"""认领文件：一个 MR 同一时间只被一个会话处理。规则见 reference/claim-rules.md。"""
from __future__ import annotations

import json
import os
import secrets
from pathlib import Path
from typing import Any, Dict, Optional

from . import inbox
from .store import now_iso, read_json, write_json_atomic
from .watch import claim_path, state_path


class ClaimError(Exception):
    pass


def claim(base: Path, repo: str, mr: int, session_id: str = "", workdir: str = "") -> Dict[str, Any]:
    path = claim_path(base, repo, mr)
    now = now_iso()
    data = {"repo": repo, "mr": mr, "claim_token": secrets.token_hex(2), "claimed_at": now,
            "updated_at": now, "stage": "proposing",
            "workdir": workdir, "push_count": 0, "note": "",
            "session_id": session_id}
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)  # 文件已存在则失败
    except FileExistsError:
        cur = read_json(path, {})
        raise ClaimError(f"{repo}!{mr} 已被认领（认领码 {cur.get('claim_token')}，阶段 {cur.get('stage')}，"
                         f"更新于 {cur.get('updated_at')}）。要接管请让用户明确说接管。") from None
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return data


def same_repo_claims(base: Path, repo: str, mr: int) -> list:
    """同仓库其它 MR 的认领。它们共用同一个项目目录，不能同时改。"""
    found = []
    for f in sorted((base / "claimed").glob(f"{repo}-*.json")):
        data = read_json(f, {}) or {}
        if data.get("repo") == repo and data.get("mr") != mr:
            found.append(data)
    return found


def _load(base: Path, repo: str, mr: int, token: str) -> Dict[str, Any]:
    cur = read_json(claim_path(base, repo, mr))
    if not cur:
        raise ClaimError(f"{repo}!{mr} 没有认领记录。")
    if cur.get("claim_token") != token:
        raise ClaimError("认领码不匹配：该 MR 已被其他会话认领或已被接管。")
    return cur


def update(base: Path, repo: str, mr: int, token: str, stage: Optional[str] = None,
           push_count: Optional[int] = None, note: Optional[str] = None) -> Dict[str, Any]:
    cur = _load(base, repo, mr, token)
    new = {**cur, "updated_at": now_iso()}
    if stage is not None:
        new["stage"] = stage
    if push_count is not None:
        new["push_count"] = push_count
    if note is not None:
        new["note"] = note
    write_json_atomic(claim_path(base, repo, mr), new)
    return new


def takeover(base: Path, repo: str, mr: int, session_id: str = "", workdir: str = "") -> Dict[str, Any]:
    """用户明确说"接管"之后才调用：旧认领码作废。"""
    try:
        claim_path(base, repo, mr).unlink()
    except FileNotFoundError:
        pass
    return claim(base, repo, mr, session_id, workdir)


def release(base: Path, repo: str, mr: int, token: str, note: str = "已处理", force: bool = False) -> bool:
    """释放前必须已调用 mark-handled（baseline_at 晚于认领时间），否则后台会把已处理的评论当新问题。"""
    cur = _load(base, repo, mr, token)
    st = read_json(state_path(base, repo, mr), {}) or {}
    if not force and (st.get("baseline_at") or "") < cur.get("claimed_at", ""):
        raise ClaimError("还没有调用 mark-handled，拒绝释放（否则已处理的评论会重新进收件箱）。")
    moved = inbox.move_to_done(base, repo, mr, note)
    claim_path(base, repo, mr).unlink()
    return moved
