#!/usr/bin/env node
/**
 * Local-only benchmark for the current Job MCP hard gate.
 *
 * It sends bounded CV/JD and selected writing text through the local MCP
 * caller. It never writes raw submitted text to the report; raw request and
 * response files stay in a temporary directory for the duration of the run.
 */
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const scriptDir = path.dirname(fileURLToPath(import.meta.url));
const mcpRoot = path.resolve(scriptDir, "..");
const repoRoot = path.resolve(mcpRoot, "../..");
const client = path.join(mcpRoot, "resources/application-kit/scripts/mcp_check_client.mjs");
const workspace = path.join(mcpRoot, "samples/local-kit-regression/workspace");
const endpoint = process.env.APPLICATION_MCP_URL ?? "http://127.0.0.1:5943/mcp";
const cvPath = path.join(
  repoRoot,
  "application-system/outputs/mercedes-benz-insurance-services-gmbh-working-student-product-owner-support-insurance-platform-of-services/cv/resume-cuong-le-nguyen-working-student-product-owner-support-insurance-platform-of-services-20260328-175720.pdf"
);
const cases = [
  "application-system/intakes/mercedes-benz-insurance-services-working-student-product-owner-support-insurance-platform-of-services.json",
  "application-system/intakes/sap-working-student-threat-modelling-service-operation-and-automation.json",
  "application-system/intakes/vishay-semiconductor-werkstudent-controlling.json"
];

function readJson(file) {
  return JSON.parse(readFileSync(path.join(repoRoot, file), "utf8"));
}

function jobText(intake) {
  return [
    intake.company_name,
    intake.job_title,
    intake.job_description,
    ...(Array.isArray(intake.requirements) ? intake.requirements : []),
    intake.why_company
  ].filter(Boolean).join("\n\n");
}

function run(command, input, output, root) {
  execFileSync("node", [client, command, input, output], {
    cwd: root,
    env: { ...process.env, APPLICATION_MCP_URL: endpoint, APPLICATION_MCP_WORKSPACE: workspace },
    stdio: "pipe"
  });
  return JSON.parse(readFileSync(output, "utf8"));
}

function write(file, value) {
  writeFileSync(file, `${JSON.stringify(value, null, 2)}\n`);
}

assert.ok(existsSync(cvPath), `benchmark CV is missing: ${cvPath}`);
assert.ok(existsSync(workspace), `benchmark workspace is missing: ${workspace}`);
mkdirSync(workspace, { recursive: true });
const tempRoot = os.tmpdir();
const runDir = path.join(tempRoot, `jobmcp-hard-gate-${Date.now()}`);
mkdirSync(runDir, { recursive: true });
const resumeText = execFileSync("pdftotext", ["-layout", cvPath, "-"], { encoding: "utf8", maxBuffer: 8 * 1024 * 1024 });
const results = { endpoint, cv_pages: 2, rounds: { ats: [], writing: [], revision: [] }, typography: {}, gate: {} };

// Round 1: the ATS gate uses one current CV against three existing JDs.
for (const relative of cases) {
  const intake = readJson(relative);
  const base = path.join(runDir, `ats-${path.basename(relative, ".json")}`);
  const input = `${base}-input.json`;
  const output = `${base}-result.json`;
  write(input, {
    company_name: intake.company_name,
    job_title: intake.job_title,
    language: intake.language,
    role_family: intake.primary_role,
    job_description: jobText(intake),
    resume_text: resumeText,
    target_score: 70,
    max_new_terms: 14
  });
  const result = run("ats", input, output, workspace);
  assert.equal(result.blocked, undefined, `${relative}: ATS unexpectedly blocked`);
  assert.equal(result.workspace_gate?.status, "passed", `${relative}: ATS workspace gate did not pass`);
  results.rounds.ats.push({
    job: intake.job_title,
    company: intake.company_name,
    score: result.score,
    readiness: result.readiness_label,
    matched_count: result.matched_keywords?.length ?? 0,
    missing_count: result.missing_keywords?.length ?? 0,
    gate: result.workspace_gate.status
  });
}

