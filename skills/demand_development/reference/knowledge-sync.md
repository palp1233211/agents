# Step 5 知识库同步

需求开发完成后，根据本次实际改动内容，判定是否需要同步外部知识库。仅当 Step 4 判定有 API / 处罚任务改动时进入，是 demand_development 的最后一步，目的是让需求改动反映到团队共享知识体系，避免 FAQ / 业务手册与代码脱节。

---

## 触发条件判定

进入 Step 5 后，先输出本次需求改动的分类清单（基于 Step 1 方案与 Step 2 实际改动文件，可直接复用 Step 4 技术评审文档中的接口/Task 改动清单）：

| 改动类型 | 判定标准 | 必须执行的 skill |
|---------|---------|----------------|
| API 改动 | 新增/修改/删除 HTTP 路由、Controller action、入参字段、返回结构 | `api-analyzer` |
| 处罚任务改动 | 修改处罚任务类（`*Task.php`）、处罚规则、判罚阈值、处罚业务相关 SQL/字段 | `punish-knowledge-base` |
| 其他改动 | 内部工具、纯重构、配置项、无对外语义变化 | 无需同步 |

> 两类可同时命中，必须依次执行（顺序：先 api-analyzer，再 punish-knowledge-base）。

---

## 执行流程

### A. API 改动 → api-analyzer

1. 列出本次新增/修改的路由清单（method + path）
2. 对每一条路由，调用 api-analyzer SKILL：
   - 入口：参考 `~/.claude/skills/api-analyzer/SKILL.md`
   - 由 api-analyzer 自身完成 Step 0（FAQ 反查）→ create 或 update 模式
3. api-analyzer 执行完毕后，回到本流程，记录：
   - 处理路由数量
   - FAQ 文档链接
   - create vs update 数量

### B. 处罚任务改动 → punish-knowledge-base

1. 列出本次涉及的处罚任务类名（如 `FakeMarkRejectionTask`）或 git diff 路径
2. 调用 punish-knowledge-base skill：
   - 新增任务：提交任务名 → 新建文档 + 更新手册索引
   - 修改任务：提交 git diff → 更新受影响段落
3. 执行完毕后记录：
   - 处理任务数量
   - 知识库文档链接

### C. 均不涉及

显式声明："本次改动不涉及 API 与处罚任务，Step 5 跳过。" 并列出依据（改动文件清单 + 排除理由）。

---

## 交付物

Step 5 完成时，主上下文需输出以下结构化报告：

```
## Step 5 知识库同步报告

### 触发类型
- [ ] API 改动
- [ ] 处罚任务改动
- [ ] 均不涉及

### API 同步（如触发）
- 路由数量：N
- create 数量：X / update 数量：Y
- FAQ 文档链接：<url>

### 处罚任务同步（如触发）
- 任务清单：[Task1, Task2, ...]
- 知识库文档链接：<url>

### 跳过说明（如均不涉及）
- 改动文件：[file1, file2, ...]
- 排除理由：<text>
```

---

## 验收确认语

```
Step 5 知识库同步已完成（或已确认无需同步），请确认通过后将 STATE 置为 completed。
```

收到用户明确"通过"后，更新 STATE 的 `allowed_next_action` 为 `completed`，并把 STATE 和 `workspace/docs/` 下该需求的所有文件（含 `yapi/` 中对应 JSON）移到 `workspace/archive/{需求编号}/`、清空 `.current`。
