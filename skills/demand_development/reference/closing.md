# Step 4 收尾文档

测试通过后一次性产出收尾文档，用户只确认一次。各部分按顺序生成，全部落盘后再汇报。

| 部分 | 模板 | 何时写 | 落盘 |
|------|------|--------|------|
| A 技术评审 | `tech-review-template.md` | 标准模式必写；轻量模式跳过 | `workspace/docs/{需求号}-技术评审.md` |
| B Yapi 文档 | `yapi.md` | 有接口新增/修改时 | `workspace/docs/yapi/` |
| C 复盘 | `retrospect-template.md` | 必写；轻量模式只写三行（目标 / 结果 / 一条可复用经验） | `workspace/docs/{需求号}-复盘.md` |
| D 测试验收信息 | `qa-template.md` | 必写 | `workspace/docs/{需求号}-测试验收信息.md` |

A 和 D 都以实际 `git diff` 为准；D 的数据表、SQL、配置等内容可直接引用 A，不重复撰写。

---

## 汇报格式

```markdown
## Step 4 收尾文档

| 部分 | 状态 | 文件 |
|------|------|------|
| A 技术评审 | 已写 / 跳过（轻量模式） | 路径 |
| B Yapi | 已写 / 跳过（无接口改动） | 路径 |
| C 复盘 | 已写 | 路径 |
| D 测试验收信息 | 已写 | 路径 |

### 知识库同步判定（Step 5）
- API 改动：有 / 无
- 处罚任务改动：有 / 无

> 以上收尾文档是否通过？回复「通过」后：有需同步项进入 Step 5，否则直接完成。
```

用户「通过」后：需要同步 → `start_step_5`；不需要 → `completed`，并把 STATE 移到 `workspace/states/archive/`、清空 `.current`。
