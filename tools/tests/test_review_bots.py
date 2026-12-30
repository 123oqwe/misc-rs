"""cubic-review 检查的 CodeRabbit 路径自测；用假的 api 喂数据，不联网。"""
import html
import json
import pathlib
import re
import textwrap
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
CI = ROOT / ".github/workflows/ci.yml"
HEAD = "a" * 40
BASE = "b" * 40
OLD = "c" * 40
PR = "12"


def ci_block():
    text = CI.read_text(encoding="utf-8")
    marker = "          def roots_for():\n"
    block = marker + text.split(marker, 1)[1].split("\n          deadline = ", 1)[0]
    return textwrap.dedent(block)


def run_script(check_runs=(), issue_comments=(), reviews=(), inline=(), head=HEAD):
    code = ci_block()

    def api(path):
        if f"pulls/{PR}/reviews" in path:
            return list(reviews)
        if f"pulls/{PR}/comments" in path:
            return list(inline)
        if f"issues/{PR}/comments" in path:
            return list(issue_comments)
        raise AssertionError(f"unexpected api path: {path}")

    def api_one(path):
        if f"commits/{head}/check-runs" in path:
            return {"check_runs": list(check_runs)}
        raise AssertionError(f"unexpected api_one path: {path}")

    env = {
        "re": re,
        "json": json,
        "html": html,
        "pr": PR,
        "head": head,
        "BOT": "cubic-dev-ai[bot]",
        "api": api,
        "api_one": api_one,
    }
    exec(code, env)
    return env


def evaluate(**kwargs):
    env = run_script(**kwargs)
    return env["evaluate"]()


def cb_check(run_id=20, title="Finished", status="completed", conclusion="success",
             slug="coderabbitai"):
    return {
        "id": run_id,
        "app": {"slug": slug},
        "status": status,
        "conclusion": conclusion,
        "output": {"title": title, "summary": "Result: Success - Review completed"},
    }


def cb_summary(covered=HEAD, kind="reviewed", login="coderabbitai[bot]", utype="Bot",
               comment_id=100):
    coverage = json.dumps({"sourceCommitId": HEAD, "coveredCommitId": covered, "kind": kind},
                          separators=(",", ":"))
    body = (
        "<!-- coderabbit-ai-generated:v1 -->\n\n"
        f"<!-- final_review_risk_coverage:{coverage} -->\n"
    )
    return {"id": comment_id, "user": {"login": login, "type": utype}, "body": body}


def cb_inline(comment_id, marker_num, commit=HEAD, path="tools/outer.py", line=100):
    marker = f"{marker_num:024x}"
    body = (
        "<!-- coderabbit-ai-generated:v1 -->\n\n"
        "**Minor** · **Data Integrity & Integration**\n\n"
        "**Validate the result file**\n\n"
        f"<!-- cr-comment:v1:{marker} -->"
    )
    return {
        "id": comment_id,
        "in_reply_to_id": None,
        "user": {"login": "coderabbitai[bot]", "type": "Bot"},
        "path": path,
        "line": line,
        "original_line": line,
        "commit_id": commit,
        "original_commit_id": commit,
        "body": body,
    }


def reply(comment_id, root_id, login="123oqwe", utype="User", body="fixed"):
    return {
        "id": comment_id,
        "in_reply_to_id": root_id,
        "user": {"login": login, "type": utype},
        "body": body,
    }


def cb_review(items, commit=HEAD, login="coderabbitai[bot]", utype="Bot", review_id=200):
    lis = []
    for marker, title in items:
        lis.append(
            f"<li><div><strong>{title}</strong></div>"
            f"<div><code>tools/outer.py</code>, lines <code>1</code></div>"
            f"<!-- cr-comment:v1:{marker} --></li>"
        )
    body = (
        "<!-- coderabbit-ai-generated:v1 -->\n\n"
        "## Review comments\n\n#### Outside diff comments: 2\n\n"
        "<ol>" + "".join(lis) + "</ol>"
    )
    return {"id": review_id, "user": {"login": login, "type": utype},
            "commit_id": commit, "state": "COMMENTED", "body": body}


