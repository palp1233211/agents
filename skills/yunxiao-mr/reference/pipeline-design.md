# 后台任务设计与实测记录

> 本文件是**设计说明 + 接口实测记录**。脚本已实现（`scripts/`，用法见 `scripts.md`），launchd 的真实安装尚未试过，见"验证清单"。
> 后台全程**不调用 Claude**，所以不消耗 token。

## 总体

```
创建 MR（本 skill）或手动登记
   ↓ 写 ~/.yunxiao-mr/watch/{repo}-{mr}.json
   ↓ 定时任务还没装 → 装上并启动（经用户确认）
定时任务（launchd 定时触发，一个任务管所有 MR）
   ↓ 每次触发：逐个检查已登记的 MR：状态、冲突、未解决评论
   ↓ 与 state/ 里上次的结果比较
有需要处理的变化 → 写 inbox/{repo}-{mr}.md →（会话盯梢时直接叫醒会话；提醒功能未实现，见文末"可选"）
   ↓
你在客户端输入 /yunxiao-mr 处理（SKILL.md）
MR 合并/关闭 → 清理登记（watch-and-create.md）
   ↓ 登记列表空了 → 定时任务自己卸载并删除配置（任务停止）
```

**为什么用登记，而不是去云效里搜"我创建的 MR"**：MR 是本 skill 创建的，创建那一刻本机就知道；登记后不依赖云效接口能否按创建人过滤，列表为空时也不需要任何网络调用。
**为什么不用飞书群消息**：云效 Webhook 到不了本机；群里的机器人消息只有"AI 审查完成"一种，没有冲突事件，且需要的监听能力未验证。直接查 MR 一个来源就覆盖评论和冲突两类事件。
**为什么不盯流水线**：本团队不使用云效流水线，MR 上没有 CI 可盯。本 skill 的范围只有评论和冲突（2026-12-07 用户决定去掉）。

## 两种发现方式的分工

| | 会话盯梢（`wait`，默认） | 定时任务（`poll`，兜底） |
|---|---|---|
| 谁启动 | 创建 MR 的会话用 Monitor 工具启动 | launchd，经用户同意安装 |
| 间隔 | 默认 60 秒，单个 MR | 默认 300 秒，所有登记的 MR |
| 发现后 | 事件行叫醒**创建它的会话**，带着上下文直接认领、出方案。收件箱有事项且没人认领、还没为它叫醒过就叫醒，**不管收件箱是谁写的** | 只写收件箱，**不通知任何人**，要用户输入 `/yunxiao-mr`（或被会话盯梢叫醒） |
| 存活条件 | 会话和应用开着；Monitor 最长 30 分钟需续期 | 机器开着（重启后自动恢复） |
| 共同点 | 同一个 `check_one`：写同一个收件箱和 state、用同一把锁、认领期间只更新观察值；事件行不含评论正文 | 同左 |

后台脚本无法叫醒会话（会话管理工具只存在于 Claude 会话里），所以"自动叫醒"只能由会话自己的 Monitor 完成；定时任务负责会话不在时不漏。**手动 B**：用户在别的会话输入 `/yunxiao-mr` 选中带 `origin_session` 的条目时，可选用 `SendMessage` 转给创建它的会话（未验证对方是否自动开始处理）。

## 定时任务（创建时装、空了就卸载）

**不是常驻进程。** 用 `launchd` 的定时触发（`StartInterval`）：到点由系统启动一个短进程，跑完就退出，两次之间机器上没有任何东西在运行。

**生命周期：配置文件只在"有 MR 要盯"时存在。**

| 时机 | 动作 |
|------|------|
| 登记第一个 MR（`watch/` 从空变非空） | 写入 `~/Library/LaunchAgents/com.yunxiao-mr.poll.plist` 并加载。**需用户确认**（见下） |
| 登记后续 MR | 任务已在运行，只写登记文件，不重复安装 |
| 某个 MR 结束 | 清理它的登记，任务继续跑 |
| 最后一个 MR 结束（`watch/` 变空） | 任务自己卸载并删除 plist，之后机器上没有任何痕迹 |
| 电脑重启 | plist 还在（说明还有 MR 在盯）→ 登录后 launchd 自动重新加载，不漏 MR；plist 不在 → 说明没有 MR，什么都不用恢复 |

### 安装与卸载

| 脚本 | 作用 |
|--------------|------|
| `scripts/monitor_start.sh` | **幂等**：已加载则直接成功；否则写 plist 并 `launchctl bootstrap gui/$UID …`。失败要明确报错，不静默 |
| `scripts/monitor_stop.sh` | 在锁内**再次确认 `watch/` 为空**才卸载：删除 plist，最后一步 `launchctl bootout gui/$UID/com.yunxiao-mr.poll` |
| `scripts/poll.sh` | 每次触发执行的检查脚本（下一节） |

plist 要点：`Label` 为 `com.yunxiao-mr.poll`；`ProgramArguments` 用 `poll.sh` 的**绝对路径**；`StartInterval` 默认 300 秒；`RunAtLoad` 为 true；标准输出和错误输出重定向到 `~/.yunxiao-mr/state/poller.log`。

### 需要用户确认

写入 `~/Library/LaunchAgents/` 是修改系统的持久配置，**不得悄悄做**。并入创建 MR / 手动登记的确认里，仅在任务**尚未安装**时才问：

确认话术的完整原文见 `watch-and-create.md` 的"后台监控的确认话术"（要点：写哪个文件、做什么、何时自动卸载、不同意会怎样，并写明"建议同意"）。

用户不同意 → MR 照常创建并登记，但**明确告知"监控未启动"**；下次 `/yunxiao-mr` 列清单时在顶部再次提示，并提供一键启动。

