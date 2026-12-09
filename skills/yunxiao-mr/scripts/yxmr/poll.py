"""定时检查：逐个检查已登记的 MR，有新的待处理项才写收件箱。从不调用 Claude，不改代码。"""
from __future__ import annotations

import logging
import logging.handlers
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List

from . import inbox, watch
from .api import ApiError, Client
from .assess import assess
from .handled import next_state
from .lock import LockTimeout, locked
from .store import now_iso, read_json, write_json_atomic

log = logging.getLogger("yxmr.poll")
HEALTH_AFTER_FAILURES = 3


def setup_logging(base: Path) -> None:
    handler = logging.handlers.RotatingFileHandler(
        base / "state" / "poller.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.setLevel(logging.INFO)
    log.addHandler(handler)


@dataclass(frozen=True)
class CheckResult:
    """kind：ended 已结束 / claimed 认领中 / quiet 无待处理 / same 有待处理但指纹未变 / notified 写了收件箱"""
    kind: str
    line: str
    kinds: List[str] = field(default_factory=list)
    pending_count: int = 0
    status: str = ""


def check_one(client: Client, base: Path, entry: Dict[str, Any]) -> CheckResult:
    """检查一个 MR（调用方持锁）。异常由调用方统计。"""
    repo, mr = entry["repo"], entry["mr"]
    sp = watch.state_path(base, repo, mr)
    state = read_json(sp, {}) or {}
    a = assess(client, entry, state)

    if a.ended:
        watch.unregister(base, repo, mr, f"MR 已{'合并' if a.status == 'MERGED' else '关闭'}")
        return CheckResult("ended", f"{repo}!{mr} 已结束（{a.status}），已清理登记；认领保留待确认",
                           status=a.status)

    if watch.claim_path(base, repo, mr).exists():
        write_json_atomic(sp, next_state(state, a))
        return CheckResult("claimed", f"{repo}!{mr} 认领中，只更新观察值", a.kinds, len(a.pending_items), a.status)

    if not a.actionable:
        inbox.delete(base, repo, mr)
        write_json_atomic(sp, next_state(state, a, last_fingerprint="", session_notified_fingerprint=""))
        return CheckResult("quiet", f"{repo}!{mr} 无待处理项", status=a.status)

    if a.fingerprint == state.get("last_fingerprint"):
        write_json_atomic(sp, next_state(state, a))
        return CheckResult("same", f"{repo}!{mr} 有待处理项，指纹未变，不重复提醒", a.kinds, len(a.pending_items), a.status)

    ipath = inbox.inbox_path(base, repo, mr)
    first_seen = inbox.read_first_seen(ipath, now_iso())
    notes: List[str] = []
    if "comment" in a.kinds and a.comments is None:
        notes.append("本轮未取到评论正文，请在会话里重新取最新评论")
    inbox.write(base, entry, inbox.render(
        entry, a.conflict, a.detail.get("behind"), a.head or "", a.kinds,
        a.pending_comments(), first_seen, notes))
    write_json_atomic(sp, next_state(state, a, last_fingerprint=a.fingerprint, last_notified_at=now_iso()))
    return CheckResult("notified", f"{repo}!{mr} 写入收件箱：{','.join(a.kinds)}（评论 {len(a.pending_items)} 条）",
                       a.kinds, len(a.pending_items), a.status)


def record_failure(base: Path, entry: Dict[str, Any], err: Exception) -> str:
    sp = watch.state_path(base, entry["repo"], entry["mr"])
    state = read_json(sp, {}) or {}
    fails = int(state.get("consecutive_failures", 0)) + 1
    write_json_atomic(sp, {**state, "consecutive_failures": fails})
    auth = isinstance(err, ApiError) and err.is_auth
    if auth or fails >= HEALTH_AFTER_FAILURES:
        reason = "令牌失效或无权限，请重新配置令牌" if auth else f"连续 {fails} 次取不到数据：{err}"
        write_json_atomic(base / "state" / "poller-health.json", {
            "status": "degraded", "mr": f"{entry['repo']}!{entry['mr']}", "reason": reason, "since": now_iso()})
    return f"{entry['repo']}!{entry['mr']} 检查失败（第 {fails} 次）：{err}"


def tick(client: Client, base: Path, stop_if_empty=watch.monitor_stop_if_empty) -> List[str]:
    results: List[str] = []
    entries = watch.list_entries(base)
    failed = False
    for entry in entries:
        try:
            results.append(check_one(client, base, entry).line)
        except Exception as err:  # 单个 MR 出错不影响其他 MR；错误必须落日志
            failed = True
            log.error("检查 %s!%s 出错：%s\n%s", entry.get("repo"), entry.get("mr"), err, traceback.format_exc())
            results.append(record_failure(base, entry, err))
    if not failed:
        health = base / "state" / "poller-health.json"
        if health.exists():
            health.unlink()
    if not watch.list_entries(base):
        try:
            out = stop_if_empty(base)
            results.append(f"登记已空，监控卸载：{out}")
        except RuntimeError as err:
            log.error("%s", err)
            results.append(str(err))
    return results


def run(client: Client, base: Path) -> int:
    """抢不到锁说明上一轮还没跑完，直接退出。"""
    setup_logging(base)
    try:
        with locked(base / "state" / "lock", wait=0):
            for line in tick(client, base):
                log.info(line)
        return 0
    except LockTimeout:
        log.info("上一轮还在运行，本轮跳过")
        return 0
