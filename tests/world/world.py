#!/usr/bin/env python3
"""假外部世界空壳（红提交）。"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class World:
    def __init__(self, host="127.0.0.1", port=0, clock_file=None):
        self.host = host
        self.port = port
        self.server = None
        self.thread = None

    def start(self):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _answer(self):
                raw = json.dumps({"ok": True, "id": "stub"}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            do_GET = _answer
            do_POST = _answer

        self.server = ThreadingHTTPServer((self.host, self.port), Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        return self.url

    def stop(self):
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()

    @property
    def url(self):
        return "http://%s:%d" % (self.host, self.port)

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *exc):
        self.stop()
