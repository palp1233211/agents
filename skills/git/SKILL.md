---
name: git
description: Git 分支操作规范。触发场景：(1) 用户要求创建分支、切分支、推分支；(2) 涉及 fbi / bi-common / ard-api / ard-etl / message / nl-data / report / hbi 任一项目的 git 操作；(3) 用户提到"测试分支""线上分支""trunk""common"等内部约定。
version: 1.0.0
---

# Git 操作规范

本 skill 统一管理以下 8 个项目的 git 分支操作。所有分支命名、创建流程必须按本规范执行。

## 项目范围（唯一权威列表）

| 项目      | 说明              |
|-----------|-------------------|
| fbi       | 商业智能化分析系统（**默认项目**） |
| bi-common | FBI & HBI 基础公用 |
| ard-api   | 接口服务系统       |
| ard-etl   | 数据清洗系统       |
| message   | KIT 端 API 系统    |
| nl-data   | 实时数据系统       |
| report    | 客户端 API 系统    |
| hbi       | HBI 分析系统       |

> 云效仓库 ID 等信息见 `reference/yunxiao.md`（备用，当前不使用）。

## 项目选择规则

| 用户输入                 | 实际操作范围                |
|--------------------------|---------------------------|
| 未指定项目               | 仅 `fbi`                  |
| 指定单个项目（如 `ard-etl`）| 该项目                    |
| 指定多个（如 `fbi, message`）| 列出的项目，逗号或顿号分隔  |
| 「全部」                  | 上表全部 8 个项目          |

> 「全部」是**约定关键字**，专指上表 7 个项目，不要扩展到其他仓库。

## 本地项目路径

所有项目统一存放在本机 `~/sites/` 目录下：

```
~/sites/fbi
~/sites/bi-common
~/sites/ard-api
~/sites/ard-etl
~/sites/message
~/sites/nl-data
~/sites/report
~/sites/hbi
```

> **默认执行方式**：分支创建 = **本地 git 操作后 push 远端**。云效 MCP 仅用于查询分支/MR 等只读场景，不用于创建分支。

## 执行脚本

分支创建统一调用 `scripts/create_branch.sh <repo_dir> <branch_name>`，不要手写内联 git 命令。脚本内置分支名校验、tracked 改动检查、已存在分支自动跳过，详见 `reference/branch.md`。

## 触发后必读

| 操作意图                    | 必读文件                |
|-----------------------------|-------------------------|
| 创建/切换分支、分支命名校验   | `reference/branch.md`   |

> `reference/yunxiao.md` 为**备用文档**，当前不使用，仅在用户明确要求走云效 MCP 时才读取。

## 强制行为

1. **任何涉及日期计算的操作前**，必须先执行 `date +%Y-%m-%d` 获取当前真实日期
2. **任何分支创建前**，必须先与用户确认生成的分支名（按 `branch.md` 规范自动生成）
3. **不符合命名规范的分支请求** → 提示用户并拒绝执行
4. **多项目操作** → 逐项目串行执行并汇报每个仓库的结果，不要静默失败
5. **工作区 tracked 改动** → 脚本自动 stash → 创建分支 → 切回原分支 → 自动 stash pop，无需人工介入