def cubic_review(body, commit=HEAD):
    return {
        "user": {"login": "cubic-dev-ai[bot]", "type": "Bot"},
        "commit_id": commit,
        "body": body,
    }


def cubic_inline(comment_id, path="tools/outer.py", line=10, commit=HEAD):
    return {
        "id": comment_id,
        "in_reply_to_id": None,
        "user": {"login": "cubic-dev-ai[bot]", "type": "Bot"},
        "path": path,
        "line": line,
        "original_line": line,
        "commit_id": commit,
        "original_commit_id": commit,
        "body": "P2: something is wrong",
    }


def cubic_bad_check():
    return {
        "id": 1,
        "app": {"slug": "cubic-dev-ai"},
        "status": "completed",
        "conclusion": "failure",
        "output": {"summary": "monthly usage limit reached"},
    }


def codex_ok(comment_id=900, commit=HEAD, has_findings=False):
    body = ("<!-- codex-review-state:v1 "
            + json.dumps({"code_review": {"commit_sha": commit, "status": "completed",
                                          "has_any_findings": has_findings}})
            + " -->")
    return {"id": comment_id,
            "user": {"login": "chatgpt-codex-connector[bot]", "type": "Bot"},
            "body": body}


class ReviewBotsChecks(unittest.TestCase):
    def test_clean_coderabbit_review_passes(self):
        ok, messages = evaluate(check_runs=[cb_check()], issue_comments=[cb_summary()])
        self.assertTrue(ok, messages)
        self.assertEqual([], messages)

    def test_head_mismatch_is_red(self):
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary(covered="d" * 40)],
        )
        self.assertFalse(ok)
        self.assertTrue(any("coveredCommitId" in m for m in messages), messages)

    def test_kind_not_reviewed_is_red(self):
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary(kind="light")],
        )
        self.assertFalse(ok)
        self.assertTrue(any("kind" in m and "reviewed" in m for m in messages), messages)

    def test_check_title_must_be_finished(self):
        for title in ("Skipped", "Review rate limited", "Failed"):
            with self.subTest(title=title):
                ok, messages = evaluate(
                    check_runs=[cb_check(run_id=10), cb_check(run_id=20, title=title)],
                    issue_comments=[cb_summary()],
                )
                self.assertFalse(ok)
                self.assertTrue(any("Finished" in m for m in messages), messages)
        ok, messages = evaluate(
            check_runs=[cb_check(run_id=10), cb_check(run_id=30)],
            issue_comments=[cb_summary()],
        )
        self.assertTrue(ok, messages)

    def test_inline_comments_need_human_replies(self):
        inline = [
            cb_inline(500 + i, i + 1, path="tools/outer.py", line=1131 + i)
            for i in range(8)
        ]
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary()],
            inline=inline,
        )
        self.assertFalse(ok)
        self.assertTrue(any("行内" in m and "tools/outer.py:1131" in m for m in messages),
                        messages)
        partial = [reply(600 + i, 500 + i) for i in range(7)]
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary()],
            inline=inline + partial,
        )
        self.assertFalse(ok)
        self.assertTrue(any("tools/outer.py:1138" in m for m in messages), messages)
        offset = [reply(600 + i, 500 + i) for i in range(8)]
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary()],
            inline=inline + offset,
        )
        self.assertTrue(ok, messages)

    def test_bot_reply_does_not_count(self):
        root = cb_inline(501, 7, path="tools/outer.py", line=42)
        self_reply = reply(601, 501, login="coderabbitai[bot]", utype="Bot", body="thanks")
        other_bot = reply(602, 501, login="coderabbitai-fake[bot]", utype="Bot", body="ok")
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary()],
            inline=[root, self_reply, other_bot],
        )
        self.assertFalse(ok)
        self.assertTrue(any("tools/outer.py:42" in m for m in messages), messages)
        human = reply(603, 501, login="123oqwe", utype="User", body="已改")
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary()],
            inline=[root, self_reply, other_bot, human],
        )
        self.assertTrue(ok, messages)

    def test_outside_diff_needs_human_pr_comment_with_result(self):
        first = "40e7b1714f0c4b63d300ac1d"
        second = "8976bee78a07b99dc077e05a"
        title1 = "Allow the supported task-only by additions."
        title2 = "Refresh the results after committing the completed skeleton."
        review = cb_review([(first, title1), (second, title2)])
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary()],
            reviews=[review],
        )
        self.assertFalse(ok)
        out = "；".join(messages)
        self.assertIn(f"cr-comment:v1:{first}", out)
        self.assertIn(title1, out)
        self.assertIn(f"cr-comment:v1:{second}", out)
        self.assertIn(title2, out)

        no_result = {
            "id": 110,
            "user": {"login": "123oqwe", "type": "User"},
            "body": f"cr-comment:v1:{first}   ",
        }
        bot_note = {
            "id": 111,
            "user": {"login": "coderabbitai[bot]", "type": "Bot"},
            "body": f"cr-comment:v1:{first} fixed",
        }
        one_done = {
            "id": 112,
            "user": {"login": "123oqwe", "type": "User"},
            "body": f"cr-comment:v1:{first} 不改：测试要守着这条",
        }
        two_done = {
            "id": 113,
            "user": {"login": "123oqwe", "type": "User"},
            "body": f"cr-comment:v1:{second} fixed",
        }
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary(), bot_note, two_done],
            reviews=[review],
        )
        self.assertFalse(ok)
        self.assertTrue(any(first in m for m in messages), messages)
        self.assertFalse(any(second in m for m in messages), messages)
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary(), no_result, bot_note, one_done],
            reviews=[review],
        )
        self.assertFalse(ok)
        self.assertTrue(any(second in m for m in messages), messages)
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary(), one_done, two_done],
            reviews=[review],
        )
        self.assertTrue(ok, messages)

    def test_outside_marker_result_is_bounded_and_not_backtick(self):
        first = "40e7b1714f0c4b63d300ac1d"
        second = "8976bee78a07b99dc077e05a"
        title1 = "Allow the supported task-only by additions."
        title2 = "Refresh the results after committing the completed skeleton."
        review = cb_review([(first, title1), (second, title2)])
        backtick_only = {
            "id": 120,
            "user": {"login": "123oqwe", "type": "User"},
            "body": f"`cr-comment:v1:{first}`",
        }
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary(), backtick_only],
            reviews=[review],
        )
        self.assertFalse(ok)
        self.assertTrue(any(first in m for m in messages), messages)
        only_second = {
            "id": 121,
            "user": {"login": "123oqwe", "type": "User"},
            "body": f"cr-comment:v1:{first}\ncr-comment:v1:{second} fixed",
        }
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary(), only_second],
            reviews=[review],
        )
        self.assertFalse(ok)
        self.assertTrue(any(first in m for m in messages), messages)
        self.assertFalse(any(second in m for m in messages), messages)
        both = {
            "id": 122,
            "user": {"login": "123oqwe", "type": "User"},
            "body": f"`cr-comment:v1:{first}` fixed\ncr-comment:v1:{second} fixed",
        }
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary(), both],
            reviews=[review],
        )
        self.assertTrue(ok, messages)

    def test_cubic_head_root_without_review_blocks_coderabbit_pass(self):
        root = cubic_inline(710, path="tools/outer.py", line=12)
        for reviews in ([], [cubic_review("Review started; 3 issues found later")]):
            with self.subTest(reviews=reviews):
                ok, messages = evaluate(
                    check_runs=[cb_check()],
                    issue_comments=[cb_summary()],
                    reviews=reviews,
                    inline=[root],
                )
                self.assertFalse(ok)
                self.assertTrue(any("Cubic" in m and "tools/outer.py:12" in m for m in messages),
                                messages)

    def test_failed_coderabbit_check_does_not_erase_head_findings(self):
        cubic = cubic_review("**No issues found** across 1 file")
        root = cb_inline(530, 12, path="tools/outer.py", line=99)
        failed = [cb_check(title="Failed", conclusion="failure")]
        ok, messages = evaluate(
            check_runs=failed,
            issue_comments=[cb_summary()],
            reviews=[cubic],
            inline=[root],
        )
        self.assertFalse(ok)
        self.assertTrue(any("tools/outer.py:99" in m for m in messages), messages)
        ok, messages = evaluate(
            check_runs=failed,
            issue_comments=[cb_summary(), codex_ok()],
            reviews=[cubic],
        )
        self.assertFalse(ok)
        self.assertTrue(any("CodeRabbit 没审" in m for m in messages), messages)

    def test_failed_coderabbit_check_keeps_head_outside_finding(self):
        marker = "40e7b1714f0c4b63d300ac1d"
        title = "Allow the supported task-only by additions."
        cubic = cubic_review("**No issues found** across 1 file")
        ok, messages = evaluate(
            check_runs=[cb_check(title="Failed", conclusion="failure")],
            issue_comments=[cb_summary()],
            reviews=[cubic, cb_review([(marker, title)])],
        )
        self.assertFalse(ok)
        self.assertTrue(any(marker in m and title in m for m in messages), messages)

    def test_old_version_inline_comment_still_needs_reply(self):
        root = cb_inline(510, 9, commit=OLD, path="tools/outer.py", line=77)
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary()],
            inline=[root],
        )
        self.assertFalse(ok)
        self.assertTrue(any("tools/outer.py:77" in m for m in messages), messages)
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary()],
            inline=[root, reply(610, 510)],
        )
        self.assertTrue(ok, messages)

    def test_cubic_quota_failure_does_not_block_coderabbit(self):
        ok, messages = evaluate(
            check_runs=[cubic_bad_check(), cb_check(run_id=20)],
            issue_comments=[cb_summary()],
        )
        self.assertTrue(ok, messages)

    def test_cubic_unresolved_comments_block_coderabbit_pass(self):
        review = cubic_review("**1 issue found** across 2 files")
        root = cubic_inline(700, path="tools/outer.py", line=10)
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary()],
            reviews=[review],
            inline=[root],
        )
        self.assertFalse(ok)
        self.assertTrue(any("Cubic" in m and "tools/outer.py:10" in m for m in messages),
                        messages)
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary()],
            reviews=[review],
            inline=[root, reply(701, 700)],
        )
        self.assertTrue(ok, messages)

    def test_coderabbit_unresolved_blocks_cubic_pass(self):
        review = cubic_review("**No issues found** across 1 file")
        root = cb_inline(520, 11, path="tools/outer.py", line=88)
        ok, messages = evaluate(
            check_runs=[cubic_bad_check(), cb_check()],
            issue_comments=[cb_summary()],
            reviews=[review],
            inline=[root],
        )
        self.assertFalse(ok)
        self.assertTrue(any("CodeRabbit" in m and "tools/outer.py:88" in m for m in messages),
                        messages)

    def test_other_bot_claiming_name_is_red(self):
        cases = [
            {"check_runs": [cb_check(slug="coderabbitai-fake")],
             "issue_comments": [cb_summary()]},
            {"check_runs": [cb_check()],
             "issue_comments": [cb_summary(login="coderabbitai-fake[bot]")]},
            {"check_runs": [cb_check()],
             "issue_comments": [cb_summary(utype="User")]},
        ]
        for kw in cases:
            with self.subTest(kw=kw):
                ok, _ = evaluate(**kw)
                self.assertFalse(ok)


