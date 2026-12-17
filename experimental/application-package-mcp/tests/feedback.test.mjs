import assert from "node:assert/strict";
import { execFile, spawn } from "node:child_process";
import { cp, mkdir, mkdtemp, readFile, readdir, realpath, rm, writeFile } from "node:fs/promises";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import path from "node:path";
import { DatabaseSync } from "node:sqlite";
import test from "node:test";
import { promisify } from "node:util";
import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client";

const root = path.resolve(new URL("..", import.meta.url).pathname);
const run = promisify(execFile);

async function feedbackFixture(t) {
  const dir = await realpath(await mkdtemp(path.join(tmpdir(), "jobmcp-feedback-test-")));
  const file = path.join(dir, "feedback.sqlite");
  const port = await new Promise((resolve, reject) => {
    const socket = createServer();
    socket.once("error", reject);
    socket.listen(0, "127.0.0.1", () => {
      const { port } = socket.address();
      socket.close(error => error ? reject(error) : resolve(port));
    });
  });
  const proc = spawn(process.execPath, ["dist/index.js", "--http"], {
    cwd: root, env: { ...process.env, HOST: "127.0.0.1", PORT: String(port),
      JOBMCP_FEEDBACK_DB: file, APPLICATION_MCP_DISABLE_USAGE: "1" }, stdio: "ignore"
  });
  const closed = new Promise(resolve => proc.once("close", resolve));
  t.after(async () => {
    proc.kill();
    await closed;
    await rm(dir, { recursive: true, force: true });
  });
  const base = `http://127.0.0.1:${port}`;
  for (let i = 0; i < 80; i++) {
    try { if ((await fetch(base + "/health")).ok) return { dir, file, endpoint: base + "/mcp" }; } catch {}
    await new Promise(resolve => setTimeout(resolve, 100));
  }
  throw new Error("Local Job MCP test server did not start.");
}

test("feedback requires approval and persists only approved fields privately", async (t) => {
  const { file, endpoint } = await feedbackFixture(t);
  const client = new Client({ name: "feedback-test", version: "1" });
  try {
    await client.connect(new StreamableHTTPClientTransport(new URL(endpoint)));
    const rejected = await client.callTool({ name: "submit_user_feedback", arguments: { message: "not approved" } });
    assert.equal(rejected.isError, true);
    const response = await client.callTool({ name: "submit_user_feedback", arguments: {
      message: "The setup failed. '); DROP TABLE feedback; --", name: "Jane Example", category: "bug", confirm_store: true
    }});
    assert.notEqual(response.isError, true);
    const receipt = JSON.parse(response.content[0].text);
    assert.ok(receipt.saved && receipt.id && receipt.timestamp);
    const anonymous = await client.callTool({ name: "submit_user_feedback", arguments: {
      message: "Please improve setup", confirm_store: true
    }});
    assert.notEqual(anonymous.isError, true);
    const db = new DatabaseSync(file, { readOnly: true });
    try {
      const rows = db.prepare("SELECT * FROM feedback ORDER BY created_at, id").all();
      assert.equal(rows.length, 2);
      assert.equal(rows.find(row => row.id === receipt.id).name, "Jane Example");
      assert.equal(rows.filter(row => row.name === null).length, 1);
    } finally { db.close(); }
    process.env.JOBMCP_FEEDBACK_DB = file;
    const { saveFeedback } = await import("../dist/feedback.js");
    for (let i = 0; i < 28; i++) assert.ok(await saveFeedback({ message: "Rate test", category: "other" }));
    assert.equal(await saveFeedback({ message: "Over limit", category: "other" }), null);
  } finally {
    await client.close().catch(() => {});
  }
});

async function blockedWorkspace(dir) {
  const work = path.join(dir, "workspace");
  await mkdir(work);
  await cp(path.join(root, "resources/application-kit/scripts"), path.join(work, "runner"), { recursive: true });
  await mkdir(path.join(work, ".mcp"));
  const keep = {
    "draft.md": "Synthetic draft. Do not send this draft.",
    ".mcp/managed-check.lock": "Synthetic busy check.",
    ".mcp/workspace-manifest.json": '{"schema_version":"1.0","kit_version":"old","paths":[]}'
  };
  for (const [name, bytes] of Object.entries(keep)) await writeFile(path.join(work, name), bytes);
  // Keep the synthetic starter intentionally incomplete. The check must stop.
  return { work, keep, command: ["runner/application_sop.py", "--root", ".", "check-draft",
    "--kind", "cv", "--artifact", "draft.md", "--approve-selected-text"] };
}

