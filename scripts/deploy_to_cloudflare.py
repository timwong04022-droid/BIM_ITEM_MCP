# -*- coding: utf-8 -*-
"""
Zero-Dependency Direct Cloudflare Workers + D1 Deployer (Official Cloudflare REST API v4).

Deploys AI-Ready BIM Family Library MCP v4 to Cloudflare Workers Free Tier + D1 Free Tier
(ZERO credit card / ZERO R2 / ZERO npm install required!):
  1. Discovers Cloudflare Account ID via GET /client/v4/accounts
  2. Ensures workers.dev subdomain is registered
  3. Creates (or reuses) D1 database `ai-ready-bim-db`
  4. Imports data/catalog_public_d1.sql (2,595 clean entries + FTS5 + 18 room kits) via D1 Import API
  5. Uploads ES-module Worker (`index.mjs` + `mcp_core.mjs`) with D1 binding & HF Dataset CDN vars
  6. Enables `https://ai-ready-bim-mcp.<subdomain>.workers.dev/mcp`

Reads token strictly from $env:CLOUDFLARE_API_TOKEN (never stores token in any file).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
WORKER_DIR = PROJECT_ROOT / "cloudflare_worker"
D1_SQL_PATH = PROJECT_ROOT / "data" / "catalog_public_d1.sql"
CF_API = "https://api.cloudflare.com/client/v4"


def cf_req(method: str, path: str, token: str, body=None, content_type: str | None = "application/json") -> dict:
    url = f"{CF_API}{path}"
    headers = {"Authorization": f"Bearer {token}", "User-Agent": "ai-ready-bim-mcp-deployer/4.0"}
    data = None
    if body is not None:
        if isinstance(body, (bytes, bytearray)):
            data = bytes(body)
        else:
            data = json.dumps(body).encode("utf-8")
        if content_type:
            headers["Content-Type"] = content_type
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_txt = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"Cloudflare API {method} {path} -> HTTP {e.code}: {err_txt[:600]}") from e


def ensure_subdomain(account_id: str, token: str, fallback_slug: str = "timmomo-bim") -> str:
    try:
        res = cf_req("GET", f"/accounts/{account_id}/workers/subdomain", token)
        sub = (res.get("result") or {}).get("subdomain")
        if sub:
            return sub
    except RuntimeError:
        pass
    # Register a clean workers.dev subdomain for a fresh Cloudflare account
    for cand in (fallback_slug, f"{fallback_slug}-{uuid.uuid4().hex[:5]}"):
        try:
            res = cf_req("PUT", f"/accounts/{account_id}/workers/subdomain", token, {"subdomain": cand})
            sub = (res.get("result") or {}).get("subdomain")
            if sub:
                return sub
        except RuntimeError:
            continue
    raise RuntimeError("Could not retrieve or register a workers.dev subdomain.")


def ensure_d1_database(account_id: str, token: str, db_name: str = "ai-ready-bim-db") -> str:
    res = cf_req("GET", f"/accounts/{account_id}/d1/database?per_page=100", token)
    for db in res.get("result") or []:
        if db.get("name") == db_name:
            return db["uuid"]
    created = cf_req("POST", f"/accounts/{account_id}/d1/database", token, {"name": db_name})
    return created["result"]["uuid"]


def import_sql_into_d1(account_id: str, db_id: str, sql_path: Path, token: str) -> dict:
    sql_bytes = sql_path.read_bytes()
    etag = hashlib.md5(sql_bytes).hexdigest()

    # Step 1: Init import -> get signed R2 upload URL
    init_res = cf_req(
        "POST",
        f"/accounts/{account_id}/d1/database/{db_id}/import",
        token,
        {"action": "init", "etag": etag},
    )
    r = init_res["result"]
    filename = r["filename"]
    upload_url = r.get("upload_url")

    # Step 2: Upload raw SQL file to Cloudflare's staging URL (skip if already uploaded by etag)
    if upload_url:
        put_req = urllib.request.Request(
            upload_url,
            data=sql_bytes,
            headers={"Content-Type": "application/sql"},
            method="PUT",
        )
        with urllib.request.urlopen(put_req, timeout=180) as put_resp:
            if put_resp.status not in (200, 201, 204):
                raise RuntimeError(f"R2 staging PUT failed: HTTP {put_resp.status}")

    # Step 3: Trigger ingest
    ing = cf_req(
        "POST",
        f"/accounts/{account_id}/d1/database/{db_id}/import",
        token,
        {"action": "ingest", "etag": etag, "filename": filename},
    )["result"]

    bookmark = ing.get("at_bookmark")
    # Step 4: Poll until complete
    for _ in range(90):
        st = ing.get("status")
        if st == "complete":
            return ing
        if st == "error":
            raise RuntimeError(f"D1 import failed: {ing}")
        time.sleep(2)
        ing = cf_req(
            "POST",
            f"/accounts/{account_id}/d1/database/{db_id}/import",
            token,
            {"action": "poll", "current_bookmark": bookmark},
        )["result"]
        if ing.get("at_bookmark"):
            bookmark = ing["at_bookmark"]
    raise RuntimeError(f"D1 import timed out: {ing}")


def upload_worker_script(account_id: str, script_name: str, db_id: str, token: str) -> dict:
    index_bytes = (WORKER_DIR / "src" / "index.mjs").read_bytes()
    core_bytes = (WORKER_DIR / "src" / "mcp_core.mjs").read_bytes()

    metadata = {
        "main_module": "index.mjs",
        "compatibility_date": "2026-01-01",
        "bindings": [
            {"type": "d1", "name": "DB", "id": db_id},
            {"type": "plain_text", "name": "HF_PUBLIC_REPO", "text": "timmomo/ai-ready-bim-library"},
            {"type": "plain_text", "name": "HF_SPACE_URL", "text": "https://huggingface.co/spaces/timmomo/ai-ready-bim-mcp"},
        ],
    }

    boundary = f"----CfWorkerBoundary{uuid.uuid4().hex}"
    parts = []

    def _add_part(name: str, filename: str | None, ctype: str, content: bytes):
        disp = f'form-data; name="{name}"' + (f'; filename="{filename}"' if filename else "")
        parts.append(
            f"--{boundary}\r\nContent-Disposition: {disp}\r\nContent-Type: {ctype}\r\n\r\n".encode("utf-8")
            + content
            + b"\r\n"
        )

    _add_part("metadata", None, "application/json", json.dumps(metadata).encode("utf-8"))
    _add_part("index.mjs", "index.mjs", "application/javascript+module", index_bytes)
    _add_part("mcp_core.mjs", "mcp_core.mjs", "application/javascript+module", core_bytes)
    body = b"".join(parts) + f"--{boundary}--\r\n".encode("utf-8")

    return cf_req(
        "PUT",
        f"/accounts/{account_id}/workers/scripts/{script_name}",
        token,
        body=body,
        content_type=f"multipart/form-data; boundary={boundary}",
    )


def main() -> None:
    token = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
    if not token:
        print("ERROR: Set CLOUDFLARE_API_TOKEN env var first!", file=sys.stderr)
        sys.exit(2)

    script_name = os.environ.get("CF_WORKER_NAME", "ai-ready-bim-mcp").strip()
    db_name = os.environ.get("CF_D1_NAME", "ai-ready-bim-db").strip()

    # 1. Discover Account ID
    accts = cf_req("GET", "/accounts?per_page=20", token).get("result") or []
    if not accts:
        raise RuntimeError("No Cloudflare accounts accessible with this token (ensure Account Settings:Read is enabled).")
    account_id = accts[0]["id"]
    account_name = accts[0].get("name", "")
    print(f"Cloudflare Account: {account_name} ({account_id})", flush=True)

    # 2. Subdomain
    subdomain = ensure_subdomain(account_id, token)
    worker_base = f"https://{script_name}.{subdomain}.workers.dev"
    print(f"Target Worker URL:  {worker_base}", flush=True)

    # 3. D1 Database
    db_id = ensure_d1_database(account_id, token, db_name)
    print(f"D1 Database Ready:  {db_name} ({db_id})", flush=True)

    # Update wrangler.toml with real database_id
    wt = WORKER_DIR / "wrangler.toml"
    if wt.exists():
        txt = wt.read_text(encoding="utf-8")
        txt = re.sub(r'database_id\s*=\s*"[^"]*"', f'database_id = "{db_id}"', txt)
        wt.write_text(txt, encoding="utf-8")

    # 4. Import clean 2,595-entry catalog_public_d1.sql into D1
    print(f"Importing {D1_SQL_PATH.name} ({D1_SQL_PATH.stat().st_size / 1024 / 1024:.2f} MB) into D1...", flush=True)
    imp = import_sql_into_d1(account_id, db_id, D1_SQL_PATH, token)
    print(f"D1 Import Complete: {json.dumps(imp.get('result') or imp, ensure_ascii=False)[:240]}", flush=True)

    # 5. Upload ES-module Worker + Enable workers.dev subdomain
    print(f"Uploading Worker `{script_name}` (index.mjs + mcp_core.mjs + D1 binding)...", flush=True)
    upload_worker_script(account_id, script_name, db_id, token)
    cf_req("POST", f"/accounts/{account_id}/workers/scripts/{script_name}/subdomain", token, {"enabled": True})
    print("WORKER_DEPLOYED_AND_LIVE!", flush=True)

    print(json.dumps({
        "status": "DEPLOYED_CLOUDFLARE_FREE",
        "account_id": account_id,
        "d1_database_id": db_id,
        "live_web_url": worker_base,
        "live_mcp_url": f"{worker_base}/mcp",
        "live_health_url": f"{worker_base}/health",
        "live_attribution_url": f"{worker_base}/attribution",
    }, indent=2), flush=True)


if __name__ == "__main__":
    main()
