#!/usr/bin/env python3
"""Read-only, task-scoped local prerequisite check. Never installs or uploads."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import shutil
import sys
from pathlib import Path

OPERATIONS = {
    "bootstrap": (),
    "native-mcp": (),
    "managed-check": (),
    "mcp-wrapper": ("node",),
    "pdf-text": ("pdftotext",),
    "pdf-reference": ("pdftoppm",),
    "docx-ats": ("python-docx",),
    "latex-pdf": ("xelatex", "pdfinfo", "pdffonts", "pdftotext"),
}
FALLBACKS = {
    "bootstrap": "Use your AI client's native MCP connection for text checks while you install Python 3.11+ from python.org or your normal system manager.",
    "managed-check": "Use the native Job MCP tool for a selected-text check, but keep the managed receipt pending.",
    "mcp-wrapper": "Use the Python managed runner or your AI client's native MCP tool; Node is not required for either.",
    "pdf-text": "Ask for a text or Markdown export of the CV. Do not treat unreadable PDF pages as an empty CV.",
    "pdf-reference": "Send the user the draft and ask them to open the PDF manually. Leave visual verification pending.",
    "docx-ats": "Ask for a plain text or Markdown export. Do not install Python packages globally.",
    "latex-pdf": "Keep the HTML, Markdown and TeX drafts. Leave PDF verification pending until TeX Live/MacTeX and Poppler are available.",
}


def check(operation: str) -> dict:
    missing = []
    if operation != "native-mcp" and sys.version_info < (3, 11):
        missing.append("Python 3.11+")
    for tool in OPERATIONS[operation]:
        available = importlib.util.find_spec("docx") is not None if tool == "python-docx" else shutil.which(tool) is not None
        if not available:
            missing.append(tool)
    return {
        "operation": operation,
        "status": "blocked" if missing else "available",
        "missing": missing,
        "os": platform.system(),
        "next_action": FALLBACKS.get(operation, "Use your client's existing connection method.") if missing else "Continue this operation under the existing SOP checks.",
        "install_policy": {"automatic_attempts": 0, "reprobe_after_user_confirms": 1,
                           "message": "Stop on a missing dependency. Do not loop, switch package managers, or start a background installer. Even with full permission, give one next step or use the fallback."},
        "help_url": "https://jobmcp.pmlecuong.com/start#dependencies",
        "boundary": "No installs, file changes or uploads. Available means prerequisites found, not extraction, visual validation or release passed. Native MCP transport is owned by your AI client and may work without local Python or Node.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--operation", choices=OPERATIONS, required=True)
    parser.add_argument("--root", help="Already selected workspace. Check only managed destinations; never create files.")
    args = parser.parse_args()
    result = check(args.operation)
    if args.root:
        root = Path(args.root).resolve()
        problems = []
        if not root.is_dir() or not os.access(root, os.W_OK):
            problems.append("Selected workspace is missing or read-only; open a writable dedicated folder.")
        for name in ("candidate", "profile", "memory", "scripts", "application-kit", ".application-sop", ".mcp", "jobs", "outputs", "applications", "voice"):
            if not (root / name).resolve().is_relative_to(root):
                problems.append("A managed destination points outside the selected workspace; choose an in-scope folder.")
        if problems:
            result["workspace_errors"] = problems
            result["status"] = "blocked"
    print(json.dumps(result, indent=2))
    return 1 if result["status"] == "blocked" else 0


if __name__ == "__main__":
    raise SystemExit(main())
