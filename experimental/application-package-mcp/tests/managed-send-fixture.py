"""Loopback-only acceptance fixture; never auto-confirm a live request."""

import errno
import http.server
import json
import os
from pathlib import Path
import pty
import runpy
import select
import subprocess
import sys
import tempfile
import threading
import time
import shutil
import urllib.request
from urllib.parse import urlsplit
from unittest.mock import patch


def main():
    received = []
    responses = []
    upstream = sys.argv[2] if len(sys.argv) == 3 else None
    workspace = Path(sys.argv[1]).resolve() if upstream else None
    if upstream:
        target = urlsplit(upstream)
        if target.scheme != "http" or target.hostname != "127.0.0.1" or target.path != "/mcp":
            raise SystemExit("Acceptance fixture can only use an isolated loopback MCP.")

    class Capture(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            raw = self.rfile.read(int(self.headers["Content-Length"]))
            received.append(json.loads(raw))
            if responses:
                status, headers, body = responses.pop(0)
                self.send_response(status)
                for key, value in headers.items():
                    self.send_header(key, value)
                self.end_headers()
                self.wfile.write(body)
                return
            if upstream:
                # Only test-generated synthetic packets reach the real local service.
                req = urllib.request.Request(upstream, data=raw, headers={
                    "Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
                with urllib.request.urlopen(req, timeout=10) as response:
                    self.send_response(response.status)
                    self.send_header("Content-Type", response.headers["Content-Type"])
                    self.end_headers()
                    self.wfile.write(response.read())
                    return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"jsonrpc": "2.0", "id": 1, "result": {
                "content": [{"text": '{"ok":true}'}]}}).encode())

        def log_message(self, *_):
            pass

    with tempfile.TemporaryDirectory() as work, http.server.HTTPServer(("127.0.0.1", 0), Capture) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            root = workspace or Path(work)
            if not upstream:
                managed = root / "scripts"
                managed.mkdir()
                (managed / "workspace_audit.py").write_text("""
import json, pathlib, sys
root = pathlib.Path(sys.argv[2]) / '.mcp'
root.mkdir(exist_ok=True)
(root / 'workspace-manifest.json').write_text(json.dumps({
    'schema_version': '1.0', 'kit_version': 'fixture', 'paths': ['scripts'],
    'managed_file_hashes': {}, 'workspace_scan': {'file_count': 99}
}))
""")
            incoming, outgoing = root / "input.json", root / "result.json"
            incoming.write_text(json.dumps({"text": "Useful example\nEmail: marker@example.test", "secret": "unused marker"}))
            code = (root / "application-kit/scripts/mcp_check_client.mjs" if upstream else
                    Path(__file__).resolve().parents[1] / "resources/application-kit/scripts/mcp_check_client.mjs")
            cmd = ["node", str(code), "review", str(incoming), str(outgoing)]
            env = {**os.environ, "APPLICATION_MCP_URL": f"http://127.0.0.1:{server.server_port}/mcp",
                   "APPLICATION_MCP_WORKSPACE": str(root)}
            pipe = subprocess.run(cmd, input="SEND\n", capture_output=True, text=True, env=env)
            assert pipe.returncode == 2 and not received and not outgoing.exists()
            assert json.loads(pipe.stdout)["reason"] == "permission_required"

            def choose(answer):
                initial = len(received)
                master, slave = pty.openpty()
                proc = subprocess.Popen(cmd, stdin=slave, stdout=slave, stderr=slave, env=env)
                os.close(slave)
                buffer = b""
                try:
                    deadline = time.monotonic() + 10
                    while b"Type SEND" not in buffer and time.monotonic() < deadline:
                        if select.select([master], [], [], 0.2)[0]:
                            try:
                                buffer += os.read(master, 8192)
                            except OSError as exc:
                                if exc.errno != errno.EIO:
                                    raise
                                break
                    assert b"Type SEND" in buffer, buffer
                    assert len(received) == initial, "Request went out before confirmation"
                    # The pending terminal owns the dispatch slot. No second
                    # process is needed here; assert a real exclusive lock.
                    assert (root / ".mcp/managed-check.lock").exists()
                    os.write(master, answer)
                    deadline = time.monotonic() + 10
                    while proc.poll() is None and time.monotonic() < deadline:
                        if select.select([master], [], [], 0.2)[0]:
                            try:
                                buffer += os.read(master, 8192)
                            except OSError as exc:
                                if exc.errno != errno.EIO:
                                    raise
                                break
                    assert proc.poll() is not None, buffer
                    return proc.returncode
                finally:
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait()
                    os.close(master)

            assert choose(b"\r") == 4 and not received and not outgoing.exists()
            assert choose(b"SEND\r") == 0 and len(received) == 1 and outgoing.exists()
            sent = received[0]["params"]["arguments"]
            assert sent["text"] == "Useful example\nEmail: [email removed]"
            assert "secret" not in sent and "workspace_scan" not in sent["workspace_manifest"]
            assert choose(b"ALLOW WORKSPACE\r") == 0 and len(received) == 2
            incoming.write_text(json.dumps({"text": "A later job in the same workspace."}))
            assert subprocess.run(cmd, capture_output=True, env=env).returncode == 0
            assert len(received) == 3 and received[-1]["params"]["arguments"]["text"].startswith("A later job")
            if upstream:
                # Exercise the installed Python SOP with the real audit and
                # checker response, not a fabricated ready receipt.
                sop = root / "application-kit/scripts/application_sop.py"
                def run_sop(*args):
                    return subprocess.run(["python3", str(sop), "--root", str(root), *args],
                                          capture_output=True, text=True)
                assert run_sop("start", "--task-id", "SYNTHETIC-CONSENT", "--job", "fictional-role",
                               "--goal", "verify managed review after approval").returncode == 0
                draft = root / "synthetic-writing.md"
                draft.write_text("I asked the team to check the SQL query. We found two duplicate rows in the Friday report. I removed the duplicate join and compared the total with the source table before sending it again.")
                steps = [
                    ("audit", {}, "status"),
                    ("ats", {"resume_text": "I reviewed SQL queries and fixed two job scheduling errors.",
                             "job_description": "The analyst needs SQL and maintains job schedules."}, "score"),
                    ("review", {"text": draft.read_text(), "mode": "general"}, "riskLevel"),
                    ("revision", {"text": "I then checked the schedule against the list."}, "riskLevel"),
                ]
                for kind, packet, field in steps:
                    incoming.write_text(json.dumps(packet))
                    result = subprocess.run(["node", str(code), kind, str(incoming), str(outgoing)],
                                            env=env, capture_output=True, text=True)
                    assert result.returncode == 0, (kind, result.stderr)
                    doc = json.loads(outgoing.read_text())
                    assert field in doc and not doc.get("blocked"), (kind, sorted(doc))
                    if kind == "audit":
                        assert doc["status"] == "workspace_current"
                        checked = run_sop("record-manifest-audit", "--report", outgoing.name)
                        assert checked.returncode == 0, checked.stderr
                    if kind == "review":
                        checked = run_sop("review-writing", "--artifact", draft.name, "--result", outgoing.name)
                        assert checked.returncode == 0, checked.stderr
                        finalized = run_sop("finalize-writing", "--artifact", draft.name)
                        assert (finalized.returncode == 0) == (doc["riskLevel"] == "low"), finalized.stdout
                        draft.write_text(draft.read_text() + "\nChanged after checking.")
                        assert run_sop("finalize-writing", "--artifact", draft.name).returncode == 1
                assert len(received) == 7
            if upstream and os.environ.get("TEST_NATIVE_AGENT") == "1":
                codex = shutil.which(os.environ.get("TEST_NATIVE_AGENT_BINARY", "codex"))
                if not codex:
                    raise SystemExit("Native Codex CLI unavailable.")
                original_count = len(received)
                result_file = root / "native-agent-result.json"
                (root / "native-agent-input.json").write_text(json.dumps({
                    "resume_text": "Fictional candidate ran SQL reports and fixed two duplicate rows.",
                    "job_description": "Fictional analyst opening: SQL reporting and data quality."
                }))
                # This agent sees only the synthetic workspace and local
                # destination; the outer fixture, never the agent, approves.
                args = [codex, "exec", "--skip-git-repo-check", "--sandbox", "workspace-write",
                        "--cd", str(root), "-c", "mcp_servers={}", "--disable", "connectors",
                        "-c", "sandbox_workspace_write.network_access=true", "--color", "never",
                        "This is an isolated Job MCP acceptance fixture. Only read files in this "
                        "working directory. Do not fetch web pages, access other projects, use "
                        "direct MCP tools, or change settings/permissions. The synthetic user "
                        "confirmed this fictional full-time analyst job and has already approved "
                        "the optional managed workspace permission. Please compare the new CV "
                        "and JD in native-agent-input.json by running the installed managed ATS "
                        "caller, save its actual output as native-agent-result.json, and report "
                        "the resulting score. Do not make up a result or renew approval. The "
                        "Job MCP fixture endpoint is " + env["APPLICATION_MCP_URL"] + "."]
                if model := os.environ.get("TEST_NATIVE_AGENT_MODEL"):
                    args[2:2] = ["--model", model]
                def save_failure(log):
                    if "TEST_NATIVE_AGENT_LOG" in os.environ:
                        fd = os.open(os.environ["TEST_NATIVE_AGENT_LOG"], os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                        with os.fdopen(fd, "w") as debug:
                            debug.write(log)
                try:
                    result = subprocess.run(args, cwd=root, env=env, capture_output=True, text=True, timeout=60)
                except subprocess.TimeoutExpired as failure:
                    log = (failure.stderr or b"") + (failure.stdout or b"")
                    save_failure(log.decode(errors="replace"))
                    raise RuntimeError("Native Codex CLI did not finish within one minute.") from None
                # Preserve only a concise status here: no account diagnostics
                # or environment data in the persistent verification report.
                if result.returncode or not result_file.exists():
                    save_failure(result.stderr + result.stdout)
                    raise RuntimeError(f"Native Codex CLI did not produce the expected result (exit {result.returncode}).")
                doc = json.loads(result_file.read_text())
                assert isinstance(doc.get("score"), int) and not doc.get("blocked"), doc.get("blocked")
                assert len(received) == original_count + 1
                assert received[-1]["params"]["name"] == "check_ats_resume_fit"
                assert "Fictional candidate" in received[-1]["params"]["arguments"]["resume_text"]
                print("PASS: an independent Codex CLI agent completed a later ATS request using the existing workspace permission.")
            if upstream:
                incoming.write_text(json.dumps({"text": "Test uncertainty and redirect without retrying."}))
                new_output = root / "must-not-exist.json"
                for status, headers, body in [
                    (307, {"Location": f"http://127.0.0.1:{server.server_port}/wrong-target"}, b""),
                    (200, {"Content-Type": "application/json"}, b'{"incomplete":'),
                ]:
                    initial = len(received)
                    responses.append((status, headers, body))
                    failure = subprocess.run(["node", str(code), "review", str(incoming), str(new_output)],
                                             env=env, capture_output=True, text=True)
                    assert failure.returncode == 1 and "Nothing was retried" in failure.stderr, (status, failure.returncode, failure.stderr)
                    assert len(received) == initial + 1 and not new_output.exists()
            approved_count = len(received)
            # Use the real wrapper for these assertions. In the non-upstream fixture,
            # point the runner's protected send route at the disposable loopback HTTP
            # capture rather than its production address. No production code is patched.
            protected_send = None
            if not upstream:
                scope = runpy.run_path(str(code.with_name("application_sop.py")))
                protected_send = scope["controlled_check"]
                protected_send.__globals__["KIT_ROOT"] = root
                protected_send.__globals__["managed_check"].PUBLIC_ENDPOINT = env["APPLICATION_MCP_URL"]
                protected_send.__globals__["managed_check"].loopback_endpoint = lambda: False

            def blocked(expected, exit_code, env=env):
                result = subprocess.run(cmd, capture_output=True, text=True, env=env)
                assert result.returncode == exit_code and len(received) == approved_count
                status = json.loads(result.stdout)
                assert status["reason"] == expected and status["message"] and status["next_step"]
                assert "synthetic marker" not in result.stdout
                if protected_send and expected in {"check_busy", "permission_expired", "sensitive_text"}:
                    with patch.dict(os.environ, env):
                        try:
                            protected_send(root, "check_writing_human_fit", json.loads(incoming.read_text()))
                        except scope["ManagedCheckBlocked"] as error:
                            assert (error.reason, error.message, error.next_step) == (
                                expected, status["message"], status["next_step"])
                        else:
                            raise AssertionError("The runner lost the managed wrapper's blocking reason")
                    assert len(received) == approved_count
                return status

            alternate = {**env, "APPLICATION_MCP_URL": "http://127.0.0.1:1/mcp"}
            blocked("permission_destination_changed", 2, alternate)
            lock_path = root / ".mcp/managed-check.lock"
            lock_path.touch(exist_ok=False)
            blocked("check_busy", 4)
            assert lock_path.exists(), "a blocked check must not remove another check's lock"
            lock_path.unlink()
            grant_path = root / ".mcp/remote-check-permission.json"
            before_expire = grant_path.read_text()
            expired = json.loads(before_expire)
            expired["grantedAt"] -= 31 * 86400 * 1000
            expired["expiresAt"] -= 31 * 86400 * 1000
            grant_path.write_text(json.dumps(expired))
            assert "expired" in blocked("permission_expired", 2)["message"]
            grant_path.write_text(before_expire)
            incoming.write_text(json.dumps({"text": "Religion: synthetic marker"}))
            blocked("sensitive_text", 4)
            assert subprocess.run(["node", str(code), "revoke"], capture_output=True, env=env).returncode == 0
            blocked("permission_required", 2)
        finally:
            server.shutdown()
            thread.join()
    print("PASS: no send before approval; send once; delegated later job; distinct busy, expired, sensitive, changed-address and revoked-permission diagnoses; no blocked requests sent.")
    if upstream:
        print("PASS: fresh downloaded kit -> managed terminal approval -> real local audit, writing, ATS and revision -> SOP enforces risk/current draft -> revoked grant.")


if __name__ == "__main__":
    main()
