"""命令行入口：python3 scripts/yxmr.py <命令> ..."""
from __future__ import annotations

import argparse
import sys
from typing import List, Optional

from . import commands as c
from .api import ApiError
from .config import ConfigError
from .lock import LockTimeout


def _mr(p: argparse.ArgumentParser) -> None:
    p.add_argument("repo")
    p.add_argument("mr", type=int)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="yxmr", description="云效 MR 监控与处理")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("status", help="MR 状态"); _mr(s); s.add_argument("--json", action="store_true"); s.set_defaults(fn=c.cmd_status)
    s = sub.add_parser("comments", help="列评论（默认只列未解决）"); _mr(s); s.add_argument("--all", action="store_true"); s.add_argument("--json", action="store_true"); s.set_defaults(fn=c.cmd_comments)
    s = sub.add_parser("find", help="列仓库打开的 MR，可按分支过滤"); s.add_argument("repo"); s.add_argument("--source"); s.add_argument("--target"); s.set_defaults(fn=c.cmd_find)

    s = sub.add_parser("create", help="创建 MR（不加 --yes 只预览）")
    s.add_argument("repo"); s.add_argument("--source", required=True); s.add_argument("--target", required=True)
    s.add_argument("--title", required=True); s.add_argument("--description-file")
    s.add_argument("--yes", action="store_true", help="用户已明确确认创建")
    s.add_argument("--no-watch", action="store_true"); s.add_argument("--start-monitor", action="store_true", help="用户已同意安装监控任务")
    s.add_argument("--session-id", help="创建它的会话 ID（get_session self 取得），用于之后直接叫醒该会话")
    s.set_defaults(fn=c.cmd_create)

    w = sub.add_parser("watch", help="登记/取消/列出监控").add_subparsers(dest="wcmd", required=True)
    s = w.add_parser("add"); _mr(s); s.add_argument("--include-existing", action="store_true", help="现有未解决评论也进收件箱"); s.add_argument("--start-monitor", action="store_true"); s.add_argument("--session-id"); s.set_defaults(fn=c.cmd_watch_add)
    s = w.add_parser("remove"); _mr(s); s.set_defaults(fn=c.cmd_watch_remove)
    s = w.add_parser("list"); s.set_defaults(fn=c.cmd_watch_list)

    s = sub.add_parser("reply", help="回复评论（--resolve 同时标记根评论已解决）"); _mr(s)
    s.add_argument("--to", required=True, help="被回复评论的 comment_biz_id")
    g = s.add_mutually_exclusive_group(required=True); g.add_argument("--text"); g.add_argument("--text-file", help="文件路径，- 表示标准输入")
    s.add_argument("--resolve", action="store_true"); s.set_defaults(fn=c.cmd_reply)
    s = sub.add_parser("resolve", help="标记根评论已解决"); _mr(s); s.add_argument("--id", required=True); s.set_defaults(fn=c.cmd_resolve)

    s = sub.add_parser("mark-handled", help="会话收尾：记录已处理评论并写新基线"); _mr(s)
    s.add_argument("--ids", help="逗号分隔的 comment_biz_id"); s.add_argument("--all", action="store_true"); s.set_defaults(fn=c.cmd_mark_handled)

    s = sub.add_parser("claim", help="认领 MR"); _mr(s); s.add_argument("--takeover", action="store_true", help="用户明确说接管后才用"); s.add_argument("--session-id", help="本会话 ID，写进认领文件，用来判断本会话是否已有进行中的 MR"); s.set_defaults(fn=c.cmd_claim)
    s = sub.add_parser("claim-update", help="更新认领阶段/推送次数"); _mr(s); s.add_argument("--token", required=True)
    s.add_argument("--stage", choices=["proposing", "awaiting_approval", "executing", "blocked"]); s.add_argument("--push-count", type=int); s.add_argument("--note"); s.set_defaults(fn=c.cmd_claim_update)
    s = sub.add_parser("release", help="释放认领（需已 mark-handled）"); _mr(s); s.add_argument("--token", required=True); s.add_argument("--note", default="已处理"); s.add_argument("--force", action="store_true"); s.set_defaults(fn=c.cmd_release)

    s = sub.add_parser("verify-env", help="检查能否在容器里验证这个 MR 的改动（Docker、容器、目录可见性）"); _mr(s); s.add_argument("--path", help="默认是项目本地目录"); s.set_defaults(fn=c.cmd_verify_env)
    s = sub.add_parser("workdir", help="核对项目目录当前分支是不是 MR 的源分支（只读，不切分支；退出码 2 = 要先问用户）"); _mr(s); s.set_defaults(fn=c.cmd_workdir)
    s = sub.add_parser("wait", help="盯单个 MR，有新事项输出一行（给会话的 Monitor 用）"); _mr(s); s.add_argument("--interval", type=float, default=60.0); s.set_defaults(fn=c.cmd_wait)
    s = sub.add_parser("poll", help="执行一轮检查（由定时任务调用）"); s.set_defaults(fn=c.cmd_poll)
    s = sub.add_parser("monitor", help="监控任务状态/启动/卸载"); s.add_argument("action", choices=["status", "start", "stop"]); s.add_argument("--dry-run", action="store_true"); s.set_defaults(fn=c.cmd_monitor)
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        args.fn(args)
        return 0
    except (c.CommandError, ConfigError) as err:
        print(f"错误：{err}", file=sys.stderr)
    except ApiError as err:
        hint = "（令牌失效或无权限，请检查 ~/.config/yunxiao-mr/config.env）" if err.is_auth else ""
        print(f"云效接口错误：{err}{hint}", file=sys.stderr)
    except LockTimeout as err:
        print(f"错误：{err}。可能另一个检查/登记正在进行，稍后重试。", file=sys.stderr)
    except (ValueError, RuntimeError) as err:
        print(f"错误：{err}", file=sys.stderr)
    return 1