### 竞争与锁

登记（可能要安装）、清理（可能要卸载）、每次检查都会改 `watch/`，必须串行：

- 用锁目录 `~/.yunxiao-mr/state/lock`，内含持有者 PID
- **锁必须能在持有者异常退出后被接管**（检查 PID 是否还活着）。因为卸载的最后一步是任务杀掉自己，来不及正常释放锁
- 卸载路径：持锁 → 再次确认 `watch/` 为空 → 删除 plist → `launchctl bootout`（本进程随之结束）。期间若有新登记，因为要抢同一把锁，只会排在后面，之后看到 plist 已不存在并重新安装
- 抢不到锁：检查脚本直接退出（上一轮还没跑完）；登记/卸载脚本最多等 30 秒，仍抢不到就报错，不强行覆盖

### 失败要让人看到

- 安装失败（权限、plist 写入、加载失败）：MR 与登记保留，告诉用户"MR 已创建，监控未启动：{原因}"
- 卸载失败：保留登记状态和日志，下次列清单时提示"监控任务未能卸载"
- 列清单时顺带检查监控状态：`watch/` 非空但任务未加载 → 顶部提示"监控未运行，有 N 个 MR 未被盯"；`watch/` 为空但 plist 仍在 → 提示"监控任务残留"
- 可选：只在工作日 9:00–20:00 检查，其余时间直接退出（plist 不用变）

## 每次触发做什么

先抢锁；`watch/` 为空（异常情况，如手动清空）→ 直接走卸载。否则对每个登记的 MR（只读接口可并行，写 `inbox/` 和 `state/` 串行）：

1. **取状态** `status`（详情接口，一次调用）：`status`、`conflictCheckStatus`、`unResolvedCommentCount`、`totalCommentCount`、`updateTime`、源分支最新提交
   - 已合并/已关闭（`MERGED`/`CLOSED`）→ 走清理（`watch-and-create.md` 的"MR 结束后的清理"），本 MR 结束
   - 取不到 → 记日志，保留登记，本轮跳过该 MR
2. **取评论** `comments`：**仅当** `unResolvedCommentCount` 或 `totalCommentCount` 与 state 里记录的不同、或有已处理评论需要复核时才调（评论数在详情里直接给出，大多数轮次省掉这一次调用）。一次调用取回全局和行内
3. **算指纹**：`冲突状态 + 待处理评论 ID 集合 + 源分支最新提交`
   - **待处理评论** = 未解决评论 − `state` 里的 `handled_comments`（会话处理过的评论，见下"防止重复处理"）
   - 已处理评论又有新动静 → 从 `handled_comments` 里移除，重新算待处理。判断依据：`last_edit_time` 比记录的更新，或回复数（根评论的 `child_comments_list` 长度）比记录的多（实测：回复挂在根评论的 `child_comments_list` 里，列表接口只返回根评论；**回复也会被详情的评论计数算进去**，所以自己回复后计数会变，必须靠 `mark_handled` 记新基线）
4. **比较**：与 `state/{repo}-{mr}.json` 里记录的"上次已通知的指纹"对比
   - 没有待处理项（无待处理评论、无冲突）→ 删除该 MR 的收件箱文件（如有，**且该 MR 未被认领**），更新 state
   - 有待处理项且指纹变了 → 写/更新 `inbox/{repo}-{mr}.md`，更新 state（飞书提醒未实现）
   - 有待处理项但指纹没变 → 什么都不做（不重复提醒）
5. **被认领的 MR 只更新 state**：该 MR 存在 `claimed/{repo}-{mr}.json` 时，**不新建、不覆盖、不删除**收件箱文件，也不提醒，只刷新 state 里的观察值。收件箱文件在认领期间只由持有会话修改。认领释放后下一轮才正常比较

### 防止重复处理

后台任务**从不处理 MR**（不调用 Claude、不改代码、不回复评论），只发现和记录。"重复处理"只可能发生在两处，分别这样防：

| 风险 | 防法 |
|------|------|
| 同一个问题反复进收件箱、反复提醒 | 指纹比较：指纹没变不提醒 |
| 两个会话同时处理同一个 MR | 认领文件（`claim-rules.md`） |
| 会话处理中，自己推送引起的变化被当成新问题 | 认领期间后台只更新 state |
| **处理完释放认领后，又被当成新问题**：回复了但未解决的评论、用户选"不改"的评论仍是"未解决"；处理前的旧基线被拿来比较 | 释放认领前必须调 `mark_handled`：把本次处理过的评论 ID 写入 `handled_comments`，并把当前指纹写成新基线。后台数待处理评论时排除这些 ID |
| 对方在已处理的评论下追加了新回复或改了内容 | 比较 `last_edit_time` 与回复数，变了就移出 `handled_comments`，作为新的待处理 |

`state/{repo}-{mr}.json` 字段（`last_notified_at` 是"写进收件箱的时间"，不代表通知到了人；`session_notified_fingerprint` 是会话盯梢已叫醒过的指纹，无待处理时清空）：

```json
{
  "last_fingerprint": "…",
  "last_notified_at": "2026-12-08T10:41:00+08:00",
  "session_notified_fingerprint": "…",
  "handled_comments": [{"id": "xxxx", "reply_count": 1, "last_edit_time": "…"}],
  "observed": {"conflict": "NO_CONFLICT", "head_commit": "3f2a9c1"},
  "consecutive_failures": 0
}
```

### 健康与失败

