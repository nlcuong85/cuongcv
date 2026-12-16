import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { execFileSync, spawn } from "node:child_process";
import { createServer } from "node:http";
import { access, mkdir, mkdtemp, readFile, readdir, rm, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import test from "node:test";

const root = path.resolve(new URL("..", import.meta.url).pathname);
const resources = path.join(root, "resources");
const policyStart = "<!-- JOB-MCP-MANDATORY-POLICY:START -->";
const policyEnd = "<!-- JOB-MCP-MANDATORY-POLICY:END -->";

async function markedBlock(relative, start = policyStart, end = policyEnd) {
  const text = await readFile(path.join(resources, "workspace-template", relative), "utf8");
  const left = text.indexOf(start);
  const right = text.indexOf(end, left);
  assert.ok(left >= 0 && right >= 0, `${relative} has managed markers`);
  return text.slice(left, right + end.length);
}

test("supported agent entry points share the same hard-gate policy", async () => {
  const files = [
    "AGENTS.md", "CLAUDE.md", "COPILOT.md", "GEMINI.md", ".github/copilot-instructions.md"
  ];
  const blocks = await Promise.all(files.map((file) => markedBlock(file)));
  assert.ok(blocks.every((block) => block === blocks[0]), "all clients receive the same managed policy block");
  for (const phrase of ["ask the user to confirm the intended job type", "--side-by-side", "three distinct review rounds", "LMRoman10-Regular", "two reviews", "privacy-safe manifest", "memory-closeout", "Never delete, move, rename, or overwrite candidate-owned files"]) {
    assert.ok(blocks[0].includes(phrase), `shared policy includes ${phrase}`);
  }
  const agents = await readFile(path.join(resources, "workspace-template/AGENTS.md"), "utf8");
  assert.doesNotMatch(agents, /There is intentionally no `README\.md`/);
  assert.match(agents, /Read `README\.md` for the short user overview/);
  await assert.rejects(access(path.join(resources, "workspace-template/jobs/sample-product-analyst/job.md")));
  await assert.rejects(access(path.join(resources, "workspace-template/candidate/writing-samples/sample.md")));
  assert.ok((await readFile(path.join(root, "docs/examples/sample-product-analyst/job.md"), "utf8")).includes("Example Analytics"));
});

test("bootstrap updates managed Copilot/style files with backups and preserves candidate data", async (t) => {
  const temp = await mkdtemp(path.join(os.tmpdir(), "jobmcp-bootstrap-sync-"));
  const workspace = path.join(temp, "workspace");
  await mkdir(workspace);
  const archive = path.join(temp, "kit.tar.gz");
  execFileSync("tar", ["-czf", archive, "-C", resources, "workspace-template", "application-kit"]);
  const archiveBytes = await readFile(archive);
  const sha = createHash("sha256").update(archiveBytes).digest("hex");

  const server = createServer((_req, res) => {
    res.writeHead(200, { "content-type": "application/gzip", "content-length": archiveBytes.length });
    res.end(archiveBytes);
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(async () => {
    await new Promise((resolve) => server.close(resolve));
    await rm(temp, { recursive: true, force: true });
  });

  const seed = async (relative, text) => {
    const target = path.join(workspace, relative);
    await mkdir(path.dirname(target), { recursive: true });
    await writeFile(target, text, "utf8");
  };
  await seed("AGENTS.md", `# My workspace\nMy private note stays.\n${policyStart}\nold Job MCP policy\n${policyEnd}\n`);
  await seed(".github/copilot-instructions.md", `# Copilot custom notes\nKeep this line.\n${policyStart}\nstale\n${policyEnd}\n`);
  const styleStart = "<!-- JOB-MCP-STYLE-GUIDE:START -->";
  const styleEnd = "<!-- JOB-MCP-STYLE-GUIDE:END -->";
  await seed("profile/agent-style-guide.md", `User note before.\n${styleStart}\nold style rules\n${styleEnd}\nUser note after.\n`);
  await seed(".github/instructions/student-writing.instructions.md", "stale managed Copilot path instructions\n");
  await seed(".github/prompts/check-writing.prompt.md", "stale managed Copilot prompt\n");
  await seed("profile/master_profile.json", "{\"candidate_owned\": true}\n");

  const result = await new Promise((resolve) => {
    const child = spawn("python3", [
      path.join(resources, "bootstrap_workspace.py"),
      "--root", workspace,
      "--base-url", `http://127.0.0.1:${server.address().port}/`,
      "--expected-sha256", sha,
      "--approve-workspace", "--legacy-in-place"
    ], { env: { ...process.env, NO_PROXY: "127.0.0.1,localhost", no_proxy: "127.0.0.1,localhost" } });
    let stdout = "";
    let stderr = "";
    const timeout = setTimeout(() => child.kill("SIGKILL"), 30000);
    child.stdout.on("data", (chunk) => { stdout += chunk.toString(); });
    child.stderr.on("data", (chunk) => { stderr += chunk.toString(); });
    child.on("error", (error) => {
      clearTimeout(timeout);
      resolve({ status: null, stdout, stderr, error });
    });
    child.on("close", (status, signal) => {
      clearTimeout(timeout);
      resolve({ status, stdout, stderr, error: signal ? new Error(`installer ended with ${signal}`) : null });
    });
  });
  assert.equal(result.status, 0, result.stderr || result.stdout || result.error?.message || "installer process returned no exit code");

  const agents = await readFile(path.join(workspace, "AGENTS.md"), "utf8");
  const copilot = await readFile(path.join(workspace, ".github/copilot-instructions.md"), "utf8");
  const style = await readFile(path.join(workspace, "profile/agent-style-guide.md"), "utf8");
  assert.match(agents, /My private note stays/);
  assert.match(copilot, /Keep this line/);
  assert.equal(agents.slice(agents.indexOf(policyStart), agents.indexOf(policyEnd) + policyEnd.length),
    copilot.slice(copilot.indexOf(policyStart), copilot.indexOf(policyEnd) + policyEnd.length));
  assert.match(style, /User note before/);
  assert.match(style, /User note after/);
  assert.match(style, /LMRoman10-Regular/);
  assert.match(await readFile(path.join(workspace, ".github/instructions/student-writing.instructions.md"), "utf8"), /Student Writing Instructions/);
  assert.match(await readFile(path.join(workspace, ".github/prompts/check-writing.prompt.md"), "utf8"), /selected text/i);
  assert.equal(await readFile(path.join(workspace, "profile/master_profile.json"), "utf8"), "{\"candidate_owned\": true}\n");
  await assert.rejects(access(path.join(workspace, "jobs/sample-product-analyst/job.md")));
  await assert.rejects(access(path.join(workspace, "candidate/writing-samples/sample.md")));

  const backupRoot = path.join(workspace, ".mcp/managed-backups");
  const backupFolders = await readdir(backupRoot);
  assert.ok(backupFolders.length > 0, "managed changes create a timestamped backup");
});
