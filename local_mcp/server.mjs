/**
 * Zero-Dependency Local MCP Server (Node.js v22 built-in node:sqlite).
 * Uses the EXACT SAME mcp_core.mjs as the Cloudflare Worker!
 *
 * Modes:
 *   node local_mcp/server.mjs                  -> MCP stdio mode (for Claude Desktop / Cursor / Antigravity)
 *   node local_mcp/server.mjs --http --port 8787 -> Local Streamable HTTP MCP + Web UI at http://127.0.0.1:8787
 */
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import readline from "node:readline";
import { fileURLToPath } from "node:url";
import { DatabaseSync } from "node:sqlite";
import { handleMcpJsonRpc, handleToolCall } from "../cloudflare_worker/src/mcp_core.mjs";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PROJECT_ROOT = path.resolve(__dirname, "..");
const DB_PATH = process.env.BIM_CATALOG_DB || path.join(PROJECT_ROOT, "data", "catalog.sqlite");
const THUMBS_DIR = path.join(PROJECT_ROOT, "public_assets", "thumbs");

const sqlite = new DatabaseSync(DB_PATH, { readOnly: true });

const dbAdapter = {
  async queryAll(sql, params = []) {
    return sqlite.prepare(sql).all(...params);
  },
  async queryOne(sql, params = []) {
    return sqlite.prepare(sql).get(...params) || null;
  },
};

const isHttp = process.argv.includes("--http");
const portIdx = process.argv.indexOf("--port");
const port = portIdx >= 0 ? Number(process.argv[portIdx + 1]) || 8787 : 8787;

if (!isHttp) {
  // Stdio JSON-RPC 2.0 (newline-delimited)
  const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
  rl.on("line", async (line) => {
    const trimmed = line.trim();
    if (!trimmed) return;
    try {
      const msg = JSON.parse(trimmed);
      const reply = await handleMcpJsonRpc(dbAdapter, msg, { baseUrl: "" });
      if (reply !== null) {
        process.stdout.write(JSON.stringify(reply) + "\n");
      }
    } catch (err) {
      const errReply = {
        jsonrpc: "2.0",
        id: null,
        error: { code: -32700, message: "Parse error: " + (err?.message || "invalid json") },
      };
      process.stdout.write(JSON.stringify(errReply) + "\n");
    }
  });
} else {
  const server = http.createServer(async (req, res) => {
    const url = new URL(req.url || "/", `http://127.0.0.1:${port}`);
    res.setHeader("Access-Control-Allow-Origin", "*");
    res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
    res.setHeader("Access-Control-Allow-Headers", "Content-Type, Authorization, Mcp-Session-Id");
    if (req.method === "OPTIONS") {
      res.writeHead(204);
      res.end();
      return;
    }

    const opts = { baseUrl: `http://127.0.0.1:${port}` };

    if (url.pathname === "/mcp" && req.method === "POST") {
      const chunks = [];
      for await (const ch of req) chunks.push(ch);
      try {
        const body = JSON.parse(Buffer.concat(chunks).toString("utf-8"));
        const reply = await handleMcpJsonRpc(dbAdapter, body, opts);
        if (reply === null) {
          res.writeHead(202);
          res.end();
          return;
        }
        res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
        res.end(JSON.stringify(reply));
      } catch (e) {
        res.writeHead(400, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ jsonrpc: "2.0", id: null, error: { code: -32700, message: String(e) } }));
      }
      return;
    }

    if (url.pathname === "/api/search" && req.method === "GET") {
      const data = await handleToolCall(
        dbAdapter,
        "search_families",
        {
          query: url.searchParams.get("q") || undefined,
          category: url.searchParams.get("category") || undefined,
          max_revit_version: url.searchParams.get("max_ver") ? Number(url.searchParams.get("max_ver")) : undefined,
          limit: url.searchParams.get("limit") ? Number(url.searchParams.get("limit")) : 12,
        },
        opts
      );
      res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
      res.end(JSON.stringify(data));
      return;
    }

    if (url.pathname.startsWith("/thumbs/") && req.method === "GET") {
      const fname = path.basename(url.pathname);
      const fp = path.join(THUMBS_DIR, fname);
      if (fs.existsSync(fp)) {
        res.writeHead(200, { "Content-Type": "image/png" });
        fs.createReadStream(fp).pipe(res);
        return;
      }
    }

    if (url.pathname === "/health") {
      const row = await dbAdapter.queryOne("SELECT COUNT(*) AS cnt FROM families");
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ ok: true, families: row?.cnt || 0 }));
      return;
    }

    res.writeHead(404);
    res.end("Not Found");
  });

  server.listen(port, "127.0.0.1", () => {
    process.stderr.write(`Open BIM Family MCP listening at http://127.0.0.1:${port}/mcp\n`);
  });
}
