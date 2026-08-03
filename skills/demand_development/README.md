# demand_development

PHP 项目需求开发的**强状态门控**全流程 Skill：从需求拆解到知识库同步，每一步都不许跳。

## 用途

覆盖 PHP（Phalcon / fbi / bi-common / ard-* 等）项目的需求开发、功能优化、功能迁移、需求文档阅读等场景，把开发拆成 9 个 Step 串行执行。

## 触发场景

提到 PHP 项目需求开发、功能优化、功能迁移、阅读需求文档等相关问题时激活。

## 工作方式：强状态门控

- 每个需求一个独立 STATE 文件：`workspace/states/STATE-{需求编号}.md`
- STATE 中的 `allowed_next_action` 字段决定**当前唯一允许的操作**，严禁跳步。
- 每步完成后必须获得用户明确"通过"确认，才能更新 STATE 并进入下一步。
- **用户回应疑问 ≠ 通过确认**——两者是独立行为。
- 需求完成后 STATE 移至 `workspace/states/archive/`。

## 激活后第一步

1. 读 `reference/checklist.md`（门控规则 + 各 Step 必读文件表）
2. 扫描 `workspace/states/`：
   - 有进行中 STATE → 读取并确认 `allowed_next_action`
   - 只有 archive / 空 → 等用户给需求文档，再从 `STATE-TEMPLATE.md` 复制创建
   - 多个进行中 → 列出让用户选
3. 按 `allowed_next_action` 读对应 Step 必读文件后执行

## 流程概览

| Step | 动作 | 说明 |
|:---:|------|------|
| 0 | 需求拆解 | 功能点 / 数据 / 权限分析 |
| 1 | 开发方案设计 | 接口 / 数据 / 影响面 / 自检 |
| 2 | 分步实现 | 每子步骤三阶段循环（见 implementation-loop.md） |
| 3 | 测试验证 | Docker 容器内执行，调用 php-testing skill |
| 4 | 技术评审文档 | 测试通过后整理：接口/Task 改动清单、SQL 全量注释、逻辑变动伪代码 |
| 5 | Yapi 文档同步 | 仅接口改动时 |
| 6 | 复盘闭环 | 目标 / 结果 / 根因 / 可复用模式 |
| 7 | 测试验收信息整理 | — |
| 8 | 知识库同步 | 条件触发：API 改动调 api-analyzer，处罚任务调处罚知识库 |

## 目录结构

```
demand_development/
├── SKILL.md                       # 主入口：门控规则 + 流程概览
├── reference/
│   ├── checklist.md               # 强制规则 / 验收标准 / Step 必读文件表
│   ├── requirement-template.md    # Step 0 需求拆解模板
│   ├── design-template.md         # Step 1 方案设计模板
│   ├── implementation-loop.md     # Step 2 子步骤三阶段循环
│   ├── test-template.md           # Step 3 测试策略入口
│   ├── tech-review-template.md    # Step 4 技术评审文档模板
│   ├── yapi.md                    # Step 5 Swagger 接口文档规范
│   ├── retrospect-template.md     # Step 6 复盘模板
│   ├── qa-template.md             # Step 7 测试验收信息模板
│   ├── knowledge-sync.md          # Step 8 知识库同步规则
│   ├── git.md                     # 分支命名 / 创建流程
│   └── docker-containers.md       # 容器清单 / 执行命令 / 路径映射
└── workspace/
    ├── states/
    │   ├── STATE-TEMPLATE.md       # 新需求 STATE 模板
    │   └── archive/                # 已完成需求 STATE
    └── docs/                       # 真实需求产物（方案 / 复盘 / 测试报告 / swagger）
```

## 强制约定

- ⚠️ 所有 PHP / 测试任务必须在 Docker 容器中执行（见 `reference/docker-containers.md`）。
- ⛔ 未读 STATE 就开始工作 / 未读 Step 必读文件就输出交付物 / 未获"通过"就更新 STATE —— 均严禁。
