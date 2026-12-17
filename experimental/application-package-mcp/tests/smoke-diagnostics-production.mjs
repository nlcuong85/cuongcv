import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdir, mkdtemp, readFile, realpath, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client";

if (process.env.JOBMCP_APPROVED_SYNTHETIC_PROD_TEST !== "1") {
  throw new Error("Explicit synthetic production test switch is required.");
}
const endpoint = process.env.MCP_URL ?? "https://jobmcp.pmlecuong.com/mcp";
const base = new URL(endpoint);
base.pathname = "/";
const client = new Client({ name: "jobmcp-production-diagnostics-smoke", version: "1" });
await client.connect(new StreamableHTTPClientTransport(new URL(endpoint)));
try {
  const tool = (name, args = {}) => client.callTool({ name, arguments: args });
  const bootstrap = JSON.parse((await tool("get_complete_bootstrap")).content[0].text);
  const installerBytes = await (await fetch(bootstrap.installer_url)).text();
  for (const kind of ["fresh", "old"]) {
    const temporary = await mkdtemp(path.join(tmpdir(), `jobmcp-prod-diagnostics-${kind}-`));
    const root = path.join(temporary, "Workspace");
    await mkdir(root);
    const installer = path.join(temporary, "reviewed-installer.py");
    const old = path.join(root, "AGENTS.md");
    await writeFile(installer, installerBytes);
    if (kind === "old") await writeFile(old, "Synthetic personalized old workspace. Keep unchanged.\n");
    const args = ["--root", root, "--base-url", base.href, "--approve-workspace", "--verify-ready",
      ...(kind === "old" ? ["--side-by-side"] : [])];
    let failed;
    try {
      execFileSync("python3", [installer, ...args, "--expected-sha256", "0".repeat(64)], { encoding: "utf8", timeout: 65_000 });
      throw new Error("Synthetic checksum failure did not fail.");
    } catch (error) {
      failed = JSON.parse(error.stdout);
    }
    assert.equal(failed.code, "checksum_mismatch");
    assert.equal(failed.diagnostics_sharing, false);
    const preview = JSON.parse(execFileSync("python3", [installer, "--root", root, "--report-preview", failed.run_id],
      { encoding: "utf8" }));
    assert.equal(preview.status, "preview_only");
    assert.equal(preview.arguments.run_id, failed.run_id);
    const denied = await tool("submit_user_feedback", preview.arguments);
    assert.equal(denied.isError, true);
    const approved = { ...preview.arguments,
      message: `PRODUCTION SYNTHETIC TEST ${kind}: ${preview.arguments.message}`,
      confirm_store: true };
    const result = await tool("submit_user_feedback", approved);
    assert.notEqual(result.isError, true);
    const receipt = JSON.parse(result.content[0].text);
    assert.equal(receipt.saved, true);
    const ready = JSON.parse(execFileSync("python3", [installer, ...args, "--expected-sha256",
      bootstrap.archive_sha256, "--retry-run", failed.run_id], { encoding: "utf8", timeout: 65_000 }));
    assert.equal(ready.status, "ready_for_local_work");
    assert.equal(ready.run_status, "recovered");
    assert.equal(ready.run_id, failed.run_id);
    assert.notEqual(ready.request_id, failed.request_id);
    assert.equal(ready.diagnostics_sharing, false);
    assert.equal(ready.kit_root === await realpath(root), kind === "fresh");
    if (kind === "old") assert.equal(await readFile(old, "utf8"), "Synthetic personalized old workspace. Keep unchanged.\n");
    console.log(JSON.stringify({ kind, run_id: failed.run_id, receipt_id: receipt.id, recovered: true,
      old_files_preserved: kind === "old", diagnostics_sharing: ready.diagnostics_sharing }));
  }
} finally {
  await client.close();
}
