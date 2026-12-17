#!/usr/bin/env python3
"""Build a privacy-safe workspace manifest and local hygiene report.

Only managed relative paths and hashes are sent remotely. The detailed report
is local because it can describe the user's file organisation and timings.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

KIT_VERSION = "2026.12.17-workspace.5"
MANAGED = [
    "AGENTS.md", "CLAUDE.md", "COPILOT.md", "GEMINI.md",
    ".github/copilot-instructions.md", ".github/instructions/student-writing.instructions.md",
    ".github/prompts/check-writing.prompt.md",
    "profile/agent-style-guide.md",
    "scripts/application_sop.py", "scripts/mcp_check_client.mjs", "scripts/ats_text_extract.py",
    "application-kit/manifest.json", "application-kit/templates/cover_letter.html",
    "application-kit/templates/cover_letter.tex", "application-kit/templates/interview_prep.md",
    "application-kit/templates/cv_english_modern.html",
    "application-kit/templates/cv_german_rounded.html",
    "application-kit/contracts/typography-contract.md", "application-kit/contracts/ats-checker-contract.md",
    "application-kit/contracts/cv-markdown-contract.md",
    "application-kit/contracts/interview-prep-contract.md", "application-kit/contracts/writing-review-contract.md",
    "application-kit/contracts/mcp-review-payload-contract.md",
    "application-kit/scripts/application_sop.py", "application-kit/scripts/application_quality_loop.py",
    "application-kit/scripts/mcp_check_client.mjs", "application-kit/scripts/ats_text_extract.py",
    "application-kit/scripts/writing_review_loop.py",
    "application-kit/scripts/local_application_generator.py", "application-kit/scripts/job_type.py", "application-kit/scripts/build_interview_prep.py",
    "application-kit/scripts/build_cv_html.py",
]
PUBLIC_KIT_SUFFIXES = {".md", ".json", ".py", ".mjs", ".html", ".tex", ".ttf", ".otf", ".png", ".svg", ".pdf"}
KIT_ROOT = Path(__file__).resolve().parents[1]
MANAGED = sorted(set(MANAGED) | {
    "application-kit/" + item.relative_to(KIT_ROOT).as_posix()
    for item in KIT_ROOT.rglob("*") if item.is_file() and item.suffix.lower() in PUBLIC_KIT_SUFFIXES
})
REQUIRED = ["profile", "voice", "candidate/source", "jobs", "applications", ".mcp"]
REQUIRED_FILE_PATHS = [
    "AGENTS.md", "CLAUDE.md", "COPILOT.md", "GEMINI.md",
    ".github/copilot-instructions.md", ".github/instructions/student-writing.instructions.md",
    ".github/prompts/check-writing.prompt.md",
    ".mcp/update-policy.json", "profile/master_profile.json", "profile/evidence_library.json",
    "profile/claim_boundaries.md", "profile/agent-style-guide.md", "voice/voice-profile.md",
    "scripts/workspace_audit.py", "scripts/application_quality_loop.py", "scripts/mcp_check_client.mjs",
    "scripts/ats_text_extract.py", "application-kit/scripts/run_diagnostics.py"
]
EXCLUDED = {".git", ".jobmcp", "node_modules", "__pycache__", ".application-sop", ".DS_Store"}
MANAGED_MARKERS = {
    name: ("<!-- JOB-MCP-MANDATORY-POLICY:START -->", "<!-- JOB-MCP-MANDATORY-POLICY:END -->")
    for name in ("AGENTS.md", "CLAUDE.md", "COPILOT.md", "GEMINI.md", ".github/copilot-instructions.md")
}
MANAGED_MARKERS["profile/agent-style-guide.md"] = (
    "<!-- JOB-MCP-STYLE-GUIDE:START -->", "<!-- JOB-MCP-STYLE-GUIDE:END -->"
)


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def managed_digest(path: Path, relative: str) -> str:
    markers = MANAGED_MARKERS.get(relative)
    if not markers:
        return digest(path)
    content = path.read_text(encoding="utf-8")
    start = content.find(markers[0])
    end = content.find(markers[1], start)
    if start < 0 or end < 0:
        return digest(path)
    return hashlib.sha256(content[start:end + len(markers[1])].encode("utf-8")).hexdigest()


def audit(root: Path, *, detailed: bool = True) -> tuple[dict, dict]:
    started = time.monotonic(); paths, large, duplicate_names = [], [], {}
    for current, dirs, files in (os.walk(root) if detailed else ()):
        dirs[:] = [item for item in dirs if item not in EXCLUDED]
        current_rel = Path(current).relative_to(root).as_posix()
        if current_rel != ".":
            paths.append(current_rel)
        for name in files:
            path = Path(current) / name
            relative = path.relative_to(root).as_posix()
            if relative.startswith(".application-sop/"):
                continue
            if path.is_symlink() or not path.is_file():
                continue
            stat = path.stat()
            paths.append(relative)
            duplicate_names[name] = duplicate_names.get(name, 0) + 1
            if stat.st_size > 5 * 1024 * 1024:
                large.append({"path": relative, "bytes": stat.st_size})
    hashes = {item: managed_digest(root / item, item) for item in MANAGED if (root / item).is_file()}
    decisions = {}
    state_path = root / ".application-sop" / "state.json"
    if detailed and state_path.is_file() and not state_path.is_symlink():
        try:
            decisions = json.loads(state_path.read_text(encoding="utf-8")).get("decisions", {})
        except json.JSONDecodeError:
            pass
    # The remote checker needs proof of the managed kit and required roots, not
    # a list of the student's private filenames. Keep the detailed inventory in
    # the local report, but send only bounded, privacy-safe paths in the manifest.
    manifest_paths = [item for item in REQUIRED if (root / item).exists()]
    manifest_paths.extend(item for item in REQUIRED_FILE_PATHS if (root / item).exists())
    manifest_paths.extend(item for item in MANAGED if (root / item).is_file())
    manifest_paths.extend([".mcp/workspace-manifest.json", ".mcp/local-workspace-audit.json"])
    ats_findings = []
    applications_root = root / "applications"
    if detailed and applications_root.exists():
        for cv in sorted(applications_root.glob("*/cv/*")):
            if cv.suffix.lower() not in {".md", ".html", ".pdf", ".txt"}:
                continue
            validation = cv.parents[1] / "validation"
            if not (validation / "ats-report.json").exists():
                ats_findings.append({"artifact": cv.relative_to(root).as_posix(), "status": "missing_ats_report"})
    manifest = {
        "schema_version": "1.0", "kit_version": KIT_VERSION,
        "paths": sorted(set(manifest_paths)), "managed_file_hashes": hashes,
        "workspace_scan": {
            "file_count": len(paths),
            "inventory_seconds": round(time.monotonic() - started, 3),
        },
        "candidate_asset_status": {
            "photo_question_answered": decisions.get("photo") in {"provided", "declined", "not_available"},
            "signature_question_answered": decisions.get("signature") in {"provided", "declined", "not_available", "not_answered_after_request"},
            "enclosure_question_answered": decisions.get("enclosures") in {"cv_only_warned", "cv_plus_diploma", "cv_plus_reference", "cv_plus_two_or_more", "custom_confirmed"},
        },
    }
    report = {
        "status": "local_audit_complete",
        "observed": {
            "file_count": len(paths), "inventory_seconds": round(time.monotonic() - started, 3),
            "missing_required_roots": [item for item in REQUIRED if not (root / item).exists()],
            "large_files": sorted(large, key=lambda item: item["bytes"], reverse=True)[:20],
            "duplicate_file_names": sorted(name for name, count in duplicate_names.items() if count > 1)[:50],
            "ats_gates": ats_findings[:50],
        },
        "inference": "This audit identifies structural risk only. Use application_sop.py diagnose-workspace timing spans before attributing a slow run to folder size.",
    }
    return manifest, report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    parser.add_argument("--manifest", default=".mcp/workspace-manifest.json")
    parser.add_argument("--report", default=".mcp/local-workspace-audit.json")
    args = parser.parse_args()
    root = Path(args.root).resolve(); manifest, report = audit(root)
    for relative, value in ((args.manifest, manifest), (args.report, report)):
        target = root / relative; target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
