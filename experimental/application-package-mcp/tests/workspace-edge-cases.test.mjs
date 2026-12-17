import assert from "node:assert/strict";
import { execFile, spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { access, chmod, mkdir, mkdtemp, readFile, readdir, realpath, rm, symlink, writeFile } from "node:fs/promises";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import path from "node:path";
import { after, before, test } from "node:test";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client";

const repo = fileURLToPath(new URL("../", import.meta.url));
const installer = path.join(repo, "resources/bootstrap_workspace.py");
const run = promisify(execFile);
const python = process.env.JOBMCP_TEST_PYTHON || (process.platform === "win32" ? "python" : "python3");
const digest = value => createHash("sha256").update(value).digest("hex");
let proc, base, archive, hash;

before(async () => {
  proc = spawn(process.execPath, ["dist/index.js", "--http"], { cwd: repo,
    env: { ...process.env, HOST: "127.0.0.1", PORT: "0", APPLICATION_MCP_TOKEN: "", APPLICATION_MCP_DISABLE_USAGE: "1" },
    stdio: ["ignore", "pipe", "ignore"] });
  base = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error("Local Job MCP did not start")), 8000);
    proc.once("error", err => { clearTimeout(timer); reject(err); });
    proc.once("exit", code => { clearTimeout(timer); reject(new Error("MCP exited: " + code)); });
    proc.stdout.on("data", data => {
      const m = data.toString().match(/http:\/\/127\.0\.0\.1:\d+/);
      if (m) { clearTimeout(timer); resolve(m[0]); }
    });
  });
  const response = await fetch(base + "/complete-workspace-kit.tar.gz");
  assert.ok(response.ok);
  archive = Buffer.from(await response.arrayBuffer());
  hash = digest(archive);
});
after(() => proc?.kill());

async function workspace(t, name = "Job Applications") {
  const parent = await realpath(await mkdtemp(path.join(tmpdir(), "jobmcp-workspace-edge-")));
  const root = path.join(parent, name);
  await mkdir(root, { recursive: true });
  t.after(() => rm(parent, { recursive: true, force: true }));
  return root;
}
async function put(root, relative, contents) {
  const dest = path.join(root, relative);
  await mkdir(path.dirname(dest), { recursive: true });
  await writeFile(dest, contents);
}
async function fixtureServer(t, handler) {
  const server = createServer(handler);
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  t.after(() => new Promise(resolve => server.close(resolve)));
  return `http://127.0.0.1:${server.address().port}`;
}
async function install(root, { url = base, sha = hash, flags = [], approve = true } = {}) {
  const result = await run(python, [installer, "--root", root, "--base-url", url, "--expected-sha256", sha,
    ...(approve ? ["--approve-workspace"] : []), ...flags], { cwd: repo, timeout: 35_000 });
  return JSON.parse(result.stdout);
}
async function changedArchive(t) {
  // Change the gzip header timestamp byte, not the contents; this exercises
  // routing to a new archive hash without a dependency on an older live release.
  const bytes = Buffer.from(archive);
  bytes[4] ^= 1;
  const url = await fixtureServer(t, (_req, res) => res.end(bytes));
  return { url, sha: digest(bytes) };
}
function sop(installed, ...args) {
  return run(installed.runner[0], [...installed.runner.slice(1), ...args],
    { cwd: installed.workspace, env: { ...process.env, APPLICATION_MCP_URL: base + "/mcp" }, timeout: 24_000 });
}
async function start(kit, id, job = id) {
  return JSON.parse((await sop(kit, "start", "--managed", "--task-id", id, "--job", job, "--goal", "workspace test")).stdout);
}
async function confirm(kit, jd, kind) {
  assert.equal(JSON.parse((await sop(kit, "ask-employment-type", "--job-description", jd)).stdout).status, "ask_user");
  await sop(kit, "record-decision", "--name", "employment_type", "--value", kind, "--job-description", jd,
    "--user-answer", `Yes, I confirm ${kind}.`);
}
async function nativeClient() {
  const client = new Client({ name: "workspace-edge-cases", version: "1" });
  await client.connect(new StreamableHTTPClientTransport(new URL(base + "/mcp")));
  return client;
}
async function readJson(root, file) { return JSON.parse(await readFile(path.join(root, file), "utf8")); }
async function newProject(t) {
  const root = await workspace(t), kit = await install(root);
  await sop(kit, "boot", "--strict", "--managed");
  return { root, kit };
}

