"""登记（watch/）、状态（state/）、监控任务的启停。调用方负责持锁。"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import inbox
from .config import SKILL_DIR
from .store import key, now_iso, read_json, write_json_atomic

PLIST_LABEL = "com.yunxiao-mr.poll"
SCRIPTS_DIR = SKILL_DIR / "scripts"


def watch_path(base: Path, repo: str, mr: int) -> Path:
    return base / "watch" / f"{key(repo, mr)}.json"


def state_path(base: Path, repo: str, mr: int) -> Path:
    return base / "state" / f"{key(repo, mr)}.json"


def claim_path(base: Path, repo: str, mr: int) -> Path:
    return base / "claimed" / f"{key(repo, mr)}.json"


def list_entries(base: Path) -> List[Dict[str, Any]]:
    entries = []
    for f in sorted((base / "watch").glob("*.json")):
        data = read_json(f)
        if data:
            entries.append(data)
    return entries


def register(base: Path, repo: str, repository_id: str, detail: Dict[str, Any], origin: str,
             session_id: str = "") -> Dict[str, Any]:
    entry = {
        "repo": repo, "repository_id": str(repository_id), "mr": int(detail["localId"]),
        "title": detail.get("title", ""), "source_branch": detail.get("sourceBranch", ""),
        "target_branch": detail.get("targetBranch", ""),
        # detailUrl 才是 MR 页面；webUrl 是仓库首页
        "url": detail.get("detailUrl", ""), "origin": origin, "registered_at": now_iso(),
    }
    creator = (detail.get("author") or {}).get("userId")
    if creator:
        entry["creator_id"] = str(creator)  # 评论作者等于它 = MR 创建者自己写的，标注出来让用户判断
    if session_id:
        entry["session_id"] = session_id  # 创建/登记它的会话，用于直接叫醒或转交
    write_json_atomic(watch_path(base, repo, entry["mr"]), entry)
    return entry


def is_watched(base: Path, repo: str, mr: int) -> bool:
    return watch_path(base, repo, mr).exists()


def unregister(base: Path, repo: str, mr: int, note: str) -> None:
    """删登记和 state，收件箱移入 done。认领文件不自动删。"""
    _rm(watch_path(base, repo, mr))
    _rm(state_path(base, repo, mr))
    inbox.move_to_done(base, repo, mr, note)


def _rm(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        pass


# --- 监控任务（launchd） ---

def plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{PLIST_LABEL}.plist"


def monitor_installed() -> bool:
    return plist_path().exists()


def monitor_loaded() -> bool:
    r = subprocess.run(["launchctl", "print", f"gui/{os.getuid()}/{PLIST_LABEL}"],
                       capture_output=True, text=True)
    return r.returncode == 0


def run_monitor_script(name: str, dry_run: bool = False) -> subprocess.CompletedProcess:
    cmd = ["/bin/bash", str(SCRIPTS_DIR / name)]
    if dry_run:
        cmd.append("--dry-run")
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def monitor_start(dry_run: bool = False) -> str:
    r = run_monitor_script("monitor_start.sh", dry_run)
    if r.returncode != 0:
        raise RuntimeError(f"监控启动失败：{(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout.strip()


def monitor_stop_if_empty(base: Path, dry_run: bool = False) -> Optional[str]:
    """登记为空才卸载（脚本里还会再确认一次）。调用方必须持锁。"""
    if list_entries(base):
        return None
    r = run_monitor_script("monitor_stop.sh", dry_run)
    if r.returncode != 0:
        raise RuntimeError(f"监控卸载失败：{(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout.strip()
