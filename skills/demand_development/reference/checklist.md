## allowed_next_action 取值

| allowed_next_action | 唯一允许的操作 | 可改项目代码 |
|---------------------|--------------|:-----------:|
| `start_step_0` | 需求拆解 | ✗ |
| `start_step_1` | 开发方案设计 + 建分支 | ✗ |
| `start_step_2_substep_N_plan` | 子步骤 N：探索 + 写计划 | ✗ |
| `start_step_2_substep_N_impl` | 子步骤 N：实现 + CodeReview | ✓ |
| `start_step_3` | 测试验证 | ✓ |
| `start_step_4` | 收尾文档 | ✗ |
| `start_step_5` | 知识库同步 | ✗ |
| `completed` | 已完成，归档 STATE | ✗ |

hook 会拒绝不在上表里的取值。

### 推进规则

| 从 | 到 | 条件 |
|----|----|------|
| `start_step_1` | `start_step_2_substep_1_plan` | 「通过」 |
| `substep_N_plan` | `substep_N_impl` | 「通过」 |
| `substep_N_impl` | `substep_{N+1}_plan` | 自动（实现与 Review 完成后） |
| 最后一个 `substep_N_impl` | `start_step_3` | 「通过」 |
| `start_step_4` | `start_step_5` 或 `completed` | 「通过」；无需知识库同步时直接 `completed` |
| 轻量模式 `start_step_0` | `start_step_2_substep_1_impl` | 「通过」 |
| 其余相邻 Step | 下一 Step | 「通过」 |
| 任意 | 更早的步骤 | 用户明确说「回退」 |

只能推进到上表中的下一步，hook 会拒绝跨步跳转（包括带着「通过」的跳转）。轻量模式跳转要求 STATE 的「模式」已记为 `lite`。

## 「通过」判定

只有用户消息里明确出现「通过」（且不是「不通过 / 没通过 / 未通过」）才算。回应疑问、提修改、补充信息、「好的 / 可以 / OK」都不算——处理完后重新输出验收确认语，再等「通过」。hook 会校验这一点，并且一条「通过」只能推进一步。

用户要求跳步时，说明当前 `allowed_next_action` 和本步交付物，问是否继续完成当前步骤。

用户说「检查 STATE」时，读 STATE 并复述：需求编号 / 名称、当前步骤、`allowed_next_action`、最近验收时间。

---

## Step 必读文件表

进入 Step 前先读对应文件；文件里引用了其他文件的，要继续读被引用文件。另外每个 Step 都要按 `reference/learning.md` 的「调取」表读经验库：本 skill `learned/{该步骤}.md`（存在时），Step 0、1 再读共享业务知识库中相关业务域。

| Step | 必读文件 |
|------|----------|
| 0 | `reference/requirement-template.md` |
| 1 | `reference/design-template.md`、`reference/git.md` |
| 2（每个子步骤） | `reference/implementation-loop.md`；审查前再读 `reference/review-brief.md` |
| 3 | `reference/test-template.md`、`reference/docker-containers.md`、`workspace/docs/{需求号}-需求拆解.md`（php-testing 的文件由 test-template 指引） |
| 4 | `reference/closing.md`（再按其中各部分读对应模板） |
| 5 | `reference/knowledge-sync.md` |

---

## 验收标准

| Step | 通过条件（均需用户「通过」） |
|------|------------|
| 0 | 功能点完整、规则明细带需求依据、疑问列出、给出是否走轻量模式的判定；通过后拆解已落盘 `{需求号}-需求拆解.md` |
| 1 | 方案可落地、影响面完整、自检清单填完、需求分支已建 |
| 2 | 每子步骤：计划获通过（含审查档位）；实现符合 php-developer 规范；`php -l` 通过；按档位完成审查（轻档除外）且没有未修的「必须修」；「待你决定」进入 Step 3 前全部有结论；设计偏离已回写方案文档 |
| 3 | 覆盖率 ≥ 80%；需求覆盖矩阵完整（每个功能点有用例，标准模式含独立用例清单）；关键用例全过或剩余失败已列入「未解决的失败」并获确认；没有靠重跑、sleep、跳过变绿；「待你决定」已有结论；php-testing 5 类自检完成；`{需求号}-测试报告.md` 已落盘 |
| 4 | `closing.md` 中适用的各部分文档已落盘（技术评审为飞书文档且通过 `tech-review-template.md` A5 校验；有上线动作时已建上线文档 `release-doc-template.md`）；STATE「纠正记录」里没有遗留的 `待升级` 项 |
| 5 | 按改动类型完成同步，或给出跳过依据 |

---

## 代码探索与 Agent

- 读项目代码一律交给 `Explore` subagent，要求它返回「文件路径 + 行号 + 一句话描述」，不贴原始代码。`reference/` 下的模板仍在主上下文读。
- Step 1 影响面分析可配合 `architect`；Step 2 实现调用 `php-developer` skill，审查按档位调用 `code-reviewer` agent（深度档并行 2 个；涉及鉴权、用户输入、文件或 URL 处理时，不论档位另加 `security-reviewer`，且至少按标准档），规则见 `review-brief.md`；Step 3 测试执行可用 `e2e-runner`。
