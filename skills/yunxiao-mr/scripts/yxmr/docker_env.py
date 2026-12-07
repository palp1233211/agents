"""验证环境检查：Docker 是否在跑、有没有对应项目的容器、项目目录在容器里是否可见。

项目约定（demand_development/reference/docker-containers.md）：测试必须在容器里跑，
容器挂载项目主目录到 /mnt/www。本 skill 直接在项目主目录里改，正常情况下容器看得到；
但仍要检查，看不到就不能假装"测过了"。本模块只做检查，不运行任何测试。
"""
from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple

Runner = Callable[[List[str]], Tuple[int, str]]


def _run(cmd: List[str]) -> Tuple[int, str]:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    return r.returncode, (r.stdout if r.returncode == 0 else r.stderr or r.stdout)


@dataclass(frozen=True)
class EnvReport:
    docker_running: bool = False
    container: Optional[str] = None
    candidates: List[str] = field(default_factory=list)
    container_up: bool = False
    mounts: List[Tuple[str, str]] = field(default_factory=list)
    path_visible: Optional[bool] = None
    container_path: Optional[str] = None
    problems: List[str] = field(default_factory=list)

    @property
    def ready(self) -> bool:
        return not self.problems and bool(self.path_visible)


def _under(path: str, root: str) -> bool:
    return path == root or path.startswith(root.rstrip("/") + "/")


def _mounts_of(run: Runner, names: List[str]) -> Tuple[bool, dict]:
    """一次 docker inspect 取所有容器的挂载：{容器名: [(宿主机路径, 容器内路径)]}。"""
    code, out = run(["docker", "inspect", "--format", "{{.Name}}\t{{json .Mounts}}", *names])
    if code != 0:
        return False, {}
    result: dict = {}
    for line in out.splitlines():
        name, _, raw = line.partition("\t")
        try:
            result[name.lstrip("/")] = [(m["Source"], m["Destination"]) for m in json.loads(raw) if m.get("Source")]
        except (ValueError, KeyError, TypeError):
            result[name.lstrip("/")] = []
    return True, result


def _container_path(real: str, mounts: List[Tuple[str, str]]) -> Optional[str]:
    for source, dest in mounts:
        src = os.path.realpath(source)
        if _under(real, src):
            return dest.rstrip("/") + real[len(src):]
    return None


def check(repo: str, path: str, run: Runner = _run) -> EnvReport:
    """找"挂载了这个项目目录"的容器（容器名常常和仓库名不同：fbi 是 mybi，ard-api 是 myapisvc）。
    按名字找只作为没有任何容器挂载该目录时的退路，用来给出更明确的提示。"""
    code, out = run(["docker", "ps", "-a", "--format", "{{.Names}}\t{{.Status}}"])
    if code != 0:
        return EnvReport(problems=["Docker 没有运行或无法连接（请先启动 Docker）"])
    rows = [line.split("\t", 1) for line in out.splitlines() if line.strip()]
    status = {r[0]: (r[1] if len(r) > 1 else "") for r in rows}
    if not status:
        return EnvReport(docker_running=True, problems=["Docker 里没有任何容器"])
    ok, all_mounts = _mounts_of(run, list(status))
    if not ok:
        return EnvReport(docker_running=True, problems=["读取容器挂载信息失败"])
    real = os.path.realpath(path)
    by_mount = [n for n in status if _container_path(real, all_mounts.get(n, [])) is not None]
    candidates = [n for n in by_mount if n == repo] or by_mount
    if not candidates:
        named = [n for n in status if repo in n]
        hint = f"；名字相近的容器 {named} 没有挂载该目录" if named else ""
        return EnvReport(docker_running=True, candidates=named,
                         problems=[f"没有找到挂载 {path} 的容器{hint}。该目录不在任何容器的挂载范围内，容器里看不到这份改动，不能在容器里验证它"])
    if len(candidates) > 1:
        return EnvReport(docker_running=True, candidates=candidates,
                         problems=[f"有多个候选容器 {candidates}，请让用户确认用哪个，不要自行选择"])
    name = candidates[0]
    up = status[name].startswith("Up")
    problems: List[str] = [] if up else [f"容器 {name} 未运行（docker start {name}）"]
    return EnvReport(True, name, candidates, up, all_mounts.get(name, []), True, _container_path(real, all_mounts[name]), problems)