- 连续 3 次取不到数据（网络、令牌失效、接口变更）→ 写 `state/poller-health.json`，（飞书提醒未实现；异常通过 `monitor status` 和 `/yunxiao-mr` 清单顶部的警告看到）
- 令牌返回未授权 → 明确提示"令牌失效，请重新配置"，**不尝试从别处找令牌**
- 绝不静默吞错：解析失败、字段缺失都要落日志（`~/.yunxiao-mr/state/poller.log`，定期轮转）

### 提醒（可选，**未实现**，2026-12-07 用户决定先停）

有新的待处理 MR 时，用**你自己的飞书身份**发一条消息给自己："fbi!968 有 2 条评论待处理，在客户端输入 /yunxiao-mr"。不监听任何群，不需要机器人加入任何群。

## 云效脚本（已实现，对应关系）

不使用云效 MCP（工具太多、占 token）。直接用 Python 标准库调 OpenAPI（不依赖 `jq`、`requests`），裁剪成摘要后再输出。

| 命令（`yxmr.py`） | 作用 | 输出 |
|------|------|------|
| `create` | 创建 MR（**仅在用户确认、加 `--yes` 后真创建**；创建前自动查同源同目标的打开 MR，防重复） | MR 编号、地址 |
| `find` | 列仓库 `state=opened` 的 MR（处理分页），本地按源/目标分支过滤 | 编号列表 |
| `status` | 取 MR 详情：状态、冲突、落后提交数、源分支最新提交 | 5 行 |
| `comments` | 列未解决评论（一次取回全局和行内），正文归一化为纯文本 | 每条：id、作者、位置、回复数、原文 |
| `reply` | 回复评论：`patchset_biz_id` 取父评论的 `related_patchset.patchSetBizId`，`resolved:false` 创建回复（全局评论已实测）；`--resolve` 再对**根评论**单独 `PUT`，`content` 原样回传 | 成功/失败一行 |
| `mark-handled` | 会话收尾时调用：把已处理的评论 ID 与当前指纹写入 `state/`，作为新基线 | 成功/失败一行 |
| `watch` / `claim` / `release` / `poll` / `monitor` | 登记、认领、轮询、监控任务启停 | 见 `scripts.md` |

参考的接口。**来源与可信度**：创建、列表、取详情三个接口来自云效官方 OpenAPI 文档（2026-12-07 读取）。**2026-12-07 已对真实 MR 做过只读实测**，结果见下方"实测记录"；创建 MR、全局评论的回复与解决也已实测通过。

| 能力 | 接口 / 字段 | 来源 |
|------|-------------|------|
| 创建 MR | `POST /oapi/v1/codeup/organizations/{orgId}/repositories/{repoId}/changeRequests`。必填 `sourceBranch`、`targetBranch`、`sourceProjectId`、`targetProjectId`（整数）、`title`（≤256 字符）；可选 `description`（≤10000）、`reviewerUserIds`（字符串数组）、`workItemIds`（逗号分隔字符串）、`triggerAIReviewRun`（布尔，默认 false）。返回 `localId`、`detailUrl`、`webUrl`、`status`、`conflictCheckStatus`。**实测：`detailUrl` 才是 MR 页面，`webUrl` 是仓库首页；创建瞬间 `conflictCheckStatus` 为 `null`、`status` 为 `UNDER_REVIEW`，几秒后变为 `NO_CONFLICT`、`TO_BE_MERGED`（无必需评审人时）** | 官方文档 `createchangerequest-create-merge-request`，已实测 |
| 列 MR（组织级） | `GET /oapi/v1/codeup/organizations/{orgId}/changeRequests`，查询参数 `projectIds`（逗号分隔）、`authorIds`、`state`（`opened`/`merged`/`closed`）、`search`（仅标题）、`orderBy`、`sort`、`page`、`perPage`；**没有按源/目标分支过滤**；分页看响应头 `x-total`、`x-next-page`、`x-per-page`；**实测**：返回项状态字段叫 `state`，取值与详情的 `status` 同一套（`TO_BE_MERGED`/`MERGED`/`CLOSED` 等），冲突是布尔 `hasConflict`，且每项带 `totalCommentCount`、`unResolvedCommentCount`、`updatedAt`、`mrBizId`（文档没写这几个字段） | 官方文档 `listchangerequests-query-the-list-of-merge-requests` |
| 取 MR 详情 | `GET /oapi/v1/codeup/organizations/{orgId}/repositories/{repoId}/changeRequests/{localId}`。状态字段叫 `status`：`UNDER_DEV` 开发中 / `UNDER_REVIEW` 评审中 / `TO_BE_MERGED` 待合并 / `CLOSED` 已关闭 / `MERGED` 已合并；冲突看 `conflictCheckStatus`（`CHECKING` / `HAS_CONFLICT` / `NO_CONFLICT` / `FAILED`）；另有 `ahead`、`behind`、`allRequirementsPass`、`mergedRevision`（仅合并后有值） | 官方文档 `getchangerequest-query-merge-request` |
| 列评论 | `POST .../changeRequests/{localId}/comments/list`，请求体全部可选：`comment_type`（`GLOBAL_COMMENT`/`INLINE_COMMENT`）、`resolved`（布尔）、`state`（`DRAFT`/`OPENED`）、`file_path`、`comment_biz_id_list`、`patchset_biz_id_list`。**返回裸数组，文档没写分页**。一次调用即可取回全局和行内评论（不传 `comment_type` 大概率返回全部，推断）。关键字段：`comment_biz_id`（示例里有，字段表里漏了）、`author`（`userId`/`username`/`name`/`email`/`state`）、`content`、`comment_time`、`comment_type`、`filePath`（响应里驼峰，请求里是 `file_path`）、`line_number`、`resolved`、`state`、`parent_comment_biz_id`、`root_comment_biz_id`、`child_comments_list`、`is_deleted`、`out_dated`、`last_edit_time`、`last_edit_user`、`last_resolved_status_change_time` | 官方文档 `listmergerequestcomments` |
| 回复/创建评论 | `POST .../comments`。**必填**：`comment_type`、`content`（1~65535 字符）、`draft`（布尔）、`patchset_biz_id`、`resolved`（布尔）；行内评论另需 `file_path`、`line_number`、`from_patchset_biz_id`、`to_patchset_biz_id`；回复加 `parent_comment_biz_id`。文档没说回复要填哪些字段，**推断从父评论复制** | 官方文档 `createchangerequestcomment` |
| 标记已解决 / 改内容 | `PUT .../comments/{commentBizId}`，返回 `{"result": true}`。**实测：`content` 实际必填**（只传 `resolved` 报 400 `"content" not given`，文档说可选是错的）；**只有根评论能改解决状态**（对回复发 PUT 报 400 `only root comment can change resolve status`）；`resolved:true` 生效，根评论解决后其下回复一并显示已解决。标记已解决时 `content` 要原样回传，不要重新拼 | 官方文档 `updatechangerequestcomment` + 2026-12-07 实测 |
| 删评论 | `DELETE .../comments/{commentBizId}`。**本 skill 不使用** | 官方文档 `deletechangerequestcomment` |
| 取 MR 版本（patch set） | `GET .../changeRequests/{localId}/diffs/patches`（注意是 `patches`，不是 `patchsets`），返回 `patchSetBizId`、`versionNo`、`commitId`、`relatedMergeItemType`（`MERGE_SOURCE`/`MERGE_TARGET`）、`createTime`。**回复评论要用其中源分支一侧最新版本的 `patchSetBizId`** | 官方文档 `listchangerequestpatchsets-query-the-list-of-merge-request-versions` |
| 失败任务日志 | `GET .../runs/{runId}/job/{jobId}/log` | MCP 源码 |