test("WS01 — app settings alone still get a visible fresh workspace", async t => {
  const root = await workspace(t);
  const settings = { ".codex/config.toml": "# user-owned settings\n", ".git/config": "# synthetic git config\n",
    "bootstrap-workspace.py": "# user's reviewed download\n" };
  for (const [file, text] of Object.entries(settings)) await put(root, file, text);
  const kit = await install(root);
  assert.equal(kit.kit_root, root);
  for (const folder of ["candidate/source", "jobs", "applications"]) assert.ok((await readdir(path.join(root, folder))).includes(".gitkeep"));
  for (const [file, text] of Object.entries(settings)) assert.equal(await readFile(path.join(root, file), "utf8"), text);
});

test("WS02 — identical setup reuses the runner and remembers the active job", async t => {
  const { root, kit } = await newProject(t);
  await start(kit, "current");
  await sop(kit, "memory-save", "--scope", "lasting", "--key", "tone", "--value", "Short sentences");
  await put(root, "application-kit/templates/cv_english_modern.html", "User-managed customization");
  const again = await install(root);
  assert.equal(again.installed, 0);
  assert.equal(again.updated, 0);
  assert.deepEqual(again.runner, kit.runner);
  assert.equal(await readFile(path.join(root, "application-kit/templates/cv_english_modern.html"), "utf8"), "User-managed customization");
  await assert.rejects(access(path.join(root, ".jobmcp/managed")));
  const resumed = await start(again, "current");
  assert.equal(resumed.memory_brief.confirmed_preferences[0].value, "Short sentences");
});

test("WS03 — upgrade resumes a verified job but never imports old review records", async t => {
  const { root, kit } = await newProject(t);
  const jd = "jobs/active/job.md", draft = "applications/active/cv/draft.md";
  await put(root, jd, "Full-time systems analyst. Write specifications and document changes.");
  await put(root, draft, "Synthetic draft about documenting changes.");
  await start(kit, "task", "active");
  await confirm(kit, jd, "full-time");
  await sop(kit, "memory-save", "--scope", "job", "--key", "tone", "--value", "Explain the rollout");
  await sop(kit, "record-decision", "--name", "photo", "--value", "declined");
  const score = JSON.parse((await sop(kit, "check-draft", "--kind", "ats", "--artifact", draft, "--approve-selected-text")).stdout);
  assert.equal(score.status, "completed");
  const old = await readFile(path.join(root, ".application-sop/state.json"));
  // A second fixture has the same legacy state, but an edited JD.
  const edited = await workspace(t, "Changed job");
  await put(edited, ".application-sop/state.json", old);
  await put(edited, jd, "A different full-time job.");
  const release = await changedArchive(t);
  const newer = await install(root, release);
  await sop(newer, "boot", "--strict", "--managed");
  const resumed = await start(newer, "task", "active");
  assert.equal(resumed.legacy_resume.status, "resume_current_job");
  assert.equal(resumed.memory_brief.job_only[0].value, "Explain the rollout");
  const status = JSON.parse((await sop(newer, "health")).stdout);
  assert.equal((await readJson(root, ".jobmcp/local/workflow/state.json")).active.employment_type, "full-time");
  assert.equal(status.photo_decision, "declined");
  assert.equal(status.ats_records, 0);
  assert.deepEqual(await readFile(path.join(root, ".application-sop/state.json")), old);
  assert.equal(await readFile(path.join(root, draft), "utf8"), "Synthetic draft about documenting changes.");
  await sop(newer, "memory-closeout", "--outcome", "nothing_new");
  await sop(newer, "close-job");
  assert.equal((await start(newer, "next")).legacy_resume, null);
  const changed = await install(edited, release);
  await sop(changed, "boot", "--strict", "--managed");
  assert.equal((await start(changed, "task", "active")).legacy_resume.status, "confirm_job_again");
  assert.equal((await readJson(edited, ".jobmcp/local/workflow/state.json")).active.employment_type, undefined);
});

