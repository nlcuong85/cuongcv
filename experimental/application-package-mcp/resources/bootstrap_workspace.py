#!/usr/bin/env python3
"""Install the public Job MCP workspace kit into one user-approved local folder.

This script never sends local candidate files to the server. It downloads a
versioned public archive, validates its digest and members, and preserves
student-owned content. The MCP manifest audit remains a separate final step.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath
from urllib.parse import urlparse
from urllib.request import Request, urlopen

# JOBMCP_EMBED_DIAGNOSTICS
# The served installer embeds the same code for use before a kit exists.
if "RunJournal" not in globals():
    sys.path.insert(0, str(Path(__file__).parent / "application-kit" / "scripts"))
    from run_diagnostics import RunJournal, diagnostic_network_error, diagnostic_preview

MAX_ARCHIVE_BYTES = 16 * 1024 * 1024
MAX_EXPANDED_BYTES = 32 * 1024 * 1024
CLIENT_SKILL = "application-kit/skills/student-application-client/SKILL.md"
AGENT_FILES = {"AGENTS.md", "CLAUDE.md", "COPILOT.md", "GEMINI.md", ".github/copilot-instructions.md"}
MANAGED_WORKSPACE_FILES = {
    ".github/instructions/student-writing.instructions.md",
    ".github/prompts/check-writing.prompt.md",
    "profile/agent-style-guide.md",
}
MANAGED_MARKERS = {
    name: ("<!-- JOB-MCP-MANDATORY-POLICY:START -->", "<!-- JOB-MCP-MANDATORY-POLICY:END -->")
    for name in AGENT_FILES
}
STYLE_GUIDE_MARKERS = ("<!-- JOB-MCP-STYLE-GUIDE:START -->", "<!-- JOB-MCP-STYLE-GUIDE:END -->")
PROTECTED_PREFIXES = ("profile/", "memory/", "voice/", "candidate/", "jobs/", "applications/", "outputs/")
ALLOWED_SUFFIXES = {".md", ".json", ".py", ".mjs", ".html", ".tex", ".ttf", ".otf", ".png", ".svg", ".pdf"}
SETUP_ENTRIES = {".DS_Store", ".git", ".gitignore", ".codex", ".claude", ".gemini", ".vscode",
                 "bootstrap-workspace.py", "bootstrap_workspace.py"}


def die(message: str) -> None:
    raise SystemExit(message)


def fetch(url: str, request_id: str) -> bytes:
    parsed = urlparse(url)
    if parsed.scheme != "https" and not (parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost"}):
        die("Bootstrap download requires HTTPS or loopback HTTP for local tests")
    request = Request(url, headers={"User-Agent": "JobMCP-WorkspaceBootstrap", "Accept": "application/gzip",
                                    "X-JobMCP-Request-ID": request_id})
    deadline = time.monotonic() + 25
    with urlopen(request, timeout=8) as response:
        length = response.headers.get("Content-Length")
        if length and int(length) > MAX_ARCHIVE_BYTES:
            die("Public kit archive exceeds size limit")
        data = bytearray()
        while True:
            if time.monotonic() >= deadline:
                raise TimeoutError("Kit download exceeded its time limit.")
            block = response.read1(128 * 1024)
            if not block:
                return bytes(data)
            data.extend(block)
            if len(data) > MAX_ARCHIVE_BYTES:
                die("Public kit archive exceeds size limit")


def safe_target(root: Path, relative: str) -> Path:
    posix = PurePosixPath(relative)
    if (posix.is_absolute() or PureWindowsPath(relative).drive or not relative or "\\" in relative
            or any(part in {"", ".", ".."} or ":" in part or part.endswith((".", " "))
                   for part in relative.split("/"))):
        die(f"Unsafe archive path: {relative!r}")
    target = root.joinpath(*posix.parts)
    if any(parent.is_symlink() for parent in (target, *target.parents) if parent == root or root in parent.parents):
        die(f"Symlink in workspace path: {relative!r}")
    if not target.resolve().is_relative_to(root):
        die(f"Archive path escapes workspace: {relative!r}")
    return target


@contextmanager
def install_lock(workspace: Path):
    target = safe_target(workspace, ".jobmcp/install.lock")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and not target.is_file():
        die("Job MCP cannot open its setup lock. Keep your files and ask the agent to inspect the setup folder.")
    with target.open("a+b") as handle:
        deadline = time.monotonic() + 10
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() >= deadline:
                    die("Another setup is still running. Wait for it to finish, then try once.")
                time.sleep(0.1)
        yield  # The OS releases the lock on close or process exit.


def write_atomic(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(data)
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def merged_marked_text(existing: bytes, incoming: bytes, markers: tuple[str, str], *, replace_legacy: bool = False) -> bytes:
    current = existing.decode("utf-8")
    template = incoming.decode("utf-8")
    start = template.find(markers[0])
    end = template.find(markers[1], start)
    if start < 0 or end < 0:
        die(f"Canonical managed markers are missing from the kit: {markers[0]}")
    block = template[start:end + len(markers[1])]
    old_start = current.find(markers[0])
    old_end = current.find(markers[1], old_start)
    if old_start >= 0 and old_end >= 0:
        current = current[:old_start] + block + current[old_end + len(markers[1]):]
    elif replace_legacy:
        current = template
    else:
        current = current.rstrip() + "\n\n" + block + "\n"
    return current.encode("utf-8")


def installed_paths(workspace: Path, root: Path) -> dict:
    runner = safe_target(root, "application-kit/scripts/application_sop.py")
    if not runner.is_file():
        die("The recorded kit runner is missing. Keep your files and reinstall the kit beside them.")
    skill = safe_target(root, CLIENT_SKILL)
    return {
        "workspace": str(workspace), "kit_root": str(root),
        "manifest": safe_target(root, ".mcp/workspace-manifest.json").relative_to(workspace).as_posix(),
        "runner": [sys.executable, str(runner), "--root", str(workspace)],
        "client_skill": str(skill) if skill.is_file() else None,
    }


def valid_digest(value: str) -> bool:
    return len(value) == 64 and all(ch in "0123456789abcdef" for ch in value)


def locate(workspace: Path) -> int:
    """Resolve the installed kit on a later turn without downloading or writing."""
    marker = safe_target(workspace, ".jobmcp/install.json")
    if not marker.is_file():
        die("No Job MCP setup was found in this folder. Ask before setting it up.")
    try:
        recorded = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        die("The saved setup information could not be read. Leave existing files untouched.")
    if (not isinstance(recorded, dict) or recorded.get("layout") not in {"root", "side-by-side"}
            or not isinstance(recorded.get("sha256"), str) or not valid_digest(recorded["sha256"])):
        die("The saved setup information is invalid. Leave existing files untouched.")
    root = workspace if recorded["layout"] == "root" else safe_target(workspace, f".jobmcp/managed/{recorded['sha256']}")
    print(json.dumps({"status": "located", "archive_sha256": recorded["sha256"],
                      **installed_paths(workspace, root)}, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, help="Existing dedicated folder approved by the user")
    parser.add_argument("--base-url", default="https://jobmcp.pmlecuong.com/")
    parser.add_argument("--expected-sha256")
    parser.add_argument("--locate", action="store_true", help="Find the installed runner; read-only, no network")
    parser.add_argument("--report-preview", metavar="RUN_ID", help="Preview a setup report locally; never send it")
    parser.add_argument("--retry-run", metavar="RUN_ID", help="Track a user-requested retry of a local setup run")
    parser.add_argument("--share-diagnostics", action="store_true", help="Only after separate user approval: share metadata for this setup attempt")
    parser.add_argument("--approve-workspace", action="store_true", help="Confirm the user approved writes to this exact folder")
    parser.add_argument("--verify-ready", action="store_true", help="Also boot the installed runner locally; do not start a job or send anything")
    parser.add_argument("--side-by-side", action="store_true", help="Keep existing workspace files byte-for-byte; install under .jobmcp/managed")
    parser.add_argument("--legacy-in-place", action="store_true", help="Explicit compatibility mode for a known stock managed workspace")
    args = parser.parse_args()
    requested_root = Path(args.root)
    if args.locate or args.report_preview:
        requested_root = requested_root.absolute()
    if not requested_root.is_absolute() or requested_root.is_symlink():
        die("Workspace must be a real absolute directory")
    root = requested_root.resolve()
    if not root.is_dir() or root in {Path.home().resolve(), (Path.home() / "Documents").resolve(), Path(root.anchor)}:
        die("Choose an existing dedicated workspace folder, not a home/Documents root")
    if args.locate or args.report_preview:
        if (args.approve_workspace or args.side_by_side or args.legacy_in_place or args.expected_sha256
                or args.verify_ready or args.retry_run or args.share_diagnostics or (args.locate and args.report_preview)):
            die("Read-only commands cannot be combined with install flags.")
        if args.locate:
            return locate(root)
        try:
            print(json.dumps(diagnostic_preview(root, args.report_preview), indent=2))
            return 0
        except (ValueError, OSError) as exc:
            die(str(exc))
    if not args.approve_workspace:
        die("Ask the user to approve the exact workspace folder before installing; then use --approve-workspace")
    # Allow OS aliases above the selected folder (e.g. /var on macOS), but
    # do not install through a shortcut named as part of the selected workspace.
    if not os.access(root, os.W_OK):
        die("This folder is not writable. Choose a writable job application folder and try again.")
    if args.side_by_side and args.legacy_in_place:
        die("Choose only one install mode.")
    expected = (args.expected_sha256 or "").lower()
    if not valid_digest(expected):
        die("Expected archive SHA-256 must be 64 hexadecimal characters")
    try:
        journal = RunJournal(root, "setup", args.retry_run, args.base_url, args.share_diagnostics)
    except ValueError as exc:
        die(str(exc))

    def failed(code, message, http_status=None):
        print(json.dumps({"status": "pending", **journal.finish("failed", code, http_status),
                          "reply_to_user": message}))
        die(message)

    try:
        archive = fetch(args.base_url.rstrip("/") + "/complete-workspace-kit.tar.gz", journal.request())
    except OSError as exc:
        code, http_status = diagnostic_network_error(exc)
        reason = "The kit download took too long." if code == "timeout" else "Could not download the kit."
        if http_status is not None:
            reason += f" The server returned HTTP {http_status}."
        failed(code, reason + " No application files were changed. Check the connection, then retry once.", http_status)
    except (ValueError, SystemExit) as exc:
        failed("setup_failed", str(exc))
    journal.stage = "verify"
    if hashlib.sha256(archive).hexdigest() != expected:
        failed("checksum_mismatch", "The downloaded kit could not be verified. No application files were changed. Get the current setup instructions and try once.")

    try:
        journal.stage = "install"
        with install_lock(root):
            return install(args, root, expected, archive, journal)
    except SystemExit as exc:
        failed("setup_failed", str(exc))
    except (OSError, UnicodeError, tarfile.TarError, subprocess.TimeoutExpired):
        failed("setup_failed", "Job MCP could not finish setting up this folder. Check that the folder is writable and files are available locally, then try once.")


def install(args: argparse.Namespace, workspace: Path, expected: str, archive: bytes, journal: RunJournal) -> int:
    marker = safe_target(workspace, ".jobmcp/install.json")
    pending = safe_target(workspace, ".jobmcp/install-pending.json")
    if marker.exists() and not marker.is_file():
        die("Job MCP install information is not a regular file. Your existing files have not been replaced.")
    try:
        previous = json.loads(marker.read_text(encoding="utf-8")) if marker.is_file() else {}
    except (ValueError, UnicodeError):
        die("Job MCP could not read its saved setup information. Ask the agent to inspect it before trying again.")
    if not isinstance(previous, dict):
        die("Job MCP saved setup information is invalid.")
    root = workspace
    fresh = all(entry.name in SETUP_ENTRIES | {".jobmcp"} for entry in workspace.iterdir())
    retrying_fresh = pending.is_file() and pending.read_text(encoding="utf-8").strip() == expected
    same_root_kit = previous.get("layout") == "root" and previous.get("sha256") == expected
    has_sidecar = safe_target(workspace, f".jobmcp/managed/{expected}").is_dir()
    if args.side_by_side or (not args.legacy_in_place and (has_sidecar or not (fresh or same_root_kit or retrying_fresh))):
        root = safe_target(workspace, f".jobmcp/managed/{expected}")
    layout = "root" if root == workspace else "side-by-side"
    reuse = not args.legacy_in_place and previous.get("sha256") == expected and previous.get("layout") == layout
    new_sidecar = root != workspace and not root.exists()
    if root.exists() and not root.is_dir():
        die("The managed kit location is occupied by a file. The previous workspace is unchanged.")
    installed, updated, preserved = [], [], []
    backup_rel = ".mcp/managed-backups/" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup_root = safe_target(root, backup_rel)
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as bundle:
        staged = []
        seen = set()
        expanded = 0
        for index, member in enumerate(bundle):
            expanded += member.size
            if index >= 1000 or expanded > MAX_EXPANDED_BYTES:
                die("The public archive has too many files or is too large.")
            parts = PurePosixPath(member.name).parts
            if not parts or parts[0] not in {"workspace-template", "application-kit"}:
                die(f"Unexpected archive member: {member.name!r}")
            if not member.isdir() and not member.isfile():
                die(f"Unsafe archive member type: {member.name!r}")
            if member.isdir():
                continue
            if parts[0] == "workspace-template":
                relative = member.name.split("/", 1)[-1]
            else:
                relative = member.name
            if Path(relative).suffix.lower() not in ALLOWED_SUFFIXES and Path(relative).name != ".gitkeep":
                continue
            folded = relative.casefold()
            if folded in seen:
                die(f"Duplicate archive member: {relative}")
            seen.add(folded)
            target = safe_target(root, relative)
            source = bundle.extractfile(member)
            if source is None or member.size > 4 * 1024 * 1024:
                die(f"Invalid or oversized kit member: {relative}")
            incoming = source.read(4 * 1024 * 1024 + 1)
            if len(incoming) != member.size:
                die(f"Truncated kit member: {relative}")
            staged.append((relative, target, incoming))
        # Validate all destinations before writing any kit file, including
        # directories that block a later file or a file that blocks a parent.
        writes = []
        for relative, target, incoming in staged:
            if any(parent.exists() and not parent.is_dir() for parent in target.parents
                   if parent == root or root in parent.parents):
                die(f"A workspace file is in the way of a kit folder: {relative}")
            if target.exists():
                if not target.is_file():
                    die(f"Kit target is not a regular file: {relative}")
                if reuse:
                    preserved.append(relative)
                    continue
                if relative in AGENT_FILES:
                    incoming = merged_marked_text(target.read_bytes(), incoming, MANAGED_MARKERS[relative])
                elif relative == "profile/agent-style-guide.md":
                    incoming = merged_marked_text(target.read_bytes(), incoming, STYLE_GUIDE_MARKERS, replace_legacy=True)
                elif relative in MANAGED_WORKSPACE_FILES:
                    pass
                elif relative.startswith(PROTECTED_PREFIXES) or not (
                    relative.startswith("application-kit/") or relative.startswith("scripts/") or relative == ".mcp/update-policy.json"
                ):
                    preserved.append(relative)
                    continue
                if target.read_bytes() == incoming:
                    continue
                backup = safe_target(backup_root, relative)
                updated.append(relative)
            else:
                installed.append(relative)
            writes.append((relative, target, incoming))
    if new_sidecar:
        root.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".staging-", dir=root.parent) as temp:
            staging = Path(temp)
            for relative, _, incoming in writes:
                write_atomic(staging / relative, incoming)
            audit_kit(staging)
            os.replace(staging, root)
    else:
        if root == workspace and writes and (fresh or retrying_fresh):
            write_atomic(pending, (expected + "\n").encode())
        for relative, target, incoming in writes:
            if relative in updated:
                backup = safe_target(backup_root, relative)
                backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, backup)
            write_atomic(target, incoming)
        audit_kit(root)
    # Publish discovery metadata only after the kit and manifest are usable.
    # Keep sha256/layout stable for older clients; the extra fields are the
    # machine-local paths an agent needs on the next turn or conversation.
    discovered = installed_paths(workspace, root)
    write_atomic(marker, (json.dumps({"sha256": expected, "layout": layout, **discovered}, indent=2) + "\n").encode())
    if root == workspace and pending.is_file() and pending.read_text(encoding="utf-8").strip() == expected:
        pending.unlink()
    result = {"status": "installed_needs_mcp_audit", **discovered,
              "installed": len(installed), "updated": len(updated), "preserved": len(preserved),
              "workspace_agreement": "not_required",
              "next": "Use the printed runner with boot --strict --managed. Start only for a real job."}
    if args.verify_ready:
        try:
            boot = subprocess.run([*discovered["runner"], "boot", "--strict", "--managed"],
                                  cwd=workspace, capture_output=True, text=True, timeout=30)
            verified = boot.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            verified = False
        if not verified:
            result.update(status="installed_boot_pending",
                          reply_to_user="The kit is installed, but its local setup check did not finish. Check that the folder is writable and try setup once more.")
            result.update(journal.finish("failed", "boot_pending"))
            print(json.dumps(result, indent=2))
            return 3
        result.update(status="ready_for_local_work", next="Stop here for a setup-only request.",
                      reply_to_user="Job MCP is ready in this folder. You can bring a job ad when you want to apply.")
    print(json.dumps({**result, **journal.finish("completed", "ok")}, indent=2))
    return 0


def audit_kit(root: Path) -> None:
    audit = subprocess.run([sys.executable, str(root / "application-kit/scripts/workspace_audit.py"), "--root", str(root)], capture_output=True, text=True, timeout=30)
    if audit.returncode:
        die("Job MCP could not verify the installed kit. Setup is not marked ready. Check that the folder is writable, then try once.")


if __name__ == "__main__":
    raise SystemExit(main())