鉴权：请求头 `x-yunxiao-token`（个人访问令牌）。**路径有两个版本**：中心版带 `/organizations/{orgId}`，Region 版没有。域名 `{domain}` 文档没读到（中心站大概率是 `openapi-rdc.aliyuncs.com`，自托管版本不同）。【待验证：用的是哪种】
`{repoId}` 文档说明可用**数字 ID，也可用 URL 编码的全路径**（如 `flashexpress%2Fard%2Fbe%2Ffbi`）。本 skill 统一用 `repos.md` 里的数字 ID。
创建 MR 的 `sourceProjectId` 与 `targetProjectId` 是整数，**同仓库 MR 两者都等于该仓库的数字 ID**（与 `repos.md` 中的值一致）——2026-12-07 在 ard-etl 实测创建成功。fork 场景未测。
令牌放 `~/.config/yunxiao-mr/config.env`（目录权限 `700`，文件权限 `600`），**由用户自己创建和放置**，权限范围只给：合并请求读写（含评论）。

```
YUNXIAO_TOKEN=<个人访问令牌>
YUNXIAO_API_BASE=<接口域名，待确认是中心站还是自托管>
```

脚本读取时只读这个文件，**读不到就报错并提示用户去配置**，不去别处找令牌，也不向用户要令牌明文。令牌不进仓库、不进命令行参数、不进日志；创建方法见 `safety.md` 第五节。
组织 ID、仓库 ID：见 `repos.md`。

## 已知难点

- **评论接口的字段名风格不统一**：请求里 `file_path`、响应里 `filePath`；响应里 `comment_biz_id` 在示例里有、在字段表里漏了；`child_comments_list` 在两页文档里类型不一致（字符串数组 vs 对象数组）。写脚本时按**真实返回**为准，不要照文档字段表写死解析
- **评论列表有分页响应头**（实测返回 `x-total`、`x-next-page`），但每页条数默认值和大于一页时的行为没测过（测过的 MR 评论都只有 1~2 条）。**坑：只有 1 条结果时 `x-next-page` 也返回 1（不是空），不能靠它判断有没有下一页**，脚本按 `x-total` 和 `x-per-page` 算；请求带 `page`/`perPage` 参数，服务端接受（不报错），但是否真的按它分页没验证
- **回复评论的必填项比想象的多**（`comment_type`、`content`、`draft`、`patchset_biz_id`、`resolved`、`parent_comment_biz_id` 都要带）。全局评论的回复已实测通过，`patchset_biz_id` 用父评论 `related_patchset.patchSetBizId` 即可；行内评论的回复（`file_path`、`line_number`、`from/to_patchset_biz_id` 从父评论复制）已实测通过（见"行内评论回复"）
- **改解决状态的坑**：`PUT` 必须带 `content`，且只能对根评论操作（见上方接口表）。回复本身不能单独解决
- **没有"评论更新时间"或"回复数"字段**：只能用 `last_edit_time`（评论被改过）和回复列表（`child_comments_list` 或 `parent_comment_biz_id` 指向它的评论）判断是否有新动静
- **AI 审查评论用一个真人账号发出，无法按账号区分**：实测 fbi 里 AI 审查留的是全局评论，作者是某位同事的 RAM 账号（`author.name` 显示为该同事姓名），和他本人手写的评论没有区别。只能按**内容特征**识别（如以 `## 🔴` 等固定标题开头、篇幅很长），这是启发式，会误判，不要据此自动忽略任何评论
- **工具名/字段名不一致**：MCP 的 README 与源码里有出入，直接调 OpenAPI 时以官方文档为准
- **MR 状态字段两处不同名，但取值同一套**：列表**请求**参数 `state` 用小写 `opened`/`merged`/`closed`；列表**返回项**的 `state` 和详情的 `status` 都是 `UNDER_DEV`/`UNDER_REVIEW`/`TO_BE_MERGED`/`CLOSED`/`MERGED`（实测）。**判断 MR 是否结束，以详情接口的 `status` 为准**：`MERGED` 或 `CLOSED` 才算结束，其余都算仍在进行；没有 `OPENED` 这个取值
- **`state=opened` 过滤是否包含 `UNDER_DEV`/`UNDER_REVIEW`/`TO_BE_MERGED` 全部三种，只验证了 `TO_BE_MERGED`**，其余两种没测
- **未解决评论数不等于"必须处理"**：实测多个已合并的 MR 仍留有未解决的 AI 审查评论（合并时没人关闭）。所以"有未解决评论"本身不触发提醒，只有**登记之后新出现的、或已处理评论又有新动静**的才提醒（见"防止重复处理"）。**手动登记**一个已有评论的 MR 时，要问用户"现有评论是否视为已处理"，默认是，避免登记瞬间轰炸收件箱
- **按分支查已有 MR 没有直接接口**：只能列该仓库 `state=opened` 的 MR（注意分页），再在本地按 `sourceBranch`/`targetBranch` 过滤
- **AI 审查机器人同时在工作**：群里的 AI 审查服务会在 MR 上留评论，也会在有人反驳后自动关闭评论（"反馈分析完成"）。本 skill 回复评论、标记已解决前，先重新取一次评论状态，已被关闭的不再重复操作

