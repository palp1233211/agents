# 知识协议与提醒 hook

本目录（agents 仓库的 `memory/knowledge/`，经 `~/.claude/knowledge` 软链访问）只放**机制**：知识协议和提醒 hook，受 git 管理。

积累下来的知识**数据**不入库（仓库是公开的），放在仓库外的 `~/.claude/knowledge-data/`，原位置留软链接并已加入 `.gitignore`，所以下文里的路径照常使用：

| 内容 | 真实位置 | 使用时的路径 |
|------|---------|-------------|
| 跨 skill 共享的业务知识（索引 `INDEX.md`） | `~/.claude/knowledge-data/business/` | `~/.claude/knowledge/business/` |
| 各 skill 自己的做事经验 | `~/.claude/knowledge-data/learned/{skill}/` | `skills/{skill}/learned/` |

- `hooks/learn_remind.py`：通用的知识记录提醒 hook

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
- 单个文件超过 40 条时按主题拆分；新增或拆分业务域文件时，在 `business/INDEX.md` 登记一行

### 调取

开始工作前：
1. 读 `business/INDEX.md`，再读与当前任务相关的业务域文件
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

3. 给 skill 建 `learned/` 数据目录和软链（见下「知识数据存放」）。

被别的 skill 调用的 skill（比如 php-developer 由 demand_development 调用）不必再挂 hook，否则同一条消息会收到两次提醒。

提醒脚本的测试：

```bash
cd memory/knowledge/hooks && python3 -m unittest test_learn_remind
```

---

## 知识数据存放（不入库）

在新环境或给新 skill 接入时，在仓库根目录执行（`.gitignore` 已含 `skills/*/learned` 和 `memory/knowledge/business`）：

```bash
D=~/.claude/knowledge-data
mkdir -p $D/business $D/learned/{skill}
ln -s $D/business memory/knowledge/business        # 每个环境一次
ln -s $D/learned/{skill} skills/{skill}/learned    # 每个 skill 一次
```

`knowledge-data` 不在 git 里，换机器或重装前需要自己备份。
