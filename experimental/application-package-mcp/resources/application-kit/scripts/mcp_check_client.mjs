#!/usr/bin/env node
// Public MCP caller only. It deliberately contains no checker rules or scores.
import fs from "node:fs/promises";
import { existsSync } from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { createInterface } from "node:readline/promises";

const endpoint = process.env.APPLICATION_MCP_URL ?? "https://jobmcp.pmlecuong.com/mcp";
const [command, inputPath, outputPath] = process.argv.slice(2);
const workspaceRoot = await fs.realpath(path.resolve(process.env.APPLICATION_MCP_WORKSPACE ?? process.cwd()));
const kitRoot = await fs.realpath(path.resolve(process.env.APPLICATION_MCP_KIT_ROOT ?? workspaceRoot));
if (kitRoot !== workspaceRoot &&
    !/^\.jobmcp[\\/]managed[\\/][a-f0-9]{64}$/.test(path.relative(workspaceRoot, kitRoot))) {
  throw new Error("The managed kit must stay inside the selected workspace.");
}
const grantDirectory = path.join(workspaceRoot, ".mcp");
const grantPath = path.join(grantDirectory, "remote-check-permission.json");
const grantPolicy = "managed-send-2026-12-06.1";
const grantDurationMs = 30 * 24 * 60 * 60 * 1000;
const permittedChecks = ["audit", "ats", "review", "revision"];
async function assertGrantDirectory() {
  const resolved = await fs.realpath(grantDirectory);
  if (resolved !== grantDirectory) throw new Error("Permission storage must stay in the selected workspace.");
}
async function readGrant({ includeExpired = false } = {}) {
  try {
    await assertGrantDirectory();
    const stat = await fs.lstat(grantPath);
    if (!stat.isFile() || (process.platform !== "win32" && ((stat.mode & 0o077) !== 0 || stat.uid !== process.getuid()))) return null;
    const grant = JSON.parse(await fs.readFile(grantPath, "utf8"));
    if (grant.policy === grantPolicy && grant.workspace === workspaceRoot &&
        JSON.stringify(grant.tools) === JSON.stringify(permittedChecks) &&
        typeof grant.expiresAt === "number" && typeof grant.grantedAt === "number" &&
        grant.grantedAt <= Date.now() && grant.expiresAt === grant.grantedAt + grantDurationMs &&
        (includeExpired || grant.expiresAt > Date.now())) return grant;
  } catch {
    // Missing, unreadable or edited permission never authorizes a send.
  }
  return null;
}
// Keep terminal messages readable and return the same diagnosis to the runner.
// The status contains no draft, credentials, absolute paths or preview text.
function reportBlock(reason, message, nextStep) {
  console.error(`Not sent: ${message} ${nextStep}`);
  console.log(JSON.stringify({ reason, message, next_step: nextStep }));
}
if (command === "permission-status") {
  const grant = await readGrant();
  console.log(JSON.stringify({active: grant?.endpoint === new URL(endpoint).href,
    endpoint: grant?.endpoint, expiresAt: grant ? new Date(grant.expiresAt).toISOString() : undefined}));
  process.exit(0);
}
if (command === "revoke") {
  try {
    await assertGrantDirectory();
    await fs.unlink(grantPath);
  } catch (error) {
    if (error?.code !== "ENOENT") throw error;
  }
  console.log("Workspace permission revoked. Future managed sends require approval.");
  process.exit(0);
}
if (!command || !inputPath || !outputPath) {
  console.error("Usage: mcp_check_client.mjs <review|revision|audit|ats> <input.json> <output.json> | permission-status | revoke");
  process.exit(2);
}
const source = JSON.parse(await fs.readFile(inputPath, "utf8"));
const toolByCommand = {
  audit: "audit_workspace_manifest",
  review: "check_writing_human_fit",
  ats: "check_ats_resume_fit",
  revision: "suggest_writing_revision"
};
const tool = Object.hasOwn(toolByCommand, command) ? toolByCommand[command] : undefined;
if (!tool) {
  console.error("Unknown command. Use review, revision, audit, or ats.");
  process.exit(2);
}
const target = new URL(endpoint);
if (target.username || target.password || target.search || target.hash || target.pathname !== "/mcp" ||
    (target.protocol !== "https:" && !(target.protocol === "http:" && ["localhost", "127.0.0.1", "[::1]"].includes(target.hostname)))) {
  reportBlock("destination_invalid", "This is not a supported Job MCP address.", "Check the configured address before trying again.");
  process.exit(2);
}
const savedGrant = await readGrant({ includeExpired: true });
const grant = savedGrant && savedGrant.expiresAt > Date.now() ? savedGrant : null;
const interactive = process.stdin.isTTY && process.stderr.isTTY;
if (!interactive && grant?.endpoint !== target.href) {
  const next = "If you want the online check, open it in your own terminal and review what will be shared.";
  if (savedGrant?.endpoint === target.href) {
    reportBlock("permission_expired", "Your permission to send checks from this folder expired.", next);
  } else if (grant) {
    reportBlock("permission_destination_changed", "Your permission is for a different server address.", next);
  } else {
    reportBlock("permission_required", "This folder has no active permission to send this check.", next);
  }
  process.exit(2);
}