## 验证清单

| # | 要验证的事 | 怎么验证 | 结果 |
|---|-----------|----------|------|
| 1 | 云效是中心站还是自托管版本 | 看公司云效访问地址 | **已确认**：中心站，`https://openapi-rdc.aliyuncs.com`，路径带 `/organizations/{orgId}` |
| 2 | 令牌权限范围够不够（读写 MR、读写评论） | 用只读接口各调一次 | **已通过**：读（列表、详情、评论列表、版本列表）和写（创建 MR、回复、解决）均成功 |
| 3 | 取 MR 详情、列评论的路径和字段是否准确 | 对一个真实 MR 逐个调用，对照返回 | **MR 详情、评论列表、版本列表已通过**（字段与文档基本一致，见"实测记录"）；评论列表翻页未测 |
| 4 | 详情接口 `status` 的实际取值，列表接口 `state` 的实际取值是否与文档一致 | 取一个已合并的和一个已关闭的 MR，两个接口各调一次对照 | **已测**：`TO_BE_MERGED`、`MERGED`、`CLOSED` 在列表和详情里一致；`UNDER_DEV`/`UNDER_REVIEW` 未遇到 |
| 5 | 创建 MR：路径、必填字段已查官方文档；`sourceProjectId`/`targetProjectId` 是否等于仓库数字 ID；`triggerAIReviewRun` 是否会触发群里那套 AI 审查 | 在测试仓库用测试分支试一次（**需用户同意**，会在云效产生真实 MR） | **已测**：ard-etl `master`→`feature/20261210/trunk` 创建成功（HTTP 200，`localId` 1336），两个 ProjectId 均取仓库数字 ID。未传 `triggerAIReviewRun`；创建后约几分钟内群里未出现 AI 审查消息（不能说明该参数的作用，未测） |
| 6 | 按分支查已有打开 MR：无直接接口，用列表接口 `state=opened` + 本地过滤；分页是否会漏 | 对 MR 较多的仓库（如 fbi）试一次 | **部分通过**：`state=opened` 能用，fbi 当前只有 1 个，不会遇到分页；`merged` 有 2867 条，**绝不能全量翻**，只按 `opened` 查 |
| 7a | 评论列表：不传 `comment_type` 是否返回全部；`resolved`/`state` 过滤是否生效；评论很多时是否被截断 | 对一个评论多的 MR 逐项试 | **部分通过**：空体 `{}` 与带 `resolved:false,state:OPENED` 都返回 200 且结果一致；样本里只有全局评论，**行内评论、大于一页、回复嵌套都没遇到** |
| 7b | 回复评论：全局评论和行内评论的回复各需要哪些字段；`resolved:true` 能否在创建时直接解决 | 在测试 MR 上各回复一次（**需用户同意**，会产生真实评论） | **全局评论通过**（见"实测记录·回复与解决"）；**行内评论通过**（2026-12-07，ard-etl!1338，见下）；"创建时直接解决"未测（统一走创建后再 PUT 根评论） |
| 7c | AI 审查服务留评论的账号特征，以及它"关闭评论"（反馈分析）后字段如何变化 | 取一个被 AI 审查过、又被反驳的 MR 的评论 | **账号特征已测**：用真人 RAM 账号发，无法按账号区分；"关闭评论"后字段变化未测 |
| 8 | `launchd` 定时任务在锁屏、睡眠后的表现 | 装好后观察一天的日志 | **部分通过**：加载后 `RunAtLoad` 立即跑一轮，之后每 60 秒触发一次（`runs` 计数递增，退出码 0）；锁屏、睡眠后的表现没测 |
| 8a | 在本 skill 的执行环境里能否成功 `launchctl bootstrap` / `bootout`（沙箱、权限） | 用一个无害的测试 plist 试装试卸 | **通过**：在本会话环境里 `launchctl bootstrap` / `print` / `bootout` 都能成功 |
| 8b | macOS 每次新增 LaunchAgent 是否弹"后台项目已添加"通知，是否烦人 | 同上，观察多次装卸 | **无法观察**：我这边看不到系统通知；请用户确认装的时候有没有弹"后台项目已添加" |
| 8c | 重启电脑后，plist 存在时是否自动加载 | 装好后重启一次 | 未测（需要重启电脑） |
| 8d | 卸载时"任务杀掉自己"与锁接管是否可靠；装卸与登记并发是否出问题 | 脚本写完后做并发压测 | **部分通过**：登记变空后，下一轮检查自己卸载（任务不在 launchd 里、plist 已删、无残留进程）；锁目录留着已死进程的 PID，下一次 `watch add` 成功接管并释放。**装卸与登记的并发压测没做** |
| 9 | 客户端能否从会话里启动新会话（`claim-rules.md`） | 在一个会话里试开一个 | 待测 |

