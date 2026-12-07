"""命令实现。输出给 Claude 读：简短、一行一事，不打印令牌。"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import claim as claimops
from . import docker_env, handled, mr as mrops, poll as pollops, watch, watcher, workdir as workdirops
from .api import Client
from .config import (ConfigError, home, load_credentials, load_org_id, load_repos,
                     resolve_repo)
from .lock import locked
from .model import is_open
from .store import ensure_dirs, read_json


class CommandError(Exception):
    """可预期的失败：消息直接给用户，退出码 1。"""


def make_client() -> Client:
    cred = load_credentials()
    return Client(cred.token, cred.api_base, load_org_id())


def base_dir() -> Path:
    base = home()
    ensure_dirs(base)
    return base


def lock_path(base: Path) -> Path:
    return base / "state" / "lock"


def _entry(base: Path, repo: str, mr: int) -> Dict[str, Any]:
    entry = read_json(watch.watch_path(base, repo, mr))
    if not entry:
        raise CommandError(f"{repo}!{mr} 没有登记监控。先执行 watch add。")
    return entry


def _guard_secret(text: str) -> None:
    """回复和描述里不得出现令牌。"""
    token = load_credentials().token
    if token and token in text:
        raise CommandError("文本里包含令牌，已拒绝。")


def _out(obj: Any, as_json: bool, lines: List[str]) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2) if as_json else "\n".join(lines))


# --- 查询 ---

def cmd_status(args) -> None:
    repo = resolve_repo(args.repo)
    client = make_client()
    d = mrops.get_detail(client, repo.repository_id, args.mr)
    head = mrops.get_head(client, repo.repository_id, args.mr)
    info = {"repo": repo.name, "mr": args.mr, "title": d.get("title"), "status": d.get("status"),
            "conflict": d.get("conflictCheckStatus"), "behind": d.get("behind"), "ahead": d.get("ahead"),
            "unresolved": d.get("unResolvedCommentCount"), "total": d.get("totalCommentCount"),
            "source": d.get("sourceBranch"), "target": d.get("targetBranch"), "head": head,
            "url": d.get("detailUrl")}
    _out(info, args.json, [
        f"{repo.name}!{args.mr} {info['title']}",
        f"状态 {info['status']} · 冲突 {info['conflict']} · 落后 {info['behind']} / 领先 {info['ahead']}",
        f"未解决评论 {info['unresolved']} / 共 {info['total']} · 源分支最新提交 {head}",
        f"{info['source']} → {info['target']}", f"{info['url']}"])


def cmd_comments(args) -> None:
    repo = resolve_repo(args.repo)
    client = make_client()
    comments = mrops.list_comments(client, repo.repository_id, args.mr, open_only=not args.all)
    creator = str((mrops.get_detail(client, repo.repository_id, args.mr).get("author") or {}).get("userId") or "")
    if args.json:
        print(json.dumps([c.__dict__ for c in comments], ensure_ascii=False, indent=2))
        return
    if not comments:
        print("没有未解决评论" if not args.all else "没有评论")
    for c in comments:
        who = f"{c.author}{'（MR 创建者本人）' if creator and c.author_id == creator else ''}"
        print(f"[{c.id}] {who} · {c.location} · 回复 {c.reply_count} · {'未解决' if is_open(c) else '已解决'}")
        print(f"```text\n{c.content}\n```")


def cmd_find(args) -> None:
    repo = resolve_repo(args.repo)
    found = mrops.find_opened(make_client(), repo.repository_id, args.source, args.target)
    if not found:
        print("没有符合条件的打开的 MR")
    for m in found:
        print(f"{repo.name}!{m['localId']} {m.get('state')} {m.get('sourceBranch')} → {m.get('targetBranch')} {m.get('title')}")


# --- 创建与登记 ---

def _register_with_monitor(base: Path, repo, detail: Dict[str, Any], origin: str,
                           include_existing: bool, start_monitor: bool, client: Client,
                           session_id: str = "") -> List[str]:
    lines: List[str] = []
    with locked(lock_path(base)):
        entry = watch.register(base, repo.name, repo.repository_id, detail, origin, session_id)
        if not include_existing:
            r = handled.mark_handled(client, base, entry, None)
            lines.append(f"现有 {r['handled']} 条未解决评论视为已处理，不会进收件箱")
        lines.append(f"已登记监控 {repo.name}!{entry['mr']}")
        if start_monitor:
            try:
                lines.append(f"监控已启动：{watch.monitor_start()}")
            except RuntimeError as err:
                lines.append(f"MR 已登记，但监控未启动：{err}")
        else:
            lines.append("监控未启动（用户未同意或未指定 --start-monitor）；输入 /yunxiao-mr 可重新启动")
    return lines


def cmd_create(args) -> None:
    repo = resolve_repo(args.repo)
    description = Path(args.description_file).read_text(encoding="utf-8") if args.description_file else ""
    if not args.yes:
        print(f"【预览，未创建】{repo.name}：{args.source} → {args.target}\n标题：{args.title}\n描述：{description or '（空）'}")
        print("用户确认后加 --yes 重新执行。")
        raise SystemExit(2)
    _guard_secret(args.title + description)
    client = make_client()
    existing = mrops.find_opened(client, repo.repository_id, args.source, args.target)
    if existing:
        raise CommandError(f"已存在同源同目标的打开 MR：{repo.name}!{existing[0]['localId']}，不重复创建。"
                           "如需监控它，用 watch add。")
    try:
        detail = mrops.create(client, repo.repository_id, args.source, args.target, args.title, description)
    except Exception as err:
        raise CommandError(f"创建失败：{err}。不要自动重试：先用 find 确认是否已经建成。") from None
    print(f"已创建 {repo.name}!{detail['localId']} {detail.get('detailUrl')}")
    if not args.no_watch:
        base = base_dir()
        for line in _register_with_monitor(base, repo, detail, "skill", True, args.start_monitor, client,
                                           args.session_id or ""):
            print(line)


def cmd_watch_add(args) -> None:
    repo = resolve_repo(args.repo)
    client, base = make_client(), base_dir()
    detail = mrops.get_detail(client, repo.repository_id, args.mr)
    if detail.get("status") in ("MERGED", "CLOSED"):
        raise CommandError(f"{repo.name}!{args.mr} 已{detail['status']}，不登记。")
    if watch.is_watched(base, repo.name, args.mr):
        print(f"{repo.name}!{args.mr} 已在监控中")
        return
    print(f"{repo.name}!{args.mr} {detail.get('title')}  {detail.get('sourceBranch')} → {detail.get('targetBranch')}")
    for line in _register_with_monitor(base, repo, detail, "manual", args.include_existing,
                                       args.start_monitor, client, args.session_id or ""):
        print(line)


def cmd_watch_remove(args) -> None:
    repo, base = resolve_repo(args.repo), base_dir()
    with locked(lock_path(base)):
        if not watch.is_watched(base, repo.name, args.mr):
            raise CommandError(f"{repo.name}!{args.mr} 没有登记。")
        watch.unregister(base, repo.name, args.mr, "用户取消监控")
        print(f"已取消监控 {repo.name}!{args.mr}")
        out = watch.monitor_stop_if_empty(base)
        if out is not None:
            print(f"已无登记，监控任务已卸载：{out}")


def cmd_watch_list(args) -> None:
    base = base_dir()
    entries = watch.list_entries(base)
    print(f"监控任务：{'已安装' if watch.monitor_installed() else '未安装'} · 登记 {len(entries)} 个")
    for e in entries:
        claimed = "（认领中）" if watch.claim_path(base, e["repo"], e["mr"]).exists() else ""
        print(f"{e['repo']}!{e['mr']} {e.get('origin')} {e.get('title')}{claimed}")


# --- 评论 ---

def cmd_reply(args) -> None:
    repo = resolve_repo(args.repo)
    text = sys.stdin.read() if args.text_file == "-" else (
        Path(args.text_file).read_text(encoding="utf-8") if args.text_file else args.text)
    text = (text or "").strip()
    if not text:
        raise CommandError("回复内容为空。")
    _guard_secret(text)
    client = make_client()
    parent = mrops.get_comment(client, repo.repository_id, args.mr, args.to)
    if parent.resolved and not args.resolve:
        print("提示：该评论已被解决（可能已被他人或 AI 审查关闭），仍按要求回复")
    created = mrops.reply(client, repo.repository_id, args.mr, parent, text)
    print(f"已回复 {created.get('comment_biz_id')}")
    if args.resolve:
        _resolve(client, repo.repository_id, args.mr, args.to)


def _resolve(client: Client, repository_id: str, mr: int, comment_id: str) -> None:
    root = mrops.get_comment(client, repository_id, mr, comment_id)
    if root.resolved:
        print("该评论已是解决状态，跳过")
        return
    mrops.resolve(client, repository_id, mr, root)
    print(f"已标记解决 {comment_id}")


def cmd_resolve(args) -> None:
    repo = resolve_repo(args.repo)
    _resolve(make_client(), repo.repository_id, args.mr, args.id)


def cmd_mark_handled(args) -> None:
    repo, base = resolve_repo(args.repo), base_dir()
    entry = _entry(base, repo.name, args.mr)
    ids = None if args.all else [i for i in (args.ids or "").split(",") if i]
    if ids is not None and not ids:
        raise CommandError("用 --ids a,b 指定评论，或 --all 表示当前所有未解决评论都已处理。")
    with locked(lock_path(base)):
        r = handled.mark_handled(make_client(), base, entry, ids)
    print(f"已记录 {r['handled']} 条已处理评论；剩余待处理评论 {r['pending']} 条；冲突 {r['conflict']}")
    if r["ignored_not_open"]:
        print(f"这些评论 ID 不在未解决列表里，已忽略：{', '.join(r['ignored_not_open'])}")


# --- 认领 ---

def cmd_claim(args) -> None:
    base = base_dir()
    repo = resolve_repo(args.repo).name
    try:
        wd = str(resolve_repo(args.repo).local_dir)
        data = (claimops.takeover(base, repo, args.mr, args.session_id or "", wd) if args.takeover
                else claimops.claim(base, repo, args.mr, args.session_id or "", wd))
    except claimops.ClaimError as err:
        raise CommandError(str(err)) from None
    print(f"已认领 {repo}!{args.mr}，认领码 {data['claim_token']}（请在对话里说出认领码）")
    print(f"工作目录：{data['workdir']}（直接在这里改，先用 workdir 命令核对当前分支）")
    for other in claimops.same_repo_claims(base, repo, args.mr):
        print(f"警告：同仓库的 {repo}!{other['mr']} 也在被认领（阶段 {other.get('stage')}，认领码 {other.get('claim_token')}）。"
              f"两个 MR 共用 {data['workdir']}，不能同时改：先处理完一个并确认分支，再动另一个。")


def cmd_claim_update(args) -> None:
    base, repo = base_dir(), resolve_repo(args.repo).name
    try:
        d = claimops.update(base, repo, args.mr, args.token, args.stage, args.push_count, args.note)
    except claimops.ClaimError as err:
        raise CommandError(str(err)) from None
    print(f"已更新：阶段 {d['stage']} · 推送 {d['push_count']} 次")


def cmd_release(args) -> None:
    base, repo = base_dir(), resolve_repo(args.repo).name
    try:
        moved = claimops.release(base, repo, args.mr, args.token, args.note, args.force)
    except claimops.ClaimError as err:
        raise CommandError(str(err)) from None
    print(f"已释放 {repo}!{args.mr}；收件箱文件{'已移入 done/' if moved else '不存在'}")


# --- 后台 ---

def cmd_wait(args) -> None:
    repo = resolve_repo(args.repo)
    base = base_dir()
    _entry(base, repo.name, args.mr)   # 必须已登记
    print(f"开始盯 {repo.name}!{args.mr}，每 {args.interval:g} 秒检查一次；有新事项才输出一行。", file=sys.stderr)
    raise SystemExit(watcher.run(make_client(), base, repo.name, args.mr, args.interval))


def cmd_verify_env(args) -> None:
    repo, base = resolve_repo(args.repo), base_dir()
    path = args.path or str(repo.local_dir)
    r = docker_env.check(repo.name, path)
    print(f"Docker：{'运行中' if r.docker_running else '不可用'} · 容器：{r.container or '无'}"
          f"（{'Up' if r.container_up else '未运行'}）")
    for src, dest in r.mounts:
        print(f"挂载：{src} -> {dest}")
    print(f"目录：{path} -> 容器内 {r.container_path or '不可见'}")
    for p in r.problems:
        print(f"问题：{p}")
    if not r.ready:
        raise SystemExit(1)
    print("可以在容器内验证（路径用上面的容器内路径）。运行前仍要按 docker-containers.md 检查 country_code 和数据库配置")


def cmd_workdir(args) -> None:
    """核对项目目录当前分支是不是 MR 的源分支。只读，不切分支。退出码 2 表示需要先问用户。"""
    repo = resolve_repo(args.repo)
    detail = mrops.get_detail(make_client(), repo.repository_id, args.mr)
    r = workdirops.inspect(str(repo.local_dir), detail.get("sourceBranch") or "")
    print(f"目录：{r.path}")
    print(f"当前分支：{r.current or '未知'} · MR 源分支：{r.target} · {'一致' if r.on_target else '不一致'}")
    if r.on_target:
        print(f"相对 origin/{r.target}：落后 {r.behind} / 领先 {r.ahead} · 未提交改动 {len(r.dirty_files)} 个文件")
    for n in r.notes:
        print(f"提示：{n}")
    for p in r.problems:
        print(f"需要先问用户：{p}")
    if r.problems:
        raise SystemExit(2)
    print("可以直接在这个目录里改")


def cmd_poll(args) -> None:
    base = base_dir()
    raise SystemExit(pollops.run(make_client(), base))


def cmd_monitor(args) -> None:
    base = base_dir()
    if args.action == "status":
        entries = watch.list_entries(base)
        health = read_json(base / "state" / "poller-health.json")
        print(f"plist：{'存在' if watch.monitor_installed() else '不存在'} · 已加载：{'是' if watch.monitor_loaded() else '否'} · 登记 {len(entries)} 个")
        if entries and not watch.monitor_installed():
            print(f"警告：监控未运行，有 {len(entries)} 个 MR 没有被盯")
        if not entries and watch.monitor_installed():
            print("警告：监控任务残留（没有登记但 plist 仍在）")
        if health:
            print(f"警告：{health.get('reason')}（{health.get('since')}）")
        return
    with locked(lock_path(base)):
        if args.action == "start":
            print(watch.monitor_start(args.dry_run))
        else:
            out = watch.monitor_stop_if_empty(base, args.dry_run)
            print(out if out is not None else "还有登记的 MR，不卸载")
