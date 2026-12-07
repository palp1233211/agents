import os
import subprocess
import tempfile
import unittest

from tests import fakes  # noqa: F401
from yxmr import workdir


def git(path, *args):
    subprocess.run(["git", "-C", path, *args], check=True, capture_output=True, text=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})


class WorkdirTest(unittest.TestCase):
    """用真实的临时 git 仓库测：remote（裸库）+ 本地克隆。"""

    def setUp(self):
        root = os.path.realpath(tempfile.mkdtemp())
        self.remote = os.path.join(root, "remote.git")
        self.local = os.path.join(root, "local")
        self.other = os.path.join(root, "other")
        git(root, "init", "--bare", "-b", "master", self.remote)
        git(root, "clone", self.remote, self.local)
        with open(os.path.join(self.local, "a.txt"), "w") as f:
            f.write("1\n")
        git(self.local, "add", "a.txt")
        git(self.local, "commit", "-m", "init")
        git(self.local, "push", "origin", "master")
        git(self.local, "checkout", "-b", "feat")
        git(self.local, "push", "-u", "origin", "feat")

    def push_from_other_clone(self):
        git(os.path.dirname(self.remote), "clone", self.remote, self.other)
        git(self.other, "checkout", "feat")
        with open(os.path.join(self.other, "b.txt"), "w") as f:
            f.write("2\n")
        git(self.other, "add", "b.txt")
        git(self.other, "commit", "-m", "remote change")
        git(self.other, "push", "origin", "feat")

    def test_on_target_clean_is_ready(self):
        r = workdir.inspect(self.local, "feat")
        self.assertTrue(r.ready, r.problems)
        self.assertEqual((r.behind, r.ahead), (0, 0))

    def test_wrong_branch_asks_user_and_does_not_switch(self):
        git(self.local, "checkout", "master")
        r = workdir.inspect(self.local, "feat")
        self.assertFalse(r.ready)
        self.assertEqual(r.current, "master")
        self.assertIn("可不可以切到 feat", r.problems[0])
        out = subprocess.run(["git", "-C", self.local, "rev-parse", "--abbrev-ref", "HEAD"],
                             capture_output=True, text=True).stdout.strip()
        self.assertEqual(out, "master")            # 检查本身不能切分支

    def test_wrong_branch_with_dirty_tree_warns(self):
        git(self.local, "checkout", "master")
        with open(os.path.join(self.local, "a.txt"), "w") as f:
            f.write("changed\n")
        r = workdir.inspect(self.local, "feat")
        self.assertTrue(any("未提交" in p for p in r.problems))
        self.assertEqual(r.dirty_files, ["a.txt"])

    def test_dirty_on_target_is_note_not_blocker(self):
        with open(os.path.join(self.local, "a.txt"), "w") as f:
            f.write("changed\n")
        r = workdir.inspect(self.local, "feat")
        self.assertTrue(r.ready)
        self.assertTrue(any("git add <具体文件>" in n for n in r.notes))

    def test_behind_remote_needs_pull(self):
        self.push_from_other_clone()
        r = workdir.inspect(self.local, "feat")
        self.assertFalse(r.ready)
        self.assertEqual((r.behind, r.ahead), (1, 0))
        self.assertIn("pull --ff-only", r.problems[0])

    def test_unpushed_local_commits_ask_user(self):
        with open(os.path.join(self.local, "c.txt"), "w") as f:
            f.write("3\n")
        git(self.local, "add", "c.txt")
        git(self.local, "commit", "-m", "mine")
        r = workdir.inspect(self.local, "feat")
        self.assertFalse(r.ready)
        self.assertEqual(r.ahead, 1)
        self.assertIn("还没推送", r.problems[0])

    def test_diverged_asks_user(self):
        self.push_from_other_clone()
        with open(os.path.join(self.local, "c.txt"), "w") as f:
            f.write("3\n")
        git(self.local, "add", "c.txt")
        git(self.local, "commit", "-m", "mine")
        r = workdir.inspect(self.local, "feat")
        self.assertEqual((r.behind, r.ahead), (1, 1))
        self.assertIn("分叉", r.problems[0])

    def test_detached_head(self):
        git(self.local, "checkout", "--detach")
        r = workdir.inspect(self.local, "feat")
        self.assertFalse(r.ready)
        self.assertIn("游离", r.problems[0])

    def test_missing_dir_and_empty_target(self):
        self.assertIn("不存在", workdir.inspect("/no/such/dir", "feat").problems[0])
        self.assertIn("源分支名", workdir.inspect(self.local, "").problems[0])

    def test_fetch_failure_is_noted(self):
        def run(cmd):
            if cmd[3] == "fetch":
                return 1, "network down"
            return workdir._run(cmd)
        r = workdir.inspect(self.local, "feat", run)
        self.assertTrue(r.fetch_failed)
        self.assertTrue(any("fetch" in n for n in r.notes))


if __name__ == "__main__":
    unittest.main()
