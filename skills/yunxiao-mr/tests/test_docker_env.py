import json
import os
import tempfile
import unittest

from tests import fakes  # noqa: F401
from yxmr import docker_env


def runner(ps=(0, ""), inspect=(0, "[]")):
    def run(cmd):
        return ps if cmd[1] == "ps" else inspect
    return run


class DockerEnvTest(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.wt = os.path.join(self.root, "wt")
        os.makedirs(self.wt)

    def mounts(self, source):
        return (0, json.dumps([{"Source": source, "Destination": "/mnt/www"}]))

    def test_docker_not_running(self):
        r = docker_env.check("ard-etl", self.wt, runner(ps=(1, "")))
        self.assertFalse(r.ready)
        self.assertIn("Docker", r.problems[0])

    def test_no_container(self):
        r = docker_env.check("ard-etl", self.wt, runner(ps=(0, "other\tUp 1 hour")))
        self.assertFalse(r.ready)
        self.assertIn("没有找到", r.problems[0])

    def test_multiple_candidates_not_guessed(self):
        r = docker_env.check("ard-etl", self.wt, runner(ps=(0, "ard-etl-th\tUp\nard-etl-ph\tUp")))
        self.assertFalse(r.ready)
        self.assertEqual(sorted(r.candidates), ["ard-etl-ph", "ard-etl-th"])
        self.assertIn("确认", r.problems[0])

    def test_exact_name_wins_over_partial(self):
        r = docker_env.check("ard-etl", self.wt, runner(ps=(0, "ard-etl\tUp 2 hours\nard-etl-ph\tUp"),
                                                         inspect=self.mounts(self.root)))
        self.assertEqual(r.container, "ard-etl")
        self.assertTrue(r.ready)

    def test_path_inside_mount_is_visible_with_container_path(self):
        r = docker_env.check("ard-etl", self.wt, runner(ps=(0, "ard-etl\tUp 2 hours"), inspect=self.mounts(self.root)))
        self.assertTrue(r.ready)
        self.assertEqual(r.container_path, "/mnt/www/wt")

    def test_path_outside_mount_is_not_ready(self):
        other = os.path.realpath(tempfile.mkdtemp())
        r = docker_env.check("ard-etl", self.wt, runner(ps=(0, "ard-etl\tUp 2 hours"), inspect=self.mounts(other)))
        self.assertFalse(r.ready)
        self.assertFalse(r.path_visible)
        self.assertIn("挂载范围", r.problems[0])

    def test_stopped_container_reported(self):
        r = docker_env.check("ard-etl", self.wt, runner(ps=(0, "ard-etl\tExited (0) 2 hours ago"),
                                                         inspect=self.mounts(self.root)))
        self.assertFalse(r.ready)
        self.assertIn("docker start", r.problems[0])

    def test_prefix_dir_is_not_confused_with_sibling(self):
        sibling = self.root + "-other"
        os.makedirs(sibling, exist_ok=True)
        r = docker_env.check("ard-etl", os.path.join(sibling), runner(ps=(0, "ard-etl\tUp"), inspect=self.mounts(self.root)))
        self.assertFalse(r.path_visible)


if __name__ == "__main__":
    unittest.main()
