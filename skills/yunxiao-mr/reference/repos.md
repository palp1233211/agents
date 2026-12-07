# 云效仓库映射

本 skill 用到的组织 ID 和仓库 ID，**独立维护在这里**，不依赖 `git` skill 的备用文档。

> **变更纪律**：仓库 ID 是基础设施配置，仅当云效后台真实变更时才修改本表，不允许凭推断改动。
> 值来源：`hbi` 以外的 ID 来自原先记录在 `skills/git/reference/yunxiao.md` 的表；`hbi` 的 ID 见下方"hbi 的 repositoryId"。

## 组织

| 字段 | 值 |
|------|----|
| organizationId | `5ea86562f89c9700014a671f` |
| Codeup 域名 | `codeup.aliyun.com` |
| 仓库全路径前缀 | `flashexpress/ard/be/` |

## 仓库

| 项目 | repositoryId | 云效全路径 | 本地目录 | 说明 |
|------|--------------|-----------|----------|------|
| fbi | 1608139 | `flashexpress/ard/be/fbi` | `~/sites/fbi` | 商业智能化分析系统 |
| bi-common | 1845658 | `flashexpress/ard/be/bi-common` | `~/sites/bi-common` | FBI & HBI 基础公用 |
| ard-api | 3641904 | `flashexpress/ard/be/ard-api` | `~/sites/ard-api` | 接口服务系统 |
| ard-etl | 3865544 | `flashexpress/ard/be/ard-etl` | `~/sites/ard-etl` | 数据清洗系统 |
| message | 552854 | `flashexpress/ard/be/message` | `~/sites/message` | KIT 端 API 系统 |
| nl-data | 552870 | `flashexpress/ard/be/nl-data` | `~/sites/nl-data` | 实时数据系统 |
| report | 552872 | `flashexpress/ard/be/report` | `~/sites/report` | 客户端 API 系统 |
| hbi | 1599404 | `flashexpress/ard/be/hbi` | `~/sites/hbi` | HBI 分析系统 |

「本地目录」列**被脚本读取**，是 `workdir`、`verify-env`、认领文件里工作目录的唯一来源（必须写成反引号包起来、以 `~/` 或 `/` 开头的路径；留空则默认 `~/sites/{项目名}`）。改了这列，脚本行为随之改变。

「云效全路径」取自各仓库本地 `git remote get-url origin`（形如 `git@codeup.aliyun.com:flashexpress/ard/be/{项目}.git`），已逐个核对。

## hbi 的 repositoryId

`1599404`。本地没有任何记录，是 2026-12-07 在 Codeup 网页上取得的：登录态下打开 `hbi` 仓库页，读取页面自己发出的接口地址 `/api/v3/projects/{id}/...` 里的项目编号。

交叉验证：用同样的方法读 `fbi` 页面得到 `1608139`，与上表一致，所以这个"项目编号"就是表里用的 repositoryId。

以后新增仓库同理：在 Codeup 里已登录的 Chrome 中打开仓库页，读页面请求里的 `/api/v3/projects/{id}`，再用已知仓库校验一次。**注意**：仓库设置页普通账号可能没有权限，不要依赖它。

## 使用约定

1. 每次调用云效接口**显式传入** `organizationId` + `repositoryId`，不从上下文猜
2. 按仓库名查本表，查不到就不处理，并告知用户
3. 只读操作可并行，写操作必须串行；单个仓库失败立即停下报告
4. 仓库全路径含多级目录（`flashexpress/ard/be/…`），解析飞书消息里的仓库地址时**按最后一段取项目名**，不要按"两级路径"解析