class BotReviewTableChecks(unittest.TestCase):
    def test_unknown_bot_inline_comment_needs_human_reply(self):
        root = {
            "id": 901, "in_reply_to_id": None,
            "user": {"login": "otherbot[bot]", "type": "Bot"},
            "path": "tools/other.py", "line": 12, "original_line": 12,
            "commit_id": HEAD, "original_commit_id": HEAD, "body": "P2: check this",
        }
        ok, messages = evaluate(
            check_runs=[cb_check()], issue_comments=[cb_summary(), codex_ok()], inline=[root],
        )
        self.assertFalse(ok)
        self.assertTrue(any("tools/other.py:12" in m for m in messages), messages)
        ok, messages = evaluate(
            check_runs=[cb_check()], issue_comments=[cb_summary(), codex_ok()],
            inline=[root, reply(902, 901)],
        )
        self.assertTrue(ok, messages)

    def test_only_unknown_bot_reviewed_is_red(self):
        check = {"id": 5, "app": {"slug": "newbot"}, "status": "completed",
                 "conclusion": "success", "output": {"title": "Finished"}}
        ok, messages = evaluate(check_runs=[check])
        self.assertFalse(ok)
        review = {"user": {"login": "newbot[bot]", "type": "Bot"},
                  "commit_id": HEAD, "body": "Looks fine"}
        ok, messages = evaluate(reviews=[review])
        self.assertFalse(ok)

    def test_codex_review_marker(self):
        def marker(commit=HEAD, status="completed"):
            return ("<!-- codex-review-state:v1 "
                    + json.dumps({"code_review": {"commit_sha": commit, "status": status}})
                    + " -->")
        user = {"login": "chatgpt-codex-connector[bot]", "type": "Bot"}
        good = {"id": 1101, "user": user, "body": marker()}
        ok, messages = evaluate(
            check_runs=[cb_check()], issue_comments=[cb_summary(), good],
        )
        self.assertTrue(ok, messages)
        for body in (marker(commit=OLD), marker(status="in_progress"),
                     "You have reached your Codex usage limits",
                     marker() + "\nYou have reached your Codex usage limits"):
            ok, messages = evaluate(
                check_runs=[cb_check()],
                issue_comments=[cb_summary(), {"id": 1102, "user": user, "body": body}],
            )
            self.assertFalse(ok, body)

    def test_cursor_bugbot_check(self):
        def cursor_check(run_id=1, name="Cursor Bugbot", title="Bugbot Review",
                         conclusion="success", slug="cursor", status="completed"):
            return {"id": run_id, "name": name, "app": {"slug": slug},
                    "status": status, "conclusion": conclusion,
                    "output": {"title": title}}
        ok, messages = evaluate(check_runs=[cursor_check(conclusion="success")])
        self.assertFalse(ok, messages)
        self.assertEqual("CodeRabbit 没审；Codex 没审", messages[0])
        neutral_root = {"id": 1402, "in_reply_to_id": None,
                        "user": {"login": "cursor[bot]", "type": "Bot"},
                        "path": "tools/outer.py", "line": 21, "original_line": 21,
                        "commit_id": HEAD, "original_commit_id": HEAD, "body": "P2: edge case"}
        for check, inline in (
            (cursor_check(conclusion="success"), []),
            (cursor_check(run_id=2, conclusion="neutral"), [neutral_root, reply(1403, 1402)]),
        ):
            ok, messages = evaluate(
                check_runs=[check, cb_check()], issue_comments=[cb_summary(), codex_ok()],
                inline=inline,
            )
            self.assertTrue(ok, messages)
        for bad in (
            cursor_check(title="Error"),
            cursor_check(conclusion="failure"),
            cursor_check(name="Cursor Automation: review"),
            cursor_check(slug="other"),
        ):
            ok, messages = evaluate(
                check_runs=[bad, cb_check()], issue_comments=[cb_summary(), codex_ok()],
            )
            self.assertTrue(ok, bad)

    def test_unregistered_bot_summary_is_noticed_not_blocking(self):
        unknown_comment = {"id": 1201, "user": {"login": "otherbot[bot]", "type": "Bot"},
                           "body": "Unregistered bot summary"}
        unknown_review = {"user": {"login": "reviewbot[bot]", "type": "Bot"},
                          "commit_id": HEAD, "body": "Unregistered review body"}
        for kw in (
            {"check_runs": [cb_check()], "issue_comments": [cb_summary(), codex_ok(), unknown_comment]},
            {"check_runs": [cb_check()], "issue_comments": [cb_summary(), codex_ok()],
             "reviews": [unknown_review]},
        ):
            ok, messages = evaluate(**kw)
            self.assertTrue(ok, messages)
            self.assertTrue(any("还没登记" in m and "总评" in m for m in messages), messages)

    def test_human_inline_comment_is_not_a_bot_comment(self):
        root = cb_inline(531, 13, path="tools/outer.py", line=99)
        root["user"] = {"login": "123oqwe", "type": "User"}
        ok, messages = evaluate(
            check_runs=[cb_check()], issue_comments=[cb_summary(), codex_ok()], inline=[root],
        )
        self.assertTrue(ok, messages)

    def test_failure_names_reviewed_and_unhandled(self):
        root = {
            "id": 903, "in_reply_to_id": None,
            "user": {"login": "otherbot[bot]", "type": "Bot"},
            "path": "tools/other.py", "line": 3, "original_line": 3,
            "commit_id": HEAD, "original_commit_id": HEAD, "body": "fix",
        }
        ok, messages = evaluate(
            check_runs=[cb_check()], issue_comments=[cb_summary()], inline=[root],
        )
        self.assertFalse(ok)
        text = "\n".join(messages)
        self.assertIn("CodeRabbit 审过", text)
        self.assertIn("Codex 没审", text)
        self.assertIn("tools/other.py:3", text)

    def test_gate_accepts_both_display_names(self):
        import runpy
        g = runpy.run_path(str(ROOT / "tools" / "gate.py"))
        ci = CI.read_text(encoding="utf-8")
        table = g["route_table"](ci, "pull_request", False, {})
        self.assertIn("cubic-review", table)
        self.assertIn("bot-review", table)
        self.assertEqual(table["cubic-review"]["key"], "cubic-review")
        self.assertEqual(table["bot-review"]["key"], "cubic-review")
        self.assertEqual(table["cubic-review"]["runner"], table["bot-review"]["runner"])