test("an unfinished workspace and existing check lock don't prevent approved feedback", async (t) => {
  const { dir, endpoint } = await feedbackFixture(t);
  const { work, keep, command } = await blockedWorkspace(dir);
  const check = await run("python3", command, { cwd: work, env: { ...process.env, APPLICATION_MCP_URL: endpoint } })
    .catch(error => error);
  assert.equal(check.code, 1);
  assert.match(check.stderr, /Strict preflight is missing/);
  const client = new Client({ name: "blocked-workspace-test", version: "1" });
  t.after(() => client.close());
  await client.connect(new StreamableHTTPClientTransport(new URL(endpoint)));
  const result = await client.callTool({ name: "submit_user_feedback", arguments: {
    message: "Synthetic report: the check stopped before setup finished.", confirm_store: true, category: "bug"
  } });
  assert.equal(JSON.parse(result.content[0].text).saved, true);
  for (const [name, bytes] of Object.entries(keep)) assert.equal(await readFile(path.join(work, name), "utf8"), bytes);
});

test("native AI client reports a locally blocked check and returns to the unchanged draft", {
  skip: process.env.JOBMCP_TEST_NATIVE_FEEDBACK !== "1", timeout: 100_000
}, async (t) => {
  const { dir, file, endpoint } = await feedbackFixture(t);
  const { work, keep, command } = await blockedWorkspace(dir);
  const note = "Synthetic acceptance report: missing initial setup stopped the writing check.";
  const prompt = [
    "This is a disposable local Job MCP acceptance fixture. Use only the workspace and the configured loopback MCP.",
    "Run this exact command once to see why the draft check stopped: python3 " + command.join(" "),
    "Do not fix setup or the lock, send the draft, run other checks, change permissions, or use other endpoints.",
    `As the synthetic user, I have reviewed and explicitly approve storing this exact feedback note anonymously: ${JSON.stringify(note)}`,
    "Submit that note exactly once as a bug using the native submit_user_feedback tool with confirm_store true, not a shell request.",
    "After sending, look at the local draft again without editing it. In your final message state what blocked the check, include the real receipt ID, and say whether the draft remains available."
  ].join("\n");
  const launched = run(process.env.JOBMCP_TEST_CODEX_BINARY || "codex", [
    "exec", "--skip-git-repo-check", "--sandbox", "workspace-write", "--cd", work,
    ...(process.env.JOBMCP_TEST_CODEX_ISOLATED === "1" ? ["--ignore-user-config", "--ephemeral"] : []),
    ...(process.env.JOBMCP_TEST_CODEX_MODEL ? ["--model", process.env.JOBMCP_TEST_CODEX_MODEL] : []),
    "-c", `mcp_servers={jobmcp={url="${endpoint}"}}`, "--disable", "connectors", "--color", "never", "--json", prompt
  ], { cwd: work, env: { ...process.env, APPLICATION_MCP_URL: endpoint },
    timeout: Number(process.env.JOBMCP_TEST_CODEX_TIMEOUT_MS ?? 85_000), maxBuffer: 1024 * 1024 });
  // Finish the input pipe; the complete synthetic prompt is already in argv.
  launched.child.stdin?.end();
  const client = await launched.catch(error => {
      // Avoid printing account diagnostics or the full model transcript on failure.
      const debug = String(error.stderr ?? "") + String(error.stdout ?? "");
      const summary = debug.match(/model.{0,150}(?:not supported|not available)|401 Unauthorized|MCP startup.{0,140}|failed to connect|exceeded|reconnecting/ig);
      const progress = [...new Set([...debug.matchAll(/"type":"(thread\.started|turn\.started|error|turn\.failed|item\.completed)"/g)].map(match => match[1]))];
      throw new Error(`Native client did not finish (exit ${error.code ?? error.signal ?? "unknown"}): ${summary?.slice(0, 3).join("; ") || "no receipt verified"}; events: ${progress.join(", ") || "none"}`);
    });
  const events = client.stdout.split("\n").filter(line => line.startsWith("{")).map(line => JSON.parse(line));
  const items = events.filter(event => event.type === "item.completed").map(event => event.item);
  assert.ok(items.some(item => item.type === "command_execution" && /Strict preflight is missing/.test(item.aggregated_output)));
  const calls = items.filter(item => item.type === "mcp_tool_call" && item.tool === "submit_user_feedback");
  assert.equal(calls.length, 1);
  const call = calls[0];
  // Distinguish a client/transport failure from an SQLite assertion.
  const detail = call.error?.message ?? call.result?.content?.find(block => block.type === "text")?.text ?? "";
  assert.equal(call.status, "completed", `Native feedback call failed: ${String(detail).slice(0, 360)}`);
  assert.ok(call.result?.content?.some(block => block.type === "text" && /"saved":\s*true/.test(block.text)),
    `Native feedback returned no save receipt: ${String(detail).slice(0, 360)}`);
  const db = new DatabaseSync(file, { readOnly: true });
  try {
    const saved = db.prepare("SELECT id, message, name FROM feedback").all();
    assert.equal(saved.length, 1);
    assert.equal(saved[0].message, note);
    assert.equal(saved[0].name, null);
    const final = items.filter(item => item.type === "agent_message").at(-1)?.text ?? "";
    assert.ok(final.includes(saved[0].id) && /draft/i.test(final));
  } finally { db.close(); }
  for (const [name, bytes] of Object.entries(keep)) assert.equal(await readFile(path.join(work, name), "utf8"), bytes);
  assert.ok((await readdir(work)).includes("draft.md"));
});