async function currentWorkspaceManifest() {
  const manifestPath = path.join(kitRoot, ".mcp", "workspace-manifest.json");
  const auditScriptCandidates = [
    path.join(kitRoot, "scripts", "workspace_audit.py"),
    path.join(kitRoot, "application-kit", "scripts", "workspace_audit.py")
  ];
  const auditScript = auditScriptCandidates.find((candidate) => existsSync(candidate));
  if (!auditScript) throw new Error("Workspace audit script is missing. Install the current Job MCP kit first.");
  // Rebuild the manifest for every checker call so a managed-file edit cannot
  // hide behind an old receipt. The script only writes .mcp audit files.
  execFileSync("python3", [auditScript, "--root", kitRoot], { stdio: "pipe", timeout: 15_000 });
  return JSON.parse(await fs.readFile(manifestPath, "utf8"));
}

function minimizedText(text, max) {
  if (typeof text !== "string" || !text.trim() || text.length > max) throw new Error("Missing or oversized text.");
  return text.replace(/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi, "[email removed]")
    .replace(/^\s*(?:telephone|phone|mobile|tel|telefon|address|anschrift|date of birth|geburtsdatum)\s*[:：].*$/gim, "[contact or identity line removed]");
}
await fs.mkdir(grantDirectory, {recursive: true, mode: 0o700});
await assertGrantDirectory();
let manifest;
try {
  manifest = await currentWorkspaceManifest();
} catch {
  reportBlock("kit_audit_failed", "The installed Job MCP kit could not verify its files.", "Check or repair the managed kit without changing your own files.");
  process.exit(2);
}
// The local audit script already allowlists managed paths; omit scan timings
// and candidate decisions from the outbound proof.
const proof = { schema_version: manifest.schema_version, kit_version: manifest.kit_version,
  paths: manifest.paths, managed_file_hashes: manifest.managed_file_hashes };
