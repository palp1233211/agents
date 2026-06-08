# webcommon

从项目中**彻底剥离 webcommon 依赖**，把所有依赖代码原样迁移到项目本地的强状态门控 Skill。

## 用途

将 `webcommon` 公共库从目标项目（fbi / bi-common / hbi / message / nl-data / report 等）中移除，依赖代码迁移到项目本地。

## 核心原则（最高优先级）

1. **只复制，不改写**：迁移 = 原样复制代码到本地，禁止优化、重构、修改任何逻辑。
2. **逻辑必须一致**：迁移前后行为完全相同，任何差异都是 bug。
3. **不怕多，就怕错**：宁可多拆子步骤，也不合并导致出错。
4. **按文件拆分**：每个文件是一个独立的迁移子步骤。

## 工作方式：强状态门控

当前 STATE 的 `allowed_next_action` 决定唯一允许的操作。用户要求执行其他步骤时不执行，说明当前状态并引导回正确路径。

| allowed_next_action | 唯一允许的操作 |
|---------------------|----------------|
| `start_step_0` | Step 0：扫描项目对 webcommon 的依赖 |
| `start_step_1` | Step 1：设计迁移方案 |
| `start_step_2` | Step 2：开始迁移执行 |
| `start_step_2_substep_N` | Step 2：执行子步骤 N 的迁移循环 |
| `start_step_3` | Step 3：验证迁移结果 |
| `start_step_4` | Step 4：复盘闭环 |
| `completed` | 已完成，无需操作 |

## 目录结构

```
webcommon/
├── SKILL.md                          # 主入口：核心原则 + 门控表
├── reference/
│   ├── checklist.md                  # 强制规则 / 验收标准
│   ├── scan-template.md              # Step 0 依赖扫描模板
│   ├── migration-plan-template.md    # Step 1 迁移方案模板
│   ├── migration-loop.md             # Step 2 单文件迁移循环
│   ├── verify-template.md            # Step 3 验证报告模板
│   ├── retrospect-template.md        # Step 4 复盘模板
│   └── docker-containers.md          # 容器清单 / 执行命令
└── workspace/
    ├── states/
    │   ├── STATE-TEMPLATE.md
    │   └── archive/                   # 已完成项目 STATE（bi-common/fbi/hbi/message/nl-data/report）
    └── docs/                          # 各项目依赖清单 / 迁移方案 / 验证报告 / 复盘
```

## 已沉淀范例

`workspace/docs/` 已完成 6 个项目的迁移：`bi-common`、`fbi`、`hbi`、`message`、`nl-data`、`report`，每个含依赖清单、迁移方案、验证报告、复盘四件套。

## 强制约定

- ⚠️ 所有验证任务必须在 Docker 容器中执行（见 `reference/docker-containers.md`）。