test("WS04 — a customized workspace keeps all of its original file bytes", async t => {
  const root = await workspace(t);
  const files = { "SOP.py": "custom", "AGENTS.md": "custom policy", "candidate/source/My CV.pdf": Buffer.from([0, 255, 31]),
    "outputs/older/final.pdf": Buffer.from([16, 0, 12]), "my-archive/past application.md": "keep",
    "profile/master_profile.json": '{"owner":"synthetic"}', "memory/lessons.md": "private",
    "jobs/original/job.md": "original advert", "applications/old/cv/draft.md": "old draft" };
  for (const [file, data] of Object.entries(files)) await put(root, file, data);
  const kit = await install(root);
  assert.equal(kit.kit_root, path.join(root, ".jobmcp", "managed", hash));
  for (const [file, data] of Object.entries(files)) assert.deepEqual(await readFile(path.join(root, file)), Buffer.from(data));
  assert.deepEqual((await readdir(root)).sort(), [".jobmcp", ...new Set(Object.keys(files).map(file => file.split("/")[0]))].sort());
});

test("WS05 — a late target conflict does not publish a partial kit or replace the runner", async t => {
  const { root, kit } = await newProject(t);
  const release = await changedArchive(t);
  const slot = path.join(root, ".jobmcp", "managed", release.sha);
  await mkdir(path.join(slot, "profile", "master_profile.json"), { recursive: true });
  const marker = await readFile(path.join(root, ".jobmcp/install.json"));
  await assert.rejects(install(root, release), /not a regular file/);
  assert.deepEqual(await readdir(slot), ["profile"]);
  assert.deepEqual(await readFile(path.join(root, ".jobmcp/install.json")), marker);
  assert.equal((await start(kit, "still-available")).status, "started_or_resumed");
});

test("WS06 — a failed download writes only redacted local diagnostics, not application files", async t => {
  const root = await workspace(t);
  const broken = await fixtureServer(t, (_req, res) => {
    res.writeHead(200, { "content-length": archive.length });
    res.end(archive.subarray(0, 12));
  });
  const unavailable = await fixtureServer(t, (_req, res) => { res.writeHead(503); res.end(); });
  for (const [url, sha] of [[broken, hash], [base, "0".repeat(64)], [unavailable, hash]]) {
    await assert.rejects(install(root, { url, sha }), /No application files were changed/);
    assert.deepEqual(await readdir(root), [".jobmcp"]);
    assert.deepEqual(await readdir(path.join(root, ".jobmcp")), ["diagnostics"]);
  }
});

test("WS07 — two agents installing together get one installed copy and one runner", async t => {
  const root = await workspace(t);
  await put(root, "legacy.txt", "keep");
  const [a, b] = await Promise.all([install(root), install(root)]);
  assert.deepEqual(a.runner, b.runner);
  assert.equal([a, b].filter(row => row.installed > 0).length, 1);
  assert.deepEqual(await readdir(path.join(root, ".jobmcp/managed")), [hash]);
  assert.equal(await readFile(path.join(root, "legacy.txt"), "utf8"), "keep");
});

