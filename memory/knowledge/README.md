# 共享知识库与知识协议

真实目录是 agents 仓库的 `memory/knowledge/`（受 git 管理），通过 `~/.claude/knowledge` 软链访问。

- `business/`：跨 skill 共享的业务知识
- `hooks/learn_remind.py`：通用的知识记录提醒 hook
- 各 skill 自己的做事经验放在各自目录的 `learned/`，不放这里

---

## 知识协议（任何 skill 通用）

### 分类

| 类别 | 判断标准 | 写到 |
|------|---------|------|
| 业务知识 | 换个任务仍成立：数据在哪张表、字段/状态含义、枚举取值、指标口径、业务规则 | `business/{业务域}.md` |
| skill 做法 | 只关乎某个 skill 怎么做事：写法、步骤、输出格式 | 该 skill 目录 `learned/{分类}.md` |
| 一次性 | 只对当前任务成立 | 不进长期库；skill 有任务状态文件的记在那里 |

- 用户**告知的业务事实**和**纠正**同等对待，都要记。比如"这个数据在 parcel_info 表""state=3 表示已妥投"，属于业务知识
- 拿不准是一次性还是长期适用时，问用户一句："这条只针对这次，还是以后都适用？"

### 写入

- 默认即时写入，并在回复里告诉用户写到了哪个文件、哪一条，方便用户纠正
- skill 有自己的补充规则（比如 demand_development 先暂存、复盘时再升级）时，按补充规则执行
- 写入前先读目标文件：已有同义条目就更新原条目；与旧条目冲突时改写原条目，并在「来源」注明「替换 {旧结论}」
- 单个文件超过 40 条时按主题拆分，并更新下方索引

### 调取

开始工作前：
1. 读本文件的 business 索引，再读与当前任务相关的业务域文件
2. 读本 skill 的 `learned/` 下所有存在的文件

冲突时的优先级：用户本次明确说的 > 长期知识 > skill 模板默认。按长期知识做了与默认不同的处理时，注明依据的条目。

### 条目格式

```markdown
### {一句话规则或事实}
- 适用：{场景 / 国家 / 表或接口}
- 原因：{为什么，保留用户原话要点}
- 来源：{任务或需求编号} {YYYY-MM-DD}
```

一条只写一个规则或事实。

---

## skill 接入方式

1. SKILL.md frontmatter 加上记录提醒 hook（检测到纠正或业务事实时提醒 Claude 记录）：

```yaml
hooks:
  UserPromptSubmit:
    - hooks:
        - type: command
          command: 'python3 "$HOME/.claude/knowledge/hooks/learn_remind.py" --skill {skill名}'
```

2. SKILL.md 正文加一段：

```markdown
## 知识
开始工作前按 `~/.claude/knowledge/README.md`「调取」读业务知识和本 skill 的 `learned/`；
用户纠正或告知业务事实时，按其「知识协议」记录。本 skill 的 learned/ 分类：{列出分类文件}。
```

被别的 skill 调用的 skill（比如 php-developer 由 demand_development 调用）不必再挂 hook，否则同一条消息会收到两次提醒。

提醒脚本的测试：

```bash
cd memory/knowledge/hooks && python3 -m unittest test_learn_remind
```

---

## business/ 索引

| 文件 | 业务域范围 |
|------|-----------|
| - | - |

新增业务域文件时，在此登记一行。
