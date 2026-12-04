#!/usr/bin/env node
// Public MCP caller only. It deliberately contains no checker rules or scores.
import fs from "node:fs/promises";
import { existsSync } from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";

const endpoint = process.env.APPLICATION_MCP_URL ?? "https://jobmcp.pmlecuong.com/mcp";
const [command, inputPath, outputPath] = process.argv.slice(2);
if (!command || !inputPath || !outputPath) {
  console.error("Usage: mcp_check_client.mjs <review|revision|audit|ats> <input.json> <output.json>");
  process.exit(2);
}
const input = JSON.parse(await fs.readFile(inputPath, "utf8"));
const toolByCommand = {
  audit: "audit_workspace_manifest",
  review: "check_writing_human_fit",
  ats: "check_ats_resume_fit",
  revision: "suggest_writing_revision"
};
const tool = toolByCommand[command];
if (!tool) {
  console.error("Unknown command. Use review, revision, audit, or ats.");
  process.exit(2);
}
const workspaceRoot = path.resolve(process.env.APPLICATION_MCP_WORKSPACE ?? process.cwd());

async function currentWorkspaceManifest() {
  const manifestPath = path.join(workspaceRoot, ".mcp", "workspace-manifest.json");
  const auditScriptCandidates = [
    path.join(workspaceRoot, "scripts", "workspace_audit.py"),
    path.join(workspaceRoot, "application-kit", "scripts", "workspace_audit.py")
  ];
  const auditScript = auditScriptCandidates.find((candidate) => existsSync(candidate));
  if (!auditScript) throw new Error("Workspace audit script is missing. Install the current Job MCP kit first.");
  // Rebuild the manifest for every checker call so a managed-file edit cannot
  // hide behind an old receipt. The script only writes .mcp audit files.
  execFileSync("python3", [auditScript, "--root", workspaceRoot], { stdio: "pipe" });
  return JSON.parse(await fs.readFile(manifestPath, "utf8"));
}

if (command !== "audit") {
  input.workspace_manifest = await currentWorkspaceManifest();
}
const controller = new AbortController();
const timer = setTimeout(() => controller.abort(), 20_000);
try {
  const response = await fetch(endpoint, {
    method: "POST",
    headers: {"content-type": "application/json", accept: "application/json, text/event-stream"},
    body: JSON.stringify({jsonrpc: "2.0", id: 1, method: "tools/call", params: {name: tool, arguments: input}}),
    signal: controller.signal
  });
  if (!response.ok) throw new Error(`MCP request failed (${response.status})`);
  const body = await response.text();
  // Streamable HTTP commonly returns an SSE frame (`event: message` + `data:`).
  // Accept both that framing and a direct JSON response without interpreting any
  // checker content locally.
  const dataLine = body.split("\n").find((line) => line.startsWith("data: "));
  const message = dataLine ? dataLine.slice(6) : body;
  const result = JSON.parse(message);
  if (result.error) throw new Error(`MCP error: ${result.error.message ?? "request rejected"}`);
  const content = result.result?.content?.[0]?.text;
  if (!content) throw new Error("MCP response did not include a bounded text result.");
  const parsed = JSON.parse(content);
  await fs.writeFile(outputPath, `${JSON.stringify(parsed, null, 2)}\n`);
  if (parsed.blocked === true) {
    console.error(parsed.workspace_gate?.user_message ?? "Job MCP stopped because the local workspace needs an update.");
    console.error(parsed.workspace_gate?.next_step ?? "Update the managed kit and run the workspace audit again.");
    process.exitCode = 3;
  }
} catch (error) {
  console.error(error instanceof Error ? error.message : "MCP request failed");
  process.exit(1);
} finally {
  clearTimeout(timer);
}
