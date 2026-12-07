"""会话收尾：把处理过的评论和当前指纹写成新基线，防止释放认领后被当成新问题。"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from . import mr as mrops
from .api import Client
from .assess import Assessment, assess
from .model import is_open
from .store import now_iso, read_json, write_json_atomic
from .watch import state_path


def next_state(state: Dict[str, Any], a: Assessment, **overrides: Any) -> Dict[str, Any]:
    """基于旧 state 生成新 state，不修改传入对象。"""
    new = {
        **state,
        "open_items": a.open_items,
        "unresolved": a.unresolved,
        "total": a.total,
        "observed": {"status": a.status, "conflict": a.conflict, "head_commit": a.head or ""},
        "consecutive_failures": 0,
    }
    new.update(overrides)
    return new


def mark_handled(client: Client, base: Path, entry: Dict[str, Any], comment_ids: Optional[Iterable[str]],
                 ) -> Dict[str, Any]:
    """comment_ids 为 None 表示"当前所有未解决评论都算已处理"。"""
    path = state_path(base, entry["repo"], entry["mr"])
    state = read_json(path, {}) or {}
    comments = mrops.list_comments(client, entry["repository_id"], entry["mr"])
    open_comments = [c for c in comments if is_open(c)]
    wanted = None if comment_ids is None else set(comment_ids)
    open_by_id = {c.id: c for c in open_comments}

    handled: List[Dict[str, Any]] = []
    for old in state.get("handled_comments", []):
        if old["id"] in open_by_id and (wanted is None or old["id"] not in wanted):
            handled.append(old)  # 仍未解决、这次没有重新处理的，保留旧记录
    for c in open_comments:
        if wanted is None or c.id in wanted:
            handled.append({"id": c.id, "reply_count": c.reply_count, "last_edit_time": c.last_edit_time})

    staged = {**state, "handled_comments": handled}
    a = assess(client, entry, staged, need_bodies=False, prefetched=comments)
    new = next_state(staged, a, last_fingerprint=a.fingerprint, baseline_at=now_iso())
    write_json_atomic(path, new)
    ignored = sorted(wanted - set(open_by_id)) if wanted is not None else []
    return {"handled": len(handled), "pending": len(a.pending_items), "conflict": a.conflict,
            "ignored_not_open": ignored, "fingerprint": a.fingerprint}
