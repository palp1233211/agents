"""内存里的假云效服务，行为按 2026-12-07 的实测结论实现。"""
import json
import re
import sys
from urllib.parse import urlsplit
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from yxmr.api import Client  # noqa: E402

ORG = "org1"
RID = "100"


class FakeServer:
    def __init__(self):
        self.mr = {"localId": 7, "status": "TO_BE_MERGED", "conflictCheckStatus": "NO_CONFLICT",
                   "title": "t", "sourceBranch": "feat", "targetBranch": "master", "behind": 3, "ahead": 1,
                   "detailUrl": "http://mr/7"}
        self.comments = []          # 根评论，child_comments_list 内嵌
        self.head = "aaaa1111"
        self.calls = []
        self.fail_next = []         # 预置的 (status, body) 失败
        self._n = 0

    # --- 测试里用的构造方法 ---
    def add_comment(self, text="请判空", author="张三"):
        self._n += 1
        c = {"comment_biz_id": f"c{self._n}", "comment_type": "GLOBAL_COMMENT", "content": text,
             "resolved": False, "state": "OPENED", "is_deleted": False, "last_edit_time": None,
             "parent_comment_biz_id": None, "child_comments_list": [], "author": {"name": author},
             "related_patchset": {"patchSetBizId": "ps1"}, "comment_time": "2026-12-07T10:00:00+08:00"}
        self.comments.append(c)
        return c["comment_biz_id"]

    def _all(self):
        for c in self.comments:
            yield c
            yield from c["child_comments_list"]

    def detail(self):
        allc = list(self._all())
        return {**self.mr, "totalCommentCount": len(allc),
                "unResolvedCommentCount": len([c for c in allc if not c["resolved"]])}

    # --- 传输层 ---
    def transport(self, req, timeout):
        parts = urlsplit(req.full_url)
        path, query = parts.path, parts.query
        params = dict(p.split("=", 1) for p in query.split("&") if "=" in p)
        body = json.loads(req.data) if req.data else None
        self.calls.append((req.get_method(), path.split("/oapi/v1/codeup/organizations/")[-1], body))
        if self.fail_next:
            status, payload = self.fail_next.pop(0)
            return status, {}, json.dumps(payload).encode()
        status, headers, data = self._route(req.get_method(), path, params, body)
        return status, headers, json.dumps(data, ensure_ascii=False).encode()

    def _route(self, method, path, params, body):
        base = f"/oapi/v1/codeup/organizations/{ORG}"
        mr = f"{base}/repositories/{RID}/changeRequests/7"
        if method == "GET" and path == mr:
            return 200, {}, self.detail()
        if method == "GET" and path == mr + "/diffs/patches":
            return 200, {}, [{"relatedMergeItemType": "MERGE_SOURCE", "versionNo": 1, "shortId": "old00000"},
                             {"relatedMergeItemType": "MERGE_SOURCE", "versionNo": 2, "shortId": self.head},
                             {"relatedMergeItemType": "MERGE_TARGET", "versionNo": 2, "shortId": "tgt"}]
        if method == "POST" and path == mr + "/comments/list":
            items = self.comments
            if body.get("resolved") is False:
                items = [c for c in items if not c["resolved"]]
            if body.get("state"):
                items = [c for c in items if c["state"] == body["state"]]
            if body.get("comment_biz_id_list"):
                ids = set(body["comment_biz_id_list"])
                items = [c for c in self.comments if c["comment_biz_id"] in ids
                         or any(k["comment_biz_id"] in ids for k in c["child_comments_list"])]
            per = int(params.get("perPage", 20)); page = int(params.get("page", 1))
            return 200, {"x-total": str(len(items)), "x-per-page": str(per), "x-next-page": str(page)}, \
                items[(page - 1) * per: page * per]
        if method == "POST" and path == mr + "/comments":
            parent = next(c for c in self.comments if c["comment_biz_id"] == body["parent_comment_biz_id"])
            self._n += 1
            child = {"comment_biz_id": f"c{self._n}", "comment_type": body["comment_type"], "content": body["content"],
                     "resolved": False, "state": "OPENED", "is_deleted": False, "last_edit_time": None,
                     "parent_comment_biz_id": parent["comment_biz_id"], "child_comments_list": [],
                     "author": {"name": "我"}, "related_patchset": {"patchSetBizId": body["patchset_biz_id"]}}
            parent["child_comments_list"].append(child)
            return 200, {}, child
        m = re.fullmatch(re.escape(mr) + r"/comments/(\w+)", path)
        if method == "PUT" and m:
            if "content" not in body:
                return 400, {}, {"message": "\"content\" not given"}
            target = next((c for c in self.comments if c["comment_biz_id"] == m.group(1)), None)
            if target is None:
                return 400, {}, {"errorMessage": "only root comment can change resolve status"}
            target["resolved"] = body["resolved"]
            for k in target["child_comments_list"]:
                k["resolved"] = body["resolved"]
            return 200, {}, {"result": True}
        if method == "GET" and path == f"{base}/changeRequests":
            return 200, {"x-total": "1", "x-per-page": params.get("perPage", "20"), "x-next-page": "1"}, \
                [{"localId": 7, "sourceBranch": "feat", "targetBranch": "master", "state": "TO_BE_MERGED"}]
        if method == "POST" and path == f"{base}/repositories/{RID}/changeRequests":
            return 200, {}, {**self.mr, "localId": 8, "title": body["title"]}
        return 404, {}, {"errorMessage": f"no route {method} {path}"}


def make_client(server):
    return Client("secret-token", "http://x", ORG, transport=server.transport, sleep=lambda s: None)


def entry():
    return {"repo": "demo", "repository_id": RID, "mr": 7, "title": "t", "source_branch": "feat",
            "target_branch": "master", "url": "http://mr/7", "origin": "skill"}
