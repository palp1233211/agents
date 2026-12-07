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


def check(repo: str, path: str, run: Runner = _run) -> EnvReport:
    code, out = run(["docker", "ps", "-a", "--format", "{{.Names}}\t{{.Status}}"])
    if code != 0:
        return EnvReport(problems=["Docker 没有运行或无法连接（请先启动 Docker）"])
    rows = [line.split("\t", 1) for line in out.splitlines() if line.strip()]
    status = {r[0]: (r[1] if len(r) > 1 else "") for r in rows}
    exact = [n for n in status if n == repo]
    candidates = exact or [n for n in status if repo in n]
    if not candidates:
        return EnvReport(docker_running=True, problems=[f"没有找到项目 {repo} 的容器"])
    if len(candidates) > 1:
        return EnvReport(docker_running=True, candidates=candidates,
                         problems=[f"有多个候选容器 {candidates}，请让用户确认用哪个，不要自行选择"])
    name = candidates[0]
    up = status[name].startswith("Up")
    problems: List[str] = [] if up else [f"容器 {name} 未运行（docker start {name}）"]
    code, out = run(["docker", "inspect", name, "--format", "{{json .Mounts}}"])
    mounts: List[Tuple[str, str]] = []
    if code == 0:
        try:
            mounts = [(m["Source"], m["Destination"]) for m in json.loads(out) if m.get("Source")]
        except (ValueError, KeyError, TypeError):
            problems.append("读不懂容器的挂载信息")
    else:
        problems.append("读取容器挂载信息失败")
    real = os.path.realpath(path)
    visible, cpath = False, None
    for source, dest in mounts:
        src = os.path.realpath(source)
        if _under(real, src):
            visible, cpath = True, dest.rstrip("/") + real[len(src):]
            break
    if not visible and not problems:
        problems.append("该目录不在容器的挂载范围内，容器里看不到这份改动，不能在容器里验证它")
    return EnvReport(True, name, candidates, up, mounts, visible, cpath, problems)
