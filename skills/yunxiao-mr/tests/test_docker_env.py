import json
import os
import tempfile
import unittest

from tests import fakes  # noqa: F401
from yxmr import docker_env


def runner(ps=(0, ""), mounts=None):
    """mounts: {容器名: 宿主机挂载源}；batch inspect 按 `名字\t[挂载 json]` 逐行返回。"""
    mounts = mounts or {}

    def run(cmd):
        if cmd[1] == "ps":
            return ps
        if cmd[1] == "inspect":
            names = cmd[4:]
            lines = [f"/{n}\t" + json.dumps([{"Source": mounts[n], "Destination": "/mnt/www"}] if n in mounts else [])
                     for n in names]
            return 0, "\n".join(lines)
        return 1, ""
    return run


class DockerEnvTest(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.sub = os.path.join(self.root, "sub")
        os.makedirs(self.sub)

    def test_docker_not_running(self):
        r = docker_env.check("ard-etl", self.root, runner(ps=(1, "")))
        self.assertFalse(r.ready)
        self.assertIn("Docker", r.problems[0])

    def test_no_container_at_all(self):
        r = docker_env.check("ard-etl", self.root, runner(ps=(0, "")))
        self.assertFalse(r.ready)

    def test_container_found_by_mount_even_if_name_differs_from_repo(self):
        """fbi 的容器叫 mybi、ard-api 的叫 myapisvc：按挂载找，不按名字。"""
        r = docker_env.check("fbi", self.root, runner(ps=(0, "mybi\tUp 2 hours\nother\tUp"),
                                                       mounts={"mybi": self.root}))
        self.assertTrue(r.ready)
        self.assertEqual(r.container, "mybi")
        self.assertEqual(r.container_path, "/mnt/www")

    def test_nothing_mounts_the_dir_reports_clearly(self):
        other = os.path.realpath(tempfile.mkdtemp())
        r = docker_env.check("hbi", self.root, runner(ps=(0, "hbi-db\tUp"), mounts={"hbi-db": other}))
        self.assertFalse(r.ready)
        self.assertIn("没有找到挂载", r.problems[0])
        self.assertIn("hbi-db", r.problems[0])          # 名字相近但没挂载的，提示出来

    def test_multiple_mounting_containers_not_guessed(self):
        r = docker_env.check("ard-etl", self.root, runner(ps=(0, "a\tUp\nb\tUp"), mounts={"a": self.root, "b": self.root}))
        self.assertFalse(r.ready)
        self.assertEqual(sorted(r.candidates), ["a", "b"])
        self.assertIn("确认", r.problems[0])

    def test_exact_name_wins_among_mounting_containers(self):
        r = docker_env.check("ard-etl", self.root, runner(ps=(0, "ard-etl\tUp 2 hours\nard-etl-ph\tUp"),
                                                           mounts={"ard-etl": self.root, "ard-etl-ph": self.root}))
        self.assertEqual(r.container, "ard-etl")
        self.assertTrue(r.ready)

    def test_subdirectory_gets_container_path(self):
        r = docker_env.check("ard-etl", self.sub, runner(ps=(0, "ard-etl\tUp"), mounts={"ard-etl": self.root}))
        self.assertTrue(r.ready)
        self.assertEqual(r.container_path, "/mnt/www/sub")

    def test_stopped_container_reported(self):
        r = docker_env.check("ard-etl", self.root, runner(ps=(0, "ard-etl\tExited (0) 2 hours ago"),
                                                           mounts={"ard-etl": self.root}))
        self.assertFalse(r.ready)
        self.assertIn("docker start ard-etl", r.problems[0])

    def test_prefix_dir_is_not_confused_with_sibling(self):
        sibling = self.root + "-other"
        os.makedirs(sibling, exist_ok=True)
        r = docker_env.check("ard-etl", sibling, runner(ps=(0, "ard-etl\tUp"), mounts={"ard-etl": self.root}))
        self.assertFalse(r.ready)

    def test_inspect_failure_is_reported(self):
        def run(cmd):
            return (0, "ard-etl\tUp") if cmd[1] == "ps" else (1, "boom")
        r = docker_env.check("ard-etl", self.root, run)
        self.assertFalse(r.ready)
        self.assertIn("读取容器挂载信息失败", r.problems[0])


if __name__ == "__main__":
    unittest.main()