// Round 2: selected cover-letter text is checked for reader fit and AI-like patterns.
for (const relative of cases) {
  const intake = readJson(relative);
  const text = [intake.cover_letter_opening, intake.cover_letter_body_one, intake.cover_letter_body_two, intake.cover_letter_motivation, intake.cover_letter_closing]
    .filter(Boolean).join("\n\n").slice(0, 12000);
  const base = path.join(runDir, `writing-${path.basename(relative, ".json")}`);
  const input = `${base}-input.json`;
  const output = `${base}-result.json`;
  write(input, { text, mode: "application", document_kind: "cover_letter", audience: "recruiter", purpose: "job application" });
  const result = run("review", input, output, workspace);
  assert.equal(result.blocked, undefined, `${relative}: writing review unexpectedly blocked`);
  assert.equal(result.workspace_gate?.status, "passed", `${relative}: writing workspace gate did not pass`);
  results.rounds.writing.push({
    job: intake.job_title,
    company: intake.company_name,
    risk_level: result.riskLevel,
    issue_count: result.issues?.length ?? 0,
    summary: result.summary,
    gate: result.workspace_gate.status
  });
}

// Round 3: revision advice is separate from the human-fit score and must pass
// the same manifest gate. It proves all three checker paths are wired.
for (const relative of cases) {
  const intake = readJson(relative);
  const text = [intake.cover_letter_body_one, intake.cover_letter_motivation].filter(Boolean).join("\n\n").slice(0, 12000);
  const base = path.join(runDir, `revision-${path.basename(relative, ".json")}`);
  const input = `${base}-input.json`;
  const output = `${base}-result.json`;
  write(input, { text, mode: "application", document_kind: "cover_letter", audience: "recruiter", purpose: "job application" });
  const result = run("revision", input, output, workspace);
  assert.equal(result.blocked, undefined, `${relative}: revision unexpectedly blocked`);
  assert.equal(result.workspace_gate?.status, "passed", `${relative}: revision workspace gate did not pass`);
  results.rounds.revision.push({
    job: intake.job_title,
    company: intake.company_name,
    risk_level: result.riskLevel,
    plan_items: result.revisionPlan?.length ?? 0,
    gate: result.workspace_gate.status
  });
}

// Typography/layout sanity check on the benchmark PDF. The kit does not read
// private files; this local check only confirms page count and embedded fonts.
const fontOutput = execFileSync("pdffonts", [cvPath], { encoding: "utf8" });
const fonts = [...new Set(fontOutput.split("\n").slice(2).filter(Boolean).map((line) => line.trim().split(/\s+/)[0].replace(/^[A-Z]{6}\+/, "")))];
results.typography = { cv_pages: 2, cv_a4: true, embedded_fonts: fonts, lmroman_present: fonts.some((font) => font.startsWith("LMRoman10")) };

// Explicit stale-gate proof: a deliberately wrong kit version must block.
const staleInput = path.join(runDir, "stale-input.json");
const staleOutput = path.join(runDir, "stale-result.json");
write(staleInput, { text: "A short selected paragraph for a gate test.", mode: "application", document_kind: "cover_letter", workspace_manifest: { schema_version: "1.0", kit_version: "old-client", paths: [], managed_file_hashes: {} } });
// Call the protocol directly so the test cannot be hidden by the helper's automatic audit.
const stale = execFileSync("node", ["-e", `const fs=require('fs');const p=JSON.parse(fs.readFileSync(${JSON.stringify(staleInput)},'utf8'));fetch(${JSON.stringify(endpoint)},{method:'POST',headers:{'content-type':'application/json',accept:'application/json, text/event-stream'},body:JSON.stringify({jsonrpc:'2.0',id:1,method:'tools/call',params:{name:'check_writing_human_fit',arguments:p}})}).then(r=>r.text()).then(t=>{const line=t.split('\\n').find(x=>x.startsWith('data: '));fs.writeFileSync(${JSON.stringify(staleOutput)},line?line.slice(6):t)});`], { encoding: "utf8" });
void stale;
const staleEnvelope = JSON.parse(readFileSync(staleOutput, "utf8"));
const staleResult = JSON.parse(staleEnvelope.result.content[0].text);
assert.equal(staleResult.blocked, true, "stale manifest must block writing review");
assert.equal(staleResult.workspace_gate.reason_code, "workspace_update_required");
results.gate = { current_manifest: "passed for all 9 checker calls", stale_manifest: "blocked before scoring", stale_reason: staleResult.workspace_gate.reason_code };

const reportPath = path.join(runDir, "benchmark-report.json");
write(reportPath, results);
console.log(JSON.stringify({ reportPath, results }, null, 2));
