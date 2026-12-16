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
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse
from urllib.request import Request, urlopen

MAX_ARCHIVE_BYTES = 16 * 1024 * 1024
MAX_EXPANDED_BYTES = 32 * 1024 * 1024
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


def die(message: str) -> None:
    raise SystemExit(message)


def fetch(url: str) -> bytes:
    parsed = urlparse(url)
    if parsed.scheme != "https" and not (parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost"}):
        die("Bootstrap download requires HTTPS or loopback HTTP for local tests")
    request = Request(url, headers={"User-Agent": "JobMCP-WorkspaceBootstrap", "Accept": "application/gzip"})
    deadline = time.monotonic() + 25
    with urlopen(request, timeout=8) as response:
        length = response.headers.get("Content-Length")
        if length and int(length) > MAX_ARCHIVE_BYTES:
            die("Public kit archive exceeds size limit")
        data = bytearray()
        while True:
            if time.monotonic() >= deadline:
                die("The kit download took too long. No workspace files were changed. Check the connection, then retry once.")
            block = response.read1(128 * 1024)
            if not block:
                return bytes(data)
            data.extend(block)
            if len(data) > MAX_ARCHIVE_BYTES:
                die("Public kit archive exceeds size limit")


def safe_target(root: Path, relative: str) -> Path:
    posix = PurePosixPath(relative)
    if posix.is_absolute() or not relative or any(part in {"", ".", ".."} for part in posix.parts):
        die(f"Unsafe archive path: {relative!r}")
    target = root.joinpath(*posix.parts)
    if any(parent.is_symlink() for parent in (target, *target.parents) if parent == root or root in parent.parents):
        die(f"Symlink in workspace path: {relative!r}")
    if not target.resolve().is_relative_to(root):
        die(f"Archive path escapes workspace: {relative!r}")
    return target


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


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, help="Existing dedicated folder approved by the user")
    parser.add_argument("--base-url", default="https://jobmcp.pmlecuong.com/")
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--approve-workspace", action="store_true", help="Confirm the user approved writes to this exact folder")
    parser.add_argument("--side-by-side", action="store_true", help="Keep existing workspace files byte-for-byte; install under .jobmcp/managed")
    parser.add_argument("--legacy-in-place", action="store_true", help="Explicit compatibility mode for a known stock managed workspace")
    args = parser.parse_args()
    if not args.approve_workspace:
        die("Ask the user to approve the exact workspace folder before installing; then use --approve-workspace")
    requested_root = Path(args.root)
    if not requested_root.is_absolute() or requested_root.is_symlink():
        die("Workspace must be a real absolute directory")
    root = requested_root.resolve()
    if not root.is_dir() or root in {Path.home().resolve(), (Path.home() / "Documents").resolve(), Path("/")}:
        die("Choose an existing dedicated workspace folder, not a home/Documents root")
    expected = args.expected_sha256.lower()
    if len(expected) != 64 or any(ch not in "0123456789abcdef" for ch in expected):
        die("Expected archive SHA-256 must be 64 hexadecimal characters")
    try:
        archive = fetch(args.base_url.rstrip("/") + "/complete-workspace-kit.tar.gz")
    except (OSError, ValueError):
        die("Could not download the kit. No workspace files were changed. Check the connection, then retry once.")
    if hashlib.sha256(archive).hexdigest() != expected:
        die("Public kit archive SHA-256 does not match the MCP bootstrap plan")

    workspace = root
    if args.side_by_side or (not args.legacy_in_place and any(
        entry.name not in {".DS_Store", "bootstrap-workspace.py", "bootstrap_workspace.py"}
        for entry in workspace.iterdir()
    )):
        root = safe_target(workspace, f".jobmcp/managed/{expected}")
        root.mkdir(parents=True, exist_ok=True)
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
                relative = PurePosixPath(*parts[1:]).as_posix()
            else:
                relative = PurePosixPath(*parts).as_posix()
            if Path(relative).suffix.lower() not in ALLOWED_SUFFIXES and Path(relative).name != ".gitkeep":
                continue
            if relative in seen:
                die(f"Duplicate archive member: {relative}")
            seen.add(relative)
            target = safe_target(root, relative)
            source = bundle.extractfile(member)
            if source is None or member.size > 4 * 1024 * 1024:
                die(f"Invalid or oversized kit member: {relative}")
            incoming = source.read(4 * 1024 * 1024 + 1)
            if len(incoming) != member.size:
                die(f"Truncated kit member: {relative}")
            staged.append((relative, target, incoming))
        # Validate the entire archive before writing any file to the workspace.
        for relative, target, incoming in staged:
            if target.exists():
                if not target.is_file():
                    die(f"Kit target is not a regular file: {relative}")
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
                backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, backup)
                updated.append(relative)
            else:
                installed.append(relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as handle:
                handle.write(incoming)
                temporary = Path(handle.name)
            os.replace(temporary, target)
    audit = subprocess.run([sys.executable, str(root / "application-kit/scripts/workspace_audit.py"), "--root", str(root)], capture_output=True, text=True, timeout=30)
    if audit.returncode:
        die("Local workspace inventory failed: " + audit.stderr[-1000:])
    print(json.dumps({"status": "installed_needs_mcp_audit", "workspace": str(workspace), "kit_root": str(root),
                      "installed": len(installed), "updated": len(updated), "preserved": len(preserved),
                      "manifest": (root / ".mcp/workspace-manifest.json").relative_to(workspace).as_posix(),
                      "runner": [sys.executable, str(root / "application-kit/scripts/application_sop.py"), "--root", str(workspace)],
                      "workspace_agreement": "not_required",
                      "next": "Use the printed runner. Audit the kit manifest for update advice. No workspace agreement is required; approve only the selected text sent for a check."}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
