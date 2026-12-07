import tempfile
import unittest
from pathlib import Path

from tests.fakes import FakeServer, entry, make_client, RID
from yxmr import claim, handled, inbox, mr as mrops, poll, watch
from yxmr.api import ApiError
from yxmr.store import ensure_dirs, read_json


class FlowBase(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        ensure_dirs(self.base)
        self.server = FakeServer()
        self.client = make_client(self.server)
        self.entry = entry()
        watch.register(self.base, "demo", RID, {**self.server.mr}, "skill")
        self.stops = []

    def tick(self):
        return poll.tick(self.client, self.base, stop_if_empty=lambda b: self.stops.append(1) or "stopped")

    def comment_list_calls(self):
        return len([c for c in self.server.calls if c[1].endswith("/comments/list")])

    def inbox_text(self):
        p = inbox.inbox_path(self.base, "demo", 7)
        return p.read_text(encoding="utf-8") if p.exists() else None

    def state(self):
        return read_json(watch.state_path(self.base, "demo", 7), {})


class PollTest(FlowBase):
    def test_new_comment_writes_inbox_once(self):
        self.server.add_comment('{"htmlValue":"<p>这里没有判空</p>"}')
        self.assertIn("写入收件箱", self.tick()[0])
        text = self.inbox_text()
        self.assertIn("kinds: [comment]", text)
        self.assertIn("这里没有判空", text)
        self.assertNotIn("htmlValue", text)
        self.assertIn("指纹未变", self.tick()[0])

    def test_unchanged_counts_skip_comment_api(self):
        self.server.add_comment()
        self.tick()
        before = self.comment_list_calls()
        self.tick()
        self.assertEqual(self.comment_list_calls(), before)

    def test_no_pending_means_no_inbox_and_no_comment_fetch_when_zero(self):
        self.tick()
        self.assertIsNone(self.inbox_text())
        self.assertIn("无待处理项", self.tick()[0])

    def test_conflict_only(self):
        self.server.mr["conflictCheckStatus"] = "HAS_CONFLICT"
        self.tick()
        self.assertIn("kinds: [conflict]", self.inbox_text())
        self.assertIn("落后目标分支：3", self.inbox_text())
        self.server.mr["conflictCheckStatus"] = "NO_CONFLICT"
        self.tick()
        self.assertIsNone(self.inbox_text())

    def test_just_created_mr_with_null_conflict_is_quiet(self):
        self.server.mr["conflictCheckStatus"] = None
        self.assertIn("无待处理项", self.tick()[0])

    def test_claimed_mr_is_not_touched(self):
        self.server.add_comment()
        self.tick()
        before = self.inbox_text()
        claim.claim(self.base, "demo", 7)
        self.server.add_comment("又一条")
        self.assertIn("认领中", self.tick()[0])
        self.assertEqual(self.inbox_text(), before)

    def test_ended_mr_cleans_up_and_stops_monitor(self):
        self.server.add_comment()
        self.tick()
        claim.claim(self.base, "demo", 7)
        self.server.mr["status"] = "MERGED"
        out = self.tick()
        self.assertIn("已结束", out[0])
        self.assertFalse(watch.watch_path(self.base, "demo", 7).exists())
        self.assertFalse(watch.state_path(self.base, "demo", 7).exists())
        self.assertIsNone(self.inbox_text())
        self.assertEqual(len(list((self.base / "done").rglob("demo-7.md"))), 1)
        self.assertTrue(watch.claim_path(self.base, "demo", 7).exists())   # 认领不自动删
        self.assertEqual(self.stops, [1])

    def test_failures_counted_and_health_written(self):
        for _ in range(3):
            self.server.fail_next = [(500, {})] * 3     # GET 重试 2 次，共消耗 3 个
            self.assertIn("检查失败", self.tick()[0])
        self.assertEqual(self.state()["consecutive_failures"], 3)
        self.assertTrue((self.base / "state" / "poller-health.json").exists())
        self.tick()   # 恢复后清除
        self.assertFalse((self.base / "state" / "poller-health.json").exists())

    def test_auth_failure_flags_health_immediately(self):
        self.server.fail_next = [(401, {"errorMessage": "bad token"})]
        self.tick()
        health = read_json(self.base / "state" / "poller-health.json")
        self.assertIn("令牌", health["reason"])

    def test_one_bad_mr_does_not_block_others(self):
        watch.register(self.base, "demo", RID, {**self.server.mr, "localId": 9}, "manual")
        self.server.add_comment()
        out = self.tick()
        self.assertEqual(len(out), 2)
        self.assertTrue(any("写入收件箱" in l for l in out))
        self.assertTrue(any("检查失败" in l for l in out))   # !9 在假服务里不存在


class HandledTest(FlowBase):
    def test_reply_resolve_mark_handled_then_quiet(self):
        cid = self.server.add_comment("要改吗")
        self.tick()
        claim.claim(self.base, "demo", 7)
        parent = mrops.get_comment(self.client, RID, 7, cid)
        mrops.reply(self.client, RID, 7, parent, "已处理")
        mrops.resolve(self.client, RID, 7, mrops.get_comment(self.client, RID, 7, cid))
        handled.mark_handled(self.client, self.base, self.entry, None)
        token = read_json(watch.claim_path(self.base, "demo", 7))["claim_token"]
        self.assertTrue(claim.release(self.base, "demo", 7, token))
        self.assertIn("无待处理项", self.tick()[0])
        self.assertIsNone(self.inbox_text())

    def test_unresolved_but_handled_comment_does_not_come_back(self):
        """用户选了"不改"、只回复没解决的评论，释放后不能再进收件箱。"""
        cid = self.server.add_comment()
        self.tick()
        mrops.reply(self.client, RID, 7, mrops.get_comment(self.client, RID, 7, cid), "不改，因为…")
        handled.mark_handled(self.client, self.base, self.entry, [cid])
        self.assertIn("无待处理项", self.tick()[0])

    def test_new_reply_from_others_reopens_handled_comment(self):
        cid = self.server.add_comment()
        handled.mark_handled(self.client, self.base, self.entry, [cid])
        self.assertIn("无待处理项", self.tick()[0])
        # 对方在已处理的评论下追加回复（直接塞进假服务）
        self.server.comments[0]["child_comments_list"].append(
            {"comment_biz_id": "x1", "resolved": False, "is_deleted": False, "content": "再看看"})
        self.assertIn("写入收件箱", self.tick()[0])

    def test_unknown_ids_are_reported_and_ignored(self):
        self.server.add_comment()
        r = handled.mark_handled(self.client, self.base, self.entry, ["nope"])
        self.assertEqual(r["ignored_not_open"], ["nope"])
        self.assertEqual(r["pending"], 1)


class ClaimTest(FlowBase):
    def test_second_claim_refused_and_token_checked(self):
        data = claim.claim(self.base, "demo", 7)
        with self.assertRaises(claim.ClaimError):
            claim.claim(self.base, "demo", 7)
        with self.assertRaises(claim.ClaimError):
            claim.update(self.base, "demo", 7, "wrong", stage="executing")
        self.assertEqual(claim.update(self.base, "demo", 7, data["claim_token"], push_count=1)["push_count"], 1)

    def test_release_requires_mark_handled(self):
        data = claim.claim(self.base, "demo", 7)
        with self.assertRaises(claim.ClaimError):
            claim.release(self.base, "demo", 7, data["claim_token"])
        handled.mark_handled(self.client, self.base, self.entry, None)
        claim.release(self.base, "demo", 7, data["claim_token"])
        self.assertFalse(watch.claim_path(self.base, "demo", 7).exists())

    def test_takeover_invalidates_old_token(self):
        old = claim.claim(self.base, "demo", 7)
        new = claim.takeover(self.base, "demo", 7)
        self.assertNotEqual(old["claim_token"], new["claim_token"])
        with self.assertRaises(claim.ClaimError):
            claim.update(self.base, "demo", 7, old["claim_token"], stage="executing")


class MrOpsTest(FlowBase):
    def test_resolve_sends_original_raw_content_unchanged(self):
        raw = '{"htmlValue":"<p>原文</p>"}'
        cid = self.server.add_comment(raw)
        mrops.resolve(self.client, RID, 7, mrops.get_comment(self.client, RID, 7, cid))
        put = [c for c in self.server.calls if c[0] == "PUT"][0]
        self.assertEqual(put[2], {"resolved": True, "content": raw})
        self.assertEqual(self.server.comments[0]["content"], raw)

    def test_resolve_refuses_reply(self):
        cid = self.server.add_comment()
        reply = mrops.reply(self.client, RID, 7, mrops.get_comment(self.client, RID, 7, cid), "hi")
        child = mrops.get_comment(self.client, RID, 7, reply["comment_biz_id"])
        with self.assertRaises(ValueError):
            mrops.resolve(self.client, RID, 7, child)

    def _inline(self, **extra):
        cid = self.server.add_comment()
        self.server.comments[0].update({"comment_type": "INLINE_COMMENT", "filePath": "a.php", "line_number": 12,
                                        "from_patchset_biz_id": "tgt1", "to_patchset_biz_id": "ps1", **extra})
        return cid

    def test_inline_reply_copies_file_line_and_patchsets_from_parent(self):
        cid = self._inline()
        mrops.reply(self.client, RID, 7, mrops.get_comment(self.client, RID, 7, cid), "好的")
        body = [c for c in self.server.calls if c[0] == "POST" and c[1].endswith("/comments")][0][2]
        self.assertEqual((body["comment_type"], body["file_path"], body["line_number"]), ("INLINE_COMMENT", "a.php", 12))
        self.assertEqual((body["from_patchset_biz_id"], body["to_patchset_biz_id"]), ("tgt1", "ps1"))

    def test_inline_reply_refused_when_parent_lacks_location_fields(self):
        cid = self._inline(from_patchset_biz_id="")
        with self.assertRaises(ValueError) as ctx:
            mrops.reply(self.client, RID, 7, mrops.get_comment(self.client, RID, 7, cid), "x")
        self.assertIn("from_patchset", str(ctx.exception))

    def test_unknown_comment_type_refused(self):
        cid = self.server.add_comment()
        self.server.comments[0]["comment_type"] = "SOMETHING_NEW"
        with self.assertRaises(ValueError):
            mrops.reply(self.client, RID, 7, mrops.get_comment(self.client, RID, 7, cid), "x")

    def test_reply_uses_parent_patchset_and_stays_unresolved(self):
        cid = self.server.add_comment()
        mrops.reply(self.client, RID, 7, mrops.get_comment(self.client, RID, 7, cid), "好的")
        body = [c for c in self.server.calls if c[0] == "POST" and c[1].endswith("/comments")][0][2]
        self.assertEqual((body["patchset_biz_id"], body["resolved"], body["draft"], body["parent_comment_biz_id"]),
                         ("ps1", False, False, cid))

    def test_head_is_latest_source_version(self):
        self.assertEqual(mrops.get_head(self.client, RID, 7), "aaaa1111")

    def test_find_filters_by_branch(self):
        self.assertEqual(len(mrops.find_opened(self.client, RID, "feat", "master")), 1)
        self.assertEqual(mrops.find_opened(self.client, RID, "feat", "other"), [])

    def test_create_sends_numeric_project_ids_and_is_not_retried(self):
        self.server.fail_next = [(500, {})]
        with self.assertRaises(ApiError):
            mrops.create(self.client, RID, "feat", "master", "标题")
        self.assertEqual(len([c for c in self.server.calls if c[0] == "POST"]), 1)
        d = mrops.create(self.client, RID, "feat", "master", "标题")
        body = [c for c in self.server.calls if c[0] == "POST"][-1][2]
        self.assertEqual((body["sourceProjectId"], body["targetProjectId"]), (int(RID), int(RID)))
        self.assertEqual(d["localId"], 8)


class InboxTest(unittest.TestCase):
    def test_backticks_in_comment_cannot_break_out_of_fence(self):
        self.assertTrue(inbox._fence("a\n```\nb").startswith("````text"))

    def test_title_with_quotes_is_escaped(self):
        e = {**entry(), "title": 'say "hi"'}
        text = inbox.render(e, "NO_CONFLICT", 0, "h", ["comment"], [], "t0")
        self.assertIn('title: "say \\"hi\\""', text)


class WatchTest(FlowBase):
    def test_register_uses_detail_url_not_web_url(self):
        e = watch.register(self.base, "demo", RID, {**self.server.mr, "webUrl": "http://repo-home"}, "manual")
        self.assertEqual(e["url"], "http://mr/7")
        self.assertEqual(e["origin"], "manual")

    def test_unregister_moves_inbox_to_done(self):
        self.server.add_comment()
        self.tick()
        watch.unregister(self.base, "demo", 7, "用户取消监控")
        self.assertEqual(watch.list_entries(self.base), [])
        done = list((self.base / "done").rglob("demo-7.md"))
        self.assertIn("用户取消监控", done[0].read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