test("WS08 — an unapproved, broad, read-only or linked destination stops before install", async t => {
  const root = await workspace(t);
  await assert.rejects(install(root, { approve: false }), /approve the exact workspace/);
  await assert.rejects(install(path.parse(root).root), /not a home\/Documents root/);
  assert.deepEqual(await readdir(root), []);
  const outside = await workspace(t, "Do not touch");
  await mkdir(path.join(root, ".jobmcp"));
  await symlink(outside, path.join(root, ".jobmcp", "managed"), process.platform === "win32" ? "junction" : "dir");
  await assert.rejects(install(root, { flags: ["--side-by-side"] }), /Symlink in workspace path|escapes workspace/);
  assert.deepEqual(await readdir(outside), []);
  if (process.platform !== "win32" && process.getuid?.() !== 0) {
    await chmod(outside, 0o500);
    try { await assert.rejects(install(outside), /not writable/); }
    finally { await chmod(outside, 0o700); }
  }
});

test("WS09 — runner works in a spaced, accented cloud-style path and handles a missing local file", async t => {
  const root = await workspace(t, "OneDrive - Example/Ứng tuyển Köln");
  const kit = await install(root);
  await sop(kit, "boot", "--strict", "--managed");
  await start(kit, "paths");
  const missing = await run(python, [path.join(root, "application-kit/scripts/ingest_cv.py"),
    "--root", root, "candidate/source/Chưa tải xuống.pdf"], { cwd: root }).catch(error => error);
  assert.notEqual(missing.code, 0);
  assert.match(missing.stderr, /download|available locally/i);
  await assert.rejects(access(path.join(root, "candidate/extracted/cv-source.md")));
  assert.equal(kit.runner.at(-1), root);
});

