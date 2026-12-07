"""评审后补的三处行为：本地目录来自 repos.md、创建者本人评论标注、同仓库认领警告。"""
import os
import tempfile
import unittest
from pathlib import Path

from tests import fakes  # noqa: F401
from yxmr import claim, config, inbox, model, watch


class LocalDirTest(unittest.TestCase):
    def setUp(self):
        os.environ.pop("YUNXIAO_MR_SITES", None)

    def write_doc(self, rows):
        f = Path(tempfile.mkdtemp()) / "repos.md"
        f.write_text("| 项目 | repositoryId | 云效全路径 | 本地目录 | 说明 |\n|---|---|---|---|---|\n" + rows, encoding="utf-8")
        return f

    def test_local_dir_comes_from_repos_table_not_from_hardcoded_name(self):
        doc = self.write_doc("| fbi | 1 | `flashexpress/ard/be/fbi` | `~/code/fbi-main` | 说明 |\n")
        repo = config.load_repos(doc)["fbi"]
        self.assertEqual(repo.local_dir, Path.home() / "code" / "fbi-main")

    def test_full_cloud_path_is_not_mistaken_for_local_dir(self):
        doc = self.write_doc("| fbi | 1 | `flashexpress/ard/be/fbi` |  | 说明 |\n")
        repo = config.load_repos(doc)["fbi"]
        self.assertEqual(repo.local_path, "")
        self.assertEqual(repo.local_dir, Path.home() / "sites" / "fbi")

    def test_env_override_wins_for_tests(self):
        doc = self.write_doc("| fbi | 1 | `a/b/fbi` | `~/code/fbi-main` | x |\n")
        os.environ["YUNXIAO_MR_SITES"] = "/tmp/sites-x"
        try:
            self.assertEqual(config.load_repos(doc)["fbi"].local_dir, Path("/tmp/sites-x/fbi"))
        finally:
            os.environ.pop("YUNXIAO_MR_SITES")

    def test_real_repos_doc_matches_default_layout(self):
        repo = config.resolve_repo("ard-etl")
        self.assertEqual(repo.local_dir, Path.home() / "sites" / "ard-etl")


class CreatorTagTest(unittest.TestCase):
    def comment(self, uid):
        return model.parse_comment({"comment_biz_id": "c1", "content": "x", "state": "OPENED",
                                    "author": {"name": "张三", "userId": uid}})

    def test_author_id_is_parsed(self):
        self.assertEqual(self.comment("u1").author_id, "u1")

    def test_creator_comment_is_tagged_in_inbox(self):
        entry = {"repo": "demo", "repository_id": "1", "mr": 7, "creator_id": "u1"}
        mine, other = self.comment("u1"), self.comment("u2")
        self.assertTrue(inbox.is_creator(mine, entry))
        self.assertFalse(inbox.is_creator(other, entry))
        text = inbox.render(entry, "NO_CONFLICT", 0, "h", ["comment"], [mine], "t0")
        self.assertIn("作者：张三（MR 创建者本人）", text)
        text = inbox.render(entry, "NO_CONFLICT", 0, "h", ["comment"], [other], "t0")
        self.assertNotIn("创建者本人", text)

    def test_old_entries_without_creator_id_are_never_tagged(self):
        entry = {"repo": "demo", "repository_id": "1", "mr": 7}
        self.assertFalse(inbox.is_creator(self.comment("u1"), entry))
        self.assertFalse(inbox.is_creator(self.comment(""), {"creator_id": ""}))

    def test_register_records_creator_id(self):
        base = Path(tempfile.mkdtemp())
        (base / "watch").mkdir()
        detail = {"localId": 7, "author": {"userId": "u1"}, "title": "t"}
        self.assertEqual(watch.register(base, "demo", "1", detail, "manual")["creator_id"], "u1")
        self.assertNotIn("creator_id", watch.register(base, "demo", "1", {"localId": 8}, "manual"))


class SameRepoClaimTest(unittest.TestCase):
    def test_other_mr_of_same_repo_is_reported(self):
        base = Path(tempfile.mkdtemp())
        claim.claim(base, "fbi", 1, "s1", "/w/fbi")
        claim.claim(base, "fbi", 2, "s2", "/w/fbi")
        claim.claim(base, "ard-etl", 1, "s3", "/w/etl")
        others = claim.same_repo_claims(base, "fbi", 2)
        self.assertEqual([o["mr"] for o in others], [1])
        self.assertEqual(claim.same_repo_claims(base, "ard-etl", 1), [])

    def test_repo_name_prefix_does_not_leak(self):
        base = Path(tempfile.mkdtemp())
        claim.claim(base, "ard", 1, "s1", "/w/ard")
        claim.claim(base, "ard-etl", 5, "s2", "/w/etl")
        self.assertEqual(claim.same_repo_claims(base, "ard-etl", 5), [])


if __name__ == "__main__":
    unittest.main()
