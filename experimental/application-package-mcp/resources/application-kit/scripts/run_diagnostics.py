"""Local run receipts and optional, metadata-only diagnostics; also embedded in the installer."""

import json
import os
import re
import tempfile
import uuid
from pathlib import Path
from urllib.parse import urlsplit
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

DIAGNOSTIC_KIT_VERSION = "2026.12.17-workspace.5"
DIAGNOSTIC_PUBLIC = "https://jobmcp.pmlecuong.com"
DIAGNOSTIC_STAGES = {"download", "verify", "install", "ats", "cv", "cover-letter"}
DIAGNOSTIC_TEXT = {
    "timeout": "The connection took too long to finish.",
    "network": "Could not reach Job MCP.",
    "http_rejected": "Job MCP turned down the request.",
    "mcp_rejected": "Job MCP did not accept the check.",
    "invalid_response": "Job MCP did not return a result I could verify.",
    "checksum_mismatch": "The downloaded kit did not match its published checksum.",
    "setup_failed": "The kit could not be installed in this folder.",
    "boot_pending": "The kit was installed, but its local setup check did not finish.",
    "local_gate": "A required local step is still missing.",
    "permission_required": "The user still needs to allow this check.",
    "user_declined": "The user chose to keep the draft on this computer.",
    "missing_dependency": "The computer is missing something this check needs.",
    "check_busy": "Another check is still open, or left its lock behind.",
    "draft_changed": "The draft or job ad changed during this check.",
}


def diagnostic_uuid(value):
    try:
        parsed = uuid.UUID(value)
        if parsed.version == 4 and str(parsed) == value:
            return value
    except (ValueError, TypeError, AttributeError):
        pass
    raise ValueError("Use the run ID printed by Job MCP.")


def diagnostic_path(root, *parts):
    target = root
    for part in (".jobmcp", "diagnostics", *parts):
        target = target / part
        if target.is_symlink():
            raise ValueError("Job MCP won't follow a link to save diagnostics.")
    return target