## 实测记录（2026-12-07，只读）

对象：fbi（`repositoryId` 1608139）的真实 MR。只调用了 GET 以及只读的 `comments/list`，没有任何写操作。

| 接口 | 结果 |
|------|------|
| 列 MR `GET …/changeRequests?projectIds=…&state=opened` | 200。`x-total=1`。返回项字段：`localId`、`mrBizId`、`state`、`hasConflict`、`totalCommentCount`、`unResolvedCommentCount`、`updatedAt`、`webUrl`、`detailUrl`、`sourceBranch`、`targetBranch`、`author`、`projectId` 等 |
| 列 MR `state=merged` / `closed` | 200。fbi 已合并 **2867** 条、已关闭 160 条；单页 `perPage=100` 可用 |
| 取详情 `GET …/changeRequests/{localId}` | 200。`status`、`conflictCheckStatus`（`NO_CONFLICT`）、`ahead`、`behind`、`allRequirementsPass`、`unResolvedCommentCount`、`totalCommentCount`、`updateTime`、`webUrl`、`aiReview`（实测为 `null`，含义未知）、`mergedRevision`（未合并时为空） |
| 版本列表 `GET …/diffs/patches` | 200，路径 `patches` 正确。返回 `patchSetBizId`、`versionNo`、`commitId`、`relatedMergeItemType`（`MERGE_SOURCE`/`MERGE_TARGET` 各一条）、`shortId`、`ref`、`createTime`。回复评论要用 `MERGE_SOURCE` 那条的 `patchSetBizId` |
| 评论列表 `POST …/comments/list` | 200，**裸数组**，响应头带 `x-total`、`x-next-page`。字段：`comment_biz_id`、`comment_type`、`content`、`comment_time`、`resolved`、`state`、`is_deleted`、`out_dated`、`last_edit_time`、`last_edit_user`、`child_comments_list`、`expression_reply_list`、`related_patchset`（含 `commitId`）、`location`、`author`（`name`/`username`/`userId`/`email`/`state`）。`filePath`/`line_number` 键在全局评论里缺失而不是为空 |

要点：
- **认证与域名**：`x-yunxiao-token` 头有效，中心站域名正确
- **详情里直接有评论数**，所以每轮检查多数情况下不必再调评论接口（见"每次触发做什么"）
- **网页提交的评论，`content` 是一个 JSON 字符串**（实测含 `htmlValue` 富文本 HTML 和 `jsonMLValue`），不是纯文本；而 AI 审查评论的 `content` 是 Markdown 纯文本。写入收件箱前必须**归一化成纯文本**：以 `{` 开头且能解析出 `htmlValue` 就去标签、还原 `&nbsp;` 等实体；否则原样当 Markdown。归一化失败要保留原文并在备注里说明，不得丢弃
- **AI 审查评论是长篇全局评论**（样本约 5700 字），写入收件箱前必须截断，只保留结论与位置，原文需要时再单独取
- 取到的 MR 作者是云效内部邮箱形式，不能用来判断"是不是我创建的"，**所以仍然用登记制**，不靠作者过滤
- **创建 MR 已实测**（ard-etl，`master` → `feature/20261210/trunk`）：HTTP 200；创建响应字段与详情一致。`createFrom` 显示 `WEB`，**无法据此区分是否 API 创建**。创建后详情里 `ahead`/`behind` 为 10/19（与 git 对照一致：master 比 trunk 多 10 个提交，trunk 比 master 多 19 个），版本列表里 `MERGE_SOURCE`/`MERGE_TARGET` 的 `shortId` 与分支头提交一致，评论为 0
- **`conflictCheckStatus` 在创建瞬间是 `null`**，不是 `CHECKING`；脚本必须把 `null` 当作 `UNKNOWN`，**不能当成无冲突**
- **评论检测实测（2026-12-07）**：用户在网页给 1336 提交一条评论（14:29:27），模拟检查以 10 秒间隔轮询，14:29:33 检出：详情里 `unResolvedCommentCount` 变为 1 → 调评论接口 → 指纹变化 → 判定"写收件箱并提醒"。延迟取决于轮询间隔，云效侧几乎无延迟。评论为全局评论、`resolved=false`、`state=OPENED`，`filePath`/`line_number` 为空，无嵌套回复，`last_edit_time` 为空
- **本地模拟了两轮定时检查**（只读调用，只写本地 state）：第 1 轮调用了评论接口并写入基线；第 2 轮因评论数未变，**跳过了评论接口**，指纹不变，不提醒。逻辑与"每次触发做什么"一致
- **回复与解决实测（2026-12-07，ard-etl!1336，用户同意）**：
  - 回复：`POST …/comments`，带 `comment_type:GLOBAL_COMMENT`、`content`（纯文本）、`draft:false`、`patchset_biz_id`（取父评论的 `related_patchset.patchSetBizId`）、`resolved:false`、`parent_comment_biz_id` → 200，返回新评论，`parent_comment_biz_id` 和 `root_comment_biz_id` 都指向被回复的根评论
  - 回复后：评论列表仍只有 1 条根评论（`x-total` 仍为 1），回复在它的 `child_comments_list`（对象数组）里；详情 `totalCommentCount` 1→2、`unResolvedCommentCount` 1→2（**回复算一条未解决评论**）
  - 解决：`PUT` 只传 `resolved` → 400（`content` 必填）；对回复 PUT → 400（只有根评论能改解决状态）；对根评论 PUT `{resolved:true, content:<原文>}` → 200 `{"result":true}`
  - 解决后：根评论 `resolved:true`、`state` 仍为 `OPENED`（**`state` 不会变，不能用它判断是否已解决，只看 `resolved`**）；原文逐字未变；回复也显示 `resolved:true`；`resolved:false` 过滤返回 0 条；详情未解决数 2→0、总数仍为 2；`last_resolved_status_change_user` 记录操作人
  - **详情的 `updateTime` 不随评论变化**（评论和回复前后都停在 14:23:48），不能拿它判断有没有新评论，只能看评论计数
  - 模拟检查：解决后详情未解决数为 0，指纹变化，判定"没有待处理项，不提醒"
