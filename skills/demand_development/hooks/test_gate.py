import json
import os
import tempfile
import unittest

import gate

STATE_TMPL = "# STATE-{num}\n\n| 字段 | 值 |\n|---|---|\n| **allowed_next_action** | `{action}` → 说明 |\n"


class GateTestBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = os.path.realpath(self.tmp.name)
        self.home = os.path.join(root, "home")
        self.repo = os.path.join(root, "agents")
        self.skill = os.path.join(self.repo, "skills", "demand_development")
        self.project = os.path.join(root, "project")
        self.states = os.path.join(self.skill, "workspace", "states")
        for d in (self.home, self.states, self.project):
            os.makedirs(d)
        self.transcript = os.path.join(root, "t.jsonl")
        self.user_says("开始")

    def tearDown(self):
        self.tmp.cleanup()

    def set_state(self, action, num="100", current=True):
        with open(self.state_path(num), "w") as f:
            f.write(STATE_TMPL.format(num=num, action=action))
        if current:
            with open(os.path.join(self.states, ".current"), "w") as f:
                f.write(num)

    def state_path(self, num="100"):
        return os.path.join(self.states, f"STATE-{num}.md")

    def user_says(self, text, uuid="u1"):
        rows = [
            {"type": "user", "uuid": uuid, "message": {"role": "user", "content": text}},
            {"type": "user", "uuid": uuid + "-tr", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "x", "content": "ok"}]}},
            {"type": "user", "uuid": uuid + "-meta", "isMeta": True,
             "message": {"role": "user", "content": [{"type": "text", "text": "skill body 通过"}]}},
        ]
        with open(self.transcript, "w") as f:
            f.write("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))

    def call(self, tool, tool_input, event="PreToolUse", session=None):
        payload = {
            "hook_event_name": event,
            "tool_name": tool,
            "tool_input": tool_input,
            "transcript_path": self.transcript,
            "cwd": self.project,
        }
        if session:
            payload["session_id"] = session
        return gate.run(payload, skill_dir=self.skill, home=self.home, tmp_roots=())

    def edit_code(self, session=None):
        return self.call("Edit", {"file_path": os.path.join(self.project, "a.php"),
                                  "old_string": "a", "new_string": "b"}, session=session)

    def select(self, num, session):
        cur = os.path.join(self.states, ".current")
        result = self.call("Write", {"file_path": cur, "content": num}, session=session)
        with open(cur, "w") as f:
            f.write(num)
        return result

    def advance(self, old, new):
        return self.call("Edit", {"file_path": self.state_path(),
                                  "old_string": f"`{old}`", "new_string": f"`{new}`"})


class CodeEditGateTest(GateTestBase):
    def test_blocks_code_edit_in_step_0(self):
        self.set_state("start_step_0")
        code, msg, _ = self.edit_code()
        self.assertEqual(code, 2)
        self.assertIn("start_step_0", msg)

    def test_blocks_code_edit_in_plan_phase(self):
        self.set_state("start_step_2_substep_1_plan")
        self.assertEqual(self.edit_code()[0], 2)

    def test_allows_code_edit_in_impl_phase(self):
        self.set_state("start_step_2_substep_3_impl")
        self.assertEqual(self.edit_code()[0], 0)

    def test_allows_code_edit_in_step_3(self):
        self.set_state("start_step_3")
        self.assertEqual(self.edit_code()[0], 0)

    def test_blocks_code_edit_without_current_state(self):
        code, msg, _ = self.edit_code()
        self.assertEqual(code, 2)
        self.assertIn(".current", msg)

    def test_blocks_code_edit_when_completed(self):
        self.set_state("completed")
        self.assertEqual(self.edit_code()[0], 2)

    def test_allows_any_edit_when_gate_off(self):
        with open(os.path.join(self.states, ".current"), "w") as f:
            f.write("off")
        self.assertEqual(self.edit_code()[0], 0)

    def test_allows_workspace_docs_in_any_step(self):
        self.set_state("start_step_0")
        doc = os.path.join(self.skill, "workspace", "docs", "100-方案.md")
        self.assertEqual(self.call("Write", {"file_path": doc, "content": "x"})[0], 0)

    def test_allows_files_under_home_claude(self):
        self.set_state("start_step_0")
        mem = os.path.join(self.home, ".claude", "projects", "m.md")
        self.assertEqual(self.call("Write", {"file_path": mem, "content": "x"})[0], 0)

    def test_resolves_relative_path_against_cwd(self):
        self.set_state("start_step_0")
        self.assertEqual(self.call("Write", {"file_path": "b.php", "content": "x"})[0], 2)

    def test_notebook_edit_uses_notebook_path(self):
        self.set_state("start_step_1")
        nb = os.path.join(self.project, "n.ipynb")
        self.assertEqual(self.call("NotebookEdit", {"notebook_path": nb, "new_source": "x"})[0], 2)


class StateTransitionGateTest(GateTestBase):
    def test_blocks_advance_without_pass(self):
        self.set_state("start_step_0")
        self.user_says("这个疑问不是问题")
        code, msg, _ = self.advance("start_step_0", "start_step_1")
        self.assertEqual(code, 2)
        self.assertIn("通过", msg)

    def test_allows_advance_with_pass(self):
        self.set_state("start_step_0")
        self.user_says("没问题，通过")
        self.assertEqual(self.advance("start_step_0", "start_step_1")[0], 0)

    def test_negated_pass_is_not_pass(self):
        self.set_state("start_step_0")
        for text in ("不通过", "还没通过，改一下", "未通过"):
            self.user_says(text)
            self.assertEqual(self.advance("start_step_0", "start_step_1")[0], 2, text)

    def test_ignores_meta_and_tool_result_messages(self):
        self.set_state("start_step_0")
        self.user_says("好的")
        self.assertEqual(self.advance("start_step_0", "start_step_1")[0], 2)

    def test_one_pass_authorizes_only_one_transition(self):
        self.set_state("start_step_0")
        self.user_says("通过", uuid="u9")
        self.assertEqual(self.advance("start_step_0", "start_step_1")[0], 0)
        self.set_state("start_step_1")
        self.assertEqual(self.advance("start_step_1", "start_step_2_substep_1_plan")[0], 2)

    def test_retry_of_same_transition_reuses_pass(self):
        self.set_state("start_step_0")
        self.user_says("通过", uuid="u9")
        self.assertEqual(self.advance("start_step_0", "start_step_1")[0], 0)
        self.assertEqual(self.advance("start_step_0", "start_step_1")[0], 0)

    def test_impl_to_next_plan_is_free(self):
        self.set_state("start_step_2_substep_1_impl")
        self.user_says("继续")
        result = self.advance("start_step_2_substep_1_impl", "start_step_2_substep_2_plan")
        self.assertEqual(result[0], 0)

    def test_impl_to_skipped_plan_is_not_free(self):
        self.set_state("start_step_2_substep_1_impl")
        self.user_says("继续")
        result = self.advance("start_step_2_substep_1_impl", "start_step_2_substep_3_plan")
        self.assertEqual(result[0], 2)

    def test_plan_to_impl_needs_pass(self):
        self.set_state("start_step_2_substep_2_plan")
        self.user_says("继续")
        result = self.advance("start_step_2_substep_2_plan", "start_step_2_substep_2_impl")
        self.assertEqual(result[0], 2)

    def test_edit_not_touching_action_is_allowed(self):
        self.set_state("start_step_1")
        self.user_says("好的")
        code, _, _ = self.call("Edit", {"file_path": self.state_path(),
                                        "old_string": "说明", "new_string": "说明2"})
        self.assertEqual(code, 0)

    def test_rejects_unknown_action_value(self):
        self.set_state("start_step_1")
        self.user_says("通过")
        code, msg, _ = self.advance("start_step_1", "start_step_9")
        self.assertEqual(code, 2)
        self.assertIn("start_step_9", msg)

    def test_new_state_must_start_at_step_0(self):
        path = self.state_path("200")
        ok = self.call("Write", {"file_path": path,
                                 "content": STATE_TMPL.format(num=200, action="start_step_0")})
        bad = self.call("Write", {"file_path": path,
                                  "content": STATE_TMPL.format(num=200, action="start_step_3")})
        self.assertEqual(ok[0], 0)
        self.assertEqual(bad[0], 2)

    def test_write_overwrite_is_checked(self):
        self.set_state("start_step_3")
        self.user_says("好的")
        code, _, _ = self.call("Write", {"file_path": self.state_path(),
                                         "content": STATE_TMPL.format(num=100, action="start_step_4")})
        self.assertEqual(code, 2)

    def test_multiedit_is_checked(self):
        self.set_state("start_step_3")
        self.user_says("好的")
        code, _, _ = self.call("MultiEdit", {"file_path": self.state_path(), "edits": [
            {"old_string": "`start_step_3`", "new_string": "`start_step_4`"}]})
        self.assertEqual(code, 2)


class ReviewFindingsTest(GateTestBase):
    def test_pass_cannot_skip_steps(self):
        self.set_state("start_step_0")
        for target in ("start_step_3", "completed", "start_step_2_substep_9_impl"):
            self.user_says("通过", uuid="u-" + target)
            self.assertEqual(self.advance("start_step_0", target)[0], 2, target)

    def test_valid_next_steps(self):
        cases = [("start_step_1", "start_step_2_substep_1_plan"),
                 ("start_step_2_substep_2_impl", "start_step_3"),
                 ("start_step_3", "start_step_4"),
                 ("start_step_4", "completed"),
                 ("start_step_4", "start_step_5"),
                 ("start_step_5", "completed")]
        for i, (old, new) in enumerate(cases):
            self.set_state(old)
            self.user_says("通过", uuid=f"v{i}")
            self.assertEqual(self.advance(old, new)[0], 0, (old, new))

    def test_lite_jump_requires_lite_mode(self):
        self.set_state("start_step_0")
        self.user_says("通过", uuid="l1")
        self.assertEqual(self.advance("start_step_0", "start_step_2_substep_1_impl")[0], 2)
        with open(self.state_path(), "a") as f:
            f.write("| 模式 | lite |\n")
        self.user_says("通过", uuid="l2")
        self.assertEqual(self.advance("start_step_0", "start_step_2_substep_1_impl")[0], 0)

    def test_rollback_needs_user_words(self):
        self.set_state("start_step_4")
        self.user_says("通过", uuid="r1")
        self.assertEqual(self.advance("start_step_4", "start_step_3")[0], 2)
        self.user_says("测试漏了场景，回退到 Step 3", uuid="r2")
        self.assertEqual(self.advance("start_step_4", "start_step_3")[0], 0)

    def test_empty_old_string_creating_state_is_checked(self):
        code, _, _ = self.call("Edit", {"file_path": self.state_path("9"), "old_string": "",
                                        "new_string": STATE_TMPL.format(num=9, action="start_step_3")})
        self.assertEqual(code, 2)

    def test_empty_old_string_creating_current_off_is_checked(self):
        cur = os.path.join(self.states, ".current")
        self.user_says("继续")
        self.assertEqual(self.call("Edit", {"file_path": cur, "old_string": "", "new_string": "off"})[0], 2)

    def test_more_negations_are_not_pass(self):
        self.set_state("start_step_0")
        for i, text in enumerate(("不能通过", "无法通过", "通过不了", "还不算通过", "这样能通过吗")):
            self.user_says(text, uuid=f"n{i}")
            self.assertEqual(self.advance("start_step_0", "start_step_1")[0], 2, text)

    def test_pass_after_comma_still_counts(self):
        self.set_state("start_step_0")
        self.user_says("没问题，通过")
        self.assertEqual(self.advance("start_step_0", "start_step_1")[0], 0)

    def test_compact_summary_is_not_user_message(self):
        self.set_state("start_step_0")
        self.user_says("好的", uuid="c1")
        with open(self.transcript, "a") as f:
            f.write("\n" + json.dumps({"type": "user", "uuid": "c2", "isCompactSummary": True,
                                       "message": {"role": "user", "content": "之前用户回复了通过"}},
                                      ensure_ascii=False))
        self.assertEqual(self.advance("start_step_0", "start_step_1")[0], 2)

    def test_task_notification_is_not_user_message(self):
        self.set_state("start_step_0")
        self.user_says("好的", uuid="h1")
        with open(self.transcript, "a") as f:
            f.write("\n" + json.dumps({"type": "user", "uuid": "tn", "origin": {"kind": "task-notification"},
                                       "message": {"role": "user",
                                                   "content": "<task-notification>报告：建议通过</task-notification>"}},
                                      ensure_ascii=False))
        self.assertEqual(self.advance("start_step_0", "start_step_1")[0], 2)

    def test_human_origin_is_user_message(self):
        self.set_state("start_step_0")
        with open(self.transcript, "a") as f:
            f.write("\n" + json.dumps({"type": "user", "uuid": "hh", "origin": {"kind": "human"},
                                       "message": {"role": "user", "content": "通过"}}, ensure_ascii=False))
        self.assertEqual(self.advance("start_step_0", "start_step_1")[0], 0)

    def test_slash_command_args_count_as_message(self):
        self.set_state("start_step_0")
        self.user_says("<command-message>demand_development</command-message>\n"
                       "<command-name>/demand_development</command-name>\n"
                       "<command-args>通过</command-args>")
        self.assertEqual(self.advance("start_step_0", "start_step_1")[0], 0)

    def test_reminder_does_not_contain_pass_word(self):
        self.set_state("start_step_0")
        self.assertNotIn("通过", self.call(None, {}, event="UserPromptSubmit")[2])

    def test_undecodable_state_fails_closed(self):
        self.set_state("start_step_3")
        with open(self.state_path(), "wb") as f:
            f.write(b"\xff\xfe broken")
        self.assertEqual(self.edit_code()[0], 2)

    def test_corrupt_auth_record_does_not_crash(self):
        self.set_state("start_step_0")
        with open(os.path.join(self.states, ".gate_auth"), "w") as f:
            f.write("[1, 2]")
        self.user_says("通过")
        self.assertEqual(self.advance("start_step_0", "start_step_1")[0], 0)

    def test_null_message_row_does_not_crash(self):
        self.set_state("start_step_0")
        with open(self.transcript, "a") as f:
            f.write("\n" + json.dumps({"type": "user", "message": None}))
        self.assertEqual(self.advance("start_step_0", "start_step_1")[0], 2)


class CurrentPointerTest(GateTestBase):
    def test_turning_gate_off_needs_user_words(self):
        cur = os.path.join(self.states, ".current")
        self.user_says("继续")
        self.assertEqual(self.call("Write", {"file_path": cur, "content": "off"})[0], 2)
        self.user_says("这个是临时改动，关闭门控")
        self.assertEqual(self.call("Write", {"file_path": cur, "content": "off"})[0], 0)

    def test_switching_requirement_is_allowed(self):
        cur = os.path.join(self.states, ".current")
        self.assertEqual(self.call("Write", {"file_path": cur, "content": "25258"})[0], 0)


class SessionIsolationTest(GateTestBase):
    def setUp(self):
        super().setUp()
        self.set_state("start_step_0", num="100", current=False)
        self.set_state("start_step_3", num="200", current=False)

    def test_each_session_uses_its_own_requirement(self):
        self.select("100", session="sess-A")
        self.select("200", session="sess-B")
        self.assertEqual(self.edit_code(session="sess-A")[0], 2)
        self.assertEqual(self.edit_code(session="sess-B")[0], 0)

    def test_session_without_selection_is_unselected(self):
        self.select("200", session="sess-B")
        code, msg, _ = self.edit_code(session="sess-C")
        self.assertEqual(code, 2)
        self.assertIn(".current", msg)

    def test_reminder_uses_session_requirement(self):
        self.select("100", session="sess-A")
        self.select("200", session="sess-B")
        out = self.call(None, {}, event="UserPromptSubmit", session="sess-A")[2]
        self.assertIn("100", out)
        self.assertNotIn("200", out)

    def test_gate_off_is_per_session(self):
        self.select("100", session="sess-A")
        self.select("100", session="sess-B")
        self.user_says("临时改个配置，关闭门控")
        self.assertEqual(self.select("off", session="sess-A")[0], 0)
        self.assertEqual(self.edit_code(session="sess-A")[0], 0)
        self.assertEqual(self.edit_code(session="sess-B")[0], 2)

    def test_blocked_off_is_not_recorded(self):
        self.select("100", session="sess-A")
        self.user_says("继续")
        self.assertEqual(self.select("off", session="sess-A")[0], 2)
        self.assertEqual(self.edit_code(session="sess-A")[0], 2)

    def test_unsafe_session_id_falls_back_to_shared_pointer(self):
        self.select("200", session="../../evil")
        self.assertEqual(self.edit_code(session="../../evil")[0], 0)
        self.assertFalse(os.path.exists(os.path.join(self.skill, "workspace", "evil")))

    def test_shell_write_to_current_is_blocked(self):
        for cmd in ("echo 100 > workspace/states/.current", "printf off >~/.claude/x/.current"):
            self.assertEqual(self.call("Bash", {"command": cmd}, session="sess-A")[0], 2, cmd)


class BashGateTest(GateTestBase):
    def test_blocks_shell_write_to_state(self):
        self.set_state("start_step_0")
        for cmd in ("sed -i '' 's/0/1/' workspace/states/STATE-100.md",
                    "echo x > ~/.claude/skills/demand_development/workspace/states/STATE-100.md",
                    "perl -pi -e 's/a/b/' STATE-100.md"):
            self.assertEqual(self.call("Bash", {"command": cmd})[0], 2, cmd)

    def test_allows_reading_and_archiving_state(self):
        self.set_state("completed")
        for cmd in ("cat workspace/states/STATE-100.md",
                    "mv workspace/states/STATE-100.md workspace/states/archive/",
                    "docker exec fbi php app/cli.php",
                    "sed -n '1,20p' workspace/states/STATE-REQ-billing.md",
                    "cat STATE-100.md > /tmp/backup.txt"):
            self.assertEqual(self.call("Bash", {"command": cmd})[0], 0, cmd)


class KnowledgeStoreTest(GateTestBase):
    def test_knowledge_stores_writable_in_any_step(self):
        self.set_state("start_step_0")
        memory = os.path.join(self.repo, "memory", "knowledge")
        os.makedirs(os.path.join(memory, "business"))
        os.makedirs(os.path.join(self.home, ".claude"), exist_ok=True)
        os.symlink(memory, os.path.join(self.home, ".claude", "knowledge"))
        paths = [os.path.join(self.home, ".claude", "knowledge", "business", "处罚.md"),
                 os.path.join(self.repo, "skills", "php-developer", "learned", "SQL.md"),
                 os.path.join(self.repo, "skills", "demand_development", "learned", "需求拆解.md")]
        for path in paths:
            self.assertEqual(self.call("Write", {"file_path": path, "content": "x"})[0], 0, path)

    def test_project_next_to_repo_is_still_gated(self):
        self.set_state("start_step_0")
        sibling = os.path.join(os.path.dirname(self.repo), "agents-other", "a.php")
        self.assertEqual(self.call("Write", {"file_path": sibling, "content": "x"})[0], 2)


class ReminderTest(GateTestBase):
    def test_reminds_current_action(self):
        self.set_state("start_step_2_substep_1_plan")
        code, _, out = self.call(None, {}, event="UserPromptSubmit")
        self.assertEqual(code, 0)
        self.assertIn("100", out)
        self.assertIn("start_step_2_substep_1_plan", out)

    def test_silent_when_gate_off(self):
        with open(os.path.join(self.states, ".current"), "w") as f:
            f.write("off")
        self.assertEqual(self.call(None, {}, event="UserPromptSubmit")[2], "")


if __name__ == "__main__":
    unittest.main()