def diagnostic_read(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError("That local run could not be found.")
    with path.open(encoding="utf-8") as handle:
        return json.loads(handle.read(8192))


def diagnostic_write(path, data):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            json.dump(data, handle)
            handle.flush()
            handle.close()
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def diagnostic_sharing(root, enabled=None):
    target = diagnostic_path(root, "sharing.json")
    if enabled is not None:
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        diagnostic_write(target, {"enabled": enabled})
    try:
        return diagnostic_read(target).get("enabled") is True
    except (ValueError, OSError, AttributeError):
        return False


class DiagnosticNoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def diagnostic_upload(endpoint, event):
    try:
        # Validate before sending too: a local receipt can be edited.
        fields = {"schema_version", "event_id", "run_id", "attempt", "stage", "outcome", "code", "kit_version"}
        if (not fields <= event.keys() or event.keys() - fields - {"request_id", "http_status"}
                or event["schema_version"] != 1 or type(event["attempt"]) is not int or not 1 <= event["attempt"] <= 10
                or event["stage"] not in DIAGNOSTIC_STAGES or event["outcome"] not in {"failed", "blocked", "completed"}
                or event["code"] not in DIAGNOSTIC_TEXT.keys() | {"ok"}
                or not re.fullmatch(r"\d{4}\.\d{2}\.\d{2}-workspace\.\d{1,3}", event["kit_version"], re.ASCII)
                or (event["outcome"] == "completed") != (event["code"] == "ok")
                or ("http_status" in event) != (event["code"] == "http_rejected")
                or ("http_status" in event and (type(event["http_status"]) is not int or not 400 <= event["http_status"] <= 599))):
            return False
        for key in ("run_id", "event_id", "request_id"):
            if key in event:
                diagnostic_uuid(event[key])
        base = urlsplit(endpoint)
        if (base.username or base.password or base.query or base.fragment or base.path not in ("", "/", "/mcp")
                or not (f"{base.scheme}://{base.netloc}" == DIAGNOSTIC_PUBLIC
                        or (base.scheme == "http" and base.hostname in {"127.0.0.1", "::1", "localhost"}))):
            return False
        url = f"{base.scheme}://{base.netloc}/diagnostics"
        request = Request(url, data=json.dumps(event).encode(), headers={"Content-Type": "application/json"})
        with build_opener(DiagnosticNoRedirect(), ProxyHandler({})).open(request, timeout=2) as response:
            ack = json.loads(response.read(1024))
        return ack == {"recorded": True, "event_id": event["event_id"]}
    except (OSError, ValueError, TypeError):
        return False


def diagnostic_network_error(error):
    if isinstance(error, HTTPError) and 400 <= error.code <= 599:
        return "http_rejected", error.code
    if isinstance(error, TimeoutError) or (isinstance(error, URLError) and isinstance(error.reason, TimeoutError)):
        return "timeout", None
    return "network", None


class RunJournal:
    def __init__(self, root, kind, retry=None, endpoint=DIAGNOSTIC_PUBLIC, share_once=False, local_key=""):
        self.root, self.kind, self.endpoint, self.share_once = root, kind, endpoint, share_once
        self.run_id = diagnostic_uuid(retry) if retry else str(uuid.uuid4())
        self.request_id = None
        self.stage = "download" if kind == "setup" else kind
        self.enabled = False
        self.previous = None
        self.attempt = 1
        self.finished = False
        self.target = None
        try:
            folder = diagnostic_path(root, self.run_id)
            if retry:
                previous = self.latest(root, retry)
                if (previous["kind"] != kind or previous["local_key"] != local_key
                        or previous["outcome"] not in {"failed", "blocked"} or previous["attempt"] >= 10):
                    raise ValueError("This run cannot be retried for this step or draft. Start a new run instead.")
                self.previous = previous
                self.attempt = previous["attempt"] + 1
            else:
                folder.mkdir(parents=True, mode=0o700)
            self.enabled = share_once or diagnostic_sharing(root)
            self.target = diagnostic_path(root, self.run_id, f"{self.attempt}.json")
            with self.target.open("x", encoding="utf-8") as handle:
                json.dump({"kind": kind, "local_key": local_key, "attempt": self.attempt,
                           "stage": self.stage, "outcome": "started"}, handle)
        except (OSError, ValueError, KeyError) as error:
            if retry:
                raise ValueError("That run is unavailable, still running, or does not match this step. Check its local status before retrying.") from error
            self.target = None
        self.local_key = local_key

    @staticmethod
    def latest(root, run_id):
        run_id = diagnostic_uuid(run_id)
        for attempt in range(10, 0, -1):
            path = diagnostic_path(root, run_id, f"{attempt}.json")
            if path.exists():
                return diagnostic_read(path)
        raise ValueError("That local run could not be found.")

    def request(self):
        self.request_id = str(uuid.uuid4())
        return self.request_id

    def finish(self, outcome, code, http_status=None):
        # If revoked mid-run, don't begin an upload after revocation.
        try:
            self.enabled = self.enabled and (self.share_once or diagnostic_sharing(self.root))
        except ValueError:
            self.enabled = False
        recovery = outcome == "completed" and self.attempt > 1
        result = {"run_id": self.run_id, "attempt": self.attempt,
                  "run_status": "recovered" if recovery else outcome,
                  "stage": self.stage, "code": code, "diagnostics_sharing": self.enabled,
                  "retry_available": outcome in {"failed", "blocked"} and self.attempt < 10}
        self.finished = True
        self.result = result
        event = {"schema_version": 1, "event_id": str(uuid.uuid4()), "run_id": self.run_id,
                 "attempt": self.attempt, "stage": self.stage, "outcome": outcome,
                 "code": code, "kit_version": DIAGNOSTIC_KIT_VERSION}
        if self.request_id:
            event["request_id"] = self.request_id
            result["request_id"] = self.request_id
        if http_status is not None:
            event["http_status"] = http_status
            result["http_status"] = http_status
        if self.target is None:
            result.update(local_receipt=False, retry_available=False)
            return result
        row = {**event, "kind": self.kind, "local_key": self.local_key, "share": self.enabled, "uploaded": False}
        try:
            diagnostic_write(self.target, row)
            result["local_receipt"] = True
            # At most the last unacknowledged opted-in event is replayed, once.
            if self.enabled and self.previous and self.previous.get("share") and not self.previous.get("uploaded"):
                old = dict(self.previous)
                if not old.get("delivery_retried"):
                    old["delivery_retried"] = True
                    prior = diagnostic_path(self.root, self.run_id, f"{self.attempt - 1}.json")
                    diagnostic_write(prior, old)
                    prior_event = {key: old[key] for key in event.keys() | {"request_id", "http_status"} if key in old}
                    old["uploaded"] = diagnostic_upload(self.endpoint, prior_event)
                    diagnostic_write(prior, old)
            if self.enabled:
                row["uploaded"] = diagnostic_upload(self.endpoint, event)
                diagnostic_write(self.target, row)
        except (OSError, ValueError):
            # Local diagnostics must not turn a successful setup or check into a failure.
            result.setdefault("local_receipt", False)
            if not result["local_receipt"]:
                result["retry_available"] = False
        return result


def diagnostic_preview(root, run_id):
    run = RunJournal.latest(root, run_id)
    if run["outcome"] not in {"failed", "blocked"}:
        raise ValueError("No current problem to report on this run. You can still write a new feedback note.")
    if run["stage"] not in DIAGNOSTIC_STAGES or type(run["attempt"]) is not int or not 1 <= run["attempt"] <= 10:
        raise ValueError("That local run could not be verified.")
    message = DIAGNOSTIC_TEXT.get(run["code"], "This step did not finish.")
    if type(run.get("http_status")) is int and 400 <= run["http_status"] <= 599:
        message += f" (HTTP {run['http_status']})"
    return {"status": "preview_only", "destination": "Job MCP feedback (stored for the operator)",
            "tool": "submit_user_feedback", "arguments": {
                "message": f"Job MCP stopped during {run['stage']} (attempt {run['attempt']}). {message}",
                "category": "bug", "run_id": diagnostic_uuid(run_id)},
            "next_step": "Show this exact report. Send it only if the user approves."}
