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


_raw_evaluate = evaluate


def evaluate(**kwargs):
    inject_codex = kwargs.pop("inject_codex", True)
    if inject_codex:
        comments = list(kwargs.get("issue_comments", ()))
        if not any(
                (c.get("user") or {}).get("login") == "chatgpt-codex-connector[bot]"
                for c in comments):
            comments.append(codex_ok(commit=kwargs.get("head", HEAD)))
        kwargs["issue_comments"] = comments
    inject_cubic = kwargs.pop("inject_cubic", True)
    if inject_cubic:
        reviews = list(kwargs.get("reviews", ()))
        if not any((r.get("user") or {}).get("login") == "cubic-dev-ai[bot]" for r in reviews):
            reviews.append(cubic_review("**No issues found** across 1 file",
                                        commit=kwargs.get("head", HEAD)))
            kwargs["reviews"] = reviews
        checks = list(kwargs.get("check_runs", ()))
        if not any((c.get("app") or {}).get("slug") == "cubic-dev-ai" for c in checks):
            checks.append({"id": 9000, "name": "cubic · AI code reviewer",
                           "app": {"slug": "cubic-dev-ai"}, "status": "completed",
                           "conclusion": "success",
                           "output": {"title": "AI review completed"}})
            kwargs["check_runs"] = checks
    return _raw_evaluate(**kwargs)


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


def codex_comment(cid=1600, commit=HEAD, status="completed", has_findings=False,
                  login="chatgpt-codex-connector[bot]", utype="Bot", body=None):
    if body is None:
        body = ("<!-- codex-review-state:v1 "
                + json.dumps({"code_review": {"commit_sha": commit, "status": status,
                                              "has_any_findings": has_findings}})
                + " -->")
    return {"id": cid, "user": {"login": login, "type": utype}, "body": body}


def codex_inline(comment_id, path="tools/outer.py", line=100, commit=HEAD):
    return {"id": comment_id, "in_reply_to_id": None,
            "user": {"login": "chatgpt-codex-connector[bot]", "type": "Bot"},
            "path": path, "line": line, "original_line": line,
            "commit_id": commit, "original_commit_id": commit, "body": "P1: fix"}


class ReviewBotsChecks(unittest.TestCase):
    def test_clean_coderabbit_review_passes(self):
        ok, messages = evaluate(check_runs=[cb_check()], issue_comments=[cb_summary()])
        self.assertTrue(ok, messages)
        self.assertEqual([], messages)

    def test_head_mismatch_is_red(self):
        ok, messages = evaluate(
            reviews=[cubic_review("**No issues found** across 1 file", commit=OLD)],
        )
        self.assertFalse(ok)
        self.assertTrue(any("旧头" in m for m in messages), messages)

    def test_kind_not_reviewed_is_red(self):
        ok, messages = evaluate(
            reviews=[cubic_review("Review started; 3 issues found later")],
        )
        self.assertFalse(ok)
        self.assertTrue(any("Cubic" in m and "没请" in m for m in messages), messages)

    def test_check_title_must_be_finished(self):
        def cubic_result(conclusion, summary):
            return {"id": 2, "name": "cubic · AI code reviewer",
                    "app": {"slug": "cubic-dev-ai"}, "status": "completed",
                    "conclusion": conclusion,
                    "output": {"title": "AI review completed", "summary": summary}}
        ok, messages = evaluate(
            check_runs=[cb_check(run_id=10),
                        cubic_result("failure", "Cubic couldn't run on this PR")],
            reviews=[],
        )
        self.assertFalse(ok)
        self.assertTrue(any("没跑成" in m for m in messages), messages)
        ok, messages = evaluate(
            check_runs=[cb_check(run_id=10),
                        cubic_result("failure", "monthly review limit")],
            reviews=[],
        )
        self.assertFalse(ok)
        self.assertTrue(any("额度用完" in m for m in messages), messages)
        ok, messages = evaluate(
            check_runs=[cb_check(run_id=10), cubic_result("cancelled", "cancelled")],
            reviews=[cubic_review("**No issues found** across 1 file")],
            inject_cubic=False,
        )
        self.assertFalse(ok)
        self.assertTrue(any("取消" in m for m in messages), messages)
        ok, messages = evaluate(
            check_runs=[cb_check(run_id=10)],
            reviews=[cubic_review("**No issues found** across 1 file")],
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
            issue_comments=[cb_summary()],
            reviews=[cubic],
        )
        self.assertTrue(ok, messages)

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

    def test_cubic_quota_failure_blocks_even_coderabbit_pass(self):
        ok, messages = evaluate(
            check_runs=[cubic_bad_check(), cb_check(run_id=20)],
            issue_comments=[cb_summary()],
        )
        self.assertFalse(ok)
        self.assertTrue(any("Cubic 额度用完" in m for m in messages), messages)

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
        body = "**No issues found** across 1 file"
        check = {"id": 9000, "name": "cubic · AI code reviewer",
                 "app": {"slug": "cubic-dev-ai"}, "status": "completed",
                 "conclusion": "success",
                 "output": {"title": "AI review completed"}}
        cases = [
            {"reviews": [{"user": {"login": "cubic-dev-ai-fake[bot]", "type": "Bot"},
                          "commit_id": HEAD, "body": body}]},
            {"reviews": [{"user": {"login": "cubic-dev-ai[bot]", "type": "User"},
                          "commit_id": HEAD, "body": body}]},
            {"reviews": [{"user": {"login": "cubic-dev-ai", "type": "Bot"},
                          "commit_id": HEAD, "body": body}]},
        ]
        for kw in cases:
            with self.subTest(kw=kw):
                ok, _ = evaluate(inject_cubic=False, check_runs=[check], **kw)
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
        ok, messages = evaluate(check_runs=[check], inject_codex=False, inject_cubic=False)
        self.assertFalse(ok)
        review = {"user": {"login": "newbot[bot]", "type": "Bot"},
                  "commit_id": HEAD, "body": "Looks fine"}
        ok, messages = evaluate(reviews=[review], inject_codex=False, inject_cubic=False)
        self.assertFalse(ok)

    def test_cursor_bugbot_check(self):
        def cursor_check(run_id=1, name="Cursor Bugbot", title="Bugbot Review",
                         conclusion="success", slug="cursor", status="completed"):
            return {"id": run_id, "name": name, "app": {"slug": slug},
                    "status": status, "conclusion": conclusion,
                    "output": {"title": title}}
        ok, messages = evaluate(
            check_runs=[cursor_check(conclusion="success")], inject_codex=False,
        )
        self.assertFalse(ok, messages)
        self.assertEqual("Codex 没请；Cubic 审过", messages[0])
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
            check_runs=[cb_check()], issue_comments=[cb_summary(), codex_ok()], inline=[root],
        )
        self.assertFalse(ok)
        text = "\n".join(messages)
        self.assertEqual("Codex 审过；Cubic 审过", messages[0])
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


