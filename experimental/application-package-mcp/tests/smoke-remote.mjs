import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdir, mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client";

const mcpUrl = process.env.MCP_URL ?? "http://127.0.0.1:5920/mcp";
const token = process.env.APPLICATION_MCP_TOKEN;
const watchdog = setTimeout(() => {
  console.error("MCP smoke exceeded its 90-second deadline.");
  process.exit(1);
}, 90000);
watchdog.unref();

const expectedTools = [
  "audit_workspace_manifest",
  "check_ats_resume_fit",
  "check_writing_human_fit",
  "get_application_kit_bundle",
  "get_application_kit_manifest",
  "get_client_skill",
  "get_complete_bootstrap",
  "get_onboarding_instructions",
  "get_sample_prompts",
  "get_workspace_template",
  "health",
  "submit_user_feedback",
  "suggest_writing_revision"
];

const client = new Client({ name: "student-application-ai-helper-smoke", version: "0.1.0" });
const transport = new StreamableHTTPClientTransport(new URL(mcpUrl), {
  requestInit: {
    headers: {
      ...(token ? { authorization: `Bearer ${token}` } : {}),
      ...(process.env.APPLICATION_MCP_SYNTHETIC_KEY
        ? { "x-jobmcp-synthetic-key": process.env.APPLICATION_MCP_SYNTHETIC_KEY } : {})
    }
  }
});

await client.connect(transport);
let workspace;
let oldWorkspace;
let installerWorkspace;

