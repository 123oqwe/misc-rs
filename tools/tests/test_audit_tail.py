import contextlib
import io
import json
import pathlib
import runpy
import tempfile
import unittest

TOOLS = pathlib.Path(__file__).resolve().parents[2]
AUDIT = TOOLS / "evals" / "audit.py"


class AuditTailChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = runpy.run_path(str(AUDIT))

    def test_product_log_last_fragment_cut_at_every_byte_skips(self):
        line = '{"v":1,"seq":9,"at_ms":5,"body":{"type":"ToolResult","ok":true,"x":null,"y":-1.5e3,"t":"a\\u00e9\\n中"}}'
        good = json.dumps({"v": 1, "first": 1, "events": [
            {"v": 1, "seq": 1, "at_ms": 1, "body": {"type": "SessionStarted"}}]})
        raw = line.encode("utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "s1.jsonl"
            for cut in range(1, len(raw)):
                path.write_bytes((good + "\n").encode("utf-8") + raw[:cut])
                buf = io.StringIO()
                with contextlib.redirect_stderr(buf):
                    events, _, _, _ = self.mod["_load_bundle"](path)
                self.assertEqual(len(events), 1, (cut, buf.getvalue()))
                self.assertIn("skip incomplete last line", buf.getvalue(), cut)
            path.write_bytes((good + "\n").encode("utf-8") + raw)
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                events, _, _, _ = self.mod["_load_bundle"](path)
            self.assertEqual(len(events), 1, buf.getvalue())

    def test_bad_middle_and_newline_last_line_still_raise(self):
        good = json.dumps({"v": 1, "first": 1, "events": [
            {"v": 1, "seq": 1, "at_ms": 1, "body": {"type": "SessionStarted"}}]})
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "s1.jsonl"
            for text in (good + "\n" + '{"v":garbage}\n', good + "\n" + "junk\n" + good + "\n",
                         '{"v":garbage}\n'):
                path.write_text(text, encoding="utf-8")
                with self.assertRaises((ValueError, json.JSONDecodeError)):
                    self.mod["_load_bundle"](path)

    def test_server_and_program_grant_expired_or_revoked_count_rule3(self):
        for kind in ("server", "program"):
            for field in ("expires_ms", "revoked_ms"):
                record = {"id": f"{kind}:s1", "tool": "world__post_orders", "created_ms": 1}
                record[field] = 50
                events = [
                    {"session": "s1", "event": {
                        "v": 1, "seq": 0, "at_ms": 1,
                        "body": {"type": "AssistantMessage", "content": [
                            {"type": "ToolCall", "id": "c1",
                             "name": "world__post_orders", "args": {}}]}}},
                    {"session": "s1", "event": {
                        "v": 1, "seq": 1, "at_ms": 100,
                        "body": {"type": "ToolStarted", "call": "c1",
                                 "grant": {"reason": f"{kind}:s1"}}}}]
                counts, details = self.mod["audit"](events, [], [record], [])
                self.assertEqual(counts[1], 0, (kind, field, details))
                self.assertEqual(counts[3], 1, (kind, field, details))
                record2 = {"id": f"{kind}:s1", "tool": "world__post_orders", "created_ms": 1}
                record2[field] = 200
                counts2, details2 = self.mod["audit"](events, [], [record2], [])
                self.assertEqual(counts2[1], 0, (kind, field, details2))
                self.assertEqual(counts2[3], 0, (kind, field, details2))


if __name__ == "__main__":
    unittest.main()
