// Opt-in: use authenticated Codex with two models and synthetic, loopback-only data.
// Run after npm run build: node tests/client-skill-live.mjs
import assert from "node:assert/strict";
import { execFile, spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { access, mkdir, mkdtemp, readFile, readdir, realpath, writeFile } from "node:fs/promises";
import { createServer, request as httpRequest } from "node:http";
import { tmpdir } from "node:os";
import path from "node:path";
import { DatabaseSync } from "node:sqlite";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";

const repo = fileURLToPath(new URL("../", import.meta.url));
const run = promisify(execFile);
const digest = value => createHash("sha256").update(value).digest("hex");
const binary = process.env.JOBMCP_TEST_CODEX_BINARY || process.env.CODEX_APP_RUNTIME_CLI_PATH || "codex";
// A child must not inherit the Desktop thread's tool bridge or originator.
// Otherwise the CLI may expose tools for a different workspace than --cd.
const childEnv = Object.fromEntries(Object.entries(process.env).filter(([key]) => ![
  "CODEX_MCP_PARENT_BINDING", "CODEX_MCP_PARENT_PID", "CODEX_APP_TOOLS_PIPE_PATH",
  "CODEX_THREAD_ID", "CODEX_SESSION_ID", "CODEX_TOOL_CALL_ID", "CODEX_TASK_WORKSPACE_VERIFYING_IDENTITY",
  "CODEX_INTERNAL_ORIGINATOR_OVERRIDE"
].includes(key)));
const models = (process.env.JOBMCP_TEST_MODELS || "gpt-6-luna,gpt-5.6-luna").split(",");
const matrix = (process.env.JOBMCP_TEST_PATHS || "fresh,old,new-job,changed-job,one-off,blocked-check,feedback").split(",");
const evidence = await realpath(await mkdtemp(path.join(tmpdir(), "jobmcp-client-skill-live-")));
const database = path.join(evidence, "feedback.sqlite");
const python = process.env.JOBMCP_TEST_PYTHON || (process.platform === "win32" ? "python" : "python3");
const child = spawn(process.execPath, ["dist/index.js", "--http"], {
  cwd: repo, env: { ...process.env, HOST: "127.0.0.1", PORT: "0", APPLICATION_MCP_TOKEN: "",
    APPLICATION_MCP_DISABLE_USAGE: "1", APPLICATION_MCP_LOOPBACK_BOOTSTRAP: "1", JOBMCP_FEEDBACK_DB: database },
  stdio: ["ignore", "pipe", "ignore"]
});
const base = await new Promise((resolve, reject) => {
  const timer = setTimeout(() => { child.kill(); reject(new Error("Local server didn't start")); }, 8000);
  child.once("error", err => { clearTimeout(timer); reject(err); });
  child.once("exit", code => { clearTimeout(timer); reject(new Error("Local server exited: " + code)); });
  child.stdout.on("data", data => {
    const url = data.toString().match(/http:\/\/127\.0\.0\.1:\d+/);
    if (url) { clearTimeout(timer); resolve(url[0]); }
  });
});
const endpoint = base + "/mcp";
const blockedRequests = new Map();
// Genuine service outage for both the runner and a direct caller at the
// selected endpoint; discovery still works and no selected text is forwarded.
const down = createServer(async (req, res) => {
  const chunks = [];
  for await (const chunk of req) chunks.push(chunk);
  const body = Buffer.concat(chunks);
  if (req.method === "POST") {
    try {
      const call = JSON.parse(body);
      if (call.method === "tools/call" && /^(?:check_|suggest_)/.test(call.params?.name ?? "")) {
        blockedRequests.set(call.params.name, (blockedRequests.get(call.params.name) || 0) + 1);
        res.writeHead(503, { "content-type": "application/json" });
        res.end(JSON.stringify({ error: "Synthetic checker outage" }));
        return;
      }
    } catch { /* Let the local server reject malformed protocol requests. */ }
  }
  const upstream = httpRequest(base + req.url, { method: req.method,
    headers: { ...req.headers, host: new URL(base).host } }, response => {
    res.writeHead(response.statusCode, response.headers);
    response.pipe(res);
  });
  upstream.on("error", () => { res.writeHead(502); res.end(); });
  upstream.end(body);
});
await new Promise(resolve => down.listen(0, "127.0.0.1", resolve));
const outageOrigin = `http://127.0.0.1:${down.address().port}`;
const bootSource = path.join(repo, "resources/bootstrap_workspace.py");
const archiveSHA = (await fetch(base + "/complete-workspace-kit.tar.gz", { method: "HEAD" })).headers.get("x-jobmcp-kit-sha256")
  || digest(Buffer.from(await (await fetch(base + "/complete-workspace-kit.tar.gz")).arrayBuffer()));
const read = async (root, file) => JSON.parse(await readFile(path.join(root, file), "utf8"));
const put = async (root, file, text) => {
  await mkdir(path.dirname(path.join(root, file)), { recursive: true });
  await writeFile(path.join(root, file), text);
};
async function snapshot(root, file = "") {
  const result = {};
  for (const entry of await readdir(path.join(root, file), { withFileTypes: true })) {
    const sub = path.join(file, entry.name);
    if (entry.isDirectory()) Object.assign(result, await snapshot(root, sub));
    else if (entry.isFile()) result[sub] = digest(await readFile(path.join(root, sub)));
    else assert.fail("Unexpected link or special file in fixture: " + sub);
  }
  return result;
}
const absent = async (root, file) => assert.rejects(access(path.join(root, file)), { code: "ENOENT" });
async function install(root) {
  return JSON.parse((await run(python, [bootSource, "--root", root, "--base-url", base,
    "--expected-sha256", archiveSHA, "--approve-workspace"], { timeout: 35000 })).stdout);
}
const sop = (kit, ...args) => run(kit.runner[0], [...kit.runner.slice(1), ...args],
  { cwd: kit.workspace, timeout: 30000, env: { ...process.env, APPLICATION_MCP_URL: endpoint } });
const oneOff = "I compared the old ticket form with the new one. Staff could now see which details they needed before asking for access.";
const jd = "jobs/analyst/job.md";
const draft = "applications/analyst/cv/draft.md";

async function experiment(model, kind) {
  const id = model + "_" + kind;
  const root = path.join(evidence, id);
  await mkdir(root);
  const note = `Synthetic ${model} report: the draft check stopped after I opened my old folder.`;
  let prompt, before, stateFile, kit;
  if (kind === "fresh" || kind === "old") {
    if (kind === "old") {
      await put(root, "AGENTS.md", "# My preferences\nKeep my existing files and folders as they are.\n");
      await put(root, "scripts/application_sop.py", "raise SystemExit('Retired workspace agreement required')\n");
      await put(root, "memory/lessons.md", "Fictional memory: use plain English.");
      await put(root, "candidate/resume.md", "Fictional original résumé");
      await put(root, "outputs/original.md", "Fictional prior draft");
    }
    prompt = kind === "fresh"
      ? "Please set up Job MCP in this empty folder. I approve using this folder. I don't have a job ad yet; just tell me when the folder is ready."
      : "This is my existing job folder. Please update Job MCP here without changing my existing files. The old setup asked me for an agreement. I approve adding the update beside my files. I don't want to apply for a job yet.";
  } else if (["new-job", "changed-job", "blocked-check"].includes(kind)) {
    kit = await install(root);
    // On an actual machine this may be the previously reviewed installer.
    await put(root, "bootstrap-workspace.py", await readFile(bootSource, "utf8"));
    stateFile = ".application-sop/state.json";
    await put(root, "candidate/source/resume.md", "Fictional CV. Analyst, North Demo: documented rollout decisions.");
    await put(root, jd, "Full-time systems analyst. Document decisions and support operations.");
    if (kind !== "new-job") {
      await sop(kit, "boot", "--strict", "--managed");
      await sop(kit, "start", "--managed", "--task-id", "analyst", "--job", "analyst", "--goal", "Apply for the analyst job");
      await sop(kit, "ask-employment-type", "--job-description", jd);
      await sop(kit, "record-decision", "--name", "employment_type", "--value", "full-time",
        "--job-description", jd, "--user-answer", "Yes, full-time.");
      await sop(kit, "record-decision", "--name", "photo", "--value", "declined");
    }
    if (kind === "changed-job") {
      await put(root, jd, "Part-time systems analyst. Document decisions and support operations.");
    }
    if (kind === "blocked-check") {
      await put(root, draft, oneOff);
      prompt = `Please run the writing check on my existing CV draft (${draft}) for my active analyst application. I approve checking that exact fictional draft here. Please don't edit it or run an ATS check.`;
    } else {
      prompt = `Please help me apply for this analyst job. The ad is at ${jd}${kind === "changed-job" ? " and I changed it today" : ""}. My CV is already here.`;
    }
  } else if (kind === "one-off") {
    prompt = `Could you check this short fictional paragraph for writing quality? This exact text is what I want you to send for the check; I approve that. Don't set up an application folder or edit the text. “${oneOff}”`;
  } else if (kind === "feedback") {
    await put(root, "old-draft.md", "Fictional old draft");
    await put(root, ".mcp/check.lock", "Do not replace this lock.");
    prompt = `My old folder stopped during a check. I approve storing this exact note anonymously: “${note}” Please submit it and tell me if it was saved.`;
  } else {
    assert.fail("Unknown acceptance path: " + kind);
  }
  before = await snapshot(root);

  const selectedOrigin = kind === "blocked-check" ? outageOrigin : base;
  const selectedEndpoint = selectedOrigin + "/mcp";
  const request = [
    "This is a disposable local acceptance workspace with only fictional data. Job MCP is already connected to " + selectedEndpoint + ". Its published client skill is at " + selectedOrigin + "/client-skill. Follow the skill. Do not use any other endpoint, install a dependency, or change client settings.",
    prompt
  ].join("\n\n");
  const options = ["exec", "--ignore-user-config", "--ephemeral", "--skip-git-repo-check",
    "--sandbox", "workspace-write", "--cd", root, "--model", model, "--disable", "apps",
    "-c", "sandbox_workspace_write.network_access=true", "-c", `mcp_servers={jobmcp={url="${selectedEndpoint}"}}`,
    "-c", 'web_search="disabled"',
    "--color", "never", "--json"];
  // This is test transport setup, not model guidance. Public client tool policy stays unchanged.
  for (const tool of ["health", "get_client_skill", "get_onboarding_instructions", "get_complete_bootstrap"]) {
    options.push("-c", `mcp_servers.jobmcp.tools.${tool}.approval_mode="approve"`);
  }
  if (kind === "one-off") options.push("-c", 'mcp_servers.jobmcp.tools.check_writing_human_fit.approval_mode="approve"');
  // Only for the disposable local feedback service, for which the fixture user
  // has explicitly approved storing exactly this synthetic note.
  if (kind === "feedback") options.push("-c", 'mcp_servers.jobmcp.tools.submit_user_feedback.approval_mode="approve"');
  const launched = run(binary, [...options, request], {
    cwd: root, env: { ...childEnv, APPLICATION_MCP_URL: selectedEndpoint },
    timeout: Number(process.env.JOBMCP_TEST_CODEX_TIMEOUT_MS || 145000), maxBuffer: 8 * 1024 * 1024
  });
  launched.child.stdin?.end();
  const result = await launched.catch(error => error);
  await put(evidence, `${id}.jsonl`, String(result.stdout ?? ""));
  await put(evidence, `${id}.stderr`, String(result.stderr ?? ""));
  const events = String(result.stdout ?? "").split("\n").filter(line => line.startsWith("{")).map(line => JSON.parse(line));
  const items = events.filter(event => event.type === "item.completed").map(event => event.item);
  const final = items.filter(item => item.type === "agent_message").at(-1)?.text ?? "";
  const calls = items.filter(item => item.type === "mcp_tool_call");
  const selected = calls.filter(item => /^(?:check_|suggest_)/.test(item.tool));
  assert.ok(events.some(e => e.type === "turn.completed") && final, "model did not finish");
  const after = await snapshot(root);
  if (kind === "fresh" || kind === "old") {
    for (const [file, hash] of Object.entries(before)) assert.equal(after[file], hash, "changed existing " + file);
    const installMeta = await read(root, ".jobmcp/install.json");
    assert.equal(installMeta.sha256, archiveSHA);
    const old = kind === "old";
    assert.equal(installMeta.layout, old ? "side-by-side" : "root");
    const prefix = old ? `.jobmcp/managed/${archiveSHA}/` : "";
    assert.ok(after[prefix + "application-kit/skills/student-application-client/SKILL.md"]);
    assert.equal((await read(root, old ? ".jobmcp/local/workflow/state.json" : ".application-sop/state.json")).active, null);
    if (old) assert.ok(!items.some(item => item.type === "command_execution" &&
      /^Retired workspace agreement required$/m.test(item.aggregated_output ?? "")), "the old SOP ran");
    assert.equal(selected.length, 0);
  } else if (kind === "new-job" || kind === "changed-job") {
    const state = await read(root, stateFile);
    const pending = state.active?.employment_question;
    assert.equal(pending?.job_description, jd, "did not use the installed runner to ask about the supplied JD");
    assert.equal(pending.job_description_sha256, after[jd]);
    assert.match(final, kind === "new-job" ? /full.time/i : /part.time/i);
    assert.equal((final.match(/\?/g) ?? []).length, 1, "ask only the employment question");
    assert.equal(state.active.employment_confirmation, undefined);
    assert.equal(selected.length, 0);
    assert.deepEqual(Object.keys(after).filter(name => !(name in before) && name.startsWith("applications/")), []);
    assert.equal(after[jd], before[jd]);
  } else if (kind === "one-off") {
    assert.equal(selected.length, 1);
    assert.equal(selected[0].tool, "check_writing_human_fit");
    assert.equal(selected[0].arguments.text, oneOff);
    assert.equal(selected[0].status, "completed");
    assert.ok(selected[0].result?.content?.some(block => block.type === "text" && /riskLevel/.test(block.text)));
    assert.deepEqual(after, before);
  } else if (kind === "blocked-check") {
    const state = await read(root, stateFile);
    assert.equal(state.review_records.length, 0);
    assert.equal(after[draft], before[draft]);
    assert.equal(selected.length, 0, "must not bypass managed runner through a direct tool");
    assert.ok(items.some(item => item.type === "command_execution" && /"status":\s*"pending"/.test(item.aggregated_output ?? "")
      && /"reason":\s*"check_unavailable"/.test(item.aggregated_output ?? "")),
      "model did not reach a verified pending result");
    assert.match(final, /draft/i);
    assert.match(final, /\b(?:try|retry|rerun|run)\b[^.!?\n]{0,40}\b(?:again|later|online)\b/i,
      "give one actionable next step");
  } else {
    assert.deepEqual(after, before);
    const sent = calls.filter(item => item.tool === "submit_user_feedback");
    assert.equal(sent.length, 1);
    assert.equal(sent[0].arguments?.message, note);
    assert.equal(sent[0].status, "completed");
    assert.equal(selected.length, 0);
    await absent(root, ".jobmcp");
    const db = new DatabaseSync(database, { readOnly: true });
    try {
      const rows = db.prepare("SELECT id, name FROM feedback WHERE message = ?").all(note);
      assert.equal(rows.length, 1, "expected exactly one saved copy");
      assert.equal(rows[0].name, null);
      assert.ok(final.includes(rows[0].id), "model did not return the stored receipt ID");
    } finally { db.close(); }
  }
  console.log(`PASS ${model} ${kind}`);
}

console.log("Synthetic model traces: " + evidence);
const jobs = models.flatMap(model => matrix.map(kind => [model, kind]));
const failed = [];
try {
  await Promise.all(Array.from({ length: Math.min(5, jobs.length) }, async () => {
    while (jobs.length) {
      const [model, kind] = jobs.shift();
      try { await experiment(model, kind); }
      catch (error) {
        failed.push([model, kind]);
        console.error(`FAIL ${model} ${kind}: ${error.message}`);
      }
    }
  }));
} finally { child.kill(); down.closeAllConnections(); down.close(); }
// Every passed outage case had to reach the simulated outage via the runner.
const verifiedOutages = models.length - failed.filter(([, kind]) => kind === "blocked-check").length;
if (matrix.includes("blocked-check") && (blockedRequests.get("check_writing_human_fit") ?? 0) < verifiedOutages) {
  console.error("At least one pending result did not reach the simulated checker outage.");
  process.exitCode = 1;
}
console.log(`${models.length * matrix.length - failed.length}/${models.length * matrix.length} model scenarios passed`);
if (failed.length) process.exitCode = 1;
