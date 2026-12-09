# 脚本用法

所有云效操作和本地状态操作都走一个入口：

```bash
python3 ~/.claude/skills/yunxiao-mr/scripts/yxmr.py <命令> [参数]
```

（软链还没建时用仓库里的路径 `~/sites/agents/skills/yunxiao-mr/scripts/yxmr.py`。）纯标准库，Python 3.9+，**不装任何依赖**。仓库名用 `repos.md` 里的名字（`fbi`、`ard-etl`…），脚本自己查 ID。令牌只读 `~/.config/yunxiao-mr/config.env`，权限不是 600 会拒绝运行。

失败时退出码为 1，错误信息在 stderr，**原样告诉用户，不要换方式绕过**。

## 查询（只读）

| 命令 | 作用 |
|------|------|
| `status {repo} {mr} [--json]` | 状态、冲突、落后/领先、未解决评论数、源分支最新提交、MR 地址 |
| `comments {repo} {mr} [--all] [--json]` | 未解决评论（`--all` 含已解决）。正文已归一化为纯文本，带 `comment_biz_id`、作者（是 MR 创建者本人会标"（MR 创建者本人）"）、位置、回复数 |
| `find {repo} [--source B] [--target B]` | 列仓库**打开的** MR，本地按分支过滤（接口没有分支过滤；不会去查已合并的） |
| `wait {repo} {mr} [--interval 60]` | **盯单个 MR**，给会话的 Monitor 工具用。有新事项才输出一行（只含编号和数量，**不含评论正文**），MR 结束或取消登记时输出结束行并退出；令牌失效输出 ERROR 并退出码 1。也会写收件箱，和定时任务共用同一把锁，认领期间只更新观察值。收件箱里有事项、没人认领、还没为它叫醒过就输出一行（定时任务先写的收件箱也算），每个事项只叫醒一次，续期不重复（记在 state 的 `session_notified_fingerprint`）。启动信息走 stderr，不触发通知 |
| `workdir {repo} {mr}` | 核对项目目录 `~/sites/{repo}` 当前分支是不是 MR 的源分支（只 `git fetch`，**不切分支、不 pull、不 stash**）；同时报告落后/领先、已跟踪文件的未提交改动。分支不对、本地落后、有未推送提交、分叉时退出码 2 并说明"要先问用户" |
| `verify-env {repo} {mr} [--path P]` | 检查能否在容器里验证改动：Docker 是否在跑、哪个容器挂载了项目目录（按挂载找，不按容器名；多个候选不替你选）、容器是否 Up、项目目录（默认 `~/sites/{repo}`）在容器里是否可见及容器内路径。**只检查，不跑测试**；不满足时退出码 1 并说明原因 |
| `watch list` | 登记列表、监控任务是否安装、哪些在认领中 |
| `monitor status` | 监控是否在跑、有无残留、有无健康告警（令牌失效等） |

## 创建与登记

| 命令 | 作用 |
|------|------|
| `create {repo} --source S --target T --title X [--description-file F]` | **不加 `--yes` 只预览**，退出码 2。用户明确确认后加 `--yes` 才真创建。同源同目标已有打开的 MR 时拒绝创建。失败**不自动重试**，要先 `find` 确认是不是已经建成 |
| 　`--start-monitor` | 仅在用户已同意安装监控任务时加 |
| 　`--session-id ID` | 创建它的会话 ID（`get_session("self")` 取得），写进登记文件和收件箱的 `origin_session`；`watch add`、`claim` 也有此参数 |
| 　`--no-watch` | 创建后不登记 |
| `watch add {repo} {mr} [--include-existing] [--start-monitor]` | 手动登记。默认把现有未解决评论视为已处理，免得登记瞬间轰炸收件箱；`--include-existing` 让它们进收件箱 |
| `watch remove {repo} {mr}` | 取消登记，收件箱文件移入 `done/`；登记空了会自动卸载监控任务 |

## 会话内

| 命令 | 作用 |
|------|------|
| `claim {repo} {mr} --session-id ID` | 认领，输出认领码（**要在对话里说出来**），并记下本会话 ID 供 Step 0 判断。已被认领则拒绝；同仓库的其它 MR 也被认领时会输出警告（共用一个项目目录，不能同时改） |
| `claim {repo} {mr} --takeover` | 用户明确说"接管"后才用，旧认领码作废 |
| `claim-update {repo} {mr} --token T [--stage S] [--push-count N] [--note X]` | 更新阶段（`proposing`/`awaiting_approval`/`executing`/`blocked`）和推送次数 |
| `reply {repo} {mr} --to {评论ID} --text X \| --text-file F [--resolve]` | 回复评论；`--resolve` 同时把**根评论**标记已解决。全局和行内评论都支持（行内评论的文件、行号、对比版本从父评论原样复制；父评论缺这些字段时拒绝） |
| `resolve {repo} {mr} --id {根评论ID}` | 只标记已解决。只能传根评论；评论原文原样回传，不会被改动 |
| `mark-handled {repo} {mr} --all \| --ids a,b` | **释放认领前必须调**：记录已处理的评论（含用户选"不改"的）并写新基线 |
| `release {repo} {mr} --token T [--note X]` | 释放认领，收件箱文件移入 `done/`。没调过 `mark-handled` 会拒绝 |

回复内容长或含引号时用 `--text-file -` 从标准输入传，避免命令行转义出错。回复和描述里出现令牌会被拒绝。

## 后台（用户一般不直接用）

| 命令 | 作用 |
|------|------|
| `poll` | 跑一轮检查。由 launchd 定时触发；抢不到锁说明上一轮还在跑，直接退出 |
| `monitor start [--dry-run]` | 安装并启动监控（**必须已得到用户同意**）。`--dry-run` 只打印 plist 和将执行的命令 |
| `monitor stop [--dry-run]` | 登记为空时卸载；还有登记则不动 |

`scripts/monitor_start.sh`、`monitor_stop.sh`、`poll.sh` 是上面三条后台命令背后的 shell 脚本。间隔默认 300 秒，可用环境变量 `YUNXIAO_MR_INTERVAL` 在安装时指定。

## 代码结构与测试

```
scripts/yxmr.py            入口
scripts/yxmr/              config / api / model / assess / poll / handled / claim / watch / inbox / mr / commands / cli
scripts/*.sh               launchd 安装、卸载、触发
tests/                     python3 -m unittest discover -s tests -t .   （含内存假云效服务，不联网）
```

改动脚本后必须跑一遍单元测试。涉及真实接口的行为，以 `pipeline-design.md` 里的实测记录为准，不要凭文档字段表改解析。

## 运行时数据（不在仓库里）

`~/.yunxiao-mr/{watch,inbox,claimed,done,state}/`，可用环境变量 `YUNXIAO_MR_HOME` 改位置（测试用）。检查日志在 `state/poller.log`（自动轮转），launchd 自己的输出在 `state/launchd.log`。
