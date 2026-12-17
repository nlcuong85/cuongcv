import assert from "node:assert/strict";
import { execFile, spawn } from "node:child_process";
import { createHash, randomUUID } from "node:crypto";
import { access, mkdir, mkdtemp, readFile, realpath, rm, writeFile } from "node:fs/promises";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import path from "node:path";
import { DatabaseSync } from "node:sqlite";
import test from "node:test";
import { promisify } from "node:util";
import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client";

const exec = promisify(execFile);
const digest = value => createHash("sha256").update(value).digest("hex");
const source = path.resolve(new URL("..", import.meta.url).pathname);
const privateMarker = "PRIVATE_SYNTHETIC_DRAFT_MARKER";

async function fixture(t, enabled = true) {
  const dir = await realpath(await mkdtemp(path.join(tmpdir(), "jobmcp-diagnostics-")));
  const dbPath = path.join(dir, "reports.sqlite");
  const proc = spawn(process.execPath, ["dist/index.js", "--http"], {
    cwd: source, env: { ...process.env, HOST: "127.0.0.1", PORT: "0", APPLICATION_MCP_TOKEN: "",
      JOBMCP_FEEDBACK_DB: dbPath, JOBMCP_DIAGNOSTICS_ENABLED: enabled ? "1" : "0",
      APPLICATION_MCP_DISABLE_USAGE: "1", APPLICATION_MCP_LOOPBACK_BOOTSTRAP: "1" }, stdio: ["ignore", "pipe", "ignore"]
  });
  const closed = new Promise(resolve => proc.once("close", resolve));
  t.after(async () => { proc.kill(); await closed; await rm(dir, { recursive: true, force: true }); });
  const base = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error("Local Job MCP did not start")), 8000);
    proc.once("error", err => { clearTimeout(timer); reject(err); });
    proc.stdout.on("data", data => {
      const match = data.toString().match(/http:\/\/127\.0\.0\.1:(\d+)\/mcp/);
      if (match) { clearTimeout(timer); resolve(match[0].slice(0, -4)); }
    });
  });
  const client = new Client({ name: "diagnostics-test", version: "1" });
  await client.connect(new StreamableHTTPClientTransport(new URL(base + "/mcp")));
  t.after(() => client.close());
  const call = (name, args = {}) => client.callTool({ name, arguments: args });
  const plan = JSON.parse((await call("get_complete_bootstrap")).content[0].text);
  const installer = path.join(dir, "install.py");
  await writeFile(installer, await (await fetch(plan.installer_url)).text());
  const inspectDb = body => {
    const db = new DatabaseSync(dbPath, { readOnly: true });
    try { return body(db); } finally { db.close(); }
  };
  const submit = async preview => {
    assert.equal(preview.status, "preview_only");
    const denied = await call(preview.tool, preview.arguments);
    assert.equal(denied.isError, true);
    const response = await call(preview.tool, { ...preview.arguments, confirm_store: true });
    assert.notEqual(response.isError, true);
    const receipt = JSON.parse(response.content[0].text);
    assert.equal(receipt.saved, true);
    const saved = inspectDb(db => db.prepare("SELECT * FROM feedback WHERE id = ?").get(receipt.id));
    assert.equal(saved.message, preview.arguments.message);
    assert.equal(saved.run_id, preview.arguments.run_id);
    assert.equal(saved.name, null);
    assert.equal(saved.created_at, receipt.timestamp);
    return receipt;
  };
  return { dir, dbPath, base, plan, installer, submit, inspectDb };
}

async function runPython(argv, endpoint, expectedCode = 0) {
  const result = await exec(argv[0], argv.slice(1), { timeout: 35_000,
    env: { ...process.env, APPLICATION_MCP_URL: endpoint } }).catch(error => error);
  assert.equal(result.code ?? 0, expectedCode, result.stderr);
  return result.stdout.trimStart().startsWith("{") ? JSON.parse(result.stdout) : result.stdout.trim();
}

const installArgs = (f, root, sha, ...more) => ["python3", f.installer, "--root", root, "--base-url", f.base,
  "--expected-sha256", sha, "--approve-workspace", "--verify-ready", ...more];