class FindingsClaimChecks(unittest.TestCase):
    CODEX = {"login": "chatgpt-codex-connector[bot]", "type": "Bot"}

    def codex_marker(self, has_findings):
        return ("<!-- codex-review-state:v1 "
                + json.dumps({"code_review": {"commit_sha": HEAD, "status": "completed",
                                              "has_any_findings": has_findings}})
                + " -->")

    def test_codex_claims_findings_without_inline_is_red(self):
        comment = {"id": 1301, "user": self.CODEX, "body": self.codex_marker(True)}
        ok, messages = evaluate(
            check_runs=[cb_check()], issue_comments=[cb_summary(), comment],
        )
        self.assertFalse(ok)
        self.assertTrue(any("它说有意见，还没看到" in m for m in messages), messages)

    def test_codex_claims_findings_with_inline_is_green(self):
        comment = {"id": 1301, "user": self.CODEX, "body": self.codex_marker(True)}
        root = {"id": 1302, "in_reply_to_id": None, "user": self.CODEX,
                "path": "tools/outer.py", "line": 20, "original_line": 20,
                "commit_id": HEAD, "original_commit_id": HEAD,
                "body": "P1: missing test"}
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary(), comment], inline=[root, reply(1303, 1302)],
        )
        self.assertTrue(ok, messages)

    def test_cursor_bugbot_neutral_without_inline_is_red(self):
        check = {"id": 1401, "name": "Cursor Bugbot", "app": {"slug": "cursor"},
                 "status": "completed", "conclusion": "neutral",
                 "output": {"title": "Bugbot Review"}}
        ok, messages = evaluate(
            check_runs=[check, cb_check()], issue_comments=[cb_summary(), codex_ok()],
        )
        self.assertFalse(ok)
        self.assertTrue(any("它说有意见，还没看到" in m for m in messages), messages)

    def test_cursor_bugbot_neutral_with_inline_is_green(self):
        check = {"id": 1401, "name": "Cursor Bugbot", "app": {"slug": "cursor"},
                 "status": "completed", "conclusion": "neutral",
                 "output": {"title": "Bugbot Review"}}
        root = {"id": 1402, "in_reply_to_id": None,
                "user": {"login": "cursor[bot]", "type": "Bot"},
                "path": "tools/outer.py", "line": 21, "original_line": 21,
                "commit_id": HEAD, "original_commit_id": HEAD,
                "body": "P2: edge case"}
        ok, messages = evaluate(
            check_runs=[check, cb_check()], issue_comments=[cb_summary(), codex_ok()],
            inline=[root, reply(1403, 1402)],
        )
        self.assertTrue(ok, messages)


