# Agents

Claude Code 自定义 Agents 与 Skills 配置仓库，沉淀个人在 PHP / BI 业务开发、代码审查、接口分析、文档协作等场景下的可复用工作流。

## 设计理念

- **强状态门控**：核心开发类 Skill（`demand_development`、`webcommon`）用外部 STATE 文件 + `allowed_next_action` 字段强制流程不跳步、不自我通过，解决 LLM "假装完成" 问题。
- **主入口 + reference 拆分**：`SKILL.md` 只放路由逻辑与门控规则，详细规范放 `reference/` 按需 Read，控制上下文消耗。
- **范例驱动**：`workspace/docs/` 沉淀真实需求产物（方案、复盘、测试报告），作为 few-shot 范例。

## 目录结构

```
agents/
├── agents/                       # 项目级 Sub-agent
│   └── code-reviewer.md          # 通用代码审查专家
├── skills/                       # 通用业务 Skills（见下表）
├── apollo-deploy-README.md       # Apollo 配置中心部署说明
├── deploy-apollo-project.sh
└── download-apollo-client.sh
```

## Skills 一览

每个 Skill 目录下都有独立 `README.md` 详述用途、流程与文件结构。

| Skill | 用途 | 触发场景 | 门控 |
|-------|------|---------|:---:|
| [`demand_development`](skills/demand_development/README.md) | 需求开发全流程（拆解→设计→实现→测试→收尾文档→知识库同步），hook 强制门控，支持轻量模式 | PHP 项目需求开发、功能优化/迁移 | ✅ |
| [`webcommon`](skills/webcommon/README.md) | 从项目中彻底剥离 webcommon 依赖，迁移到本地（只复制不改写） | 公共库依赖移除 | ✅ |
| [`api-analyzer`](skills/api-analyzer/README.md) | 接口逆向分析：路由→参数/SQL/翻译文档→飞书知识库 | "分析接口 / 接口文档化 / 这个接口干了什么" | — |
| [`php-developer`](skills/php-developer/README.md) | PHP/Phalcon 开发规范（SQL 绑定、PSR、命名空间、RESTful） | PHP 代码开发、阅读、优化、排查 | — |
| [`php-testing`](skills/php-testing/README.md) | 测试金字塔（Unit/Integration/E2E）+ 反伪测试方法论 | 写测试 / 补测试 / 覆盖率分析 | — |
| [`CodeReview`](skills/CodeReview/README.md) | 当前分支未合并代码的专业审查 | 代码合入前 review | — |
| [`req-review`](skills/req-review/README.md) | 需求文档审查，识别疑问/风险/待确认事项 | 评审产品需求文档 | — |
| [`git`](skills/git/README.md) | 7 个内部项目的 git 分支操作与命名规范 | 创建/切换/推送分支 | — |
| [`bi-iteration-docs`](skills/bi-iteration-docs/README.md) | 创建 BI 周迭代上线文档套件并联动云效建分支 | "创建迭代文档 / 上线文档 / 周迭代" | — |
| [`pua`](skills/pua/README.md) | 大厂文化压力驱动的高 agency 穷尽式问题解决 | 重复失败、被动、用户不满、`/pua` | — |
| `learned` | 学习沉淀（占位目录，当前为空） | — | — |

## Agents 一览

| Agent | 用途 | 位置 |
|-------|------|------|
| `code-reviewer` | 代码质量/安全/可维护性审查专家，写完代码后主动调用 | `agents/` |

## 核心约定

### 强状态门控流程

`demand_development` 与 `webcommon` 每个任务一个独立 STATE 文件：

```
skills/{skill}/workspace/states/STATE-{编号}.md
```

`allowed_next_action` 字段决定当前唯一可执行的操作，未获用户"通过"严禁更新 STATE 或跳步。完成后移至 `states/archive/`（demand_development 为 `workspace/archive/{需求编号}/`，STATE 与文档一起归档）。

### 执行环境

> ⚠️ 所有 PHP 任务必须在 Docker 容器中执行，本机环境不可用。

```bash
docker ps
docker exec {php_container} {command}
```

### 内部项目范围（git skill 权威列表）

`fbi`（默认）、`bi-common`、`ard-api`、`ard-etl`、`message`、`nl-data`、`report`、`hbi`，统一存放于 `~/sites/`。

### 云效分支命名

```
feature/YYYYMMDD/trunk    # 测试分支
feature/YYYYMMDD/common   # 线上分支
```

分支从 `master` 创建。默认走本地 git 操作后 push 远端，云效 MCP 仅用于只读查询。

## 维护

- 修改 Skill 后无需重启，Claude Code 下次激活时自动加载。
- Skill 触发条件写在 frontmatter 的 `description` 中，关键词要尽量覆盖真实场景。
- 新增 Skill 推荐沿用现有结构：`SKILL.md` 主入口 + `reference/` 详细规范 + `workspace/`（如需）运行时状态 + `README.md` 说明。
