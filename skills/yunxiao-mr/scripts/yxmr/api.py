"""云效 OpenAPI 客户端。只用标准库；令牌只放请求头，不进异常信息和日志。"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterator, Optional, Tuple

MAX_PAGES = 20


class ApiError(Exception):
    def __init__(self, status: int, message: str, error_code: str = ""):
        super().__init__(f"HTTP {status} {error_code} {message}".strip())
        self.status = status
        self.message = message
        self.error_code = error_code

    @property
    def is_auth(self) -> bool:
        return self.status in (401, 403)


@dataclass(frozen=True)
class Response:
    status: int
    headers: Dict[str, str]
    data: Any


Transport = Callable[[urllib.request.Request, float], Tuple[int, Dict[str, str], bytes]]


def _urllib_transport(req: urllib.request.Request, timeout: float):
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, {k.lower(): v for k, v in resp.getheaders()}, resp.read()
    except urllib.error.HTTPError as err:
        return err.code, {k.lower(): v for k, v in err.headers.items()}, err.read()


class Client:
    def __init__(self, token: str, api_base: str, org_id: str,
                 transport: Transport = _urllib_transport, timeout: float = 20.0,
                 sleep: Callable[[float], None] = time.sleep):
        self._token = token
        self._base = api_base.rstrip("/")
        self.org_id = org_id
        self._transport = transport
        self._timeout = timeout
        self._sleep = sleep

    # --- 路径 ---
    def repo_path(self, repository_id: str, *parts: Any) -> str:
        base = f"/oapi/v1/codeup/organizations/{self.org_id}/repositories/{repository_id}"
        return "/".join([base, *[str(p) for p in parts]])

    def mr_path(self, repository_id: str, mr: int, *parts: Any) -> str:
        return self.repo_path(repository_id, "changeRequests", mr, *parts)

    # --- 请求 ---
    def _once(self, method: str, path: str, params: Optional[Dict[str, Any]],
              body: Optional[Dict[str, Any]]) -> Response:
        url = self._base + path
        if params:
            url += "?" + urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, method=method, data=data, headers={
            "x-yunxiao-token": self._token, "Content-Type": "application/json"})
        status, headers, raw = self._transport(req, self._timeout)
        text = raw.decode("utf-8", errors="replace")
        try:
            parsed = json.loads(text) if text else None
        except ValueError:
            parsed = text
        if status >= 400:
            msg, code = text[:300], ""
            if isinstance(parsed, dict):
                msg = str(parsed.get("errorMessage") or parsed.get("message") or msg)
                code = str(parsed.get("errorCode") or "")
            raise ApiError(status, msg, code)
        return Response(status, headers, parsed)

    def request(self, method: str, path: str, params: Optional[Dict[str, Any]] = None,
                body: Optional[Dict[str, Any]] = None, retries: int = 0) -> Response:
        """只有 GET 允许重试（网络错误、5xx）。写请求绝不重试：可能已经生效。"""
        attempt = 0
        while True:
            try:
                return self._once(method, path, params, body)
            except ApiError as err:
                transient = err.status >= 500
                if not (transient and attempt < retries):
                    raise
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as err:
                if attempt >= retries:
                    raise ApiError(0, f"网络错误：{type(err).__name__}") from None
            attempt += 1
            self._sleep(1.5 * attempt)

    def get(self, path: str, params: Optional[Dict[str, Any]] = None) -> Response:
        return self.request("GET", path, params=params, retries=2)

    def post(self, path: str, body: Dict[str, Any], params: Optional[Dict[str, Any]] = None) -> Response:
        return self.request("POST", path, params=params, body=body)

    def put(self, path: str, body: Dict[str, Any]) -> Response:
        return self.request("PUT", path, body=body)

    # --- 翻页 ---
    def pages(self, fetch: Callable[[int], Response], per_page: int) -> Iterator[Any]:
        """按 x-total / x-per-page 翻页。注意：只有 1 条结果时 x-next-page 也是 1，不能靠它判断。"""
        for page in range(1, MAX_PAGES + 1):
            resp = fetch(page)
            items = resp.data if isinstance(resp.data, list) else []
            yield from items
            total = _to_int(resp.headers.get("x-total"))
            size = _to_int(resp.headers.get("x-per-page")) or per_page
            if not items or total is None or page * size >= total:
                return


def _to_int(value: Optional[str]) -> Optional[int]:
    try:
        return int(value) if value is not None else None
    except ValueError:
        return None