class BothBotsRequiredChecks(unittest.TestCase):
    CODEX = {"login": "chatgpt-codex-connector[bot]", "type": "Bot"}

    @staticmethod
    def codex_marker(commit=HEAD, has_findings=False):
        return ("<!-- codex-review-state:v1 "
                + json.dumps({"code_review": {"commit_sha": commit, "status": "completed",
                                              "has_any_findings": has_findings}})
                + " -->")

    def test_only_coderabbit_reviewed_is_red(self):
        ok, messages = evaluate(check_runs=[cb_check()], issue_comments=[cb_summary()])
        self.assertFalse(ok)
        self.assertEqual("CodeRabbit 审过；Codex 没审", messages[0])

    def test_only_codex_reviewed_is_red(self):
        comment = {"id": 1501, "user": self.CODEX, "body": self.codex_marker()}
        ok, messages = evaluate(issue_comments=[comment])
        self.assertFalse(ok)
        self.assertEqual("CodeRabbit 没审；Codex 审过", messages[0])

    def test_both_reviewed_and_opinions_replied_is_green(self):
        cbroot = cb_inline(1510, 31, path="tools/outer.py", line=50)
        cxroot = {"id": 1511, "in_reply_to_id": None, "user": self.CODEX,
                  "path": "tools/outer.py", "line": 51, "original_line": 51,
                  "commit_id": HEAD, "original_commit_id": HEAD, "body": "P1: edge"}
        comment = {"id": 1512, "user": self.CODEX, "body": self.codex_marker(has_findings=True)}
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary(), comment],
            inline=[cbroot, cxroot, reply(1513, 1510), reply(1514, 1511)],
        )
        self.assertTrue(ok, messages)

    def test_codex_old_version_is_red(self):
        comment = {"id": 1520, "user": self.CODEX, "body": self.codex_marker(commit=OLD)}
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary(), comment],
        )
        self.assertFalse(ok)
        self.assertEqual("CodeRabbit 审过；Codex 没审", messages[0])

    def test_codex_quota_exhausted_is_red_with_notice(self):
        comment = {"id": 1530, "user": self.CODEX,
                   "body": "You have reached your Codex usage limits"}
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary(), comment],
        )
        self.assertFalse(ok)
        self.assertEqual("CodeRabbit 审过；Codex 没审", messages[0])
        self.assertTrue(any("Codex 额度用完了，要 owner 定" in m for m in messages), messages)

    def test_status_line_comes_first_then_unhandled(self):
        root = cb_inline(1540, 32, path="tools/outer.py", line=60)
        ok, messages = evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary(), {"id": 1541, "user": self.CODEX, "body": self.codex_marker()}],
            inline=[root],
        )
        self.assertFalse(ok)
        self.assertEqual("CodeRabbit 审过；Codex 审过", messages[0])
        self.assertTrue(any("tools/outer.py:60" in m for m in messages[1:]), messages)


if __name__ == "__main__":
    unittest.main()
