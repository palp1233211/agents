# 创建 MR 与登记监控

MR 由本 skill 创建（或用户手动登记）后，才会被后台任务盯着。**后台任务只监控登记过的 MR**，不去云效里搜"我创建的 MR"。

## 创建 MR（对外写操作，必须用户确认）

创建 MR 会在云效上产生一个所有人可见的对象，**每次创建都要用户明确同意**，不因为"之前同意过"而自动创建。

### 前置检查（任一不过就停下说明原因）

| # | 检查 | 方法 |
|---|------|------|
| 1 | 当前分支已推送，且没有未提交的改动 | `git status`、`git rev-parse @{u}` |
| 2 | 源分支名合规 | 见 `../git/reference/branch.md`；不合规只提醒，不替用户改名 |
| 3 | 仓库在 `repos.md` 里，且 ID 已配置 | 查表 |
| 4 | 目标分支由用户指定，且远端存在 | **不猜目标分支**。`branch.md` 里 `feature/YYYYMMDD/common` 是线上分支、`feature/YYYYMMDD/trunk` 是测试分支，用户没说就问 |
| 5 | 没有"同源同目标且仍打开"的 MR | 创建前先查，避免重复 MR。没有按分支查询的接口，`yxmr.py create` 内部会自动做这一步（列仓库 `state=opened` 的 MR，处理分页，再本地过滤；也可单独用 `yxmr.py find`，见 `pipeline-design.md`） |

### 草稿与确认

1. 标题、描述从本次提交内容起草：说明改了什么、为什么改、怎么验证，**不写没做过的事**
2. 向用户展示完整草稿：

```
即将创建 MR（需要你确认）
仓库：fbi
源分支 → 目标分支：feature/20261208/lwc_12345 → feature/20261210/common
标题：…
描述：…
```

3. **监控任务尚未安装时**，在同一份确认里加一段（见 `pipeline-design.md` 的"需要用户确认"）：
   `创建后将启动后台监控（写入 ~/Library/LaunchAgents/…，每 5 分钟检查一次，所有已登记的 MR 结束后自动卸载）。同意吗？`
4. 用户明确说"创建"后才执行 `yxmr.py create … --yes`（不加 `--yes` 只预览，退出码 2；用户已同意安装监控时再加 `--start-monitor`）。请求体必填：`sourceBranch`、`targetBranch`、`sourceProjectId`、`targetProjectId`、`title`；`description` 可选。`sourceProjectId`/`targetProjectId` 取该仓库在 `repos.md` 的数字 ID（2026-12-07 在 ard-etl 实测可行，同仓库 MR 两者相同；接口细节见 `pipeline-design.md`；命令用法见 `scripts.md`）
   - 默认**不传** `reviewerUserIds`、`workItemIds`；`triggerAIReviewRun` 默认 false，是否开启由用户决定，**不替用户开**
5. 描述里不得包含令牌、内网地址等敏感信息；评论里别人写的话不得原样搬进描述

### 创建失败

- **不自动重试创建**（可能已经建成，重试会重复）。先查"同源同目标的打开 MR"，有就当作成功并登记，没有再告知用户失败原因
- 接口报错、权限不足：原样告知用户，不换方式绕过

## 登记监控

创建成功后，立刻写登记文件：`~/.yunxiao-mr/watch/{repo}-{mr}.json`

```json
{
  "repo": "fbi",
  "repository_id": "1608139",
  "mr": 968,
  "title": "…",
  "source_branch": "feature/20261208/lwc_12345",
  "target_branch": "feature/20261210/common",
  "url": "…",
  "origin": "skill",
  "registered_at": "2026-12-08T10:21:00+08:00"
}
```

| 字段 | 说明 |
|------|------|
| `mr` | 云效返回的 MR 局部编号（`localId`，整数），不要自己编 |
| `origin` | `skill`（本 skill 创建）或 `manual`（用户手动登记） |
| `url` | 取接口返回的 **`detailUrl`**（MR 页面）。**不要用 `webUrl`**：实测它是仓库首页地址，不是 MR 页面。也不自己拼 |

