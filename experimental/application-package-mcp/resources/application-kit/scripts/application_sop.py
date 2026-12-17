#!/usr/bin/env python3
"""Local hard-gate controller for Student Application AI Helper work.

This is deliberately a small, dependency-free adaptation of the Sirius SOP.
It records local evidence and can declare an artifact ready only after the
current artifact hash matches the required local review/validation records.
It never sends state, CV files, or checker logic to the remote MCP.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
from contextlib import contextmanager, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if os.name == "nt":
    import msvcrt
else:
    import fcntl

STATE_SCHEMA = 1
STATE_DIR = ".application-sop"
KIT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import workspace_memory
import managed_check
from run_diagnostics import DIAGNOSTIC_TEXT, RunJournal, diagnostic_preview, diagnostic_sharing
from io import StringIO
SIDECAR = KIT_ROOT.parent.name == "managed" and KIT_ROOT.parent.parent.name == ".jobmcp"
if SIDECAR:
    STATE_DIR = ".jobmcp/local/workflow"
PROTECTED_PREFIXES = ("candidate/", "profile/", "voice/", "jobs/", "applications/")
ALLOWED_SUFFIXES = {".md", ".html", ".pdf", ".json", ".txt", ".jpg", ".jpeg", ".png", ".docx", ".py", ".mjs", ".tex", ".ttf", ".svg"}
MANAGED_MARKERS = {
    name: ("<!-- JOB-MCP-MANDATORY-POLICY:START -->", "<!-- JOB-MCP-MANDATORY-POLICY:END -->")
    for name in ("AGENTS.md", "CLAUDE.md", "COPILOT.md", "GEMINI.md", ".github/copilot-instructions.md")
}
MANAGED_MARKERS["profile/agent-style-guide.md"] = (
    "<!-- JOB-MCP-STYLE-GUIDE:START -->", "<!-- JOB-MCP-STYLE-GUIDE:END -->"
)


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def runner_args(root: Path, *command: str) -> list[str]:
    """Return argv, not shell text: this also works with spaces and on Windows."""
    return [sys.executable, str(Path(__file__).resolve()), "--root", str(root), *command]


def current_employment(active: dict[str, Any], relative: str, digest: str) -> bool:
    proof = active.get("employment_confirmation") or {}
    return (active.get("job_description") == relative and active.get("job_description_sha256") == digest
            and proof.get("source") == "user" and proof.get("employment_type") == active.get("employment_type")
            and proof.get("job_description_sha256") == digest)


def safe_rel(value: str) -> str:
    path = Path(value)
    if not value or path.is_absolute() or ".." in path.parts or "\\" in value:
        raise ValueError(f"Unsafe relative path: {value!r}")
    return path.as_posix()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def managed_sha256(path: Path, relative: str) -> str:
    markers = MANAGED_MARKERS.get(relative)
    if not markers:
        return sha256(path)
    content = path.read_text(encoding="utf-8")
    start = content.find(markers[0])
    end = content.find(markers[1], start)
    if start < 0 or end < 0:
        return sha256(path)
    return hashlib.sha256(content[start:end + len(markers[1])].encode("utf-8")).hexdigest()


def default_state(root: Path) -> dict[str, Any]:
    return {
        "schema_version": STATE_SCHEMA,
        "created_at": now(),
        "updated_at": now(),
        "root": ".",
        "active": None,
        "decisions": {},
        "voice_intake": {},
        "evidence": {},
        "manifest_audit": None,
        "review_records": [],
        "ats_records": [],
        "command_receipts": [],
        "snapshot": {},
        "handoff": {},
        "risks": [],
    }


def paths(root: Path) -> tuple[Path, Path, Path, Path]:
    directory = workspace_memory.inside(root, STATE_DIR)
    return directory, directory / "state.json", directory / "state.lock", directory / "SOP_STATE.md"


@contextmanager
def state_lock(lock_path: Path):
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+") as handle:
        deadline = time.monotonic() + 3
        while True:
            try:
                if os.name == "nt":
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    raise ValueError("Another Job MCP step is running. Let it finish, then retry this step once.")
                time.sleep(0.1)
        try:
            yield
        finally:
            if os.name == "nt":
                handle.seek(0)
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def load(root: Path) -> dict[str, Any]:
    directory, state_path, _, _ = paths(root)
    directory.mkdir(parents=True, exist_ok=True)
    if not state_path.exists():
        state = default_state(root)
        if SIDECAR:
            resume_legacy(root, state)
        return state
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise SystemExit(f"SOP state is invalid JSON; restore it before continuing: {error}")
    if state.get("schema_version") != STATE_SCHEMA:
        raise SystemExit("Unsupported Application SOP state schema.")
    return state


def resume_legacy(root: Path, state: dict[str, Any]) -> None:
    """Read the previous local record once; never rewrite it or import check results."""
    try:
        old_path = workspace_memory.inside(root, ".application-sop/state.json")
        if not old_path.is_file() or old_path.stat().st_size > 2 * 1024 * 1024:
            return
        old = json.loads(old_path.read_text(encoding="utf-8"))
        if not isinstance(old, dict) or old.get("schema_version") != STATE_SCHEMA:
            return
        decisions = old.get("decisions")
        if isinstance(decisions, dict):
            state["decisions"] = {key: value for key, value in decisions.items()
                                  if key in {"photo", "signature", "enclosures", "voice"} and isinstance(value, str)}
        voice_intake = old.get("voice_intake")
        if isinstance(voice_intake, dict) and voice_intake.get("status") in {"enough", "declined"}:
            state["voice_intake"] = {"status": voice_intake["status"]}
        memory = old.get("memory")
        if isinstance(memory, dict) and isinstance(memory.get("preferences"), dict):
            state["memory"] = {"preferences": {key: value for key, value in memory["preferences"].items()
                                                if isinstance(value, dict) and value.get("source") == "user_confirmed"}}
        active = old.get("active")
        if not isinstance(active, dict) or not all(isinstance(active.get(key), str) and active[key]
                                                    for key in ("task_id", "job_slug")):
            return
        state["legacy_resume"] = {"task_id": active["task_id"], "job_slug": active["job_slug"], "status": "confirm_job_again"}
        kind = active.get("employment_type")
        proof = active.get("employment_confirmation")
        if (kind not in {"full-time", "part-time", "working-student", "internship", "other"}
                or not isinstance(proof, dict) or proof.get("source") != "user"
                or proof.get("employment_type") != kind or not isinstance(active.get("job_description"), str)):
            return
        jd = workspace_memory.inside(root, active["job_description"])
        if not jd.is_file() or sha256(jd) != active.get("job_description_sha256") or proof.get("job_description_sha256") != active.get("job_description_sha256"):
            return
        state["active"] = {key: active[key] for key in ("task_id", "job_slug", "employment_type", "job_description",
                                                        "job_description_sha256", "employment_confirmation")}
        state["active"].update({"managed": True, "phase": "intake", "started_at": now()})
        if isinstance(active.get("job_memory"), dict):
            state["active"]["job_memory"] = {key: value for key, value in active["job_memory"].items()
                                                 if isinstance(value, dict) and value.get("source") == "user_confirmed"}
        state["legacy_resume"]["status"] = "resume_current_job"
    except (OSError, ValueError, TypeError):
        return


def mirror(root: Path, state: dict[str, Any]) -> str:
    active = state.get("active") or {}
    review_count = len(state.get("review_records", []))
    handoff = state.get("handoff") or {}
    voice_intake = state.get("voice_intake") or {}
    return "\n".join([
        "# Application SOP State",
        "",
        f"Updated: {state.get('updated_at')}",
        f"Active task: {active.get('task_id', 'None')}",
        f"Job: {active.get('job_slug', 'None')}",
        f"Phase: {active.get('phase', 'ready')}",
        f"Review records: {review_count}",
        f"Open risks: {len(state.get('risks', []))}",
        f"Writing-sample intake: {voice_intake.get('status', 'not asked')}",
        "",
        "## Recovery",
        "",
        f"Current: {handoff.get('current', 'No handoff recorded.')}",
        f"Installed runner argv: {json.dumps(runner_args(root), ensure_ascii=False)}",
        f"Next action: {handoff.get('next_action', 'Run boot --strict --managed with the installed runner.')}",
        f"Do not assume: {handoff.get('risk', 'No unverified document can be called ready without a release receipt.')}",
        "",
    ])


def save(root: Path, state: dict[str, Any]) -> None:
    directory, state_path, _, mirror_path = paths(root)
    directory.mkdir(parents=True, exist_ok=True)
    state["updated_at"] = now()
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=directory, delete=False) as handle:
        json.dump(state, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
        temporary = Path(handle.name)
    os.replace(temporary, state_path)
    mirror_path.write_text(mirror(root, state), encoding="utf-8")


def inventory(root: Path) -> dict[str, dict[str, Any]]:
    excluded = {STATE_DIR, ".jobmcp", ".git", "node_modules", "__pycache__", ".DS_Store"}
    values: dict[str, dict[str, Any]] = {}
    for current, dirs, files in os.walk(root):
        dirs[:] = [item for item in dirs if item not in excluded]
        for name in files:
            path = Path(current) / name
            rel = path.relative_to(root).as_posix()
            if path.suffix.lower() not in ALLOWED_SUFFIXES or rel.startswith(".mcp/"):
                continue
            if path.is_symlink() or not path.is_file():
                continue
            stat = path.stat()
            values[rel] = {"size": stat.st_size, "sha256": managed_sha256(path, rel)}
    return values


def audit_diff(old: dict[str, Any], new: dict[str, Any]) -> dict[str, list[str]]:
    old_files = old.get("files", {})
    return {
        "new": sorted(set(new) - set(old_files)),
        "missing": sorted(set(old_files) - set(new)),
        "modified": sorted(key for key in set(old_files) & set(new) if old_files[key].get("sha256") != new[key].get("sha256")),
    }


def managed_path(relative: str) -> bool:
    return relative in {*MANAGED_MARKERS.keys(), ".github/instructions/student-writing.instructions.md", ".github/prompts/check-writing.prompt.md"} or relative.startswith(("application-kit/", "scripts/"))


def require_active(state: dict[str, Any]) -> dict[str, Any]:
    if not state.get("last_strict_boot_at"):
        raise SystemExit("Strict preflight is missing. Run application_sop.py boot --strict first.")
    active = state.get("active")
    if not active or not active.get("task_id"):
        raise SystemExit("No active application task. Run start after boot --strict.")
    return active


def receipt(state: dict[str, Any], command: str, inputs: list[str], outputs: list[str], status: str = "passed", detail: str = "") -> None:
    state.setdefault("command_receipts", []).append({
        "at": now(), "command": command, "status": status, "inputs": inputs,
        "outputs": outputs, "detail": detail,
    })
    state["command_receipts"] = state["command_receipts"][-100:]


def decision_gate(state: dict[str, Any], document: str, root: Path) -> list[str]:
    missing = []
    active = state.get("active") or {}
    if document in {"cv", "cover-letter", "interview-prep"}:
        confirmation = active.get("employment_confirmation") or {}
        if (active.get("employment_type") not in {"full-time", "part-time", "working-student", "internship", "other"}
                or confirmation.get("source") != "user"
                or confirmation.get("employment_type") != active.get("employment_type")
                or confirmation.get("job_description_sha256") != active.get("job_description_sha256")):
            missing.append("ask the user to confirm this job's employment type before drafting or release")
    if document in {"cv", "cover-letter", "interview-prep"} and state.get("active", {}).get("job_description"):
        job_path = Path(state["active"]["job_description"])
        if not job_path.is_absolute():
            source = root / job_path
            if not source.is_file() or source.is_symlink() or sha256(source) != state["active"].get("job_description_sha256"):
                missing.append("job description changed after employment type confirmation")
    if document in {"cv", "cover-letter"} and state.get("decisions", {}).get("photo") not in {"provided", "declined", "not_available"}:
        missing.append("photo question has not been answered")
    if document == "cover-letter" and state.get("decisions", {}).get("signature") not in {"provided", "declined", "not_available", "not_answered_after_request"}:
        missing.append("signature has not been requested/recorded")
    if document == "cover-letter" and state.get("decisions", {}).get("enclosures") not in {"cv_only_warned", "cv_plus_diploma", "cv_plus_reference", "cv_plus_two_or_more", "custom_confirmed"}:
        missing.append("cover-letter enclosure choices have not been recorded")
    if not active.get("managed") and (not state.get("manifest_audit") or state["manifest_audit"].get("status") != "workspace_current"):
        missing.append("current workspace audit is missing")
    return missing


def current_reviews(state: dict[str, Any], artifact_rel: str) -> list[dict[str, Any]]:
    return [record for record in state.get("review_records", []) if record.get("artifact") == artifact_rel]


def current_ats_records(state: dict[str, Any], artifact_rel: str) -> list[dict[str, Any]]:
    return [record for record in state.get("ats_records", []) if record.get("artifact") == artifact_rel]


def cmd_boot(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    _, _, lock_path, _ = paths(root)
    with state_lock(lock_path):
        state = load(root)
        current = {} if SIDECAR or args.managed else inventory(root)
        baseline = state.get("snapshot") or {}
        if not baseline:
            state["snapshot"] = {"at": now(), "files": current}
            state["last_strict_boot_at"] = now()
            save(root, state)
            print("Application SOP initialized local baseline.")
            return 0
        diff = audit_diff(baseline, current)
        managed_diff = {} if SIDECAR or args.managed else {kind: [path for path in values if managed_path(path)] for kind, values in diff.items()}
        managed_changed = any(managed_diff.values())
        if args.strict and managed_changed:
            verified = state.get("manifest_audit") or {}
            recorded_hashes = verified.get("managed_file_hashes") or {}
            changed_paths = {path for values in managed_diff.values() for path in values}
            if verified.get("status") != "workspace_current" or any(
                path not in recorded_hashes or recorded_hashes[path] != current.get(path, {}).get("sha256")
                for path in changed_paths
            ):
                print(json.dumps({"status": "blocked", "reason": "managed workspace drift needs a current MCP audit", "diff": managed_diff}, indent=2))
                return 1
        if args.strict:
            state["last_strict_boot_at"] = now()
            # CV, JD, voice, and generated-output changes are expected user work.
            # Once managed files are verified, refresh their shared baseline too.
            state["snapshot"] = {"at": now(), "files": current}
            save(root, state)
        print(json.dumps({"status": "ready", "active": state.get("active"), "drift": diff, "managed_audit_verified": bool(managed_changed)}, indent=2))
        return 0


def cmd_start(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    _, _, lock_path, _ = paths(root)
    with state_lock(lock_path):
        state = load(root)
        if not state.get("last_strict_boot_at"):
            raise SystemExit("Strict preflight is missing. Use the installed runner with boot --strict --managed first.")
        if state.get("active") and state["active"].get("task_id") != args.task_id:
            raise SystemExit("Another application task is active; handoff/postflight it first.")
        if state.get("active") and state["active"].get("job_slug") != args.job:
            raise SystemExit("That task ID already belongs to a different job.")
        if not state.get("active"):
            state["active"] = {"task_id": args.task_id, "job_slug": args.job, "phase": "intake", "started_at": now(), "managed": SIDECAR or args.managed}
        active = state["active"]
        state["handoff"] = {
            "current": "Application task started or resumed.",
            "next_action": "Use ask-employment-type on the current JD. Wait for the user's answer if confirmation is needed.",
            "risk": "Do not draft before the job type is confirmed for this version of the JD.",
        }
        receipt(state, "start", [], [], detail=args.goal)
        if active.get("managed"):
            value = supply_memory(root, state)
            print(json.dumps({"status": "started_or_resumed", "memory_brief": value,
                              "legacy_resume": state.get("legacy_resume"),
                              "runner": runner_args(root), "next_action": state["handoff"]["next_action"],
                              "default_workspace_paths": {
                                  "original_cv_and_assets": "candidate/source/",
                                  "job_descriptions": "jobs/",
                                  "drafts_and_finished_applications": "applications/",
                                  "guidance": "Use these paths for new files unless the user already chose another layout. Leave existing files where they are."
                              }}, ensure_ascii=False))
        else:
            print(f"Started {args.task_id} for {args.job}")
        save(root, state)
    return 0


def supply_memory(root: Path, state: dict, refresh: bool = False) -> dict:
    active = require_active(state)
    query = active["job_slug"]
    if active.get("job_description"):
        jd = workspace_memory.inside(root, active["job_description"])
        if jd.is_file():
            with jd.open(encoding="utf-8", errors="replace") as handle:
                query += " " + handle.read(8000)
    value = workspace_memory.brief(root, state.setdefault("memory", {}), active, query, refresh=refresh)
    value["pending_confirmations"] = [row for row in state.get("completed_memory_closeouts", [])
                                       if row["outcome"] == "confirm_later"][-3:]
    active["memory_brief_sha256"] = hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
    receipt(state, "memory-brief", value["local_sources"], [], detail=active["memory_brief_sha256"])
    return value


def cmd_memory(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    with state_lock(paths(root)[2]):
        state = load(root)
        memory = state.setdefault("memory", {})
        if args.command == "memory-register":
            result = {"source": workspace_memory.register(root, memory, args.source)}
        else:
            active = require_active(state)
            if args.command == "memory-brief":
                result = supply_memory(root, state, refresh=args.refresh)
            elif args.command == "memory-save":
                if not args.key.strip() or len(args.key) > 80 or not args.value.strip() or len(args.value) > 400:
                    raise ValueError("Use a short preference name and a value of up to 400 characters.")
                bucket = memory.setdefault("preferences", {}) if args.scope == "lasting" else active.setdefault("job_memory", {})
                key = args.key.strip().casefold()
                if key not in bucket and len(bucket) >= (20 if args.scope == "lasting" else 12):
                    raise ValueError("Memory is full; update an existing preference instead.")
                bucket[key] = {"key": key, "value": args.value.strip(), "at": now(), "source": "user_confirmed"}
                active.pop("memory_closeout", None)
                result = supply_memory(root, state)
            elif args.command == "memory-closeout":
                if args.outcome == "confirm_later" and not args.note.strip():
                    raise ValueError("Record the one question that still needs confirmation.")
                if args.outcome == "saved" and not any(
                    item.get("command") == "memory-save" and item.get("detail") == active["task_id"]
                    for item in state.get("command_receipts", [])
                ):
                    raise ValueError("Save the confirmed preference first, or choose nothing_new.")
                result = {"outcome": args.outcome, "note": args.note[:400], "at": now()}
                active["memory_closeout"] = result
            else:
                if not active.get("memory_closeout"):
                    raise ValueError("Record the memory closeout first.")
                result = {"closed": active["task_id"]}
                state.setdefault("completed_memory_closeouts", []).append({"task_id": active["task_id"], **active["memory_closeout"]})
                state["completed_memory_closeouts"] = state["completed_memory_closeouts"][-30:]
                state["active"] = None
                if (state.get("legacy_resume") or {}).get("task_id") == active["task_id"]:
                    state.pop("legacy_resume", None)
        receipt(state, args.command, [], [], detail=(state.get("active") or {}).get("task_id", ""))
        save(root, state)
    print(json.dumps(result, ensure_ascii=False))
    return 0


def cmd_ask_employment_type(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    jd_rel = safe_rel(args.job_description)
    jd_path = workspace_memory.inside(root, jd_rel)
    if not jd_path.is_file():
        raise SystemExit("Job description file is missing")
    from job_type import classify
    jd_bytes = jd_path.read_bytes()
    jd_digest = hashlib.sha256(jd_bytes).hexdigest()
    prediction = classify(jd_bytes.decode("utf-8"))
    suggested = prediction["employment_type"]
    labels = {"full-time": "a full-time job", "part-time": "a part-time job", "working-student": "a working-student job", "internship": "an internship"}
    label = labels.get(suggested)
    question = (f"The ad looks like {label}. Is that the type of job you want to apply for?"
                if label else "Are you applying for full-time work, part-time work, a working-student job, or an internship?")
    _, _, lock_path, _ = paths(root)
    with state_lock(lock_path):
        state = load(root); active = require_active(state)
        if getattr(args, "expected_task", active["task_id"]) != active["task_id"]:
            raise SystemExit("The active job switched. Check which job should continue before preparing a question.")
        if current_employment(active, jd_rel, jd_digest):
            print(json.dumps({"status": "already_confirmed", "employment_type": active["employment_type"],
                              "next_action": "Continue with the confirmed job type without asking again."}))
            return 0
        pending = active.get("employment_question") or {}
        if pending.get("job_description") == jd_rel and pending.get("job_description_sha256") == jd_digest:
            print(json.dumps({"status": "ask_user", "question": pending["question"], "prediction": prediction}, indent=2))
            return 0
        active["employment_question"] = {"job_description": jd_rel, "job_description_sha256": jd_digest,
                                         "suggested": suggested, "question": question, "asked_at": now()}
        active.pop("employment_confirmation", None)
        state["handoff"] = {"current": "Employment-type question prepared.", "next_action": question,
                            "risk": "Wait for the user's actual answer before recording the job type."}
        receipt(state, "ask-employment-type", [jd_rel], [], detail="Question prepared; wait for the user's answer")
        save(root, state)
    print(json.dumps({"status": "ask_user", "question": question, "prediction": prediction}, indent=2))
    return 0


def cmd_intake_job(args: argparse.Namespace) -> int:
    """Prepare a local question in one invocation; no remote requests or drafting."""
    root = Path(args.root).resolve()
    relative = safe_rel(args.job_description)
    if not workspace_memory.inside(root, relative).is_file():
        raise SystemExit("Choose an existing job description in this folder.")
    folder = Path(relative).parent.name
    slug = re.sub(r"[^a-z0-9]+", "-", (folder or Path(relative).stem).lower()).strip("-") or "application"
    identity = hashlib.sha256(relative.encode("utf-8")).hexdigest()[:12]
    with state_lock(paths(root)[2]):
        active = load(root).get("active")
        if active:
            previous = (active.get("employment_question") or {}).get("job_description") or active.get("job_description")
            if (previous and previous != relative) or (not previous and active["job_slug"] != slug):
                raise SystemExit("Another job is active. Ask which one to continue; no job was replaced.")
            if not active.get("managed"):
                raise SystemExit("Use the new kit beside the old workspace to prepare this job without changing its old SOP.")
            task, slug = active["task_id"], active["job_slug"]
        else:
            task = f"{slug}-{identity}"
    with redirect_stdout(StringIO()):
        cmd_boot(argparse.Namespace(root=root, strict=True, managed=True))
        cmd_start(argparse.Namespace(root=root, managed=True, task_id=task, job=slug, goal=f"Application for {slug}"))
    return cmd_ask_employment_type(argparse.Namespace(root=root, job_description=relative, expected_task=task))


def cmd_decision(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    _, _, lock_path, _ = paths(root)
    with state_lock(lock_path):
        state = load(root); require_active(state)
        if args.name == "employment_type":
            if args.value not in {"full-time", "part-time", "working-student", "internship", "other"}:
                raise SystemExit("Invalid employment type")
            if not args.job_description:
                raise SystemExit("Record the job description path with employment type")
            jd_rel = safe_rel(args.job_description)
            jd_path = workspace_memory.inside(root, jd_rel)
            if not jd_path.is_file():
                raise SystemExit("Job description file is missing")
            pending = state["active"].get("employment_question") or {}
            jd_hash = sha256(jd_path)
            if pending.get("job_description") != jd_rel or pending.get("job_description_sha256") != jd_hash:
                raise SystemExit("Ask the employment-type question for the current job description first")
            if not args.user_answer or not args.user_answer.strip() or len(args.user_answer) > 1000:
                raise SystemExit("Record the user's actual answer with --user-answer")
            answer = args.user_answer.strip().lower()
            if answer in {"yes", "confirmed", "correct", "that is right"} and pending.get("suggested") != args.value:
                raise SystemExit("A generic confirmation can only accept the suggested employment type")
            mentioned_types = {kind for kind in ("full-time", "part-time", "working-student", "internship") if kind in answer}
            if mentioned_types and args.value not in mentioned_types:
                raise SystemExit("Recorded employment type conflicts with the user's answer")
            from job_type import classify
            prediction = classify(jd_path.read_text(encoding="utf-8"))
            if prediction["status"] == "confirmed" and prediction["employment_type"] != args.value:
                raise SystemExit("Employment type contradicts the explicit job description")
            state["active"]["employment_type"] = args.value
            state["active"]["job_description"] = jd_rel
            state["active"]["job_description_sha256"] = jd_hash
            state["active"]["employment_confirmation"] = {"source": "user", "employment_type": args.value,
                                                          "job_description_sha256": jd_hash,
                                                          "answer": args.user_answer.strip(), "confirmed_at": now()}
            state["active"].pop("employment_question", None)
            state["handoff"] = {"current": "Employment type confirmed for this job description.",
                                "next_action": "Read the job's memory brief and ask only for the next missing detail."}
        else:
            state.setdefault("decisions", {})[args.name] = args.value
        receipt(state, "record-decision", [], [], detail=f"{args.name}={args.value}")
        save(root, state)
    print(f"Recorded {args.name}: {args.value}")
    return 0


def voice_intake_status(state: dict[str, Any]) -> dict[str, Any]:
    """Return the consent-aware state that tells an agent whether to ask once."""
    intake = state.get("voice_intake") or {}
    status = intake.get("status")
    if status == "enough":
        return {"status": "suppressed", "ask_user": False, "reason": "candidate_marked_enough", "voice_intake": intake}
    if status == "declined":
        return {"status": "suppressed", "ask_user": False, "reason": "candidate_declined_optional_samples", "voice_intake": intake}
    reminder_at = intake.get("next_reminder_at")
    if reminder_at:
        try:
            due = datetime.fromisoformat(reminder_at.replace("Z", "+00:00"))
        except ValueError:
            due = None
        if due and due > datetime.now(timezone.utc):
            return {"status": "not_due", "ask_user": False, "reason": "reminder_not_due", "next_reminder_at": reminder_at, "voice_intake": intake}
    return {"status": "ask_now", "ask_user": True, "reason": "no_active_suppression_or_reminder", "voice_intake": intake}


def cmd_voice_intake_status(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    print(json.dumps(voice_intake_status(load(root)), indent=2))
    return 0


def cmd_record_voice_intake(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    _, _, lock_path, _ = paths(root)
    with state_lock(lock_path):
        state = load(root)
        entry: dict[str, Any] = {
            "status": args.status,
            "source_count": args.source_count,
            "updated_at": now(),
            "note": args.note.strip(),
        }
        if args.status in {"pending", "collecting", "revisit_later"}:
            entry["next_reminder_at"] = datetime.fromtimestamp(
                time.time() + args.remind_after_days * 86400, timezone.utc
            ).replace(microsecond=0).isoformat()
        state["voice_intake"] = entry
        receipt(state, "record-voice-intake", [], [], detail=f"status={args.status}; sources={args.source_count}")
        save(root, state)
    print(json.dumps(voice_intake_status(state), indent=2))
    return 0


def cmd_record_manifest(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve(); report = root / safe_rel(args.report)
    if not report.exists(): raise SystemExit(f"Manifest audit report not found: {report}")
    value = json.loads(report.read_text(encoding="utf-8"))
    recorded_hashes: dict[str, str] | None = None
    manifest_path = root / ".mcp" / "workspace-manifest.json"
    if value.get("status") == "workspace_current" and manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        expected = manifest.get("managed_file_hashes")
        if not isinstance(expected, dict) or not all(isinstance(path, str) and isinstance(digest, str) for path, digest in expected.items()):
            raise SystemExit("Current workspace manifest has invalid managed-file hashes.")
        recorded_hashes = {}
        for relative, digest in expected.items():
            path = root / safe_rel(relative)
            if not managed_path(relative) or not path.is_file() or path.is_symlink() or managed_sha256(path, relative) != digest:
                raise SystemExit("Managed files changed since the workspace manifest was built; audit again.")
            recorded_hashes[relative] = digest
    _, _, lock_path, _ = paths(root)
    with state_lock(lock_path):
        state = load(root); require_active(state)
        state["manifest_audit"] = {"status": value.get("status"), "at": now(), "report": report.relative_to(root).as_posix(), "managed_file_hashes": recorded_hashes}
        receipt(state, "record-manifest-audit", [report.relative_to(root).as_posix()], [])
        save(root, state)
    print(value.get("status", "unknown"))
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve(); artifact_rel = safe_rel(args.artifact); artifact = root / artifact_rel
    if not artifact.exists(): raise SystemExit(f"Draft not found: {artifact_rel}")
    _, _, lock_path, _ = paths(root)
    with state_lock(lock_path):
        state = load(root); require_active(state)
        missing = decision_gate(state, args.document, root)
        if missing: raise SystemExit("Review blocked: " + "; ".join(missing))
        digest = sha256(artifact); prior = current_reviews(state, artifact_rel)
        if args.document == "cv" and args.loop != 1:
            raise SystemExit("CV review uses exactly one loop: 1.")
        if args.document == "cover-letter":
            if args.loop not in {1, 2, 3}:
                raise SystemExit("Cover-letter review loops must be 1, 2, or 3.")
            same_loop = [item for item in prior if item.get("loop") == args.loop]
            if same_loop and same_loop[-1].get("result", {}).get("riskLevel") == "low":
                raise SystemExit(f"Cover-letter loop {args.loop} already passed; continue to the next loop.")
            if args.loop > 1:
                previous = [item for item in prior if item.get("loop") == args.loop - 1]
                if not previous or previous[-1].get("result", {}).get("riskLevel") != "low":
                    raise SystemExit(f"Cover-letter loop {args.loop - 1} must pass at low risk before loop {args.loop}.")
        if args.document == "interview-prep" and args.loop not in {1, 2}:
            raise SystemExit("Interview-prep review loops must be 1 or 2.")
        if args.document == "interview-prep" and any(item.get("loop") == args.loop and item.get("artifact_sha256") == digest for item in prior):
            raise SystemExit(f"Interview-prep loop {args.loop} already recorded for the current artifact.")
        if args.document == "writing" and args.loop not in {1, 2, 3}:
            raise SystemExit("Writing review loops must be 1, 2, or 3.")
        if args.document == "cover-letter" and prior and prior[-1].get("artifact_sha256") == digest:
            raise SystemExit("Cover-letter review requires a revised draft with a distinct hash.")
        result_path = root / safe_rel(args.result)
        if not result_path.exists(): raise SystemExit(f"Checker result not found: {result_path}")
        result = json.loads(result_path.read_text(encoding="utf-8"))
        if not isinstance(result, dict) or result.get("blocked") is True or result.get("riskLevel") not in {"low", "medium", "high"}:
            raise SystemExit("Review result is not a completed writing check. Run the managed check for this draft before recording it.")
        state.setdefault("review_records", []).append({"at": now(), "document": args.document, "loop": args.loop, "artifact": artifact_rel, "artifact_sha256": digest, "result": result, "result_path": result_path.relative_to(root).as_posix()})
        receipt(state, f"review-{args.document}", [artifact_rel, result_path.relative_to(root).as_posix()], [])
        save(root, state)
    print("Review recorded")
    return 0


def cmd_record_ats(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    artifact_rel = safe_rel(args.artifact)
    result_rel = safe_rel(args.result)
    artifact = root / artifact_rel
    result_path = root / result_rel
    if not artifact.exists():
        raise SystemExit(f"CV/resume artifact not found: {artifact_rel}")
    if not result_path.exists():
        raise SystemExit(f"ATS result not found: {result_rel}")
    result = json.loads(result_path.read_text(encoding="utf-8"))
    if not isinstance(result, dict) or result.get("blocked") is True:
        raise SystemExit("ATS result is not a completed check. Run the managed check for this CV and job description.")
    score = result.get("score")
    if not isinstance(score, int):
        raise SystemExit("ATS result is invalid: integer score is required.")
    if not isinstance(result.get("matched_keywords"), list) or not isinstance(result.get("missing_keywords"), list):
        raise SystemExit("ATS result is invalid: matched_keywords and missing_keywords are required.")
    if result.get("privacy", {}).get("stored") is not False:
        raise SystemExit("ATS result is invalid: privacy.stored must be false.")
    jd_rel = safe_rel(args.job_description) if args.job_description else None
    jd_digest = None
    if jd_rel:
        jd_path = root / jd_rel
        if not jd_path.exists():
            raise SystemExit(f"Job description file not found: {jd_rel}")
        jd_digest = sha256(jd_path)
    _, _, lock_path, _ = paths(root)
    with state_lock(lock_path):
        state = load(root)
        require_active(state)
        record = {
            "at": now(),
            "document": "cv",
            "artifact": artifact_rel,
            "artifact_sha256": sha256(artifact),
            "job_description": jd_rel,
            "job_description_sha256": jd_digest,
            "score": score,
            "targetScore": result.get("targetScore", 70),
            "readiness_label": result.get("readiness_label"),
            "result_path": result_rel,
            "must_ask_user": result.get("must_ask_user", []),
        }
        state.setdefault("ats_records", []).append(record)
        state["ats_records"] = state["ats_records"][-100:]
        receipt(state, "record-ats-cv", [artifact_rel, result_rel] + ([jd_rel] if jd_rel else []), [], detail=f"score={score}")
        save(root, state)
    print(json.dumps({"status": "recorded", "artifact": artifact_rel, "score": score}, indent=2))
    return 0


class ManagedCheckBlocked(Exception):
    def __init__(self, reason: str, message: str, next_step: str):
        self.reason = reason
        self.message = message
        self.next_step = next_step


def pending_check(reason: str, message: str, next_step: str, diagnostic: dict) -> int:
    print(json.dumps({"status": "pending", "reason": reason, "message": message,
                      "next_step": next_step, "reply_to_user": f"{message}\n\nNext: {next_step}", **diagnostic}))
    return 3


def cmd_check(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    if not root.is_dir():
        raise ValueError("Choose your existing Job MCP folder.")
    identity = [args.kind, args.artifact, args.loop]
    try:
        artifact = workspace_memory.inside(root, safe_rel(args.artifact))
        if (artifact.suffix.lower() in {".md", ".txt"} and
                artifact.relative_to(root).parts[0] not in {"memory", "voice", "profile", "candidate", ".jobmcp", ".application-sop"}):
            identity.append(checked_text(artifact, managed_check.LIMIT)[0])
    except (ValueError, OSError):
        pass
    journal = RunJournal(root, args.kind, args.retry_run, os.environ.get("APPLICATION_MCP_URL", managed_check.PUBLIC_ENDPOINT),
                         local_key=hashlib.sha256(json.dumps(identity).encode()).hexdigest())
    try:
        return check_draft(args, root, journal)
    except (ValueError, OSError, SystemExit) as exc:
        if not journal.finished:
            print(json.dumps({"status": "pending", **journal.finish("blocked", "local_gate"),
                              "reply_to_user": f"{exc}\n\nNext: Fix the local step before retrying."}))
        raise


def cmd_diagnostics(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    if not root.is_dir():
        raise ValueError("Choose your existing Job MCP folder.")
    if args.command == "report-preview":
        print(json.dumps(diagnostic_preview(root, args.run_id), indent=2))
    else:
        print(json.dumps({"diagnostics_sharing": diagnostic_sharing(root, {"on": True, "off": False}.get(args.choice)),
                          "scope": "metadata only; never includes documents; feedback approval is separate"}))
    return 0


def check_draft(args: argparse.Namespace, root: Path, journal: RunJournal) -> int:
    artifact = workspace_memory.inside(root, safe_rel(args.artifact))
    limits = {"ats": managed_check.LIMIT, "cv": managed_check.LIMIT, "cover-letter": managed_check.LIMIT}
    if artifact.suffix.lower() not in {".md", ".txt"}:
        raise ValueError("Use only the selected reader-facing Markdown or text. Do not send a source PDF or memory file.")
    relative = artifact.relative_to(root).as_posix()
    if artifact.relative_to(root).parts[0] in {"memory", "voice", "profile", "candidate", ".jobmcp", ".application-sop"}:
        raise ValueError("Keep private source files local. Choose a reader-facing draft.")
    doc = "cv" if args.kind == "ats" else args.kind
    with state_lock(paths(root)[2]):
        state = load(root)
        active = require_active(state)
        if not active.get("managed"):
            raise ValueError("Start a managed job with start --managed.")
        if not active.get("memory_brief_sha256"):
            raise ValueError("Read the memory brief before checking this job.")
        if missing := decision_gate(state, doc, root):
            raise ValueError("; ".join(missing))
        digest, draft = checked_text(artifact, limits[args.kind])
        if doc == "cover-letter" and draft.startswith("# Cover Letter\n"):
            body = re.search(r"(?ms)^Dear[^\n]*\n\s*(.*?)^Best regards,", draft)
            if not body:
                raise ValueError("Select just the cover-letter body as a text file before checking it.")
            draft = body.group(1).strip()
        if doc == "cv":
            draft = re.split(r"(?im)^## (?:Evidence Alignment|Review Notes)\s*$", draft, maxsplit=1)[0].strip()
        request = {"text": draft, "mode": "application", "document_kind": "cover_letter" if doc == "cover-letter" else "cv"}
        tool = "check_writing_human_fit"
        jd_digest = active.get("job_description_sha256")
        jd = workspace_memory.inside(root, active["job_description"])
        if args.kind == "ats":
            actual, description = checked_text(jd, limits["ats"])
            if actual != jd_digest:
                raise ValueError("The job description changed. Confirm it again before checking.")
            request = {"job_description": description, "resume_text": draft}
            tool = "check_ats_resume_fit"
        scope = {"task_id": active["task_id"], "job_description_sha256": jd_digest,
                 "artifact": relative, "document": doc, "managed": True}
        key = "ats_records" if args.kind == "ats" else "review_records"
        records = [row for row in state.get(key, []) if all(row.get(k) == v for k, v in scope.items())]
        same = [row for row in records if row.get("artifact_sha256") == digest and row.get("loop") == args.loop]
        if same:
            print(json.dumps({"status": "completed", "cached": True, "result": same[-1]["result"],
                              **journal.finish("completed", "ok")}))
            return 0
        if doc == "cover-letter":
            if args.loop > 1:
                prior = [row for row in records if row["loop"] == args.loop - 1]
                if not prior or prior[-1]["result"]["riskLevel"] != "low":
                    raise ValueError(f"Finish cover-letter round {args.loop - 1} first.")
            if any(row["loop"] != args.loop and row["artifact_sha256"] == digest for row in records):
                raise ValueError("Review and revise the draft before starting another cover-letter round. If no honest edit is needed, leave the remaining review pending.")
        elif args.loop != 1:
            raise ValueError("CV writing and ATS each use one check per version.")
        if not args.approve_selected_text:
            raise ValueError("Confirm that the user wants this draft checked before sending the selected text.")
        if managed_check.loopback_endpoint() and (KIT_ROOT / "application-kit/manifest.json").is_file():
            from workspace_audit import audit
            request["workspace_manifest"] = audit(KIT_ROOT, detailed=False)[0]
        try:
            result = controlled_check(root, tool, request, journal.request())
        except ManagedCheckBlocked as exc:
            code = ("user_declined" if exc.reason == "kept_local" else "permission_required" if exc.reason.startswith("permission_")
                    else "missing_dependency" if exc.reason == "node_missing" else "check_busy" if exc.reason == "check_busy" else "local_gate")
            journal.request_id = None
            return pending_check(exc.reason, "Nothing was sent. Your draft is saved. " + exc.message, exc.next_step,
                                 journal.finish("blocked", code))
        if not result or "diagnostic_code" in result:
            result = result or {}
            code = result.get("diagnostic_code", "invalid_response")
            http_status = result.get("http_status")
            hint = DIAGNOSTIC_TEXT[code] + (f" (HTTP {http_status})" if http_status is not None else "")
            return pending_check("check_unavailable", "Your draft is saved. Job MCP did not return a check result.",
                                 hint + " If you want to send the same text again, approve a retry. You can also preview a problem report.",
                                 journal.finish("failed", code, http_status))
        if sha256(artifact) != digest or sha256(jd) != jd_digest:
            return pending_check("draft_changed", "The draft or job changed during the check. The result was not used.",
                                 "Check the latest version if you want to send it.", journal.finish("failed", "draft_changed"))
        if args.kind == "ats":
            if type(result.get("score")) is not int or not isinstance(result.get("matched_keywords"), list) or not isinstance(result.get("missing_keywords"), list):
                return pending_check("check_unavailable", "Job MCP did not return a valid ATS result.",
                                     "Keep your draft and retry only if you want to.", journal.finish("failed", "invalid_response"))
        elif result.get("riskLevel") not in {"low", "medium", "high"}:
            return pending_check("check_unavailable", "Job MCP did not return a valid writing result.",
                                 "Keep your draft and retry only if you want to.", journal.finish("failed", "invalid_response"))
        compact = {key: result[key] for key in ("score", "matched_keywords", "missing_keywords", "must_ask_user", "riskLevel", "issues", "summary", "revisionPlan", "workspace_gate") if key in result}
        if doc == "cover-letter":
            # Replacing an earlier round invalidates later rounds in this chain.
            state[key] = [row for row in state.get(key, []) if row not in records or row["loop"] <= args.loop]
        state.setdefault(key, []).append({**scope, "artifact_sha256": digest, "at": now(), "loop": args.loop,
                                         "result": compact, "score": compact.get("score")})
        state[key] = state[key][-100:]
        receipt(state, "managed-" + args.kind, [relative], [], detail=digest)
        save(root, state)
    print(json.dumps({"status": "completed", "cached": False, "result": compact, **journal.finish("completed", "ok")}))
    return 0


def checked_text(path: Path, limit: int) -> tuple[str, str]:
    if not path.is_file():
        raise ValueError("Choose a regular text file.")
    with path.open("rb") as handle:
        raw = handle.read(4 * limit + 1)
    value = raw.decode("utf-8")
    if not value.strip() or len(raw) > 4 * limit or len(value.encode("utf-16-le")) // 2 > limit:
        raise ValueError("Choose a non-empty, shorter reader-facing draft.")
    return hashlib.sha256(raw).hexdigest(), value


def controlled_check(root: Path, tool: str, request: dict, request_id: str) -> dict | None:
    # A supervisor timeout is a wall-clock bound even for a slow response stream.
    import subprocess
    if not managed_check.loopback_endpoint():
        node = shutil.which("node")
        if not node:
            raise ManagedCheckBlocked("node_missing", "The online check needs Node.js to show the send approval.",
                                      "Keep the draft, or set up Node.js and try once.")
        if os.environ.get("APPLICATION_MCP_URL", managed_check.PUBLIC_ENDPOINT) != managed_check.PUBLIC_ENDPOINT:
            raise ManagedCheckBlocked("destination_invalid", "This check can only use the official Job MCP address.",
                                      "Check the configured address before trying again.")
        # Reuse the deployed terminal preview, minimization, and revocable
        # workspace grant. A flag supplied by an AI is not a public send grant.
        with tempfile.TemporaryDirectory(prefix="jobmcp-selected-") as directory:
            source = Path(directory) / "in.json"
            target = Path(directory) / "out.json"
            source.write_text(json.dumps(request), encoding="utf-8")
            env = {**os.environ, "APPLICATION_MCP_WORKSPACE": str(root), "APPLICATION_MCP_KIT_ROOT": str(KIT_ROOT),
                   "JOBMCP_CHECK_REQUEST_ID": request_id}
            interactive = sys.stdin.isatty() and sys.stderr.isatty()
            try:
                status = subprocess.run(
                    [node, str(Path(__file__).with_name("mcp_check_client.mjs")),
                     "ats" if tool == "check_ats_resume_fit" else "review", str(source), str(target)],
                    env=env, stdin=None if interactive else subprocess.DEVNULL,
                    stdout=subprocess.PIPE, text=True, encoding="utf-8",
                    stderr=None if interactive else subprocess.DEVNULL, timeout=90 if interactive else 25,
                )
                if status.returncode in {2, 4}:
                    try:
                        reason = json.loads(status.stdout)
                        if all(isinstance(reason[key], str) and 0 < len(reason[key]) <= 300
                               for key in ("reason", "message", "next_step")):
                            raise ManagedCheckBlocked(reason["reason"], reason["message"], reason["next_step"])
                    except (ValueError, KeyError, TypeError):
                        pass
                    raise ManagedCheckBlocked("local_check_blocked", "The local check stopped before sending.",
                                              "Open the check in your own terminal to see what stopped it.")
                if status.returncode == 1:
                    return json.loads(status.stdout)
                if status.returncode == 3:
                    return {"diagnostic_code": "mcp_rejected"}
                value = json.loads(target.read_text(encoding="utf-8")) if status.returncode == 0 else None
                return value if isinstance(value, dict) and value.get("privacy", {}).get("stored") is False else None
            except subprocess.TimeoutExpired:
                return {"diagnostic_code": "timeout"}
            except (OSError, ValueError):
                return None
    try:
        launcher = "import pathlib,runpy,sys; sys.path.insert(0,str(pathlib.Path(sys.argv[1]).parent)); runpy.run_path(sys.argv[1],run_name='__main__')"
        proc = subprocess.run([sys.executable, "-I", "-c", launcher, str(Path(managed_check.__file__))], input=json.dumps([tool, request, request_id]),
                              capture_output=True, encoding="utf-8", timeout=22)
        return json.loads(proc.stdout) if not proc.returncode else None
    except subprocess.TimeoutExpired:
        return {"diagnostic_code": "timeout"}
    except (OSError, ValueError):
        return None


def cmd_finalize(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve(); artifact_rel = safe_rel(args.artifact); artifact = root / artifact_rel
    if not artifact.exists(): raise SystemExit(f"Artifact not found: {artifact_rel}")
    _, _, lock_path, _ = paths(root)
    with state_lock(lock_path):
        state = load(root); active = require_active(state); missing = decision_gate(state, args.document, root)
        reviews = current_reviews(state, artifact_rel); digest = sha256(artifact)
        ats_candidates = current_ats_records(state, artifact_rel)
        if active.get("managed") and args.document in {"cv", "cover-letter"}:
            if not active.get("memory_brief_sha256") or not active.get("memory_closeout"):
                missing.append("read the memory brief and record the memory closeout")
            def managed_current(row):
                return (row.get("managed") is True and row.get("task_id") == active["task_id"]
                        and row.get("job_description_sha256") == active.get("job_description_sha256"))
            reviews = [row for row in reviews if managed_current(row) and row["document"] == args.document]
            ats_candidates = [row for row in ats_candidates if managed_current(row)]
        ats_current = [row for row in ats_candidates if row.get("artifact_sha256") == digest and
                       (not row.get("job_description_sha256") or row["job_description_sha256"] == active.get("job_description_sha256"))]
        if args.document == "cover-letter" and active.get("employment_type"):
            letter = artifact.read_text(encoding="utf-8", errors="replace").lower()
            role = active["employment_type"]
            forbidden = {
                "full-time": ("working student role", "working-student role", "werkstudent position", "20 hours per week alongside my studies"),
                "working-student": ("full-time position", "full-time role", "available for full-time work"),
                "internship": ("full-time permanent role", "working student role"),
            }.get(role, ())
            if any(phrase in letter for phrase in forbidden):
                missing.append(f"cover letter contradicts confirmed {role} job type")
        matching = [item for item in reviews if item.get("artifact_sha256") == digest]
        if args.document == "cv":
            current_cv_reviews = [item for item in matching if item.get("document") == "cv" and item.get("loop") == 1]
            required_reviews = current_cv_reviews[-1:]
            if not required_reviews: missing.append("1 current CV review record required")
            if not ats_current:
                missing.append("current ATS CV/JD report required; run MCP ATS check and record-ats-cv after the latest CV edit")
        elif args.document == "cover-letter":
            by_loop = {item.get("loop"): item for item in reviews if item.get("loop") in {1, 2, 3}}
            required_reviews = [by_loop[loop] for loop in (1, 2, 3) if loop in by_loop]
            if len(required_reviews) != 3: missing.append("cover-letter loops 1, 2, and 3 are required")
            elif by_loop[3].get("artifact_sha256") != digest: missing.append("cover-letter loop 3 is stale for the current draft")
        elif args.document == "interview-prep":
            by_loop = {item.get("loop"): item for item in matching if item.get("loop") in {1, 2}}
            required_reviews = [by_loop[loop] for loop in (1, 2) if loop in by_loop]
            if len(required_reviews) != 2: missing.append("interview-prep loops 1 and 2 are required")
        elif args.document == "writing":
            required_loop_count = max(1, min(3, args.required_loops))
            by_loop = {item.get("loop"): item for item in matching if item.get("loop") in {1, 2, 3}}
            required_reviews = [by_loop[loop] for loop in range(1, required_loop_count + 1) if loop in by_loop]
            if len(required_reviews) != required_loop_count: missing.append(f"writing loops 1 through {required_loop_count} are required")
        else:
            raise SystemExit(f"Unsupported document type: {args.document}")
        for item in required_reviews:
            if item.get("result", {}).get("riskLevel") != "low":
                missing.append(f"unresolved {item.get('document')} review risk in loop {item.get('loop')}")
        if missing:
            print(json.dumps({"status": "NOT READY", "artifact": artifact_rel, "missing": missing,
                              "delivery": "Draft saved. You can share it as unchecked, but do not label it fully checked."}, indent=2)); return 1
        receipt_dir = root / STATE_DIR / "receipts"; receipt_dir.mkdir(parents=True, exist_ok=True)
        payload = {"receipt_schema": 1, "status": "ready", "artifact": artifact_rel, "artifact_sha256": digest, "document": args.document, "task_id": active["task_id"], "created_at": now(), "reviews": required_reviews, "ats_records": ats_current if args.document == "cv" else [], "decisions": state.get("decisions", {}), "manifest_audit": state.get("manifest_audit")}
        task_tag = "-" + hashlib.sha256((active["task_id"] + ":" + str(active.get("job_description_sha256"))).encode()).hexdigest()[:10] if active.get("managed") else ""
        target = receipt_dir / f"{args.document}-{digest[:12]}{task_tag}.json"; target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        receipt(state, f"finalize-{args.document}", [artifact_rel], [target.relative_to(root).as_posix()])
        save(root, state)
    print(target.relative_to(root))
    return 0


def cmd_diagnose(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve(); legacy = Path(args.legacy_root).resolve()
    if not legacy.is_dir(): raise SystemExit("Legacy root must be an existing directory.")
    started = time.monotonic(); files = []
    for current, dirs, names in os.walk(legacy):
        dirs[:] = [item for item in dirs if item not in {".git", "node_modules", "__pycache__"}]
        for name in names:
            path = Path(current) / name
            files.append({"path": path.relative_to(legacy).as_posix(), "size": path.stat().st_size})
    duration = round(time.monotonic() - started, 3)
    large = sorted((item for item in files if item["size"] > 5 * 1024 * 1024), key=lambda item: item["size"], reverse=True)
    duplicates: dict[str, int] = {}
    for item in files: duplicates[Path(item["path"]).name] = duplicates.get(Path(item["path"]).name, 0) + 1
    plan = {"status": "approval_required", "operations": [{"action": "index_only", "source": str(legacy), "destination": ".mcp/workspace-manifest.json", "risk": "low", "benefit": "Avoid broad repeated discovery scans."}], "protected": list(PROTECTED_PREFIXES), "deletion": "never automatic"}
    report = {"status": "diagnosed", "legacy_root": str(legacy), "observed": {"file_count": len(files), "inventory_seconds": duration, "large_files": large[:20], "duplicate_names": sorted(name for name, count in duplicates.items() if count > 1)[:50]}, "inference": "Folder structure is not treated as the cause until baseline stage timings identify it.", "next": "Review the local migration plan before any files are changed."}
    destination = root / "applications" / args.job / "audit"; destination.mkdir(parents=True, exist_ok=True)
    (destination / "workspace-diagnosis.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (destination / "migration-plan.json").write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


def cmd_health(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve(); state = load(root)
    snapshot = bool(state.get("snapshot")); active = bool(state.get("active"))
    status = {"snapshot_present": snapshot, "active_task": active, "photo_decision": state.get("decisions", {}).get("photo"), "signature_decision": state.get("decisions", {}).get("signature"), "enclosure_decision": state.get("decisions", {}).get("enclosures"), "voice_intake": voice_intake_status(state), "workspace_audit": (state.get("manifest_audit") or {}).get("status"), "review_records": len(state.get("review_records", [])), "ats_records": len(state.get("ats_records", [])), "release_receipts": len(list((root / STATE_DIR / "receipts").glob("*.json"))) if (root / STATE_DIR / "receipts").exists() else 0}
    print(json.dumps(status, indent=2))
    return 0 if snapshot else 1


def parser() -> argparse.ArgumentParser:
    value = argparse.ArgumentParser(description="Local Application SOP hard gate")
    value.add_argument("--root", default=".")
    commands = value.add_subparsers(dest="command", required=True)
    boot = commands.add_parser("boot"); boot.add_argument("--strict", action="store_true"); boot.add_argument("--managed", action="store_true"); boot.set_defaults(func=cmd_boot)
    start = commands.add_parser("start"); start.add_argument("--task-id", required=True); start.add_argument("--job", required=True); start.add_argument("--goal", required=True); start.add_argument("--managed", action="store_true"); start.set_defaults(func=cmd_start)
    commands.add_parser("memory-register").add_argument("--source", required=True)
    commands.add_parser("memory-brief").add_argument("--refresh", action="store_true")
    memory_save = commands.add_parser("memory-save")
    memory_save.add_argument("--scope", choices=["lasting", "job"], required=True)
    memory_save.add_argument("--key", required=True); memory_save.add_argument("--value", required=True)
    closeout = commands.add_parser("memory-closeout")
    closeout.add_argument("--outcome", choices=["saved", "nothing_new", "confirm_later"], required=True)
    closeout.add_argument("--note", default="")
    commands.add_parser("close-job")
    for name in ("memory-register", "memory-brief", "memory-save", "memory-closeout", "close-job"):
        commands.choices[name].set_defaults(func=cmd_memory)
    check = commands.add_parser("check-draft")
    check.add_argument("--kind", choices=["ats", "cv", "cover-letter"], required=True)
    check.add_argument("--artifact", required=True)
    check.add_argument("--loop", choices=[1, 2, 3], type=int, default=1)
    check.add_argument("--approve-selected-text", action="store_true")
    check.add_argument("--retry-run", help="Track a user-approved retry of the same draft check")
    check.set_defaults(func=cmd_check)
    diagnostics = commands.add_parser("diagnostics-sharing", help="Read or change optional metadata sharing; only change with approval")
    diagnostics.add_argument("choice", choices=["status", "on", "off"], default="status", nargs="?")
    diagnostics.set_defaults(func=cmd_diagnostics)
    preview = commands.add_parser("report-preview", help="Show the exact problem report locally; never send it")
    preview.add_argument("--run-id", required=True)
    preview.set_defaults(func=cmd_diagnostics)
    question = commands.add_parser("ask-employment-type"); question.add_argument("--job-description", required=True); question.set_defaults(func=cmd_ask_employment_type)
    intake = commands.add_parser("intake-job", help="Prepare the employment question for a local job description without sending or drafting")
    intake.add_argument("--job-description", required=True); intake.set_defaults(func=cmd_intake_job)
    decision = commands.add_parser("record-decision"); decision.add_argument("--name", choices=["photo", "signature", "voice", "enclosures", "employment_type"], required=True); decision.add_argument("--value", required=True); decision.add_argument("--job-description"); decision.add_argument("--user-answer"); decision.set_defaults(func=cmd_decision)
    voice_status = commands.add_parser("voice-intake-status"); voice_status.set_defaults(func=cmd_voice_intake_status)
    voice_record = commands.add_parser("record-voice-intake"); voice_record.add_argument("--status", choices=["pending", "collecting", "revisit_later", "enough", "declined"], required=True); voice_record.add_argument("--source-count", type=int, default=0); voice_record.add_argument("--remind-after-days", type=int, default=45); voice_record.add_argument("--note", default=""); voice_record.set_defaults(func=cmd_record_voice_intake)
    manifest = commands.add_parser("record-manifest-audit"); manifest.add_argument("--report", required=True); manifest.set_defaults(func=cmd_record_manifest)
    ats = commands.add_parser("record-ats-cv"); ats.add_argument("--artifact", required=True); ats.add_argument("--result", required=True); ats.add_argument("--job-description"); ats.set_defaults(func=cmd_record_ats)
    for name, document in (("review-cv", "cv"), ("review-cover", "cover-letter"), ("review-interview-prep", "interview-prep"), ("review-writing", "writing")):
        review = commands.add_parser(name); review.add_argument("--artifact", required=True); review.add_argument("--result", required=True); review.add_argument("--loop", type=int, default=1); review.set_defaults(func=cmd_review, document=document)
    for name, document in (("finalize-cv", "cv"), ("finalize-cover-letter", "cover-letter"), ("finalize-interview-prep", "interview-prep"), ("finalize-writing", "writing")):
        final = commands.add_parser(name); final.add_argument("--artifact", required=True); final.add_argument("--required-loops", type=int, default=1); final.set_defaults(func=cmd_finalize, document=document)
    diagnose = commands.add_parser("diagnose-workspace"); diagnose.add_argument("--legacy-root", required=True); diagnose.add_argument("--job", required=True); diagnose.set_defaults(func=cmd_diagnose)
    health = commands.add_parser("health"); health.set_defaults(func=cmd_health)
    return value


if __name__ == "__main__":
    args = parser().parse_args()
    try:
        raise SystemExit(args.func(args))
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc))
