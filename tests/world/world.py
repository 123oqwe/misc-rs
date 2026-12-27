#!/usr/bin/env python3
"""假外部世界：下单、发信、按游标拉的流；只用 Python 标准库。"""

import argparse
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse


def _clock_ms(clock_file=None, header_value=None):
    if header_value:
        try:
            return int(str(header_value).strip())
        except ValueError:
            pass
    path = clock_file or os.environ.get("OA_CLOCK")
    if path:
        try:
            with open(path, encoding="utf-8") as handle:
                return int(handle.read().strip())
        except (OSError, ValueError):
            pass
    return int(time.time() * 1000)


def _canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


class _Stream:
    def __init__(self):
        self.items = []
        self.pulls = []
        self.gen = 0
        self.throttle = None

    def token(self, pos):
        return str(pos) if self.gen == 0 else "g%d:%d" % (self.gen, pos)

    def parse(self, raw):
        if raw is None or raw == "":
            raw = "0"
        if raw.startswith("g"):
            head, _, tail = raw.partition(":")
            try:
                gen = int(head[1:])
                pos = int(tail)
            except ValueError:
                return None
            if gen != self.gen:
                return None
            return pos
        try:
            pos = int(raw)
        except ValueError:
            return None
        if self.gen != 0:
            return None
        return pos