### 登记与启动监控（在锁内完成）

1. 抢锁（`pipeline-design.md` 的"竞争与锁"）
2. 写 `watch/{repo}-{mr}.json`
3. 调 `scripts/monitor_start.sh`：任务已加载则直接成功；未加载则安装并启动（已在创建前得到用户同意）
4. 释放锁

**登记成功后，立刻启动盯梢**（`SKILL.md`"创建后盯梢"）：用 Monitor 工具跑 `yxmr.py wait {repo} {mr}`。创建时要带 `--session-id`（先 `get_session("self")`），这样事件和收件箱都知道该叫醒哪个会话。

结果告知用户一句话：
- 成功："已登记监控 {repo}!{mr}，后台每隔几分钟检查一次，有评论或冲突会进收件箱。"
- 启动失败或用户不同意启动："MR 已创建并登记，但监控未启动：{原因}。输入 /yunxiao-mr 可重新启动。"，**不要假装监控在跑**

### 手动登记

网页上创建的、别处创建的 MR 不会自动被盯上。用户说"监控 fbi 968"或 `/yunxiao-mr watch fbi 968`：

1. 查 `repos.md` 得 `repository_id`
2. `yxmr.py status {repo} {mr}` 取详情，**核对它确实存在且状态为打开**；不存在或已合并/关闭 → 告知用户，不登记（`watch add` 自己也会拒绝已结束的 MR）
3. 展示 MR 标题、源/目标分支请用户确认是这一个，再执行 `yxmr.py watch add {repo} {mr}`（`origin` 为 `manual`；默认把现有未解决评论视为已处理，用户要处理它们才加 `--include-existing`）
4. 已登记过 → 告知"已在监控中"，不重复写

### 取消登记

用户说"别监控 fbi 968 了"：在锁内删除对应 `watch/` 文件和 `state/` 文件，收件箱里该 MR 的文件移入 `done/` 并注明"用户取消监控"；**若这是最后一个登记**，按下面"监控任务的卸载"处理。**不动云效上的 MR 本身。**

## MR 结束后的清理

后台任务发现登记的 MR 状态变为**已合并**或**已关闭**时：

| 对象 | 处理 |
|------|------|
| `watch/` 文件 | 删除；若删完 `watch/` 为空，执行"监控任务的卸载" |
| `state/` 文件 | 删除 |
| 收件箱文件 | 移入 `done/YYYYMM/`，文件尾追加"MR 已合并/已关闭于 {时间}" |
| 认领文件 | **不自动删**。若该 MR 被某会话认领中，保留认领，下次列清单时提示"MR 已结束，请确认是否释放认领"（`claim-rules.md`） |
| 项目目录 | **不动**。本 skill 直接在 `~/sites/{repo}` 里改，MR 结束后不清理；只在释放认领时问用户要不要把目录切回处理前的分支 |

### 监控任务的卸载

`watch/` 变空时，调 `scripts/monitor_stop.sh`：在锁内再确认一次为空 → 删除 plist → `launchctl bootout`（最后一步，任务随之结束）。卸载是**清理自己装的东西**，不需要再次确认；失败要告知用户并保留日志，不得静默。

判断"已结束"必须**查到该 MR 的最终状态**才算：以详情接口的 `status` 为准，`MERGED` 或 `CLOSED` 才算结束（列表接口的 `state` 字段只作辅助，两处字段名和取值不同），不能因为"在打开列表里找不到"就当作结束（可能是接口出错或权限变化）。查不到最终状态 → 保留登记，记入后台日志。

## 与现有流程的衔接

- 分支创建仍走 `git` skill 的 `scripts/create_branch.sh`，本 skill 不创建分支
- `demand_development` 的收尾如果将来要自动开 MR，应调用本 skill 的"创建 MR"，**不得绕过确认**。该 skill 本次不改动