for (const mode of ["fresh", "old"]) {
  test(`${mode}: setup and draft retries correlate; two approved reports work with diagnostics off`, async t => {
    const f = await fixture(t);
    const root = path.join(f.dir, "Workspace");
    await mkdir(root);
    const prior = {
      "AGENTS.md": "My legacy instructions, not for the server.",
      "SOP.py": "A customized legacy file that is never executed.",
      "memory.md": "User-owned memory outside the kit."
    };
    if (mode === "old") for (const [file, text] of Object.entries(prior)) await writeFile(path.join(root, file), text);
    const side = mode === "old" ? ["--side-by-side"] : [];
    const failed = await runPython(installArgs(f, root, "0".repeat(64), ...side), f.base + "/mcp", 1);
    assert.equal(failed.code, "checksum_mismatch");
    assert.equal(failed.diagnostics_sharing, false);
    const setupPreview = await runPython(["python3", f.installer, "--root", root, "--report-preview", failed.run_id]);
    await assert.rejects(access(f.dbPath));
    const receipt1 = await f.submit(setupPreview);
    assert.match(setupPreview.arguments.message, /checksum/);
    const installed = await runPython(installArgs(f, root, f.plan.archive_sha256, ...side, "--retry-run", failed.run_id));
    assert.equal(installed.status, "ready_for_local_work");
    assert.equal(installed.run_status, "recovered");
    assert.equal(installed.run_id, failed.run_id);
    assert.equal(installed.attempt, 2);
    assert.notEqual(installed.request_id, failed.request_id);
    assert.equal(await realpath(installed.kit_root) === root, mode === "fresh");
    const runner = (args, code = 0, endpoint = f.base + "/mcp") => runPython([...installed.runner, ...args], endpoint, code);
    await writeFile(path.join(root, "job.md"), "Full-time process analyst. Use Jira, write acceptance criteria and document workflows.");
    const draft = `Process analyst. Mapped incident handling in Jira and wrote acceptance criteria for duplicate tickets. ${privateMarker}`;
    await writeFile(path.join(root, "draft.md"), draft);
    await runner(["start", "--managed", "--task-id", "case-one", "--job", "process-analyst", "--goal", "test"]);
    await runner(["ask-employment-type", "--job-description", "job.md"]);
    await runner(["record-decision", "--name", "employment_type", "--value", "full-time", "--job-description", "job.md",
      "--user-answer", "Yes, full time."]);
    await runner(["record-decision", "--name", "photo", "--value", "declined"]);
    await runner(["record-decision", "--name", "signature", "--value", "declined"]);
    await runner(["record-decision", "--name", "enclosures", "--value", "cv_only_warned"]);
    let packets = 0;
    let observedId;
    const fault = createServer(async (req, res) => {
      const body = [];
      for await (const chunk of req) body.push(chunk);
      const request = JSON.parse(Buffer.concat(body));
      packets++;
      observedId = request.id;
      res.writeHead(mode === "old" ? 200 : 503, { "content-type": "application/json" });
      res.end(JSON.stringify({ jsonrpc: "2.0", id: request.id, result: { isError: true, content: [{ type: "text", text: privateMarker }] } }));
    });
    await new Promise(resolve => fault.listen(0, "127.0.0.1", resolve));
    t.after(() => fault.close());
    const check = ["check-draft", "--kind", "ats", "--artifact", "draft.md", "--approve-selected-text"];
    const blocked = await runner(check, 3, `http://127.0.0.1:${fault.address().port}/mcp`);
    assert.equal(blocked.status, "pending");
    assert.equal(blocked.code, mode === "old" ? "mcp_rejected" : "http_rejected");
    assert.equal(blocked.attempt, 1);
    assert.equal(blocked.request_id, observedId);
    assert.equal(packets, 1);
    const checkPreview = await runner(["report-preview", "--run-id", blocked.run_id]);
    assert.doesNotMatch(JSON.stringify(checkPreview), new RegExp(privateMarker));
    assert.equal(f.inspectDb(db => db.prepare("SELECT count(*) AS n FROM feedback").get().n), 1);
    const receipt2 = await f.submit(checkPreview);
    assert.notEqual(receipt1.id, receipt2.id);
    const recovered = await runner([...check, "--retry-run", blocked.run_id]);
    assert.equal(recovered.status, "completed");
    assert.equal(recovered.run_status, "recovered");
    assert.equal(recovered.run_id, blocked.run_id);
    assert.equal(recovered.attempt, 2);
    assert.notEqual(recovered.request_id, blocked.request_id);
    assert.equal((await runner(["diagnostics-sharing", "status"])).diagnostics_sharing, false);
    assert.equal(f.inspectDb(db => db.prepare("SELECT name FROM sqlite_master WHERE name='diagnostic_events'").get()), undefined);
    assert.equal(await readFile(path.join(root, "draft.md"), "utf8"), draft);
    if (mode === "old") for (const [file, text] of Object.entries(prior)) assert.equal(await readFile(path.join(root, file), "utf8"), text);
    for (const id of [failed.run_id, blocked.run_id]) {
      for (const index of [1, 2]) {
        const row = await readFile(path.join(root, ".jobmcp", "diagnostics", id, `${index}.json`), "utf8");
        assert.doesNotMatch(row, new RegExp(privateMarker));
      }
    }
  });
}

