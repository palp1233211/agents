"""工作目录检查：直接在用户的项目目录（~/sites/{repo}）里改，不再另开 worktree。

只读：只做 git fetch（更新远端引用）和各种查询，**绝不切分支、不 pull、不 stash**。
当前分支不是 MR 的源分支时，由 Claude 提醒用户，用户同意后才由 Claude 切换。
"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional, Tuple

Runner = Callable[[List[str]], Tuple[int, str]]


def _run(cmd: List[str]) -> Tuple[int, str]:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    return r.returncode, (r.stdout if r.returncode == 0 else (r.stderr or r.stdout))


@dataclass(frozen=True)
class WorkdirReport:
    path: str
    target: str
    current: Optional[str] = None
    on_target: bool = False
    dirty_files: List[str] = field(default_factory=list)   # 已跟踪文件的未提交改动
    behind: int = 0                                         # 落后 origin/{target} 的提交数
    ahead: int = 0                                          # 本地领先、还没推送的提交数
    fetch_failed: bool = False
    problems: List[str] = field(default_factory=list)       # 必须先让用户决定的事
    notes: List[str] = field(default_factory=list)          # 提示，不阻塞

    @property
    def ready(self) -> bool:
        """可以直接开始改：在源分支上、与远端一致、没有未处理的问题。"""
        return not self.problems and self.on_target and self.behind == 0 and self.ahead == 0


def _git(run: Runner, path: str, *args: str) -> Tuple[int, str]:
    return run(["git", "-C", path, *args])


def inspect(path: str, target: str, run: Runner = _run) -> WorkdirReport:
    if not target:
        return WorkdirReport(path, target, problems=["没有拿到 MR 的源分支名，无法核对当前分支"])
    if not Path(path).is_dir():
        return WorkdirReport(path, target, problems=[f"项目目录不存在：{path}"])
    code, out = _git(run, path, "rev-parse", "--abbrev-ref", "HEAD")
    if code != 0:
        return WorkdirReport(path, target, problems=[f"{path} 不是 git 仓库或读取分支失败：{out.strip()[:120]}"])
    current = out.strip()

    code, out = _git(run, path, "status", "--porcelain", "--untracked-files=no")
    dirty = [line[3:].strip() for line in out.splitlines() if line.strip()] if code == 0 else []

    problems: List[str] = []
    notes: List[str] = []
    fcode, _ = _git(run, path, "fetch", "origin", target)
    fetch_failed = fcode != 0
    if fetch_failed:
        notes.append(f"git fetch origin {target} 失败，下面的落后/领先数据可能不是最新的")

    if current == "HEAD":
        problems.append(f"当前是游离 HEAD（没有在任何分支上），需要用户决定是否切到 {target}")
    elif current != target:
        problems.append(f"当前分支是 {current}，不是 MR 的源分支 {target}。请提醒用户，问可不可以切到 {target}")
        if dirty:
            problems.append(f"当前分支有 {len(dirty)} 个文件未提交的改动，切分支前要用户先处理（提交或暂存），不要替用户 stash")
        return WorkdirReport(path, target, current, False, dirty, 0, 0, fetch_failed, problems, notes)

    behind = ahead = 0
    code, out = _git(run, path, "rev-list", "--left-right", "--count", f"origin/{target}...HEAD")
    if code == 0 and len(out.split()) == 2:
        behind, ahead = (int(x) for x in out.split())
    else:
        notes.append(f"读不到 origin/{target}，无法比较本地和远端（分支可能还没推送）")

    if behind and ahead:
        problems.append(f"本地和远端分叉（落后 {behind}、领先 {ahead}），请用户决定怎么处理，不要自行 merge 或 rebase")
    elif behind:
        problems.append(f"本地落后远端 {behind} 个提交，需要先 git pull --ff-only"
                        + ("；但有未提交改动，要先问用户" if dirty else "（没有未提交改动时可以直接做，做之前在方案里说明）"))
    elif ahead:
        problems.append(f"本地有 {ahead} 个还没推送的提交（可能是用户自己的），推送会把它们一起推上去，要先问用户")
    if dirty:
        notes.append(f"有 {len(dirty)} 个已跟踪文件带未提交改动：{', '.join(dirty[:8])}"
                     "。只能用 git add <具体文件> 提交自己改的文件，不用 git add -A；"
                     "和要改的文件重叠时先问用户")
    return WorkdirReport(path, target, current, current == target, dirty, behind, ahead,
                         fetch_failed, problems, notes)
