#!/usr/bin/env node
/**
 * Zero-Dependency AI-Ready BIM Family MCP v4 Runner (Node.js 22+, Stdio MCP).
 * Auto-downloads & caches the 6.55 MB catalog_public.sqlite from Hugging Face Datasets on first run!
 * Exposes all 7 AI spatial tools (incl. plan_room_layout & get_batch_revit_loader), 3 Prompts, 3 Resources.
 */
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import readline from "node:readline";
import { DatabaseSync } from "node:sqlite";
import { handleMcpJsonRpc } from "./mcp_core.mjs";

const HF_REPO = process.env.HF_PUBLIC_REPO || "timmomo/ai-ready-bim-library";
const HF_BASE = `https://huggingface.co/datasets/${HF_REPO}/resolve/main`;
const CACHE_DIR = path.join(os.homedir(), ".cache", "ai-ready-bim-mcp");
const DB_PATH = path.join(CACHE_DIR, "catalog_public.sqlite");

async function ensureCatalog() {
  fs.mkdirSync(CACHE_DIR, { recursive: true });
  if (!fs.existsSync(DB_PATH) || fs.statSync(DB_PATH).size < 100_000) {
    process.stderr.write(`[ai-ready-bim-mcp] Downloading 6.55 MB catalog from ${HF_REPO}...\n`);
    const resp = await fetch(`${HF_BASE}/catalog_public.sqlite`, { redirect: "follow" });
    if (!resp.ok) throw new Error(`Failed to fetch catalog_public.sqlite: HTTP ${resp.status}`);
    fs.writeFileSync(DB_PATH, Buffer.from(await resp.arrayBuffer()));
    process.stderr.write(`[ai-ready-bim-mcp] Catalog cached at ${DB_PATH}\n`);
  }
}

await ensureCatalog();
const sqlite = new DatabaseSync(DB_PATH, { readOnly: true });
const dbAdapter = {
  async queryAll(sql, params = []) { return sqlite.prepare(sql).all(...params); },
  async queryOne(sql, params = []) { return sqlite.prepare(sql).get(...params) || null; },
};

const opts = {
  baseUrl: HF_BASE,
  r2PublicBase: HF_BASE,
  hfPublicRepo: HF_REPO,
  donationMode: true,
  checkoutUrl: `https://huggingface.co/datasets/${HF_REPO}`,
};

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
rl.on("line", async (line) => {
  const trimmed = line.trim();
  if (!trimmed) return;
  try {
    const req = JSON.parse(trimmed);
    const resp = await handleMcpJsonRpc(dbAdapter, req, opts);
    if (resp !== null) process.stdout.write(JSON.stringify(resp) + "\n");
  } catch (err) {
    process.stdout.write(JSON.stringify({ jsonrpc: "2.0", id: null, error: { code: -32700, message: String(err) } }) + "\n");
  }
});
