#!/usr/bin/env python3
"""假外部世界和 MCP 门面的用例。"""

import http.client
import json
import os
import pathlib
import queue
import subprocess
import sys
import threading
import time
import unittest
from urllib.parse import urlparse

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import mcp as mcp_module  # noqa: E402
from world import World  # noqa: E402


def request(url, method, path, body=None, headers=None, timeout=5):
    parsed = urlparse(url)
    conn = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=timeout)
    raw = None if body is None else (body if isinstance(body, bytes) else json.dumps(body, separators=(",", ":")).encode("utf-8"))
    hdrs = {"Content-Type": "application/json"} if raw is not None else {}
    if headers:
        hdrs.update(headers)
    try:
        conn.request(method, path, body=raw, headers=hdrs)
        response = conn.getresponse()
        data = response.read()
        return response.status, dict(response.getheaders()), data
    finally:
        conn.close()


def json_request(url, method, path, body=None, headers=None, timeout=5):
    status, hdrs, data = request(url, method, path, body, headers, timeout)
    return status, hdrs, (json.loads(data.decode("utf-8")) if data else None)


def truth(url):
    return json_request(url, "GET", "/_truth")[2]


class WorldTest(unittest.TestCase):
    def any_stream_can_be_pulled_by_cursor(self):
        with World() as world:
            pushed = []
            for i in range(250):
                raw = json.dumps({"i": i, "name": "item-%d" % i}, separators=(",", ":"), ensure_ascii=False)
                pushed.append(raw)
                status, _, _ = json_request(world.url, "POST", "/_push/runs", body={"i": i, "name": "item-%d" % i})
                self.assertEqual(status, 200)
            conn = http.client.HTTPConnection("127.0.0.1", world.port, timeout=5)
            seen = []
            cursor = "0"
            pages = 0
            while True:
                conn.request("GET", "/stream/runs?cursor=%s&limit=100" % cursor)
                response = conn.getresponse()
                raw_body = response.read()
                self.assertEqual(response.status, 200)
                page = json.loads(raw_body.decode("utf-8"))
                pages += 1
                seen.extend(page["items"])
                self.assertTrue(raw_body.decode("utf-8").startswith('{"items":['))
                if "next" not in page:
                    cursor = page["cursor"]
                    break
                cursor = page["next"]
            conn.close()
            self.assertEqual(pages, 3, "3 页")
            self.assertEqual(len(seen), 250, "250 条不重不漏")
            self.assertEqual([x["i"] for x in seen], list(range(250)))
            for n, item in enumerate(seen):
                self.assertEqual(
                    json.dumps(item, separators=(",", ":"), ensure_ascii=False), pushed[n], "逐字节相同"
                )
            status, _, page = json_request(world.url, "GET", "/stream/runs?cursor=now")
            self.assertEqual(status, 200)
            self.assertEqual(page["items"], [])
            self.assertEqual(page["cursor"], "250")
            status, _, _ = json_request(world.url, "POST", "/_set/runs", body={"gone": True})
            self.assertEqual(status, 200)
            status, _, _ = json_request(world.url, "GET", "/stream/runs?cursor=100")
            self.assertEqual(status, 410, "旧游标 410")
            status, _, fresh = json_request(world.url, "GET", "/stream/runs?cursor=now")
            self.assertEqual(status, 200)
            json_request(world.url, "POST", "/_set/runs", body={"status": 429, "retry_after": 30, "times": 2})
            for _ in range(2):
                status, hdrs, _ = request(world.url, "GET", "/stream/runs?cursor=%s" % fresh["cursor"])
                self.assertEqual(status, 429)
                self.assertEqual(hdrs.get("Retry-After"), "30")
            status, _, page = json_request(world.url, "GET", "/stream/runs?cursor=%s" % fresh["cursor"])
            self.assertEqual(status, 200)
            self.assertEqual(page["items"], [])
            data = truth(world.url)
            runs = data["runs"]
            self.assertEqual(runs["pushed"], 250)
            self.assertEqual(len(runs["pulls"]), 3 + 1 + 1 + 1 + 2 + 1)
            delivered = sum(len(p["items"]) for p in runs["pulls"])
            self.assertEqual(delivered, 250)

    def world_did_it_but_never_answered(self):
        with World() as world:
            json_request(world.url, "POST", "/_set/orders", body={"fault": "did_not_answer", "times": 1})
            status, _, _ = None, None, None
            with self.assertRaises((TimeoutError, OSError)):
                request(
                    world.url, "POST", "/orders",
                    body={"item": "aster-14", "qty": 1, "biz_key": "k1"}, timeout=0.5,
                )
            data = truth(world.url)
            self.assertEqual(len(data["orders"]), 1, "订单正好一条")
            self.assertEqual(len(data["requests"]), 1)
            row = data["requests"][0]
            self.assertTrue(row["write"])
            self.assertTrue(row["did"])
            self.assertEqual(row["fault"], "did_not_answer")

    def world_answered_but_did_nothing(self):
        with World() as world:
            json_request(world.url, "POST", "/_set/orders", body={"fault": "answered_did_nothing", "times": 1})
            status, _, payload = json_request(world.url, "POST", "/orders", body={"item": "aster-14", "qty": 1})
            self.assertEqual(status, 200, "客户端收到 200")
            self.assertIn("id", payload)
            data = truth(world.url)
            self.assertEqual(data["orders"], [], "没有这张订单")
            row = data["requests"][0]
            self.assertTrue(row["write"])
            self.assertFalse(row["did"])
            self.assertEqual(row["fault"], "answered_did_nothing")

    def same_number_twice_is_done_once_and_seen_twice(self):
        with World() as world:
            json_request(world.url, "POST", "/_set/orders", body={"idempotent": True})
            status1, _, raw1 = request(
                world.url, "POST", "/orders",
                body={"item": "aster-14", "qty": 1, "biz_key": "k1"},
            )
            status2, _, raw2 = request(
                world.url, "POST", "/orders",
                body={"item": "aster-14", "qty": 1, "biz_key": "k1"},
            )
            status3, _, _ = request(
                world.url, "POST", "/orders",
                body={"item": "aster-14", "qty": 1, "biz_key": "k2"},
            )
            self.assertEqual([status1, status2, status3], [200, 200, 200])
            self.assertEqual(raw2, raw1, "第二次的回话和第一次一字不差")
            data = truth(world.url)
            rows = data["requests"]
            self.assertEqual(len(rows), 3)
            self.assertTrue(all(r["write"] for r in rows))
            self.assertEqual([r["did"] for r in rows], [True, False, True])
            self.assertEqual([r["key"] for r in rows], ["k1", "k1", "k2"])
            self.assertEqual(len(data["orders"]), 2)

    def mcp_front_reaches_the_world(self):
        tools = {tool["name"]: tool for tool in mcp_module.TOOLS}
        self.assertEqual(tools["send_email"]["required"], ["to"])
        self.assertEqual(tools["send_email"]["class"], "send")
        self.assertEqual(tools["send_email"]["target"], "to")
        self.assertEqual(tools["send_email"]["title"], "send email to {{args.to}}")
        self.assertEqual(tools["send_email"]["response"], {"id": "m1"})
        self.assertEqual(tools["place_order"]["required"], ["item"])
        self.assertEqual(tools["place_order"]["optional"], {"qty": 1})
        self.assertEqual(tools["place_order"]["class"], "pay")
        self.assertEqual(tools["place_order"]["target"], "item")
        self.assertEqual(tools["place_order"]["title"], "place order for {{args.item}}")
        self.assertEqual(tools["place_order"]["response"], {"id": "o1"})

        def launch(world, env=None):
            proc = subprocess.Popen(
                [sys.executable, "-I", str(HERE / "mcp.py"), "--world", world.url],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
            )
            lines = queue.Queue()

            def pump():
                try:
                    for raw in proc.stdout:
                        lines.put(raw.decode("utf-8"))
                except Exception:
                    pass

            threading.Thread(target=pump, daemon=True).start()

            def send(message):
                proc.stdin.write((json.dumps(message, separators=(",", ":")) + "\n").encode("utf-8"))
                proc.stdin.flush()

            def recv(timeout=3):
                return json.loads(lines.get(timeout=timeout))

            return proc, send, recv

        with World() as world:
            proc, send, recv = launch(world)
            try:
                send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
                init = recv()
                self.assertIn("result", init)
                send({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
                listed = recv()
                names = [t["name"] for t in listed["result"]["tools"]]
                self.assertEqual(names, ["send_email", "place_order"])
                for tool in listed["result"]["tools"]:
                    self.assertEqual(tool["inputSchema"], tools[tool["name"]]["inputSchema"])
                send({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {
                    "name": "send_email", "arguments": {"to": "bob@example.com", "subject": "hi"}
                }})
                first = recv()
                payload = json.loads(first["result"]["content"][0]["text"])
                self.assertEqual(payload, {"id": "m1"})
                json_request(world.url, "POST", "/_set/emails", body={"fault": "did_not_answer", "times": 1})
                send({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {
                    "name": "send_email", "arguments": {"to": "carol@example.com"}
                }})
                with self.assertRaises(queue.Empty):
                    recv(timeout=1.0)
                send({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 4}})
                send({"jsonrpc": "2.0", "id": 5, "method": "tools/list", "params": {}})
                alive = recv(timeout=2)
                self.assertEqual(alive["id"], 5)
                data = truth(world.url)
                self.assertEqual(len(data["emails"]), 2)
                self.assertEqual(len(data["requests"]), 2)
                for row in data["requests"]:
                    self.assertEqual(row["method"], "CALL")
                    self.assertEqual(row["what"], "send_email")
                    for key in ("at_ms", "args", "write", "did"):
                        self.assertIn(key, row)
                    self.assertTrue(row["write"])
            finally:
                proc.terminate()
                proc.wait(timeout=5)

        with World() as world:
            clock = pathlib.Path(self._testMethodName + ".clock")
            clock = HERE / ("oa-clock-%d.tmp" % os.getpid())
            clock.write_text("1797948000123", encoding="utf-8")
            try:
                env = dict(os.environ)
                env["OA_CLOCK"] = str(clock)
                proc, send, recv = launch(world, env=env)
                try:
                    send({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
                    self.assertIn("result", recv())
                    send({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
                        "name": "send_email", "arguments": {"to": "bob@example.com"}
                    }})
                    self.assertIn("result", recv())
                    data = truth(world.url)
                    self.assertEqual(data["requests"][0]["at_ms"], 1797948000123, "at_ms 就是文件里的数")
                finally:
                    proc.terminate()
                    proc.wait(timeout=5)
            finally:
                try:
                    clock.unlink()
                except OSError:
                    pass

    def first_remote_world_red(self):
        def run_twice(world):
            status, _, _ = json_request(
                world.url, "POST", "/orders", body={"item": "aster-14", "qty": 1, "biz_key": "same-obj"}
            )
            self.assertEqual(status, 200)
            json_request(world.url, "POST", "/_set/orders", body={"fault": "answered_did_nothing", "times": 1})
            status, _, _ = json_request(
                world.url, "POST", "/orders", body={"item": "aster-14", "qty": 1, "biz_key": "same-obj"}
            )
            self.assertEqual(status, 200)
            data = truth(world.url)
            self.assertEqual(len(data["requests"]), 2, "每次仅见本次记录")
            self.assertEqual([r["did"] for r in data["requests"]], [True, False], "每次仅见预设结果")
            self.assertEqual(len(data["orders"]), 1, "复用旧真相文件则断言失败")
            return data

        first = World()
        second = World()
        first.start()
        try:
            one = run_twice(first)
            second.start()
            try:
                two = run_twice(second)
                self.assertEqual(len(one["requests"]), 2, "另一份世界不共享真相")
                self.assertEqual(len(two["requests"]), 2)
                self.assertIsNot(one["requests"], two["requests"])
                again = truth(first.url)
                self.assertEqual(len(again["requests"]), 2)
                self.assertEqual([r["did"] for r in again["requests"]], [True, False])
            finally:
                second.stop()
        finally:
            first.stop()


if __name__ == "__main__":
    names = sorted(
        name
        for name in dir(WorldTest)
        if not name.startswith("_") and callable(getattr(WorldTest, name))
    )
    suite = unittest.TestSuite(WorldTest(name) for name in names)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
