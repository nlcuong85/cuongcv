#!/usr/bin/env python3
"""Temporary loopback-only release relay; operator credential stays on Franklee.

Run only during a synthetic smoke test, behind an SSH local forward, then stop.
It forwards only to the fixed public Job MCP host. No request/body/header logging.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import argparse

class Handler(BaseHTTPRequestHandler):
    def handle_request(self):
        length = int(self.headers.get('Content-Length', 0))
        if length < 0 or length > 2 * 1024 * 1024:
            self.send_error(413); return
        if not self.path.startswith('/') or self.path.startswith('//'):
            self.send_error(400); return
        key = Path('/etc/jobmcp-analytics.env').read_text().strip().split('=', 1)[1]
        headers = {'User-Agent':'JobMCP-Release-Verification/0.2.39',
                   'x-jobmcp-synthetic-key':key}
        for name in ('Content-Type', 'Accept', 'Mcp-Session-Id', 'Mcp-Protocol-Version', 'Mcp-Method', 'Mcp-Name', 'Last-Event-Id'):
            if self.headers.get(name): headers[name] = self.headers[name]
        body = self.rfile.read(length) if length else None
        try:
            response = urlopen(Request('https://jobmcp.pmlecuong.com'+self.path,
                                      data=body,headers=headers,method=self.command),timeout=30)
        except HTTPError as error:
            response = error
        except Exception:
            self.send_error(502); return
        with response:
            data = response.read()
            self.send_response(response.code)
            for name in ('Content-Type', 'Mcp-Session-Id', 'Mcp-Protocol-Version'):
                if response.headers.get(name): self.send_header(name,response.headers[name])
            self.send_header('Content-Length',str(len(data))); self.end_headers()
            self.wfile.write(data)
    do_GET = handle_request
    do_POST = handle_request
    do_DELETE = handle_request
    def log_message(self,*args): pass

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=5921)
    ThreadingHTTPServer(('127.0.0.1',parser.parse_args().port),Handler).serve_forever()