test("opt-in upload records recovery; malformed, duplicate and browser requests cannot pollute the table", async t => {
  const f = await fixture(t);
  const root = path.join(f.dir, "Workspace");
  await mkdir(root);
  const failed = await runPython(installArgs(f, root, "0".repeat(64), "--share-diagnostics"), undefined, 1);
  const recovered = await runPython(installArgs(f, root, f.plan.archive_sha256, "--share-diagnostics", "--retry-run", failed.run_id));
  assert.equal(recovered.run_status, "recovered");
  const read = () => f.inspectDb(db => db.prepare("SELECT * FROM diagnostic_events ORDER BY attempt").all());
  const [first, second] = read();
  assert.equal(first.outcome, "failed");
  assert.equal(second.outcome, "completed");
  assert.equal(second.run_id, first.run_id);
  assert.notEqual(second.request_id, first.request_id);
  assert.equal(f.inspectDb(db => db.prepare("SELECT status FROM diagnostic_run_status WHERE run_id = ?").get(first.run_id).status),
    "failed_then_recovered");
  assert.equal((await fetch(f.base + "/diagnostics")).status, 405);
  const { received_at, ...data } = first;
  for (const key of ["request_id", "http_status"]) if (data[key] === null) delete data[key];
  const event = { schema_version: 1, ...data };
  const post = (body, extra = {}) => fetch(f.base + "/diagnostics", { method: "POST",
    headers: { "content-type": "application/json", ...extra }, body: JSON.stringify(body) });
  assert.equal((await post(event)).status, 200);
  assert.equal((await post({ ...event, code: "setup_failed" })).status, 409);
  assert.equal((await post({ ...event, event_id: randomUUID() })).status, 409);
  assert.equal((await post({ ...event, text: privateMarker })).status, 400);
  assert.equal((await post({ ...event, text: "x".repeat(5000) })).status, 413);
  assert.equal((await post(event, { Origin: "https://example.test" })).status, 403);
  assert.equal(read().length, 2);
});

test("the server can disable uploads independently; feedback migrates an old database in place", async t => {
  const f = await fixture(t, false);
  assert.equal((await fetch(f.base + "/diagnostics", { method: "POST" })).status, 404);
  const db = new DatabaseSync(f.dbPath);
  db.exec(`CREATE TABLE feedback (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, name TEXT, category TEXT NOT NULL, message TEXT NOT NULL);
    INSERT INTO feedback VALUES ('old-receipt','2001-01-01T00:00:00.000Z',NULL,'bug','Keep this note');`);
  db.close();
  await f.submit({ status: "preview_only", tool: "submit_user_feedback",
    arguments: { message: "I was not able to start.", category: "bug", run_id: randomUUID() } });
  assert.equal(f.inspectDb(database => database.prepare("SELECT message FROM feedback WHERE id='old-receipt'").get().message), "Keep this note");
});