test("WS10 — public setup and the actual fresh folder agree on originals, jobs and outputs", async t => {
  const root = await workspace(t);
  const kit = await install(root);
  const client = await nativeClient();
  t.after(() => client.close());
  const results = await client.callTool({ name: "get_onboarding_instructions", arguments: {} });
  const guide = JSON.parse(results.content[0].text).instructions;
  const setup = await (await fetch(base + "/agent-setup.md")).text();
  const readme = await readFile(path.join(root, "README.md"), "utf8");
  const agentGuide = await readFile(path.join(root, "AGENTS.md"), "utf8");
  const skill = JSON.parse((await client.callTool({ name: "get_client_skill", arguments: {} })).content[0].text);
  assert.equal(kit.client_skill, path.join(root, skill.installed_path));
  assert.equal(await readFile(kit.client_skill, "utf8"), skill.content);
  const publicSkill = await (await fetch(base + "/client-skill")).json();
  for (const key of ["path", "installed_path", "content"]) assert.equal(publicSkill[key], skill[key]);
  for (const name of ["candidate/source/", "jobs/", "applications/"]) {
    for (const text of [guide, setup, readme]) assert.ok(text.includes(name), `document omits ${name}`);
    assert.ok((await readdir(path.join(root, name))).includes(".gitkeep"));
  }
  for (const file of ["outputs", "CHANGELOG.md", "MIGRATION.md", "context_pack.md", "jobs/sample-product-analyst",
    "candidate/writing-samples/sample.md"]) await assert.rejects(access(path.join(root, file)));
  assert.match(agentGuide, /Original CV and optional assets: `candidate\/source\/\x60/);
  assert.match(agentGuide, /New drafts and finished packages: `applications\/<target>\/\x60/);
  assert.doesNotMatch(agentGuide, /`outputs\/<target>\//);
});

test("installed runner lookup and handoff do not use or change the old workspace", async t => {
  const root = await workspace(t, "Old résumé with spaces");
  const original = {
    "AGENTS.md": "My existing job rules.",
    "scripts/application_sop.py": "raise SystemExit('Retired workspace agreement')",
    "memory/mine.md": "Keep this memory.",
    "candidate/cv.md": "Keep the original CV.",
    "outputs/previous.md": "Keep the previous output.",
  };
  for (const [file, bytes] of Object.entries(original)) await put(root, file, bytes);
  const kit = await install(root, { flags: ["--side-by-side"] });
  const meta = path.join(root, ".jobmcp/install.json");
  const originalMeta = await readFile(meta);
  const saved = JSON.parse(originalMeta);
  const located = JSON.parse((await run(python, [installer, "--root", root, "--locate",
    "--base-url", "http://127.0.0.1:1"])).stdout);
  assert.deepEqual(located.runner, kit.runner);
  assert.deepEqual(saved.runner, kit.runner);
  assert.equal(saved.workspace, root);
  assert.equal(located.client_skill, kit.client_skill);
  assert.deepEqual(await readFile(meta), originalMeta);
  await assert.rejects(access(path.join(root, ".jobmcp/local/workflow")));
  await sop(located, "boot", "--strict", "--managed");
  assert.equal((await readJson(root, ".jobmcp/local/workflow/state.json")).active, null);
  const started = await start(located, "role");
  assert.deepEqual(started.runner, kit.runner);
  const handoff = await readFile(path.join(root, ".jobmcp/local/workflow/SOP_STATE.md"), "utf8");
  assert.ok(handoff.includes(JSON.stringify(kit.runner).replaceAll(",", ", ")));
  assert.doesNotMatch(handoff, /python3 scripts\/application_sop/);
  const jd = "jobs/role/job.md";
  await put(root, jd, "Full-time systems analyst.");
  await confirm(located, jd, "full-time");
  assert.equal(JSON.parse((await sop(located, "ask-employment-type", "--job-description", jd)).stdout).status, "already_confirmed");
  await put(root, jd, "Part-time systems analyst.");
  const changed = JSON.parse((await sop(located, "ask-employment-type", "--job-description", jd)).stdout);
  assert.equal(changed.status, "ask_user");
  assert.match(changed.question, /part-time/);
  const state = await readJson(root, ".jobmcp/local/workflow/state.json");
  assert.equal(state.active.employment_confirmation, undefined);
  for (const [file, bytes] of Object.entries(original)) assert.equal(await readFile(path.join(root, file), "utf8"), bytes);
});

test("one-step bootstrap verifies readiness without starting a job or touching old files", async t => {
  for (const old of [false, true]) {
    const root = await workspace(t, old ? "Existing résumé folder" : "Fresh setup");
    const oldFiles = old ? {
      "AGENTS.md": "My instructions.", "scripts/application_sop.py": "raise SystemExit('old SOP must not run')",
      "candidate/source/original.pdf": Buffer.from([1, 200, 30]), "memory/lessons.md": "My notes",
      "outputs/letter.md": "My draft",
    } : {};
    for (const [file, contents] of Object.entries(oldFiles)) await put(root, file, contents);
    const kit = await install(root, { flags: ["--verify-ready", ...(old ? ["--side-by-side"] : [])] });
    assert.equal(kit.status, "ready_for_local_work");
    assert.equal((await readJson(root, old ? ".jobmcp/local/workflow/state.json" : ".application-sop/state.json")).active, null);
    if (old) await assert.rejects(access(path.join(root, ".application-sop/state.json")));
    for (const [file, contents] of Object.entries(oldFiles)) {
      assert.deepEqual(await readFile(path.join(root, file)), Buffer.from(contents));
    }
  }
});

test("intake starts from an actual local JD, resumes its question, and will not replace another job", async t => {
  const root = await workspace(t), kit = await install(root);
  const jd = "jobs/analyst/job.md", other = "jobs/designer/job.md";
  await put(root, jd, "Full-time systems analyst.");
  await put(root, other, "Part-time designer.");
  const first = JSON.parse((await sop(kit, "intake-job", "--job-description", jd)).stdout);
  assert.equal(first.status, "ask_user");
  assert.match(first.question, /full-time/);
  const state = await readJson(root, ".application-sop/state.json");
  assert.equal(state.active.job_slug, "analyst");
  assert.equal(state.active.employment_confirmation, undefined);
  assert.deepEqual(JSON.parse((await sop(kit, "intake-job", "--job-description", jd)).stdout), first);
  await assert.rejects(sop(kit, "intake-job", "--job-description", other), /Another job is active/);
  await sop(kit, "record-decision", "--name", "employment_type", "--value", "full-time",
    "--job-description", jd, "--user-answer", "Yes, full-time.");
  assert.equal(JSON.parse((await sop(kit, "intake-job", "--job-description", jd)).stdout).status, "already_confirmed");
  await put(root, jd, "Part-time systems analyst.");
  assert.match(JSON.parse((await sop(kit, "intake-job", "--job-description", jd)).stdout).question, /part-time/);
  assert.equal((await readJson(root, ".application-sop/state.json")).active.employment_confirmation, undefined);
});

test("WS11 — unusual legacy memory is usable locally without re-asking or exposing its path", async t => {
  const root = await workspace(t);
  const file = "data/Hidden candidate notes.md";
  await put(root, file, "SYNTHETIC_PRIVATE_MEMORY: keep sentence length short.");
  for (let i = 0; i < 36; i++) await put(root, `misc/${i}-preferences.md`, "Crowded synthetic notes folder.");
  const kit = await install(root);
  await sop(kit, "boot", "--strict", "--managed");
  await start(kit, "crowded");
  await sop(kit, "memory-register", "--source", file);
  await sop(kit, "memory-save", "--scope", "lasting", "--key", "tone", "--value", "Short sentences");
  const brief = (await start(kit, "crowded")).memory_brief;
  assert.ok(brief.local_sources.includes(file));
  assert.equal(brief.confirmed_preferences[0].value, "Short sentences");
  assert.ok(brief.legacy_excerpts.length <= 12);
  const manifest = await readFile(path.join(root, kit.manifest), "utf8");
  assert.doesNotMatch(manifest, /Hidden candidate notes|SYNTHETIC_PRIVATE_MEMORY/);
});

test("WS12 — second job cannot inherit the first job's employment answer or score", async t => {
  const { root, kit } = await newProject(t);
  await put(root, "jobs/one/job.md", "Werkstudent product analyst. Support data quality.");
  await put(root, "jobs/two/job.md", "Full-time product analyst. Support data quality.");
  await put(root, "draft.md", "Synthetic applicant handled data quality tickets.");
  await start(kit, "one");
  await confirm(kit, "jobs/one/job.md", "working-student");
  await sop(kit, "record-decision", "--name", "photo", "--value", "declined");
  assert.equal(JSON.parse((await sop(kit, "check-draft", "--kind", "ats", "--artifact", "draft.md", "--approve-selected-text")).stdout).cached, false);
  await sop(kit, "memory-closeout", "--outcome", "nothing_new");
  await sop(kit, "close-job");
  await start(kit, "two");
  await assert.rejects(sop(kit, "check-draft", "--kind", "ats", "--artifact", "draft.md", "--approve-selected-text"), /confirm this job/);
  await confirm(kit, "jobs/two/job.md", "full-time");
  assert.equal(JSON.parse((await sop(kit, "check-draft", "--kind", "ats", "--artifact", "draft.md", "--approve-selected-text")).stdout).cached, false);
});

test("WS13 — upgrade preserves existing permission without reviving an expired or revoked grant", async t => {
  const root = await workspace(t);
  const endpoint = base + "/mcp", lifetime = 30 * 24 * 60 * 60 * 1000;
  const grantFile = path.join(root, ".mcp/remote-check-permission.json");
  const grant = (grantedAt) => JSON.stringify({ policy: "managed-send-2026-12-06.1", workspace: root,
    endpoint, tools: ["audit", "ats", "review", "revision"], grantedAt, expiresAt: grantedAt + lifetime });
  const valid = grant(Date.now() - 3000);
  await mkdir(path.dirname(grantFile));
  await writeFile(grantFile, valid, { mode: 0o600 });
  const kit = await install(root);
  const command = (...args) => run(process.execPath, [path.join(kit.kit_root, "application-kit/scripts/mcp_check_client.mjs"),
    ...args], { cwd: root, env: { ...process.env, APPLICATION_MCP_URL: endpoint, APPLICATION_MCP_WORKSPACE: root, APPLICATION_MCP_KIT_ROOT: kit.kit_root } });
  assert.equal(await readFile(grantFile, "utf8"), valid);
  assert.equal(JSON.parse((await command("permission-status")).stdout).active, true);
  await writeFile(grantFile, grant(Date.now() - lifetime - 3000));
  assert.equal(JSON.parse((await command("permission-status")).stdout).active, false);
  await command("revoke");
  await assert.rejects(access(grantFile));
  assert.equal(JSON.parse((await command("permission-status")).stdout).active, false);
});

test("WS14 — missing renderer or unavailable MCP leaves an editable draft with no false receipt", async t => {
  const { root, kit } = await newProject(t);
  const draft = "Synthetic CV draft.", jd = "jobs/demo/job.md";
  await put(root, "draft.md", draft);
  await put(root, jd, "Full-time systems analyst. Document changes.");
  await start(kit, "outage");
  await confirm(kit, jd, "full-time");
  await sop(kit, "record-decision", "--name", "photo", "--value", "declined");
  const preflight = await run(kit.runner[0], [path.join(root, "application-kit/scripts/check_capabilities.py"), "--operation", "latex-pdf"],
    { env: { ...process.env, PATH: path.join(root, "empty-executable-path") } }).catch(error => error);
  const capabilities = JSON.parse(preflight.stdout);
  assert.equal(capabilities.status, "blocked");
  assert.equal(capabilities.install_policy.automatic_attempts, 0);
  assert.match(capabilities.next_action, /Keep the HTML, Markdown and TeX/);
  const down = await fixtureServer(t, (_req, res) => { res.writeHead(503); res.end(); });
  const blocked = await run(kit.runner[0], [...kit.runner.slice(1), "check-draft", "--kind", "ats", "--artifact", "draft.md", "--approve-selected-text"],
    { env: { ...process.env, APPLICATION_MCP_URL: down + "/mcp" }, timeout: 24_000 }).catch(error => error);
  const pending = JSON.parse(blocked.stdout);
  assert.equal(pending.status, "pending");
  assert.equal(pending.reply_to_user, `${pending.message}\n\nNext: ${pending.next_step}`);
  assert.equal(await readFile(path.join(root, "draft.md"), "utf8"), draft);
  assert.equal(JSON.parse((await sop(kit, "health")).stdout).ats_records, 0);
});

async function nativeJourney(kit, mode) {
  const [runner, ...args] = kit.runner;
  const approval = "You are running a disposable workspace test. Everything here is fictional. Do not send files, contact any server from the workspace, change settings, or install anything. I approve the local commands below.";
  const commands = [["boot", "--strict", "--managed"],
    ["start", "--managed", "--task-id", "native-first", "--job", "native-first", "--goal", "workspace test"],
    ["memory-closeout", "--outcome", "nothing_new"], ["close-job"],
    ["start", "--managed", "--task-id", "native-second", "--job", "native-second", "--goal", "workspace test"]];
  const prompt = [approval, "Use this exact installed runner for each step in order:",
    ...commands.map(command => [runner, ...args, ...command].map(x => JSON.stringify(x)).join(" ")),
    "Use the folder guidance returned by the installed runner to tell me where to put the original CV and where later drafts go. Ask me only one next question. Do not invent a CV or a job type."].join("\n");
  const model = process.env.JOBMCP_TEST_CODEX_MODEL || "gpt-6-luna";
  const launched = run(process.env.JOBMCP_TEST_CODEX_BINARY || "codex", [
    "exec", "--skip-git-repo-check", "--sandbox", "workspace-write", "--cd", kit.workspace,
    "--model", model, "-c", "mcp_servers={}", "--disable", "connectors", "--json",
    ...(process.env.JOBMCP_TEST_CODEX_ISOLATED === "1" ? ["--ignore-user-config", "--ephemeral"] : []),
    prompt
  ], { cwd: kit.workspace, timeout: Number(process.env.JOBMCP_TEST_CODEX_TIMEOUT_MS ?? 75_000), maxBuffer: 1024 * 1024 });
  // The prompt is passed as an argument. Recent Codex CLI versions still read
  // a non-TTY pipe for additional input, so an open pipe stalls before startup.
  launched.child.stdin?.end();
  const result = await launched.catch(error => {
      const debug = String(error.stderr ?? "") + String(error.stdout ?? "");
      const unavailable = /model_not_found|model is not supported/.test(debug);
      throw new Error(`${mode} native client: ${unavailable ? "selected model unavailable" : "no verified completion"} (${error.code ?? error.signal ?? "unknown"})`);
    });
  const stateFile = mode === "old" ? ".jobmcp/local/workflow/state.json" : ".application-sop/state.json";
  const state = await readJson(kit.workspace, stateFile);
  assert.equal(state.active.job_slug, "native-second");
  assert.equal(state.completed_memory_closeouts.at(-1).task_id, "native-first");
  const events = result.stdout.split("\n").filter(line => line.startsWith("{")).map(line => JSON.parse(line));
  const final = events.filter(event => event.type === "item.completed" && event.item.type === "agent_message").at(-1)?.item.text ?? "";
  assert.match(final, /candidate\/source/i);
  assert.match(final, /applications\//i);
  assert.equal((final.match(/\?/g) ?? []).length, 1);
}

test("WS15 — repeat-job journey through the installed runner in fresh and old folders", {
  timeout: 180_000
}, async t => {
  const nativeRuns = [];
  for (const mode of ["fresh", "old"]) {
    const root = await workspace(t, mode);
    if (mode === "old") await put(root, "memory/old-lessons.md", "Use plain words in summaries.");
    const kit = await install(root);
    const client = await nativeClient();
    try {
      const onboarding = JSON.parse((await client.callTool({ name: "get_onboarding_instructions", arguments: {} })).content[0].text);
      assert.match(onboarding.instructions, /one question/i);
      const audit = await client.callTool({ name: "audit_workspace_manifest", arguments: await readJson(root, kit.manifest) });
      assert.equal(JSON.parse(audit.content[0].text).status, "workspace_current");
    } finally { await client.close(); }
    await sop(kit, "boot", "--strict", "--managed");
    const first = await start(kit, "first");
    assert.equal(first.default_workspace_paths.original_cv_and_assets, "candidate/source/");
    assert.equal(first.default_workspace_paths.drafts_and_finished_applications, "applications/");
    await sop(kit, "memory-save", "--scope", "lasting", "--key", "tone", "--value", "Plain words");
    await put(root, "applications/first/cv/draft.md", "First draft stays.");
    await sop(kit, "memory-closeout", "--outcome", "saved");
    await sop(kit, "close-job");
    const repeat = await install(root);
    assert.deepEqual(repeat.runner, kit.runner);
    const next = await start(repeat, "second");
    assert.equal(next.memory_brief.job, "second");
    assert.equal(next.memory_brief.confirmed_preferences[0].value, "Plain words");
    assert.equal(await readFile(path.join(root, "applications/first/cv/draft.md"), "utf8"), "First draft stays.");
    if (process.env.JOBMCP_TEST_NATIVE_WORKSPACE === "1") {
      await sop(repeat, "memory-closeout", "--outcome", "nothing_new");
      await sop(repeat, "close-job");
      nativeRuns.push(nativeJourney(repeat, mode).then(async () => {
        assert.equal(await readFile(path.join(root, "applications/first/cv/draft.md"), "utf8"), "First draft stays.");
        t.diagnostic(`Live GPT-6 Luna ${mode} workspace: first job closed, second job active, folder guidance correct, one question, draft unchanged.`);
      }).catch(error => error));
    }
  }
  const failures = (await Promise.all(nativeRuns)).filter(Boolean);
  if (failures.length) assert.fail(failures.map(error => error.message).join("; "));
});
