---
name: demand_development
description: PHP 项目开发与维护 需求开发，功能优化、功能迁移、阅读需求文档 等 相关问题。
hooks:
  PreToolUse:
    - matcher: "Edit|Write|MultiEdit|NotebookEdit|Bash"
      hooks:
        - type: command
          command: 'python3 "$HOME/.claude/skills/demand_development/hooks/gate.py"'
  UserPromptSubmit:
    - hooks:
        - type: command
          command: 'python3 "$HOME/.claude/skills/demand_development/hooks/gate.py"'
        - type: command
          command: 'python3 "$HOME/.claude/knowledge/hooks/learn_remind.py" --skill demand_development'
---

## 工作方式

强状态门控的需求开发流程。门控由 hook（`hooks/gate.py`）强制执行，不靠自觉：

- **改项目代码**只在 `start_step_2_substep_N_impl` 和 `start_step_3` 阶段放行，其他阶段 Edit/Write 会被拦截
- **推进 `allowed_next_action`** 要求用户最新一条消息明确「通过」，一次「通过」只推进一步
- 每轮用户消息会自动注入当前需求和 `allowed_next_action`
- 改代码、改 STATE 一律用 Edit/Write，不用 shell（shell 绕过门控）

被 hook 拦截时，按拦截提示回到正确步骤，不要换方式绕过。

---

## 激活后

1. **选定需求**：扫描 `workspace/states/`（不含 `archive/`）
   - 一个进行中 → 用它；多个 → 列出让用户选；没有 → 等用户给需求文档，按 `reference/state-template.md` 创建 `STATE-{需求编号}.md`
   - 选定后用 Write 工具把需求编号写入 `workspace/states/.current`。hook 会按会话记录，多个会话可以各自选不同需求；本会话没写过就视为未选定
   - 并行开发多个需求时，每个需求各用一个 git worktree，避免同一目录来回切分支
2. **读必读文件**：按 `reference/checklist.md` 的 Step 必读文件表，读当前 `allowed_next_action` 对应文件
3. **执行并验收**：输出交付物，以验收确认语结尾，等用户「通过」后更新 STATE

---

## 流程

| Step | 动作 | 确认次数 |
|------|------|---------|
| 0 | 需求拆解（含是否走轻量模式的判定） | 1 |
| 1 | 开发方案设计 + 建需求分支 | 1 |
| 2 | 分步实现：每子步骤确认计划，实现与 CodeReview 自动跑完 | 每子步骤 1 |
| 3 | 测试验证（Docker 容器内，调用 php-testing） | 1 |
| 4 | 收尾文档：技术评审 + Yapi（有接口改动时）+ 复盘 + 测试验收信息 | 1 |
| 5 | 知识库同步（API / 处罚任务改动时，否则直接 completed） | 0~1 |

### 轻量模式

适用：改动 ≤ 2 个文件、无表结构变更、无接口契约变化（bug 修复、小优化）。Step 0 判定命中时提议，用户「通过」即启用，STATE 的 `模式` 记为 `lite`：

```
Step 0（拆解 + 简版方案）→ 通过 → 建分支 → start_step_2_substep_1_impl
→ Step 3 → Step 4（只写测试验收信息 + 三行复盘）→ Step 5（条件）
```

### 知识进化

用户的每条纠正、意见或告知的业务事实（表、字段含义、口径），按通用知识协议 `~/.claude/knowledge/README.md` 和本 skill 补充规则 `reference/learning.md` 归类：本需求 → STATE 关键决策；业务规则 → 共享知识库 `~/.claude/knowledge/business/`；代码规范 → php-developer 的 `learned/`；流程做法 → 本 skill 的 `learned/`。实时先记入 STATE「纠正记录」，Step 4 复盘时升级进长期库；用户说「记住」「以后都」时立即写入。`learn_remind` hook 检测到疑似纠正或业务事实时会提醒。

### 临时关闭门控

做与当前需求无关的改动时，用户回复「关闭门控」后把 `.current` 写成 `off`（只影响本会话）；回到需求时写回需求编号。

---

## 产物位置

| 类型 | 路径 |
|------|------|
| STATE 文件 | `workspace/states/STATE-{需求编号}.md` |
| 当前需求指针 | `workspace/states/.current` |
| 已完成需求归档 | `workspace/archive/{需求编号}/`（STATE + 全部文档） |
| 方案/测试/收尾文档 | `workspace/docs/` |

以上路径均相对 `~/.claude/skills/demand_development/`。
