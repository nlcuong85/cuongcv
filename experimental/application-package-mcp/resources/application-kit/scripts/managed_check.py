"""Transport only: send reviewed text, never local memory or private files."""
from __future__ import annotations

import json
import os
import sys
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from run_diagnostics import diagnostic_network_error

LIMIT = 256 * 1024
PUBLIC_ENDPOINT = "https://jobmcp.pmlecuong.com/mcp"


def loopback_endpoint() -> bool:
    url = urlsplit(os.environ.get("APPLICATION_MCP_URL", PUBLIC_ENDPOINT))
    return url.scheme == "http" and url.hostname in {"127.0.0.1", "::1", "localhost"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def call(tool: str, arguments: dict, request_id=1) -> dict:
    endpoint = os.environ.get("APPLICATION_MCP_URL", PUBLIC_ENDPOINT)
    url = urlsplit(endpoint)
    if url.username or url.password or url.path != "/mcp" or url.query or url.fragment:
        raise ValueError("Use the configured Job MCP endpoint.")
    if not loopback_endpoint():
        raise ValueError("Public sends must use the installed approval client.")
    body = json.dumps({"jsonrpc": "2.0", "id": request_id, "method": "tools/call",
                       "params": {"name": tool, "arguments": arguments}}, ensure_ascii=False).encode()
    if len(body) > LIMIT:
        raise ValueError("This check is too large. Select a smaller section.")
    request = Request(endpoint, data=body, headers={"Content-Type": "application/json",
                                                    "Accept": "application/json, text/event-stream"})
    # Do not let a machine proxy forward a loopback candidate-data test.
    opener = build_opener(NoRedirect(), ProxyHandler({}))
    with opener.open(request, timeout=15) as response:
        raw = response.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("Job MCP sent an oversized response.")
    text = raw.decode("utf-8")
    line = next((line[5:].strip() for line in text.splitlines() if line.startswith("data:")), text)
    payload = json.loads(line)
    result = payload.get("result") or {}
    if payload.get("id") != request_id:
        raise ValueError("Unexpected response ID.")
    if payload.get("error") or result.get("isError"):
        return {"diagnostic_code": "mcp_rejected"}
    if not result.get("content"):
        raise ValueError("Missing check result.")
    parsed = json.loads(result["content"][0]["text"])
    if isinstance(parsed, dict) and parsed.get("blocked"):
        return {"diagnostic_code": "mcp_rejected"}
    if not isinstance(parsed, dict) or parsed.get("privacy", {}).get("stored") is not False:
        raise ValueError("Job MCP did not return a completed check.")
    return parsed


if __name__ == "__main__":
    try:
        values = json.load(sys.stdin)
        print(json.dumps(call(*values)))
    except OSError as exc:
        code, http_status = diagnostic_network_error(exc)
        print(json.dumps({"diagnostic_code": code, "http_status": http_status}))
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        print(json.dumps({"diagnostic_code": "invalid_response"}))