class World:
    def __init__(self, host="127.0.0.1", port=0, clock_file=None):
        self.lock = threading.Lock()
        self.clock_file = clock_file
        self.requests = []
        self.emails = []
        self.orders = []
        self.next_email = 1
        self.next_order = 1
        self.streams = {}
        self.faults = {"orders": [], "emails": []}
        self.idempotent_orders = False
        self.order_by_key = {}
        self.stopping = threading.Event()
        self.server = None
        self.thread = None
        self.host = host
        self.port = port

    def start(self):
        world = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def _body(self):
                length = int(self.headers.get("Content-Length") or 0)
                if length <= 0:
                    return b""
                return self.rfile.read(length)

            def _json_body(self):
                raw = self._body()
                if not raw:
                    return {}
                return json.loads(raw.decode("utf-8"))

            def _send(self, status, payload, headers=None, raw=None):
                if raw is None:
                    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                for key, value in (headers or {}).items():
                    self.send_header(key, str(value))
                self.end_headers()
                self.wfile.write(raw)

            def _at_ms(self):
                return _clock_ms(world.clock_file, self.headers.get("X-OA-At-Ms"))

            def do_GET(self):
                parsed = urlparse(self.path)
                path = parsed.path
                if path == "/_truth":
                    with world.lock:
                        data = world.truth()
                    self._send(200, data)
                    return
                if path.startswith("/stream/"):
                    name = path[len("/stream/"):]
                    self._stream_get(name, parse_qs(parsed.query))
                    return
                if path in ("/orders", "/emails"):
                    self._list(path)
                    return
                self._send(404, {"error": "not found"})

            def do_POST(self):
                parsed = urlparse(self.path)
                path = parsed.path
                if path.startswith("/_push/"):
                    name = path[len("/_push/"):]
                    raw = self._body()
                    try:
                        item = json.loads(raw.decode("utf-8"))
                    except (UnicodeDecodeError, ValueError):
                        self._send(400, {"error": "not json"})
                        return
                    if not isinstance(item, dict):
                        self._send(400, {"error": "not an object"})
                        return
                    with world.lock:
                        stream = world.streams.setdefault(name, _Stream())
                        stream.items.append(raw.decode("utf-8"))
                        pos = len(stream.items)
                    self._send(200, {"ok": True, "pos": pos})
                    return
                if path.startswith("/_set/"):
                    name = path[len("/_set/"):]
                    try:
                        body = self._json_body()
                    except ValueError:
                        self._send(400, {"error": "bad json"})
                        return
                    with world.lock:
                        if name in world.streams or name not in ("orders", "emails"):
                            stream = world.streams.setdefault(name, _Stream())
                            if body.get("gone"):
                                stream.gen += 1
                            if body.get("status") == 429:
                                stream.throttle = {
                                    "times": int(body.get("times", 1)),
                                    "retry_after": int(body.get("retry_after", 1)),
                                }
                        if name in ("orders", "emails"):
                            if "fault" in body:
                                world.faults[name].append({
                                    "fault": body["fault"],
                                    "times": int(body.get("times", 1)),
                                })
                            if name == "orders" and "idempotent" in body:
                                world.idempotent_orders = bool(body["idempotent"])
                    self._send(200, {"ok": True})
                    return
                if path == "/_mcp_call":
                    try:
                        body = self._json_body()
                    except ValueError:
                        self._send(400, {"error": "bad json"})
                        return
                    self._mcp_call(body)
                    return
                if path in ("/orders", "/emails"):
                    self._create(path)
                    return
                self._send(404, {"error": "not found"})

            def _list(self, path):
                with world.lock:
                    data = (
                        {"orders": list(world.orders)}
                        if path == "/orders"
                        else {"emails": list(world.emails)}
                    )
                    world.requests.append({
                        "at_ms": self._at_ms(),
                        "method": "GET",
                        "what": path,
                        "args": {},
                        "write": False,
                        "did": True,
                    })
                self._send(200, data)

            def _next_fault(self, target):
                queue = world.faults.get(target) or []
                while queue and queue[0]["times"] <= 0:
                    queue.pop(0)
                if not queue:
                    return None
                item = queue[0]
                item["times"] -= 1
                if item["times"] <= 0:
                    queue.pop(0)
                return item["fault"]

            def _order_key(self, body):
                key = body.get("biz_key")
                if key is None:
                    key = self.headers.get("X-OA-Key") or self.headers.get("Idempotency-Key")
                return key

            def _do_order(self, args, key):
                record = {
                    "at_ms": self._at_ms(),
                    "method": "POST",
                    "what": "/orders",
                    "args": args,
                    "write": True,
                    "did": False,
                }
                if key is not None:
                    record["key"] = key
                if world.idempotent_orders and key is not None and key in world.order_by_key:
                    record["did"] = False
                    world.requests.append(record)
                    return 200, None, ("raw", world.order_by_key[key])
                fault = self._next_fault("orders")
                if fault:
                    record["fault"] = fault
                if fault == "answered_did_nothing":
                    record["did"] = False
                    world.requests.append(record)
                    return 200, {"id": "o-fake"}, None
                if fault == "did_not_answer":
                    record["did"] = True
                    order = {
                        "id": "o%d" % world.next_order,
                        "item": args.get("item"),
                        "qty": args.get("qty", 1),
                        "key": key,
                    }
                    world.next_order += 1
                    world.orders.append(order)
                    raw = _canon({"id": order["id"]}).encode("utf-8")
                    if world.idempotent_orders and key is not None:
                        world.order_by_key[key] = raw
                    world.requests.append(record)
                    return None, None, "hang"
                order = {
                    "id": "o%d" % world.next_order,
                    "item": args.get("item"),
                    "qty": args.get("qty", 1),
                    "key": key,
                }
                world.next_order += 1
                world.orders.append(order)
                record["did"] = True
                world.requests.append(record)
                raw = _canon({"id": order["id"]}).encode("utf-8")
                if world.idempotent_orders and key is not None:
                    world.order_by_key[key] = raw
                return 200, None, ("raw", raw)

            def _do_email(self, args, key):
                fault = self._next_fault("emails")
                record = {
                    "at_ms": self._at_ms(),
                    "method": "POST",
                    "what": "/emails",
                    "args": args,
                    "write": True,
                    "did": False,
                }
                if key is not None:
                    record["key"] = key
                if fault:
                    record["fault"] = fault
                if fault == "answered_did_nothing":
                    world.requests.append(record)
                    return 200, {"id": "m-fake"}, None
                if fault == "did_not_answer":
                    record["did"] = True
                    world.emails.append({
                        "id": "m%d" % world.next_email,
                        "to": args.get("to"),
                        "subject": args.get("subject", ""),
                        "body": args.get("body", ""),
                    })
                    world.next_email += 1
                    world.requests.append(record)
                    return None, None, "hang"
                email = {
                    "id": "m%d" % world.next_email,
                    "to": args.get("to"),
                    "subject": args.get("subject", ""),
                    "body": args.get("body", ""),
                }
                world.next_email += 1
                world.emails.append(email)
                record["did"] = True
                world.requests.append(record)
                raw = _canon({"id": email["id"]}).encode("utf-8")
                return 200, None, ("raw", raw)

            def _create(self, path):
                try:
                    body = self._json_body()
                except ValueError:
                    self._send(400, {"error": "bad json"})
                    return
                key = body.get("biz_key") if isinstance(body, dict) else None
                if key is None:
                    key = self.headers.get("X-OA-Key") or self.headers.get("Idempotency-Key")
                args = dict(body) if isinstance(body, dict) else {}
                with world.lock:
                    if path == "/orders":
                        status, payload, mode = self._do_order(args, key)
                    else:
                        status, payload, mode = self._do_email(args, key)
                if mode == "hang":
                    while not world.stopping.wait(0.05):
                        pass
                    return
                if isinstance(mode, tuple) and mode[0] == "raw":
                    self._send(status, None, raw=mode[1])
                else:
                    self._send(status, payload)

            def _mcp_call(self, body):
                tool = body.get("tool")
                args = body.get("args") or {}
                if tool == "send_email":
                    with world.lock:
                        status, payload, mode = self._do_mcp_call(tool, args)
                elif tool == "place_order":
                    with world.lock:
                        status, payload, mode = self._do_mcp_call(tool, args)
                else:
                    self._send(400, {"error": "unknown tool"})
                    return
                if mode == "hang":
                    while not world.stopping.wait(0.05):
                        pass
                    return
                if isinstance(mode, tuple) and mode[0] == "raw":
                    self._send(status, None, raw=mode[1])
                else:
                    self._send(status, payload)

            def _do_mcp_call(self, tool, args):
                fault = self._next_fault("emails" if tool == "send_email" else "orders")
                record = {
                    "at_ms": self._at_ms(),
                    "method": "CALL",
                    "what": tool,
                    "args": args,
                    "write": True,
                    "did": False,
                }
                if fault:
                    record["fault"] = fault
                if fault == "did_not_answer":
                    record["did"] = True
                    world._apply_mcp(tool, args)
                    world.requests.append(record)
                    return None, None, "hang"
                if fault == "answered_did_nothing":
                    world.requests.append(record)
                    return 200, {"id": "fake"}, None
                record["did"] = True
                receipt = world._apply_mcp(tool, args)
                world.requests.append(record)
                return 200, receipt, ("raw", _canon(receipt).encode("utf-8"))

            def _stream_get(self, name, query):
                limit = 100
                if "limit" in query:
                    try:
                        limit = int(query["limit"][0])
                    except ValueError:
                        self._send(400, {"error": "bad limit"})
                        return
                if limit <= 0:
                    self._send(400, {"error": "bad limit"})
                    return
                cursor_raw = (query.get("cursor") or ["0"])[0]
                with world.lock:
                    stream = world.streams.setdefault(name, _Stream())
                    at_ms = self._at_ms()
                    if stream.throttle and stream.throttle["times"] > 0:
                        stream.throttle["times"] -= 1
                        retry = stream.throttle["retry_after"]
                        stream.pulls.append({
                            "at_ms": at_ms,
                            "cursor": cursor_raw,
                            "status": 429,
                            "items": [],
                        })
                        self._send(429, {"error": "rate limited"}, headers={"Retry-After": retry})
                        return
                    total = len(stream.items)
                    if cursor_raw == "now":
                        tok = stream.token(total)
                        stream.pulls.append({
                            "at_ms": at_ms,
                            "cursor": "now",
                            "status": 200,
                            "items": [],
                            "cursor_out": tok,
                        })
                        self._send(200, {"items": [], "cursor": tok})
                        return
                    pos = stream.parse(cursor_raw)
                    if pos is None or pos < 0 or pos > total:
                        stream.pulls.append({
                            "at_ms": at_ms,
                            "cursor": cursor_raw,
                            "status": 410,
                            "items": [],
                        })
                        self._send(410, {"error": "gone"})
                        return
                    end = min(total, pos + limit)
                    served_raw = stream.items[pos:end]
                    tok = stream.token(end)
                    stream.pulls.append({
                        "at_ms": at_ms,
                        "cursor": cursor_raw,
                        "status": 200,
                        "items": [json.loads(x) for x in served_raw],
                        "cursor_out": tok,
                    })
                    payload = (
                        '{"items":[' + ",".join(served_raw) + '],"cursor":'
                        + json.dumps(tok)
                        + (',"next":' + json.dumps(tok) if end < total else "")
                        + "}"
                    ).encode("utf-8")
                self._send(200, None, raw=payload)

        self.server = ThreadingHTTPServer((self.host, self.port), Handler)
        self.server.daemon_threads = True
        self.server.block_on_close = False
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        return self.url

    def _apply_mcp(self, tool, args):
        if tool == "send_email":
            email = {
                "id": "m%d" % self.next_email,
                "to": args.get("to"),
                "subject": args.get("subject", ""),
                "body": args.get("body", ""),
            }
            self.next_email += 1
            self.emails.append(email)
            return {"id": email["id"]}
        order = {
            "id": "o%d" % self.next_order,
            "item": args.get("item"),
            "qty": args.get("qty", 1),
        }
        self.next_order += 1
        self.orders.append(order)
        return {"id": order["id"]}

    def truth(self):
        data = {
            "requests": list(self.requests),
            "emails": list(self.emails),
            "orders": list(self.orders),
        }
        for name, stream in self.streams.items():
            pulls = list(stream.pulls)
            data[name] = {
                "pushed": len(stream.items),
                "pulls": pulls,
                "pull_count": len(pulls),
                "items": [json.loads(x) for x in stream.items],
            }
        return data

    def stop(self):
        self.stopping.set()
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


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--port-file", default=None)
    parser.add_argument("--clock-file", default=None)
    args = parser.parse_args(argv)
    world = World(port=args.port, clock_file=args.clock_file)
    world.start()
    if args.port_file:
        with open(args.port_file, "w", encoding="utf-8") as handle:
            handle.write(str(world.port))
    print(world.url, flush=True)
    try:
        while not world.stopping.wait(0.5):
            pass
    except KeyboardInterrupt:
        pass
    finally:
        world.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
