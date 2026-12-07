"""评估一个已登记 MR 当前需不需要处理：取详情 → 必要时取评论 → 算待处理与指纹。"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from . import mr as mrops
from .api import Client
from .model import (ENDED_STATUSES, Comment, conflict_of, fingerprint, kinds_of,
                    pending, snapshot_of)


@dataclass(frozen=True)
class Assessment:
    status: str
    conflict: str
    behind: Any
    unresolved: int
    total: int
    open_items: List[Dict[str, Any]]
    pending_items: List[Dict[str, Any]]
    comments: Optional[List[Comment]]     # 本轮实际取到的评论；没取则为 None
    head: Optional[str]
    fingerprint: str                      # 没有待处理项时为空串
    detail: Dict[str, Any] = field(default_factory=dict)

    @property
    def ended(self) -> bool:
        return self.status in ENDED_STATUSES

    @property
    def actionable(self) -> bool:
        return bool(self.pending_items) or self.conflict == "HAS_CONFLICT"

    @property
    def kinds(self) -> List[str]:
        return kinds_of(self.conflict, self.pending_items)

    def pending_comments(self) -> List[Comment]:
        ids = {p["id"] for p in self.pending_items}
        return [c for c in (self.comments or []) if c.id in ids]


def assess(client: Client, entry: Dict[str, Any], state: Dict[str, Any],
           need_bodies: bool = True, prefetched: Optional[List[Comment]] = None) -> Assessment:
    """need_bodies：指纹有变化且要写收件箱时，补取评论正文（轮询用；mark_handled 不需要）。"""
    rid, mr = entry["repository_id"], entry["mr"]
    detail = mrops.get_detail(client, rid, mr)
    status = detail.get("status", "")
    unresolved = int(detail.get("unResolvedCommentCount") or 0)
    total = int(detail.get("totalCommentCount") or 0)
    conflict = conflict_of(detail)
    behind = detail.get("behind")
    if status in ENDED_STATUSES:
        return Assessment(status, conflict, behind, unresolved, total, [], [], None, None, "", detail)

    comments = prefetched
    cached = state.get("open_items")
    counts_same = (unresolved, total) == (state.get("unresolved"), state.get("total"))
    if comments is None and (cached is None or not counts_same):
        comments = mrops.list_comments(client, rid, mr)
    open_items = snapshot_of(comments) if comments is not None else cached
    handled = state.get("handled_comments", [])
    pend = pending(open_items, handled)
    actionable = bool(pend) or conflict == "HAS_CONFLICT"
    head = mrops.get_head(client, rid, mr) if actionable else None
    fp = fingerprint(conflict, [p["id"] for p in pend], head) if actionable else ""

    if need_bodies and actionable and pend and comments is None and fp != state.get("last_fingerprint"):
        comments = mrops.list_comments(client, rid, mr)
        open_items = snapshot_of(comments)
        pend = pending(open_items, handled)
        fp = fingerprint(conflict, [p["id"] for p in pend], head)
    return Assessment(status, conflict, behind, unresolved, total, open_items, pend, comments, head, fp, detail)