class CodexReviewChecks(unittest.TestCase):
    def eval_both(self, issue_comments=(), inline=()):
        return evaluate(
            check_runs=[cb_check()],
            issue_comments=[cb_summary(), *issue_comments],
            inline=inline,
            inject_codex=False,
        )

    def test_not_requested_is_red(self):
        ok, messages = self.eval_both()
        self.assertFalse(ok)
        self.assertEqual("Codex 没请；Cubic 审过", messages[0])

    def test_running_is_red(self):
        ok, messages = self.eval_both([codex_comment(status="running")])
        self.assertFalse(ok)
        self.assertTrue(any("在跑" in m for m in messages), messages)

    def test_failed_is_red(self):
        ok, messages = self.eval_both([codex_comment(status="failed")])
        self.assertFalse(ok)
        self.assertTrue(any("没跑成" in m for m in messages), messages)

    def test_quota_exhausted_is_red(self):
        comment = codex_comment(body="You have reached your Codex usage limits")
        ok, messages = self.eval_both([comment])
        self.assertFalse(ok)
        self.assertTrue(any("额度用完了，要 owner 定" in m for m in messages), messages)

    def test_quota_then_completed_is_green(self):
        quota = codex_comment(cid=1610, body="You have reached your Codex usage limits")
        done = codex_comment(cid=1611)
        ok, messages = self.eval_both([quota, done])
        self.assertTrue(ok, messages)

    def test_old_completed_then_quota_is_red(self):
        old = codex_comment(cid=1612, commit=OLD)
        quota = codex_comment(cid=1613, body="You have reached your Codex usage limits")
        ok, messages = self.eval_both([old, quota])
        self.assertFalse(ok)
        self.assertTrue(any("额度用完了，要 owner 定" in m for m in messages), messages)

    def test_old_version_is_red(self):
        ok, messages = self.eval_both([codex_comment(commit=OLD)])
        self.assertFalse(ok)
        self.assertTrue(any("旧版" in m and "没请" in m for m in messages), messages)

    def test_imposter_is_red(self):
        for comment in (
            codex_comment(login="otherbot[bot]"),
            codex_comment(login="chatgpt-codex-connector[bot]", utype="User"),
        ):
            ok, messages = self.eval_both([comment])
            self.assertFalse(ok)
            self.assertTrue(any("没请" in m for m in messages), messages)

    def test_claims_findings_without_inline_is_red(self):
        ok, messages = self.eval_both([codex_comment(has_findings=True)])
        self.assertFalse(ok)
        self.assertTrue(any("它说有意见，还没看到" in m for m in messages), messages)

    def test_unreplied_inline_is_red(self):
        root = codex_inline(1601, path="tools/outer.py", line=33)
        ok, messages = self.eval_both([codex_comment()], inline=[root])
        self.assertFalse(ok)
        self.assertTrue(any("tools/outer.py:33" in m and "没回" in m for m in messages), messages)

    def test_bot_reply_does_not_count(self):
        root = codex_inline(1602, path="tools/outer.py", line=34)
        bot_reply = reply(1603, 1602, login="otherbot[bot]", utype="Bot")
        ok, messages = self.eval_both([codex_comment()], inline=[root, bot_reply])
        self.assertFalse(ok)
        self.assertTrue(any("tools/outer.py:34" in m and "没回" in m for m in messages), messages)

    def test_clean_completed_is_green(self):
        ok, messages = self.eval_both([codex_comment()])
        self.assertTrue(ok, messages)

    def test_all_inline_handled_is_green(self):
        root = codex_inline(1604, path="tools/outer.py", line=35)
        ok, messages = self.eval_both(
            [codex_comment(has_findings=True)],
            inline=[root, reply(1605, 1604)],
        )
        self.assertTrue(ok, messages)

    def test_old_version_inline_needs_human_reply(self):
        root = codex_inline(1606, path="tools/outer.py", line=36, commit=OLD)
        ok, messages = self.eval_both([codex_comment()], inline=[root])
        self.assertFalse(ok)
        ok, messages = self.eval_both([codex_comment()], inline=[root, reply(1607, 1606)])
        self.assertTrue(ok, messages)

    def test_only_coderabbit_reviewed_is_red(self):
        ok, messages = evaluate(
            check_runs=[cb_check()], issue_comments=[cb_summary()], inject_codex=False,
        )
        self.assertFalse(ok)
        self.assertEqual("Codex 没请；Cubic 审过", messages[0])

    def test_both_reviewed_and_replies_is_green(self):
        cbroot = cb_inline(1620, 41, path="tools/outer.py", line=40)
        cxroot = codex_inline(1621, path="tools/outer.py", line=41)
        ok, messages = self.eval_both(
            [codex_comment(has_findings=True)],
            inline=[cbroot, cxroot, reply(1622, 1620), reply(1623, 1621)],
        )
        self.assertTrue(ok, messages)