- **验证步骤的缺口（2026-12-07，用户指出）**：之前的流程只在 SKILL.md 里有一行"在 Docker 里跑测试"，没有分级、没有做法、没有失败处理，也没发现**容器只挂载 `~/sites/{repo}`、而改动放在 `~/.yunxiao-mr/worktrees/` 下，容器看不到**，且新 worktree 没有 `app/vendor`、`.env` 等未跟踪文件。已补 `verify.md`（0/1/2 级、在哪跑、失败处理、汇报）和 `verify-env` 命令（8 个单元测试）。**默认做法 A（主目录验证）和 B/C 还没在真实 Docker 上跑过**（本机 Docker 当时没启动）；1337 的那次改动是纯文本，按 0 级处理，没跑测试
- **去掉 worktree（2026-12-07，用户指示）**：改为直接在 `~/sites/{repo}` 的当前分支上改；当前分支不是 MR 源分支时提醒用户、问可不可以切，同意才切。新增只读命令 `workdir`（10 个单元测试，用真实临时 git 仓库）。好处是容器直接看得到改动、不缺 `app/vendor`/`.env`，上面"验证步骤的缺口"里的容器不可见问题随之消失（旧的 A/B/C 方案改为"环境问题时用户选"）。代价是改动期间占用用户的工作目录，同一仓库两个 MR 不能同时处理。旧的 `~/.yunxiao-mr/worktrees/ard-etl-1337` 目录仍在磁盘上，未删
- **真实 Docker 验证（2026-12-07，用户已启动 Docker）**：`verify-env ard-etl 1337` 通过（容器 `ard-etl` Up，`~/sites/ard-etl` → `/mnt/www`）；容器内 `php -l` 能用（PHP 7.2.34），`vendor/bin/phpunit`（8.5.53）能跑 `tests/Unit/ExampleTest.php`（7 个通过）。1 级的"语法检查 + 现有单元测试"路径可行。**注意**：容器 `.env` 是 `country_code=ph`，数据库指向远程 RDS，所以碰数据库的集成测试跑之前必须先让用户确认库是不是测试环境；**还没跑过真实的"改 PHP → 补用例 → 对照验证 → 推送"**
- **2 级改动端到端演练（2026-12-07，ard-etl!1337）**：监控叫醒会话 → 认领 → 方案 → 用户同意并同意切分支 → 移除旧 worktree、切到源分支 → 先写测试（无实现时 14 个全失败）→ 实现 → 容器内 14/14 与 ExampleTest 7/7 通过 → 推送 `ef368c7e` → 回复并解决 → `mark-handled` → `release`。**发现**：ard-etl 的 `.gitignore` 有 `tests/*`，`git add` 拒绝测试文件；已在 `verify.md` 补"出方案前先 `check-ignore`"。用户选只提交实现类，回复里如实写了测试未入库
- **行内评论回复（2026-12-07，ard-etl!1338，已关闭）**：行内评论创建：`POST …/comments`，`comment_type: INLINE_COMMENT` + `file_path`、`line_number`、`from_patchset_biz_id`（MERGE_TARGET 版本）、`to_patchset_biz_id`（MERGE_SOURCE 版本）、`patchset_biz_id`（同 to）→ 200，响应带 `filePath`/`line_number`，`comments` 命令能显示"文件 第 N 行"。回复：复制父评论的 `filePath`→`file_path`、`line_number`、`from/to_patchset_biz_id`，类型 `INLINE_COMMENT`，加 `parent_comment_biz_id` → 200，子评论的 `comment_type/filePath/line_number` 和根评论一致，`--resolve` 同样只作用于根评论并成功。**评论过期后回复（ard-etl!1339，已关闭）**：在版本1上留行内评论，再推送一个提交生成版本2，然后用同样的做法（复制父评论的文件、行号和版本1的 from/to_patchset）回复并 `--resolve` → 全部 200，回复仍挂在原文件原行，根评论解决成功。**观察**：此时评论的 `related_patchset` 仍是版本1，`out_dated` 仍为 false（改的恰好是那一行，云效没有标过期，原因不明，可能是异步更新）。所以回复**不需要**改用最新版本号，沿用父评论的即可；`out_dated: true` 的情形没遇到过，没测
- **容器按挂载查找（2026-12-07，复查发现）**：原来按容器名匹配，但 fbi 的容器叫 `mybi`、ard-api 叫 `myapisvc`、report 叫 `report-php85`，这三个仓库会被误报"没有容器"。改为一次 `docker inspect` 取所有容器的挂载，找挂载了项目目录的；hbi 确实没有容器挂载。已对 7 个仓库逐个跑过 `verify-env`（只有 ard-etl 当时在运行，其余报"容器未运行"）。**除 ard-etl 外，其它仓库的"在容器里跑测试"路径都没真正跑过**（phpunit 位置、国家配置可能不同）
- **未测**：评论翻页、`triggerAIReviewRun`、关闭/合并 MR 后的状态检测

