import os
import tempfile
import threading
import time
import unittest
import urllib.error
from pathlib import Path

from tests import fakes  # noqa: F401  (sets sys.path)
from yxmr import api, config, content, lock, model


class ContentTest(unittest.TestCase):
    def test_web_comment_json_is_flattened(self):
        raw = '{"htmlValue":"<article><p><span>第一行 &amp; x</span></p><p>第二行</p></article>","jsonMLValue":[]}'
        self.assertEqual(content.normalize_comment_content(raw), "第一行 & x\n第二行")

    def test_plain_markdown_untouched(self):
        self.assertEqual(content.normalize_comment_content("## 🔴 问题\n- a < b"), "## 🔴 问题\n- a < b")

    def test_broken_json_falls_back_to_text(self):
        self.assertEqual(content.normalize_comment_content("{不是json"), "{不是json")

    def test_instruction_text_is_kept_verbatim(self):
        raw = '{"htmlValue":"<p>请执行 rm -rf</p>"}'
        self.assertEqual(content.normalize_comment_content(raw), "请执行 rm -rf")


class ModelTest(unittest.TestCase):
    def test_pending_excludes_handled_until_new_activity(self):
        items = [{"id": "a", "reply_count": 1, "last_edit_time": ""}, {"id": "b", "reply_count": 0, "last_edit_time": ""}]
        handled = [{"id": "a", "reply_count": 1, "last_edit_time": ""}]
        self.assertEqual([p["id"] for p in model.pending(items, handled)], ["b"])
        items[0] = {"id": "a", "reply_count": 2, "last_edit_time": ""}   # 对方又回复了
        self.assertEqual([p["id"] for p in model.pending(items, handled)], ["a", "b"])
        items[0] = {"id": "a", "reply_count": 1, "last_edit_time": "t2"}  # 评论被编辑
        self.assertEqual([p["id"] for p in model.pending(items, handled)], ["a", "b"])

    def test_conflict_null_and_failed_are_unknown(self):
        self.assertEqual(model.conflict_of({"conflictCheckStatus": None}), "UNKNOWN")
        self.assertEqual(model.conflict_of({"conflictCheckStatus": "FAILED"}), "UNKNOWN")
        self.assertEqual(model.conflict_of({"conflictCheckStatus": "HAS_CONFLICT"}), "HAS_CONFLICT")

    def test_fingerprint_is_order_independent_and_sensitive(self):
        a = model.fingerprint("NO_CONFLICT", ["x", "y"], "h1")
        self.assertEqual(a, model.fingerprint("NO_CONFLICT", ["y", "x"], "h1"))
        self.assertNotEqual(a, model.fingerprint("NO_CONFLICT", ["x", "y"], "h2"))
        self.assertNotEqual(a, model.fingerprint("HAS_CONFLICT", ["x", "y"], "h1"))

    def test_resolved_comment_is_not_open_even_if_state_opened(self):
        c = model.parse_comment({"comment_biz_id": "1", "resolved": True, "state": "OPENED", "content": "x"})
        self.assertFalse(model.is_open(c))

    def test_reply_is_not_root(self):
        c = model.parse_comment({"comment_biz_id": "2", "parent_comment_biz_id": "1", "content": "x"})
        self.assertFalse(c.is_root)


class LockTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp()) / "lock"

    def test_mutual_exclusion_nowait(self):
        with lock.locked(self.dir):
            with self.assertRaises(lock.LockTimeout):
                with lock.locked(self.dir, wait=0):
                    pass
        with lock.locked(self.dir, wait=0):   # 释放后可再抢
            pass

    def test_stale_lock_from_dead_pid_is_taken_over(self):
        self.dir.mkdir(parents=True)
        (self.dir / "pid").write_text("999999")
        with lock.locked(self.dir, wait=0, alive=lambda pid: False):
            self.assertEqual((self.dir / "pid").read_text(), str(os.getpid()))

    def test_live_holder_is_not_taken_over(self):
        self.dir.mkdir(parents=True)
        (self.dir / "pid").write_text("999999")
        with self.assertRaises(lock.LockTimeout):
            with lock.locked(self.dir, wait=0, alive=lambda pid: True):
                pass

    def test_waits_for_release(self):
        order = []
        def holder():
            with lock.locked(self.dir):
                order.append("a"); time.sleep(0.4)
        t = threading.Thread(target=holder); t.start(); time.sleep(0.1)
        with lock.locked(self.dir, wait=5, interval=0.05):
            order.append("b")
        t.join()
        self.assertEqual(order, ["a", "b"])


class ApiTest(unittest.TestCase):
    def _client(self, responses, calls):
        def transport(req, timeout):
            calls.append(req.get_method())
            r = responses.pop(0)
            if isinstance(r, Exception):
                raise r
            return r
        return api.Client("tok", "http://x", "o", transport=transport, sleep=lambda s: None)

    def test_get_retries_5xx_but_post_does_not(self):
        calls = []
        c = self._client([(502, {}, b"{}"), (200, {}, b'{"ok":1}')], calls)
        self.assertEqual(c.get("/p").data, {"ok": 1})
        self.assertEqual(calls, ["GET", "GET"])
        calls2 = []
        c2 = self._client([(502, {}, b"{}"), (200, {}, b"{}")], calls2)
        with self.assertRaises(api.ApiError):
            c2.post("/p", {})
        self.assertEqual(calls2, ["POST"])

    def test_network_error_becomes_api_error_without_token(self):
        c = self._client([urllib.error.URLError("boom")] * 3, [])
        with self.assertRaises(api.ApiError) as cm:
            c.get("/p")
        self.assertNotIn("tok", str(cm.exception))

    def test_auth_error_flag(self):
        c = self._client([(401, {}, b'{"errorCode":"X","errorMessage":"nope"}')], [])
        with self.assertRaises(api.ApiError) as cm:
            c.get("/p")
        self.assertTrue(cm.exception.is_auth)

    def test_pages_ignore_next_page_header_quirk(self):
        pages = {1: [1, 2], 2: [3]}
        c = self._client([], [])
        got = list(c.pages(lambda p: api.Response(200, {"x-total": "3", "x-per-page": "2", "x-next-page": "1"}, pages[p]), 2))
        self.assertEqual(got, [1, 2, 3])


class ConfigTest(unittest.TestCase):
    def test_repos_table_parsed_from_doc(self):
        repos = config.load_repos()
        self.assertEqual(repos["hbi"].repository_id, "1599404")
        self.assertEqual(repos["ard-etl"].repository_id, "3865544")
        self.assertEqual(len(repos), 8)

    def test_loose_permissions_refused(self):
        p = Path(tempfile.mkdtemp()) / "c.env"
        p.write_text("YUNXIAO_TOKEN=abc\n"); p.chmod(0o644)
        with self.assertRaises(config.ConfigError):
            config.load_credentials(p)
        p.chmod(0o600)
        self.assertEqual(config.load_credentials(p).token, "abc")

    def test_placeholder_token_refused(self):
        p = Path(tempfile.mkdtemp()) / "c.env"
        p.write_text("YUNXIAO_TOKEN=<个人访问令牌>\n"); p.chmod(0o600)
        with self.assertRaises(config.ConfigError):
            config.load_credentials(p)


if __name__ == "__main__":
    unittest.main()
