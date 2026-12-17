import assert from "node:assert/strict";
import { execFile, spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { access, mkdir, mkdtemp, readFile, readdir, realpath, symlink, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { promisify } from "node:util";
import test from "node:test";

const exec = promisify(execFile);
const digest = value => createHash("sha256").update(value).digest("hex");
const md = "draft.md";
const jd = "job.md";
const secret = "LEGACY_LOCAL_MEMORY_ONLY_9347";

async function localMcp(t) {
  const proc = spawn(process.execPath, ["dist/index.js", "--http"], {
    env: { ...process.env, HOST: "127.0.0.1", PORT: "0", APPLICATION_MCP_TOKEN: "" },
    stdio: ["ignore", "pipe", "pipe"]
  });
  t.after(() => proc.kill());
  const address = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error("Local Job MCP did not start")), 8000);
    proc.once("error", err => { clearTimeout(timer); reject(err); });
    proc.once("exit", code => { clearTimeout(timer); reject(new Error("Server exited: " + code)); });
    proc.stdout.on("data", data => {
      const match = data.toString().match(/http:\/\/127\.0\.0\.1:(\d+)\/mcp/);
      if (match && match[1] !== "0") { clearTimeout(timer); resolve(match[0]); }
    });
  });
  return address;
}

for (const mode of ["fresh", "custom"]) test(`managed setup and checks: ${mode}`, async t => {
  const endpoint = await localMcp(t);
  const work = await realpath(await mkdtemp(path.join(tmpdir(), "jobmcp-managed-")));
  const fixtures = new Map();
  if (mode === "custom") {
    const relative = "unusual/old-lessons.md";
    await mkdir(path.join(work, "unusual"));
    fixtures.set(relative, Buffer.from(`# Preferences\n- Use direct descriptions for product operations. ${secret}\n`));
    fixtures.set("AGENTS.md", Buffer.from("My custom agent rules.\n"));
    fixtures.set("SOP.py", Buffer.from("This is an untouched legacy SOP with a retired agreement rule.\n"));
    if (process.env.JOB_MCP_EXISTING_WORKSPACE) {
      await mkdir(path.join(work, "data"));
      for (const relativePath of ["AGENTS.md", "data/writing-mode-framework.md"]) {
        fixtures.set(relativePath, await readFile(path.join(process.env.JOB_MCP_EXISTING_WORKSPACE, relativePath)));
      }
    }
    for (const [file, bytes] of fixtures) await writeFile(path.join(work, file), bytes);
  }
  const base = endpoint.replace(/mcp$/, "");
  const archive = Buffer.from(await (await fetch(base + "complete-workspace-kit.tar.gz")).arrayBuffer());
  const sha = digest(archive);
  const install = ["resources/bootstrap_workspace.py", "--root", work, "--base-url", base, "--expected-sha256", sha, "--approve-workspace", ...(mode === "custom" ? ["--side-by-side"] : [])];
  const { stdout } = await exec("python3", install, { timeout: 30_000 });
  const installed = JSON.parse(stdout);
  assert.equal(installed.workspace_agreement, "not_required");
  assert.equal(installed.kit_root === work, mode === "fresh");
  for (const legacy of ["context_pack.md", "copilot_context.md", "copilot_quick_context.md", "CHANGELOG.md", "MIGRATION.md",
    "scripts/migrate_legacy_workspace.py", "scripts/build_context_pack.py", "scripts/build_copilot_pack.py"]) {
    await assert.rejects(access(path.join(installed.kit_root, legacy)));
  }
  const command = (...args) => exec(installed.runner[0], [...installed.runner.slice(1), ...args],
    { timeout: 30_000, env: { ...process.env, APPLICATION_MCP_URL: endpoint } });
  const json = async (...args) => JSON.parse((await command(...args)).stdout);
  for (const [file, bytes] of fixtures) assert.ok((await readFile(path.join(work, file))).equals(bytes));
  const manifest = JSON.parse(await readFile(path.join(work, installed.manifest), "utf8"));
  assert.doesNotMatch(JSON.stringify(manifest), /old-lessons|writing-mode-framework|LEGACY_LOCAL_MEMORY_ONLY/);
  const draft = "Process Analyst\nMapped the incident queue in Jira and wrote acceptance criteria for duplicate ticket handling. Updated the support guide after three test runs and handed it to the service desk.\n";
  await writeFile(path.join(work, md), draft);
  await writeFile(path.join(work, jd), "Full-time process analyst. Write support documentation and acceptance criteria. Use Jira.");
  await command("boot", "--strict", "--managed");
  const start = () => json("start", "--managed", "--task-id", "one", "--job", "process-analyst", "--goal", "test");
  const started = await start();
  if (mode === "custom") assert.match(JSON.stringify(started.memory_brief.legacy_excerpts), new RegExp(secret));
  if (fixtures.has("data/writing-mode-framework.md")) {
    await command("memory-register", "--source", "data/writing-mode-framework.md");
    const realBrief = await json("memory-brief");
    assert.ok(realBrief.local_sources.includes("data/writing-mode-framework.md"));
  }
  await command("ask-employment-type", "--job-description", jd);
  await command("record-decision", "--name", "employment_type", "--value", "full-time", "--job-description", jd, "--user-answer", "Yes, full time.");
  await command("record-decision", "--name", "photo", "--value", "declined");
  await command("record-decision", "--name", "signature", "--value", "declined");
  await command("record-decision", "--name", "enclosures", "--value", "cv_only_warned");
  const sample = JSON.parse(await readFile("resources/application-kit/examples/german-cover-letter-demo/cover-letter-draft.json", "utf8"));
  sample.signature_path = "";
  sample.enclosures = ["Curriculum Vitae"];
  const renderDir = path.join(work, "test-render");
  await writeFile(path.join(work, "render-draft.json"), JSON.stringify(sample));
  await exec(installed.runner[0], [path.join(installed.kit_root, "application-kit/scripts/local_application_generator.py"),
    "--draft", path.join(work, "render-draft.json"), "--output-dir", renderDir], { timeout: 55_000 });
  const rendered = (await readdir(renderDir)).find(file => /^cover-letter-.*\.pdf$/.test(file));
  assert.ok(rendered);
  const fonts = (await exec("pdffonts", [path.join(renderDir, rendered)])).stdout;
  assert.match(fonts, /LMRoman10-Regular/);
  assert.match(fonts, /LMRoman10-Bold/);
  assert.match((await exec("pdfinfo", [path.join(renderDir, rendered)])).stdout, /^Pages:\s+1$/m);
  t.diagnostic(`Synthetic ${mode} cover letter: ${path.join(renderDir, rendered)}`);
  await command("memory-save", "--scope", "lasting", "--key", "tone", "--value", "Short direct sentences");
  await command("memory-save", "--scope", "job", "--key", "tone", "--value", "More formal for this role");
  const resumed = await start();
  assert.equal(resumed.memory_brief.confirmed_preferences[0].value, "Short direct sentences");
  assert.equal(resumed.memory_brief.job_only[0].value, "More formal for this role");
  assert.equal(resumed.memory_brief.effective_preferences[0].value, "More formal for this role");
  const check = (kind, ...extra) => json("check-draft", "--artifact", md, "--kind", kind, "--approve-selected-text", ...extra);
  await assert.rejects(command("check-draft", "--kind", "ats", "--artifact", md), /Confirm that the user/);
  const noGrant = await exec(installed.runner[0], [...installed.runner.slice(1), "check-draft", "--artifact", md, "--kind", "ats", "--approve-selected-text"], {
    timeout: 5000, env: { ...process.env, APPLICATION_MCP_URL: "https://jobmcp.pmlecuong.com/mcp" }
  }).catch(err => err);
  assert.equal(noGrant.code, 3);
  const pending = JSON.parse(noGrant.stdout);
  assert.equal(pending.reason, "permission_required");
  assert.match(pending.message, /Nothing was sent.*no active permission/);
  assert.match(pending.next_step, /your own terminal/);
  await writeFile(path.join(work, "fake.json"), JSON.stringify({ riskLevel: "low" }));
  await command("review-cv", "--artifact", md, "--result", "fake.json");
  await assert.rejects(command("finalize-cv", "--artifact", md), err => /memory closeout/.test(err.stdout) && /current CV review/.test(err.stdout));
  const ats = await check("ats");
  assert.equal(typeof ats.result.score, "number");
  assert.equal(ats.result.workspace_gate.status, "passed");
  assert.equal((await check("ats")).cached, true);
  assert.doesNotMatch(JSON.stringify(ats), new RegExp(secret));
  assert.equal((await check("cv")).status, "completed");
  await command("memory-closeout", "--outcome", "saved");
  await writeFile(path.join(work, jd), "Full-time engineer. A different job description.");
  await assert.rejects(command("finalize-cv", "--artifact", md), err => /job description changed/.test(err.stdout));
  await writeFile(path.join(work, jd), "Full-time process analyst. Write support documentation and acceptance criteria. Use Jira.");
  await writeFile(path.join(work, md), draft + "Updated draft text.");
  await assert.rejects(command("finalize-cv", "--artifact", md), err => /current ATS CV\/JD report required/.test(err.stdout));
  await assert.rejects(check("cover-letter", "--loop", "2"), /Finish cover-letter round 1 first/);
  const letter = "Your team needs one place to explain what happens when a support request arrives twice. That part of the role got my attention.\n\nLast spring, I mapped the incident queue in Jira. A duplicate looked resolved from one view and open from another, so the support desk sometimes sent two replies. I tested three cases with a colleague and wrote acceptance criteria for what each view should show. She used those examples to check the release.\n\nFor this role I would start with the actual ticket history. I can work on site on Thursdays.";
  for (const [index, edit] of ["three cases", "three duplicate cases", "three duplicate tickets"].entries()) {
    await writeFile(path.join(work, md), letter.replace("three cases", edit));
    const round = await check("cover-letter", "--loop", String(index + 1));
    assert.equal(round.result.riskLevel, "low", JSON.stringify(round.result.issues));
  }
  const coverReceipt = (await command("finalize-cover-letter", "--artifact", md)).stdout.trim();
  assert.equal(JSON.parse(await readFile(path.join(work, coverReceipt), "utf8")).reviews.length, 3);
  await writeFile(path.join(work, md), letter + " Late edit.");
  await assert.rejects(command("finalize-cover-letter", "--artifact", md), err => /loop 3 is stale/.test(err.stdout));
  const stopped = await exec(installed.runner[0], [...installed.runner.slice(1), "check-draft", "--artifact", md, "--kind", "ats", "--approve-selected-text"], {
    timeout: 25_000, env: { ...process.env, APPLICATION_MCP_URL: "http://127.0.0.1:0/mcp" }
  }).catch(err => err);
  assert.equal(stopped.code, 3);
  assert.equal(JSON.parse(stopped.stdout).status, "pending");
  assert.equal(await readFile(path.join(work, md), "utf8"), letter + " Late edit.");
  await command("close-job");
  const next = await json("start", "--managed", "--task-id", "two", "--job", "next-job", "--goal", "test");
  assert.equal(next.memory_brief.confirmed_preferences[0].value, "Short direct sentences");
  assert.deepEqual(next.memory_brief.job_only, []);
  await symlink(path.join(work, jd), path.join(work, "memory-link.md"));
  await assert.rejects(command("memory-register", "--source", "memory-link.md"), /linked file/);
  for (const [file, bytes] of fixtures) assert.ok((await readFile(path.join(work, file))).equals(bytes));
});

test("missing renderer stops immediately and offers editable fallback without installation", async () => {
  const { stdout } = await exec("python3", ["-c", "import sys; print(sys.executable)"]);
  const result = await exec(stdout.trim(), ["resources/application-kit/scripts/check_capabilities.py", "--operation", "latex-pdf"], {
    env: { ...process.env, PATH: path.join(tmpdir(), "no-executables") },
    timeout: 3000,
  }).catch(error => error);
  assert.equal(result.code, 1);
  const value = JSON.parse(result.stdout);
  assert.equal(value.status, "blocked");
  assert.ok(value.missing.includes("xelatex"));
  assert.equal(value.install_policy.automatic_attempts, 0);
  assert.match(value.next_action, /HTML, Markdown and TeX/);
});