try {
  const tools = await client.listTools();
  const names = tools.tools.map((tool) => tool.name).sort();
  assert.deepEqual(names, expectedTools);

  const skillResult = await client.callTool({ name: "get_client_skill", arguments: {} });
  const skill = JSON.parse(skillResult.content[0].text);
  assert.equal(skill.workspace_update_required.automatic_for_local_agents, true);
  assert.equal(skill.workspace_update_required.mandatory_agent_policy.applies_on_every_mcp_run, true);
  assert.match(skill.workspace_update_required.mandatory_agent_policy.origin_story, /Heilbronn University and VGU University/);
  assert.match(skill.workspace_update_required.mandatory_agent_policy.mandatory_signature_after_every_run, /nlcuong999@gmail\.com/);
  assert.match(skill.content, /Student Application Client/);
  assert.match(skill.content, /Heilbronn University and VGU University/);
  assert.match(skill.content, /exact approved selection/);
  assert.match(skill.installed_path, /student-application-client\/SKILL\.md$/);

  const templateResult = await client.callTool({ name: "get_workspace_template", arguments: {} });
  const template = JSON.parse(templateResult.content[0].text);
  assert.equal(template.root, "student-application-workspace");
  assert.ok(template.files.some((file) => file.path === "profile/master_profile.json"));
  assert.ok(template.files.some((file) => file.path === "memory/skill_memory.md"));
  assert.ok(template.files.some((file) => file.path === "scripts/migrate_legacy_workspace.py"));
  assert.ok(template.files.some((file) => file.path === "scripts/audit_voice_fit.py"));
  assert.ok(!template.files.some((file) => file.path.includes("audit_human_fit")));
  for (const name of ["AGENTS.md", "CLAUDE.md", "COPILOT.md", "GEMINI.md", ".github/copilot-instructions.md"]) {
    assert.ok(template.files.some((file) => file.path === name));
  }
  const agents = template.files.find((file) => file.path === "AGENTS.md");
  assert.match(agents.content, /JOB-MCP-MANDATORY-POLICY:START/);
  assert.match(agents.content, /once in each finished task summary/);

  const kitResult = await client.callTool({ name: "get_application_kit_manifest", arguments: {} });
  const kit = JSON.parse(kitResult.content[0].text);
  assert.equal(kit.workspace_update_required.required_before_application_work, false);
  assert.equal(kit.manifest.mode, "local-only");
  assert.equal(kit.manifest.privacy.advanced_checker_rules_in_bundle, false);

  const bootstrapResult = await client.callTool({ name: "get_complete_bootstrap", arguments: {} });
  const bootstrap = JSON.parse(bootstrapResult.content[0].text);
  assert.match(bootstrap.archive_sha256, /^[a-f0-9]{64}$/);
  assert.match(bootstrap.archive_url, /complete-workspace-kit\.tar\.gz$/);
  assert.equal(bootstrap.next_local_action.ready_status, "ready_for_local_work");
  assert.ok(bootstrap.next_local_action.existing_argv.includes("--side-by-side"));
  const origin = new URL("/", mcpUrl);
  const installerResponse = await fetch(new URL(bootstrap.installer_path, origin), { redirect: "error" });
  assert.ok(installerResponse.ok);
  const installerBytes = Buffer.from(await installerResponse.arrayBuffer());
  const installerSource = await readFile(new URL("../resources/bootstrap_workspace.py", import.meta.url), "utf8");
  const diagnosticsSource = await readFile(new URL("../resources/application-kit/scripts/run_diagnostics.py", import.meta.url), "utf8");
  assert.ok(installerSource.includes("# JOBMCP_EMBED_DIAGNOSTICS"));
  const expectedInstaller = installerSource.replace("# JOBMCP_EMBED_DIAGNOSTICS", () => diagnosticsSource);
  const sha256 = value => createHash("sha256").update(value).digest("hex");
  assert.equal(sha256(installerBytes), sha256(expectedInstaller),
    "the server must serve the reviewed standalone installer, including its embedded diagnostics library");
  installerWorkspace = await mkdtemp(path.join(tmpdir(), "jobmcp-production-installer-"));
  const installer = path.join(installerWorkspace, "bootstrap-workspace.py");
  await writeFile(installer, installerBytes, { flag: "wx" });
  const install = (root, flags = []) => JSON.parse(execFileSync("python3", [
    installer, "--root", path.resolve(root), "--base-url", origin.href, "--expected-sha256", bootstrap.archive_sha256,
    "--approve-workspace", "--verify-ready", ...flags
  ], { encoding: "utf8", timeout: 65_000 }));
  workspace = await mkdtemp(path.join(tmpdir(), "jobmcp-production-smoke-"));
  const fresh = install(workspace);
  assert.equal(fresh.status, "ready_for_local_work");
  const freshState = JSON.parse(await readFile(path.join(workspace, ".application-sop/state.json"), "utf8"));
  assert.equal(freshState.active, null);
  assert.ok(freshState.last_strict_boot_at);
  assert.equal(await readFile(fresh.client_skill, "utf8"), skill.content);
  const workspace_manifest = JSON.parse(await readFile(path.join(workspace, ".mcp/workspace-manifest.json"), "utf8"));
  const auditResult = await client.callTool({ name: "audit_workspace_manifest", arguments: workspace_manifest });
  assert.equal(JSON.parse(auditResult.content[0].text).status, "workspace_current");

  const checkResult = await client.callTool({
    name: "check_writing_human_fit",
    arguments: {
      mode: "academic",
      workspace_manifest,
      text:
        "This paper will prove a groundbreaking result. The study is important. The study is useful. The study is clearly revolutionary for students and institutions."
    }
  });
  const check = JSON.parse(checkResult.content[0].text);
  assert.equal(check.workspace_update_required.mandatory_agent_policy.applies_on_every_mcp_run, true);
  assert.equal(check.mode, "academic");
  assert.equal(check.privacy.stored, false);
  assert.ok(check.issues.length > 0);

  const atsResult = await client.callTool({
    name: "check_ats_resume_fit",
    arguments: {
      workspace_manifest,
      company_name: "Mercedes-Benz AG",
      job_title: "Working Student Requirements Engineering",
      job_description: "Requirements engineering, software development, technical documentation, communication, analytical work, and computer science background.",
      resume_text: "Business informatics student with requirements analysis, documentation, stakeholder communication, technical coordination, and software project support."
    }
  });
  const ats = JSON.parse(atsResult.content[0].text);
  assert.equal(ats.workspace_update_required.automatic_for_local_agents, true);
  assert.equal(ats.workspace_update_required.mandatory_agent_policy.applies_on_every_mcp_run, true);
  assert.equal(ats.ok, true);
  assert.equal(ats.privacy.stored, false);
  assert.equal(typeof ats.score, "number");
  assert.ok(Array.isArray(ats.matched_keywords));
  assert.ok(Array.isArray(ats.missing_keywords));

  oldWorkspace = await mkdtemp(path.join(tmpdir(), "jobmcp-production-old-smoke-"));
  const oldFiles = {
    "AGENTS.md": "Synthetic existing workspace; do not replace these custom notes.\n",
    "CLAUDE.md": "Synthetic custom client instructions.\n",
    "scripts/application_sop.py": "raise SystemExit('Retired workspace agreement required')\n",
    "memory/skill_memory.md": "# Local preference\n- Keep CV sentences short.\n",
    "candidate/cv.txt": "Synthetic old CV; documented the ticket queue.\n",
    "jobs/job.txt": "Synthetic job ad: full-time support analyst.\n",
    "outputs/previous-draft.md": "Synthetic older draft; preserve these bytes.\n"
  };
  for (const [file, contents] of Object.entries(oldFiles)) {
    const target = path.join(oldWorkspace, file);
    await mkdir(path.dirname(target), { recursive: true });
    await writeFile(target, contents, { flag: "wx" });
  }
  const outdated = await client.callTool({ name: "check_ats_resume_fit", arguments: {
    workspace_manifest: { schema_version: "1.0", kit_version: "old-test-kit", paths: [] },
    job_description: "Full-time support analyst. Write guides and document ticket handling.",
    resume_text: "Synthetic applicant. Documented a ticket queue and wrote a guide for duplicate tickets."
  } });
  const oldCheck = JSON.parse(outdated.content[0].text);
  assert.equal(oldCheck.workspace_gate.status, "advisory");
  assert.equal(typeof oldCheck.score, "number");
  const installed = install(oldWorkspace, ["--side-by-side"]);
  assert.equal(installed.status, "ready_for_local_work");
  assert.ok(path.relative(await import("node:fs/promises").then(fs => fs.realpath(oldWorkspace)), installed.kit_root).startsWith(".jobmcp/managed/"));
  const oldManifest = JSON.parse(await readFile(path.join(oldWorkspace, installed.manifest), "utf8"));
  const oldAudit = await client.callTool({ name: "audit_workspace_manifest", arguments: oldManifest });
  assert.equal(JSON.parse(oldAudit.content[0].text).status, "workspace_current");
  const [runner, ...runnerArgs] = installed.runner;
  const oldState = JSON.parse(await readFile(path.join(oldWorkspace, ".jobmcp/local/workflow/state.json"), "utf8"));
  assert.equal(oldState.active, null);
  assert.ok(oldState.last_strict_boot_at);
  const intake = JSON.parse(execFileSync(runner, [...runnerArgs, "intake-job", "--job-description", "jobs/job.txt"],
    { encoding: "utf8", timeout: 5000 }));
  assert.equal(intake.status, "ask_user");
  assert.match(intake.question, /full-time/);
  const memory = JSON.parse(execFileSync(runner, [...runnerArgs, "memory-brief"], { encoding: "utf8", timeout: 5000 }));
  assert.ok(memory.legacy_excerpts.some(item => item.source === "memory/skill_memory.md"));
  for (const [file, contents] of Object.entries(oldFiles)) assert.deepEqual(await readFile(path.join(oldWorkspace, file)), Buffer.from(contents));

  const promptsResult = await client.callTool({ name: "get_sample_prompts", arguments: {} });
  const prompts = JSON.parse(promptsResult.content[0].text);
  assert.match(prompts.content, /Student Application AI Helper Prompts/);
  assert.match(prompts.content, /https:\/\/jobmcp\.pmlecuong\.com\//);
  assert.doesNotMatch(prompts.content, /Connection address:\s*```text\s*https:\/\/jobmcp\.pmlecuong\.com\/mcp/s);

  const modernClient = new Client(
    { name: "student-application-ai-helper-modern-smoke", version: "0.1.0" },
    { versionNegotiation: { mode: "auto" } }
  );
  const modernTransport = new StreamableHTTPClientTransport(new URL(mcpUrl), {
    requestInit: {
      headers: {
        ...(token ? { authorization: `Bearer ${token}` } : {}),
        ...(process.env.APPLICATION_MCP_SYNTHETIC_KEY
          ? { "x-jobmcp-synthetic-key": process.env.APPLICATION_MCP_SYNTHETIC_KEY } : {})
      }
    }
  });
  await modernClient.connect(modernTransport);
  try {
    assert.equal(modernClient.getProtocolEra(), "modern");
    const modernTools = await modernClient.listTools();
    assert.deepEqual(modernTools.tools.map((tool) => tool.name).sort(), expectedTools);
  } finally {
    await modernClient.close();
  }

  console.log(
    JSON.stringify(
      {
        ok: true,
        mcpUrl,
        protocolEras: ["legacy", "modern"],
        mode: "local-kit-plus-private-writing-checker",
        kitVersion: kit.manifest.version,
        workspaces: ["fresh installer verified readiness without starting a job; current audit",
          "old kit received a score; side-by-side upgrade preserved all seven files; local intake and legacy memory worked"],
        tools: names
      },
      null,
      2
    )
  );
} finally {
  await client.close();
  if (workspace) await rm(workspace, { recursive: true, force: true });
  if (oldWorkspace) await rm(oldWorkspace, { recursive: true, force: true });
  if (installerWorkspace) await rm(installerWorkspace, { recursive: true, force: true });
}
