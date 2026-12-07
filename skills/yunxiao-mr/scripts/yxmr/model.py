"""纯逻辑：评论解析、待处理判定、指纹。不做 IO，方便测试。"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Sequence

from .content import normalize_comment_content

ENDED_STATUSES = ("MERGED", "CLOSED")


@dataclass(frozen=True)
class Comment:
    id: str
    author: str
    comment_type: str
    location: str
    content: str          # 归一化后的纯文本
    raw_content: str      # 云效原始 content（标记已解决时必须原样回传）
    reply_count: int
    last_edit_time: str
    resolved: bool
    state: str
    comment_time: str
    patchset_id: str
    is_root: bool
    author_id: str = ""      # 云效 userId，用来识别"MR 创建者本人"的评论
    file_path: str = ""      # 行内评论所在文件（全局评论为空）
    line_number: int = 0
    from_patchset_id: str = ""   # 行内评论的对比起点/终点版本，回复时要原样带上
    to_patchset_id: str = ""


def parse_comment(d: Dict[str, Any]) -> Comment:
    file_path = d.get("filePath") or d.get("file_path")
    line = d.get("line_number") or d.get("lineNumber")
    if file_path:
        location = f"{file_path} 第 {line} 行" if line else str(file_path)
    else:
        location = "全局"
    children = [c for c in (d.get("child_comments_list") or []) if isinstance(c, dict) and not c.get("is_deleted")]
    author = d.get("author") or {}
    raw = d.get("content") or ""
    return Comment(
        id=d["comment_biz_id"],
        author=author.get("name") or author.get("username") or "未知",
        comment_type=d.get("comment_type") or "",
        location=location,
        content=normalize_comment_content(raw),
        raw_content=raw,
        reply_count=len(children),
        last_edit_time=d.get("last_edit_time") or "",
        resolved=bool(d.get("resolved")),
        state=d.get("state") or "",
        comment_time=d.get("comment_time") or "",
        patchset_id=(d.get("related_patchset") or {}).get("patchSetBizId") or "",
        is_root=not d.get("parent_comment_biz_id"),
        author_id=str(author.get("userId") or ""),
        file_path=str(file_path or ""),
        line_number=int(line or 0),
        from_patchset_id=str(d.get("from_patchset_biz_id") or ""),
        to_patchset_id=str(d.get("to_patchset_biz_id") or ""),
    )


def is_open(c: Comment) -> bool:
    """未解决且有效。state 解决后仍为 OPENED，所以只看 resolved。"""
    return not c.resolved and c.state == "OPENED"


def snapshot_of(comments: Iterable[Comment]) -> List[Dict[str, Any]]:
    """存进 state 的评论摘要（不含正文）。"""
    return [{"id": c.id, "reply_count": c.reply_count, "last_edit_time": c.last_edit_time}
            for c in comments if is_open(c)]


def pending(open_items: Sequence[Dict[str, Any]], handled: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """待处理 = 未解决 − 已处理且没有新动静。回复数变多或编辑时间变了，就重新算待处理。"""
    handled_by_id = {h["id"]: h for h in handled}
    result = []
    for item in open_items:
        h = handled_by_id.get(item["id"])
        if h and item["reply_count"] <= h.get("reply_count", 0) \
                and (item.get("last_edit_time") or "") == (h.get("last_edit_time") or ""):
            continue
        result.append(item)
    return result


def conflict_of(detail: Dict[str, Any]) -> str:
    """null（刚创建）和 FAILED 都归为 UNKNOWN，不能当成无冲突。"""
    value = detail.get("conflictCheckStatus")
    return value if value in ("HAS_CONFLICT", "NO_CONFLICT", "CHECKING") else "UNKNOWN"


def fingerprint(conflict: str, pending_ids: Iterable[str], head: Optional[str]) -> str:
    payload = json.dumps([conflict, sorted(pending_ids), head or ""], ensure_ascii=False)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:10]


def kinds_of(conflict: str, pending_items: Sequence[Any]) -> List[str]:
    kinds = []
    if pending_items:
        kinds.append("comment")
    if conflict == "HAS_CONFLICT":
        kinds.append("conflict")
    return kinds
