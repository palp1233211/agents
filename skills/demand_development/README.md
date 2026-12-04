# demand_development

PHP 项目需求开发的**强状态门控**全流程 Skill：从需求拆解到知识库同步，门控由 hook 强制执行，不靠模型自觉。

## 用途

覆盖 PHP（Phalcon / fbi / bi-common / ard-* 等）项目的需求开发、功能优化、功能迁移、需求文档阅读，把开发拆成 6 个 Step 串行执行；小改动可走轻量模式。

## 门控（hooks/gate.py）

skill 被调用后，frontmatter 中声明的 hook 在本会话内持续生效：

| 拦截点 | 规则 |
|--------|------|
| Edit / Write 项目代码 | 只在 `start_step_2_substep_N_impl`、`start_step_3` 放行 |
| 修改 STATE 的 `allowed_next_action` | 用户最新消息必须明确「通过」；一条「通过」只推进一步；取值必须合法 |
| 新建 STATE | 必须从 `start_step_0` 开始 |
| shell 改写 STATE / 关闭门控 | 拦截，必须走 Edit/Write |
| 每轮用户消息 | 注入当前需求与 `allowed_next_action` |

当前需求按会话隔离：Claude 用 Write 写 `workspace/states/.current` 时，hook 把「会话 → 需求」记到 `workspace/states/.sessions/{session_id}`，之后只按本会话的记录判断，多个会话可并行做不同需求。用户回复「关闭门控」后可写成 `off`，只关闭本会话。shell 写 `.current` 会被拦截。

测试：

```bash
cd skills/demand_development/hooks && python3 -m unittest test_gate
```

## 知识进化

用户的纠正、意见和告知的业务事实（表、字段含义、口径）按类型分四处保存。通用规则见 `~/.claude/knowledge/README.md`「知识协议」，本 skill 的补充规则见 `reference/learning.md`：

| 类别 | 保存位置 | 调取时机 |
|------|---------|---------|
| 只对本需求有效 | STATE「关键决策」 | 本需求全程 |
| 业务规则 / 口径 | `~/.claude/knowledge/business/{业务域}.md`（共享，真实目录为仓库 `memory/knowledge/`） | Step 0、1 |
| 代码规范 | `php-developer/learned/{分类}.md` | Step 2 写代码与 CodeReview |
| 流程做法 | 本 skill `learned/{步骤}.md` | 进入对应 Step |

通用提醒 hook `~/.claude/knowledge/hooks/learn_remind.py` 检测到疑似纠正或业务事实时提醒记录；实时先记入 STATE「纠正记录」，Step 4 复盘时列「知识升级清单」，用户「通过」后写入长期库。用户说「记住」「以后都」时立即写入。

## 流程概览

| Step | 动作 | 确认次数 |
|:---:|------|:---:|
| 0 | 需求拆解 + 模式判定 | 1 |
| 1 | 开发方案设计 + 建分支 | 1 |
| 2 | 分步实现：每子步骤确认计划，实现 + CodeReview 自动跑完 | 每子步骤 1 |
| 3 | 测试验证（Docker 内，调用 php-testing） | 1 |
| 4 | 收尾文档：技术评审 / Yapi / 复盘 / 测试验收信息 | 1 |
| 5 | 知识库同步（API → api-analyzer，处罚任务 → punish-knowledge-base） | 0~1 |

轻量模式（≤ 2 个文件、无表结构变更、无接口契约变化）：Step 0 拆解 + 简版方案 → 实现 → 测试 → 收尾（只写测试验收信息 + 三行复盘）。

## 目录结构

```
demand_development/
├── SKILL.md                       # 主入口：hook 声明 + 流程
├── hooks/
│   ├── gate.py                    # 门控 hook
│   └── test_gate.py               # 门控测试
├── reference/
│   ├── checklist.md               # 取值表 / 推进规则 / 必读文件 / 验收标准
│   ├── state-template.md          # 新需求 STATE 模板
│   ├── requirement-template.md    # Step 0 拆解 + 轻量模式简版方案
│   ├── design-template.md         # Step 1 方案设计
│   ├── git.md                     # 分支命名 / 创建流程
│   ├── implementation-loop.md     # Step 2 子步骤节拍（审查档位、复核、复审）
│   ├── review-brief.md            # Step 2 审查说明书（项目规矩、分类、复核与复审模式）
│   ├── test-template.md           # Step 3 测试入口
│   ├── docker-containers.md       # 容器清单 / 执行命令
│   ├── closing.md                 # Step 4 收尾入口
│   ├── tech-review-template.md    # Step 4 · A 技术评审（复制飞书模板到 年/月 目录，图表优先）
│   ├── yapi.md                    # Step 4 · B Swagger 规范
│   ├── retrospect-template.md     # Step 4 · C 复盘
│   ├── qa-template.md             # Step 4 · D 测试验收信息
│   ├── knowledge-sync.md          # Step 5 知识库同步
│   └── learning.md                # 知识进化：分类 / 记录 / 升级 / 调取
├── learned/                       # 流程经验（按步骤分文件，按需创建）
└── workspace/                     # 不入库
    ├── states/                    # 进行中的 STATE、.current、.sessions/
    ├── docs/                      # 进行中需求的产物
    └── archive/{需求编号}/         # 已完成需求：STATE + 全部文档；MANIFEST.tsv 记录移动来源
```

## 强制约定

- 所有 PHP / 测试任务在 Docker 容器中执行（见 `reference/docker-containers.md`）。
- 代码规范以 `php-developer` skill 为准，本 skill 只管流程。