let input;
if (command === "audit") input = proof;
else if (command === "ats") {
  input = { document_kind: "cv", resume_text: minimizedText(source.resume_text, 262144),
    job_description: minimizedText(source.job_description, 262144), workspace_manifest: proof };
} else {
  input = { text: minimizedText(source.text, 262144), mode: source.mode ?? "general",
    document_kind: source.document_kind, workspace_manifest: proof };
}
const suppliedId = process.env.JOBMCP_CHECK_REQUEST_ID ?? "";
const requestId = /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/.test(suppliedId) ? suppliedId : 1;
const packet = JSON.stringify({jsonrpc: "2.0", id: requestId, method: "tools/call", params: {name: tool, arguments: input}});
if (Buffer.byteLength(packet) > 256 * 1024) {
  reportBlock("request_too_large", "The text and check details together exceed 256 KiB (262144 bytes).", "Choose a smaller excerpt and review it again.");
  process.exit(2);
}
// Conservative reminder for clearly labelled sensitive sections. This cannot
// recognize arbitrary sensitive speech; every packet still needs minimization.
const sensitiveLabel = /^\s*(?:religion|medical history|health condition|sexual orientation|ethnicity|political opinion)\s*[:：]/im;
if ([input.text, input.resume_text, input.job_description].some(value => typeof value === "string" && sensitiveLabel.test(value))) {
  reportBlock("sensitive_text", "The selected text contains a section labelled as sensitive.", "Leave it out of the selected excerpt and review the excerpt again.");
  process.exit(4);
}
async function dispatch() {
if (interactive && grant?.endpoint !== target.href) {
  console.error(`Local preview only. Nothing has been sent.\nDestination: ${target.href}\nOperation: ${tool}\n${JSON.stringify(input, null, 2)}`);
  console.error("Review this carefully. Automatic filtering cannot find every name, phone number, or sensitive detail.");
  console.error("ALLOW WORKSPACE lets your agent send managed folder audits, relevant CV/job text and selected writing for checks at this endpoint—including later jobs in this folder—for 30 days. Run revoke to stop it sooner.");
  const prompt = createInterface({input: process.stdin, output: process.stderr});
  let answer;
  try {
    answer = await prompt.question("Type SEND once, ALLOW WORKSPACE, or Enter to keep it local: ");
  } finally {
    prompt.close();
  }
  if (answer !== "SEND" && answer !== "ALLOW WORKSPACE") {
    reportBlock("kept_local", "You chose to keep the draft local.", "You can keep working without an online check.");
    return 4;
  }
  if (answer === "ALLOW WORKSPACE") {
    const grantedAt = Date.now();
    const temporary = await fs.mkdtemp(path.join(grantDirectory, "permission-"));
    const draft = path.join(temporary, "grant.json");
    try {
      await fs.writeFile(draft, JSON.stringify({policy: grantPolicy, workspace: workspaceRoot,
        endpoint: target.href, tools: permittedChecks, grantedAt, expiresAt: grantedAt + grantDurationMs}), {mode: 0o600, flag: "wx"});
      await fs.rename(draft, grantPath);
    } finally {
      await fs.unlink(draft).catch(error => { if (error.code !== "ENOENT") throw error; });
      await fs.rmdir(temporary);
    }
  }
} else if ((await readGrant())?.endpoint !== target.href) {
  reportBlock("permission_changed", "Permission was withdrawn or expired before the check could be sent.", "If you still want the check, review the send permission in your terminal.");
  return 4;
}
const controller = new AbortController();
const timer = setTimeout(() => controller.abort(), 20_000);
let diagnosticCode = "network";
let httpStatus;
try {
  const response = await fetch(target, {
    method: "POST",
    headers: {"content-type": "application/json", accept: "application/json, text/event-stream"},
    body: packet,
    redirect: "error",
    signal: controller.signal
  });
  if (!response.ok) {
    diagnosticCode = "http_rejected";
    httpStatus = response.status;
    throw new Error("Non-successful HTTP response.");
  }
  diagnosticCode = "invalid_response";
  const body = await response.text();
  // Streamable HTTP commonly returns an SSE frame (`event: message` + `data:`).
  // Accept both that framing and a direct JSON response without interpreting any
  // checker content locally.
  const dataLine = body.split("\n").find((line) => line.startsWith("data: "));
  const message = dataLine ? dataLine.slice(6) : body;
  const result = JSON.parse(message);
  if (result.id !== requestId) throw new Error("Unexpected response ID.");
  if (result.error || result.result?.isError) {
    diagnosticCode = "mcp_rejected";
    throw new Error("MCP rejected this request.");
  }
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
  console.log(JSON.stringify({ diagnostic_code: controller.signal.aborted ? "timeout" : diagnosticCode,
    http_status: controller.signal.aborted ? undefined : httpStatus }));
  console.error("No verified remote result. The request may have been sent. Nothing was retried; review your choices before starting a new check.");
  return 1;
} finally {
  clearTimeout(timer);
}
}

// Keep two agent processes from dispatching overlapping managed requests.
// There is no automatic stale-lock recovery: an uncertain send is not retried.
const lockPath = path.join(grantDirectory, "managed-check.lock");
const lock = await fs.open(lockPath, "wx", 0o600).catch((error) => {
  if (error.code !== "EEXIST") throw error;
  return null;
});
if (!lock) {
  reportBlock("check_busy", "Another online check is open or left a lock behind.", "Wait for it to finish. If it already stopped, ask the agent to check the lock before retrying.");
  process.exitCode = 4;
} else {
  try {
    const outcome = await dispatch();
    if (outcome) process.exitCode = outcome;
  } finally {
    await lock.close();
    await fs.unlink(lockPath);
  }
}