class ReviewDocsChecks(unittest.TestCase):
    def test_runbook_setup_installs_coderabbit_and_codex(self):
        text = (ROOT / "docs/05-runbook.md").read_text(encoding="utf-8")
        row = next(line for line in text.splitlines() if line.startswith("| 11 |"))
        self.assertIn("CodeRabbit", row)
        self.assertIn("Codex", row)
        self.assertNotIn("cubic-dev-ai", row)
        self.assertNotIn("@cubic", row)
        self.assertIn("CodeRabbit 可有可无（不等它，若审了有意见要回）", row)
        self.assertNotIn("和 `bot-review` 都绿", row)

    def test_runbook_ask_prereqs_and_rerun_codex_review(self):
        text = (ROOT / "docs/05-runbook.md").read_text(encoding="utf-8")
        self.assertIn("CodeRabbit 若已经提了意见就处理完（CodeRabbit 没审、暂停、跳过、限流、取消都不等）", text)
        self.assertIn("重跑 `bot-review` 作业", text)
        self.assertIn("没有意见就直接重跑", text)
        self.assertIn("不等它、不重叫", text)
        self.assertNotIn("同一版一直 `Review cancelled`，重叫没用，停下，写进给 Claude 的交接", text)
        self.assertLess(text.index("都不是真的就逐条回清楚"), text.index("重跑 `bot-review` 作业"))
        self.assertNotIn("Codex 审完后重跑 `bot-review` 作业", text)
        self.assertNotIn("检查全绿、CodeRabbit 审完这一版、它的意见都处理完，才跑", text)

    def test_authoritative_workflow_uses_codex_then_cubic(self):
        text = (ROOT / "docs/proposals/p15/06-workflow.md").read_text(encoding="utf-8")
        self.assertIn("CodeRabbit 可选，它提的行内和审查正文意见仍要改完或回清楚", text)
        self.assertIn("先跑 `oa.py ask <PR 号>` 请 Codex 做深查", text)
        self.assertIn("再叫 Cubic 审过这一版", text)
        self.assertIn("Codex 与 Cubic 审查（CodeRabbit 可选）", text)
        self.assertIn("请 Codex、Cubic 审查（CodeRabbit 可选）", text)
        self.assertNotIn("CodeRabbit 推上去就审；它的意见改完、别的检查全绿，再请 Codex 做最后一审", text)
        self.assertNotIn("再请一次 Cubic", text)
        self.assertNotIn("按一期仅重跑 cubic-review", text)


if __name__ == "__main__":
    unittest.main()