已验证（2026-12-07）：用户身份可读取飞书群历史消息（含机器人消息）；群内 AI 审查消息格式已获取。但本方案已不依赖飞书群。

## 脚本实测记录（2026-12-07，ard-etl!1336）

- **单元测试**：`python3 -m unittest discover -s tests -t .`，60 个用例，用内存假云效服务（行为按上面的实测结论实现：回复计入评论数、只有根评论能解决、`PUT` 必须带 `content`）。覆盖：评论归一化、待处理判定、指纹、锁（互斥、死进程接管）、GET 重试而写请求不重试、翻页、轮询各分支（新评论、指纹未变不重复、计数不变不调评论接口、认领中不动、MR 结束清理、失败计数与健康告警、令牌失效）、已处理评论不回流、对方追加回复后重新进入、认领与释放守卫、创建防重复
- **真实接口走了一遍完整闭环**：真实 `poll` 检出新评论并写入收件箱（正文已转纯文本、`url` 为 `detailUrl`）→ 第二轮指纹未变不重复 → `claim` 出认领码 → 重复认领被拒 → 没调 `mark-handled` 就 `release` 被拒 → `reply --resolve`（回复 + 解决根评论）→ 认领期间 `poll` 只更新观察值 → `mark-handled --all` → `release`（收件箱文件移入 `done/202612/`）→ 再 `poll` 无待处理项、不回流
- **`watch remove` / `watch add`**：取消登记后登记空了会走卸载脚本（本机未装 plist，安全返回）；重新登记时现有评论默认视为已处理；重复登记提示"已在监控中"；`create --yes` 在同源同目标已有打开 MR 时拒绝创建
- **踩到的坑**：`bash` 在 `LANG=C`（launchd 环境也是）下，`$VAR` 后面紧跟全角标点会被当成变量名的一部分（`$PLIST，` 报 unbound variable）。shell 脚本里所有变量必须写成 `${VAR}`
- **盯梢叫醒实测（方案 A）**：用 Monitor 工具跑 `wait ard-etl 1336 --interval 5`，在网页之外用接口给 MR 加一条测试评论，约 14 秒内会话收到通知事件，事件行只含编号和数量，不含评论正文；随后认领（`--session-id` 已写入认领文件）→ 回复并解决 → `mark-handled` → 释放，之后盯梢保持安静，没有重复事件。收件箱里的 `origin_session` 由单元测试覆盖（1336 是更早登记的，没有会话 ID）
- **launchd 真实安装验证（2026-12-07，用户同意后，间隔临时设为 60 秒）**：`monitor start` → 任务加载、立即跑一轮；加一条测试评论，约 55 秒后定时触发检出并写入收件箱；处理完后删除登记，下一轮检查发现登记为空，**任务自己 `bootout`**，plist 随之删除，无残留进程；因为 `bootout` 杀掉了自己，**不会留下"监控卸载"的日志行**（预期，不是失败）；死进程留下的锁被下一次抢锁接管。验证完已取消 1336 的登记，监控任务不在系统里
- **没测**：重启后自动恢复、锁屏睡眠、多进程并发压测、系统通知；以下是更早的记录：launchd 真实安装/卸载（需要用户同意后才能装）、锁在真实多进程并发下的表现、行内评论、评论超过一页、`create --yes` 的真实创建（已在之前用 yx_create 测过接口，脚本版只测了防重复拒绝）

## 待办

- [x] 用户创建云效个人访问令牌并放到 `~/.config/yunxiao-mr/`
- [x] 写云效脚本、轮询、认领、登记（`scripts/yxmr.py` 与 `scripts/yxmr/`）
- [x] 写 `monitor_start.sh` / `monitor_stop.sh` / `poll.sh`（只做过 `--dry-run`）
- [x] 真实装过一次监控任务并验证了加载、间隔触发、自我卸载、锁接管（见"脚本实测记录"）
- [ ] 剩余：重启后自动恢复、锁屏睡眠表现、装卸与登记并发压测、后台项目通知是否弹出
- [x] 已软链到 `~/.claude/skills/yunxiao-mr`（2026-12-07）；新会话里 `/yunxiao-mr` 才会出现在技能列表
- [x] 会话盯梢（`wait` + Monitor）叫醒已在测试 MR 上验证
- [ ] 手动 B：用 `SendMessage` 把收件箱条目转给创建它的会话，验证对方是否自动开始处理（需要第二个会话配合，且要用户同意发消息）
- [x] 端到端演练：测试 MR 上完整走过 盯梢叫醒 → 认领 → 方案 → 切分支 → 改代码 → 容器验证 → 推送 → 回复解决 → 收尾（ard-etl!1337，含 2 级改动）；行内评论回复（!1338、!1339）
- [x] 关闭 MR 后的检测（盯梢自动结束、卸载监控）已在 1337 / 1338 / 1339 上观察到
- [ ] 补测：评论翻页（>1 页）、`start_session` 开新会话、`out_dated: true` 的评论回复
- [ ] 可选：飞书/系统通知（目前只写收件箱和日志，没有主动提醒）
