"""云效 MR 的接口操作：详情、评论、创建、查找、回复、解决。"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from .api import ApiError, Client
from .model import Comment, parse_comment

PER_PAGE = 100


def get_detail(client: Client, repository_id: str, mr: int) -> Dict[str, Any]:
    return client.get(client.mr_path(repository_id, mr)).data


def get_head(client: Client, repository_id: str, mr: int) -> Optional[str]:
    """源分支一侧最新版本的提交短号（详情接口里没有这个字段）。"""
    patches = client.get(client.mr_path(repository_id, mr, "diffs", "patches")).data or []
    sources = [p for p in patches if p.get("relatedMergeItemType") == "MERGE_SOURCE"]
    if not sources:
        return None
    latest = max(sources, key=lambda p: p.get("versionNo") or 0)
    return latest.get("shortId") or (latest.get("commitId") or "")[:8] or None


def list_comments(client: Client, repository_id: str, mr: int, open_only: bool = True) -> List[Comment]:
    body: Dict[str, Any] = {"resolved": False, "state": "OPENED"} if open_only else {}
    path = client.mr_path(repository_id, mr, "comments", "list")
    items = client.pages(
        lambda page: client.post(path, body, params={"page": page, "perPage": PER_PAGE}), PER_PAGE)
    return [parse_comment(d) for d in items if not d.get("is_deleted")]


def get_comment(client: Client, repository_id: str, mr: int, comment_id: str) -> Comment:
    path = client.mr_path(repository_id, mr, "comments", "list")
    items = client.post(path, {"comment_biz_id_list": [comment_id]}).data or []
    for d in items:
        if d.get("comment_biz_id") == comment_id:
            return parse_comment(d)
        for child in d.get("child_comments_list") or []:
            if isinstance(child, dict) and child.get("comment_biz_id") == comment_id:
                return parse_comment({**child, "related_patchset": child.get("related_patchset") or d.get("related_patchset")})
    raise ApiError(404, f"找不到评论 {comment_id}")


def find_opened(client: Client, repository_id: str, source: Optional[str] = None,
                target: Optional[str] = None) -> List[Dict[str, Any]]:
    """列仓库里打开的 MR 后本地按分支过滤（接口没有分支过滤）。绝不查 merged：量很大。"""
    path = f"/oapi/v1/codeup/organizations/{client.org_id}/changeRequests"
    items = client.pages(lambda page: client.get(path, params={
        "projectIds": repository_id, "state": "opened", "perPage": PER_PAGE, "page": page}), PER_PAGE)
    return [m for m in items
            if (source is None or m.get("sourceBranch") == source)
            and (target is None or m.get("targetBranch") == target)]


def create(client: Client, repository_id: str, source: str, target: str, title: str,
           description: str = "") -> Dict[str, Any]:
    """创建 MR。调用方必须已得到用户确认；不重试。同仓库 MR 的两个 ProjectId 相同。"""
    body: Dict[str, Any] = {
        "sourceBranch": source, "targetBranch": target, "title": title,
        "sourceProjectId": int(repository_id), "targetProjectId": int(repository_id)}
    if description:
        body["description"] = description
    return client.post(client.repo_path(repository_id, "changeRequests"), body).data


def reply(client: Client, repository_id: str, mr: int, parent: Comment, text: str) -> Dict[str, Any]:
    """回复评论（全局或行内）。行内评论的文件、行号、对比版本从父评论原样复制。"""
    if parent.comment_type not in ("GLOBAL_COMMENT", "INLINE_COMMENT"):
        raise ValueError(f"不认识的评论类型 {parent.comment_type!r}，不回复。")
    if not parent.patchset_id:
        raise ValueError("父评论缺少 patchset 信息，无法回复。")
    body = {"comment_type": parent.comment_type, "content": text, "draft": False,
            "patchset_biz_id": parent.patchset_id, "resolved": False,
            "parent_comment_biz_id": parent.id}
    if parent.comment_type == "INLINE_COMMENT":
        missing = [n for n, v in (("文件", parent.file_path), ("行号", parent.line_number),
                                  ("from_patchset", parent.from_patchset_id),
                                  ("to_patchset", parent.to_patchset_id)) if not v]
        if missing:
            raise ValueError(f"行内评论缺少{'、'.join(missing)}，无法回复。")
        body.update({"file_path": parent.file_path, "line_number": parent.line_number,
                     "from_patchset_biz_id": parent.from_patchset_id,
                     "to_patchset_biz_id": parent.to_patchset_id})
    return client.post(client.mr_path(repository_id, mr, "comments"), body).data


def resolve(client: Client, repository_id: str, mr: int, root: Comment) -> None:
    """只有根评论能改解决状态；content 必填且必须原样回传，避免改动原文。"""
    if not root.is_root:
        raise ValueError("只有根评论能标记已解决，请传根评论的 ID。")
    path = client.mr_path(repository_id, mr, "comments", root.id)
    client.put(path, {"resolved": True, "content": root.raw_content})
