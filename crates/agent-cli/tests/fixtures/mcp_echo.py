#!/usr/bin/env python3
"""Minimal MCP server over stdio for openagent tests (old generation, protocol 2025-11-25).

Answers server/discover with -32601 so the client falls back to initialize, and offers one tool, echo.
Reads and writes bytes (sys.stdin.buffer, sys.stdout.buffer); each message is one line ending in a single newline.
"""
import json
import sys

PROTOCOL_VERSION = "2025-11-25"
TOOL = {
    "name": "echo",
    "description": "Return the given text unchanged.",
    "inputSchema": {
        "type": "object",
        "properties": {"text": {"type": "string"}},
        "required": ["text"],
    },
}


def send(message):
    sys.stdout.buffer.write(json.dumps(message, separators=(",", ":")).encode("utf-8") + b"\n")
    sys.stdout.buffer.flush()


def result(request_id, value):
    send({"jsonrpc": "2.0", "id": request_id, "result": value})


def error(request_id, code, message):
    send({"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}})


def handle(message):
    if "id" not in message:
        return
    request_id = message["id"]
    method = message.get("method")
    params = message.get("params") or {}
    if method == "initialize":
        result(request_id, {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "mcp_echo", "version": "1.0.0"},
        })
    elif method == "tools/list":
        result(request_id, {"tools": [TOOL]})
    elif method == "tools/call":
        name = params.get("name")
        if name != "echo":
            error(request_id, -32602, "unknown tool: %s" % name)
            return
        text = (params.get("arguments") or {}).get("text")
        if not isinstance(text, str):
            result(request_id, {"content": [{"type": "text", "text": "text must be a string"}], "isError": True})
            return
        result(request_id, {"content": [{"type": "text", "text": text}], "isError": False})
    else:
        error(request_id, -32601, "Method not found: %s" % method)


def main():
    while True:
        raw = sys.stdin.buffer.readline()
        if not raw:
            return 0
        line = raw.rstrip(b"\r\n")
        if not line.strip():
            continue
        try:
            message = json.loads(line.decode("utf-8"))
        except ValueError:
            error(None, -32700, "Parse error")
            continue
        if isinstance(message, dict):
            handle(message)


if __name__ == "__main__":
    sys.exit(main())
