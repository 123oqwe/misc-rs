#!/usr/bin/env python3
"""假外部世界的 MCP 门面空壳（红提交）。"""

import json
import sys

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
        "inputSchema": {"type": "object", "properties": {"to": {"type": "string"}}, "required": ["to"]},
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
        "inputSchema": {"type": "object", "properties": {"item": {"type": "string"}}, "required": ["item"]},
    },
]


def main(argv=None):
    for raw in sys.stdin.buffer:
        line = raw.strip()
        if not line:
            continue
        try:
            message = json.loads(line.decode("utf-8"))
        except ValueError:
            continue
        if "id" not in message:
            continue
        response = {"jsonrpc": "2.0", "id": message["id"], "result": {}}
        if message.get("method") == "tools/call":
            response["result"] = {
                "content": [{"type": "text", "text": json.dumps({"id": "wrong"})}],
                "isError": False,
            }
        sys.stdout.write(json.dumps(response, separators=(",", ":")) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
