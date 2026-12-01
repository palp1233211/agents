import io
import json
import sys
import unittest
from unittest import mock

import learn_remind


class ReminderTest(unittest.TestCase):
    def test_corrections_trigger(self):
        for text in ("这里不对，应该取 parcel 表", "下次 SQL 别在循环里查", "记住：PH 不参与处罚"):
            self.assertIn("知识协议", learn_remind.reminder(text, "demand_development"), text)

    def test_questioning_complaints_trigger(self):
        for text in ("你为什么吧 doc下的sql文件加到git了", "谁让你提交这个文件的", "这个文件没让你加", "怎么又漏了"):
            self.assertIn("知识协议", learn_remind.reminder(text, "demand_development"), text)

    def test_plain_business_facts_trigger(self):
        for text in ("这个数据在 parcel_info 表", "state 字段 3 表示已妥投",
                     "ard_status 对应派件状态", "is_del 的含义是软删除标记"):
            self.assertIn("知识协议", learn_remind.reminder(text, "sql-analysis"), text)

    def test_plain_messages_do_not_trigger(self):
        for text in ("通过", "继续", "好的，开始吧", ""):
            self.assertEqual(learn_remind.reminder(text, "demand_development"), "", text)

    def test_reminder_names_skill_and_its_learned_dir(self):
        out = learn_remind.reminder("这里不对", "sql-analysis")
        self.assertIn("sql-analysis", out)
        self.assertIn("learned/", out)
        self.assertIn("business/", out)

    def test_reminder_has_no_pass_word(self):
        self.assertNotIn("通过", learn_remind.reminder("这里不对", "demand_development"))


class MainTest(unittest.TestCase):
    def run_main(self, stdin_text, argv=("--skill", "demand_development")):
        out = io.StringIO()
        with mock.patch.object(sys, "stdin", io.StringIO(stdin_text)), mock.patch.object(sys, "stdout", out):
            code = learn_remind.main(list(argv))
        return code, out.getvalue()

    def test_prints_reminder_for_prompt(self):
        code, out = self.run_main(json.dumps({"prompt": "字段 state=3 表示已妥投"}, ensure_ascii=False))
        self.assertEqual(code, 0)
        self.assertIn("demand_development", out)

    def test_bad_input_is_silent(self):
        for stdin_text in ("not json", "[]", json.dumps({"prompt": None})):
            self.assertEqual(self.run_main(stdin_text), (0, ""), stdin_text)


if __name__ == "__main__":
    unittest.main()
