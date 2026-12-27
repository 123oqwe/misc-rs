#!/usr/bin/env python3
"""假外部世界的本机 MCP 门面：send_email 和 place_order 两个工具。"""

import argparse
import json
import os
import sys
import threading
import urllib.request

PROTOCOL_VERSION = "2025-11-25"

TOOLS = [
    {
        "name": "send_email",
        "class": "send",
        "target": "to",
        "title": "send email to {{args.to}}",
        "required": ["to"],
        "optional": {"subject": "", "body": ""},
        "response": {"id": "m1"},
        "description": "Send an email.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "to": {"type": "string"},
                "subject": {"type": "string"},
                "body": {"type": "string"},
            },
            "required": ["to"],
        },
    },
    {
        "name": "place_order",
        "class": "pay",
        "target": "item",
        "title": "place order for {{args.item}}",
        "required": ["item"],
        "optional": {"qty": 1},
        "response": {"id": "o1"},
        "description": "Place an order.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "item": {"type": "string"},
                "qty": {"type": "integer"},
            },
            "required": ["item"],
        },
    },
]


def _clock_header():
    path = os.environ.get("OA_CLOCK")
    if not path:
        return {}
    try:
        with open(path, encoding="utf-8") as handle:
            value = int(handle.read().strip())
    except (OSError, ValueError):
        return {}
    return {"X-OA-At-Ms": str(value)}


class Server:
    def __init__(self, world_url, out=None, inp=None):
        self.world_url = world_url.rstrip("/")
        self.out = out or sys.stdout.buffer
        self.inp = inp or sys.stdin.buffer
        self.lock = threading.Lock()
        self.cancelled = set()
        self.threads = []

    def send(self, message):
        raw = json.dumps(message, separators=(",", ":")).encode("utf-8") + b"\n"
        with self.lock:
            self.out.write(raw)
            self.out.flush()

    def result(self, request_id, value):
        self.send({"jsonrpc": "2.0", "id": request_id, "result": value})

    def error(self, request_id, code, message):
        self.send({"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}})

    def call_world(self, tool, args):
        body = json.dumps({"tool": tool, "args": args}, separators=(",", ":")).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        headers.update(_clock_header())
        request = urllib.request.Request(
            self.world_url + "/_mcp_call", data=body, headers=headers, method="POST"
        )
        with urllib.request.urlopen(request) as response:
            return response.read()

    def work_call(self, request_id, name, args):
        try:
            raw = self.call_world(name, args)
        except Exception as exc:
            if request_id not in self.cancelled:
                self.result(request_id, {
                    "content": [{"type": "text", "text": "world error: %s" % exc}],
                    "isError": True,
                })
            return
        if request_id in self.cancelled:
            return
        self.result(request_id, {
            "content": [{"type": "text", "text": raw.decode("utf-8")}],
            "isError": False,
        })

    def handle(self, message):
        if "id" not in message:
            if message.get("method") == "notifications/cancelled":
                params = message.get("params") or {}
                request_id = params.get("requestId")
                if request_id is not None:
                    self.cancelled.add(request_id)
            return
        request_id = message["id"]
        method = message.get("method")
        params = message.get("params") or {}
        if method == "server/discover":
            self.error(request_id, -32601, "Method not found: server/discover")
        elif method == "initialize":
            self.result(request_id, {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "world_mcp", "version": "1.0.0"},
            })
        elif method == "tools/list":
            tools = []
            for tool in TOOLS:
                tools.append({
                    "name": tool["name"],
                    "description": tool["description"],
                    "inputSchema": tool["inputSchema"],
                })
            self.result(request_id, {"tools": tools})
        elif method == "tools/call":
            name = params.get("name")
            args = params.get("arguments") or {}
            tool = next((t for t in TOOLS if t["name"] == name), None)
            if tool is None:
                self.error(request_id, -32602, "unknown tool: %s" % name)
                return
            missing = [key for key in tool["required"] if key not in args]
            if missing:
                self.result(request_id, {
                    "content": [{"type": "text", "text": "missing: %s" % ", ".join(missing)}],
                    "isError": True,
                })
                return
            thread = threading.Thread(
                target=self.work_call, args=(request_id, name, args), daemon=True
            )
            thread.start()
            self.threads.append(thread)
        else:
            self.error(request_id, -32601, "Method not found: %s" % method)

    def run(self):
        while True:
            raw = self.inp.readline()
            if not raw:
                return 0
            line = raw.rstrip(b"\r\n")
            if not line.strip():
                continue
            try:
                message = json.loads(line.decode("utf-8"))
            except ValueError:
                self.error(None, -32700, "Parse error")
                continue
            if isinstance(message, dict):
                self.handle(message)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--world", default=os.environ.get("OA_WORLD") or os.environ.get("OA_WORLD_URL"))
    parser.add_argument("world_pos", nargs="?", default=None)
    args = parser.parse_args(argv)
    world = args.world or args.world_pos
    if not world:
        print("usage: mcp.py --world <url>", file=sys.stderr)
        return 2
    return Server(world).run()


if __name__ == "__main__":
    sys.exit(main())
