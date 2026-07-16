---
name: punish-knowledge-base
description: BI 处罚业务知识库维护。触发场景：(1) 用户给出处罚任务名（如 FakeMarkRejectionTask）→ 新建文档并更新手册索引；(2) 用户给出 git diff → 更新受影响文档的对应段落。
version: 1.0.0
---

# BI 处罚业务知识库

## 固定配置

| 配置项 | 值 |
|--------|---|
| 主手册 doc_id | `UIYadOd8uoTnMQxc20jcJHsInhh` |
| 主手册 URL | https://flashexpress.feishu.cn/docx/UIYadOd8uoTnMQxc20jcJHsInhh |
| 新文档目标目录 folder_token | `V5mRfmj6olq5SJdqKzIc53EcnDd` |
| 身份 | `--as user` |

---

## 场景一：新建处罚项文档

### 强制代码阅读清单（按顺序，缺一不可）

1. **找所有国家的 Task 文件**
   ```bash
   find app -name "*{TaskName}*" -path "*/tasks/punish*"
   ```
2. **逐个读 Task 文件**，提取：`category`、`schedule_conf`、`hr_is_staff_judge`、`contract_fh`、`avg_proportion_type`、`task_enums`、`from_table`、`getData()` 调用链、`after_get_data()`、`after_save_data()`
3. **读父类默认值**（如果 Task 未显式设置属性）
   - `hr_is_staff_judge` 默认 `false`
   - `abnormal_object` 默认 `0`
   - `contract_fh` 默认 `false`
4. **追踪 getData() 调用的 BLL 方法**，读源码，逐行提取所有 WHERE 条件：
   - 数据来源表（主表 + 所有 JOIN 表）
   - **每个 WHERE 条件**：字段名、比较符、值来源（hardcode / Task 属性 / 入参 / 日期计算）
   - `merge_column` 取哪个字段（揽件任务ID / 运单号 / 工单ID）
   - `punish_sub_category` 的值和分支逻辑（何时取哪个值）
   - **国家差异**：不同国家 Task 子类是否覆盖了不同 BLL 方法或不同条件

   > SQL 提取见下方「SQL 条件提取规范」章节。
5. **读 after_get_data() 中的字段组装方法**，确认：
   - 金额分档逻辑（个人代理/IVR/default）
   - `abnormal_object` 何时被覆盖为 2
   - 是否有集体处罚（`avgCourierSupervi...`）
6. **确认生效国家矩阵**（自营 + FH，每国单独确认）

> ⚠️ 禁止根据文件名猜测逻辑，必须读源码后再写文档。

### 文档标题格式

```
【处罚 cat={N}】{中文名称}
```

### 文档结构模板

```markdown
# 【处罚 cat=XX】XXX

<!-- src: Xx/tasks/punish/XxxTask.php -->
<!-- src: BLL/punish/XxxBLL.php -->

> 一句话说明：什么行为触发此处罚。

生效国家表（lark-table，TH自营/TH FH/MY自营/MY FH/PH自营/PH FH）

---

## 产品视角：业务规则

### 处罚子类
punish_sub_category 值及含义表

### 判定条件

**数据来源 SQL（等价 SQL 全文，参数化写法）**

```sql
SELECT m.order_id, m.rider_id, m.station_id, m.finish_time, ...
FROM `flashget`.`map_order` m
LEFT JOIN `flashget`.`riders` r ON r.id = m.rider_id
WHERE m.finish_time >= :startDate
  AND m.finish_time < :endDate
  AND m.status = 3          -- hardcode：已完成
  AND m.country_id = :countryId
  AND m.isdel = 0
```

**WHERE 条件说明表**

| 字段 | 比较符 | 值 / 来源 | 说明 |
|------|--------|-----------|------|
| finish_time | >= / < | getData() 传入日期 | 取前 N 天数据 |
| status | = | 3（hardcode） | 只取已完成订单 |
| country_id | = | Task::$countryId | 各国 Task 分别注入 |
| isdel | = | 0（hardcode） | 过滤软删除 |

**每国差异对比表**

| 条件 | TH 自营 | TH FH | MY 自营 | MY FH | PH 自营 | PH FH |
|------|---------|-------|---------|-------|---------|-------|
| 数据来源表 | map_order | fh_order | map_order | fh_order | map_order | - |
| 基准日期字段 | finish_time | complete_time | finish_time | complete_time | finish_time | - |
| 额外过滤条件 | - | fh_type=1 | - | - | - | - |
| 生效 | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |

### 豁免规则
- hr_is_staff_judge 是否过滤临时工
- contract_fh 承包加盟商是否处罚
- 其他特殊剔除逻辑（checkFakeComplaint 等）

---

## 测试视角：异常原因排查

> 本节不是测试用例，而是故障排查指南。测试发现某条数据「没有被处罚」或「被处罚了但不理解原因」时，来这里找答案。

### 为什么某条记录没有被处罚？
按从高到低的可能性列出原因，每条说明对应的字段/条件。

### 为什么被处罚了？（反向解释）
说明触发处罚的完整路径，帮助测试理解"这是正常的"。

### 为什么金额/员工/网点和预期不符？
针对金额分档、FH 网点 staff_info_id=null、承包加盟商使用不同金额等容易误解的点作说明。

---

## 数据视角：取数指南

### 核心输入表（表名 + 数据库 + 关键字段）

### 输出表 abnormal_message（字段 + 值说明）

### 关键查询

**① 入参数据来源验证 SQL**（对应 BLL getData，逐数据源各一个）

```sql
-- TH 自营：验证某日的原始数据是否存在
SELECT order_id, rider_id, station_id, finish_time, status
FROM `flashget`.`map_order`
WHERE finish_time >= '2024-01-01'
  AND finish_time < '2024-01-02'
  AND status = 3
  AND country_id = 764   -- TH
  AND isdel = 0
LIMIT 100;

-- TH FH：同日 FH 侧数据
SELECT order_id, rider_id, hub_id, complete_time
FROM `flashget_fh`.`fh_order`
WHERE complete_time >= '2024-01-01'
  AND complete_time < '2024-01-02'
  AND fh_type = 1
  AND country_id = 764
  AND isdel = 0
LIMIT 100;
```

**② 输出结果验证 SQL**（查 abnormal_message 确认处罚已写入）

abnormal_time **只能 IN 逐日查询**，禁止 BETWEEN / 范围查询：

```sql
SELECT abnormal_time, punish_category, punish_sub_category,
       abnormal_object, merge_column, punish_money, country_id
FROM `punish`.`abnormal_message`
WHERE punish_category = XX
  AND abnormal_time IN ('2024-01-01')
  AND isdel = 0
ORDER BY created_at DESC
LIMIT 100;
```

> 两类查询都要写：① 确认原始数据存在；② 确认处罚结果已落库。

### 创建 + 更新手册步骤

**第一步**：创建文档
```bash
lark-cli docs +create \
  --title "【处罚 cat=XX】XXX" \
  --folder-token "V5mRfmj6olq5SJdqKzIc53EcnDd" \
  --as user \
  --markdown "<按模板组织的内容>"
```

**第二步**：更新主手册处罚项总览表，追加一行

> ⚠️ **避坑**：主手册总览是一张 Feishu 大表格，`<tr>` 的 block ID 不会出现在 `docs +fetch --detail with-ids` 的 XML 输出中。
> 如果用 `block_insert_after` 指定某个 `<p>` 的 block ID，内容会被插入到该 `<td>` 内部（成为段落），而非新的 `<tr>`，产生错误格式。
>
> **正确做法：`str_replace --doc-format markdown` 两步法**

```bash
# 步骤 A：先用 markdown 模式获取总览区块末尾，确认最后一行的精确文本
lark-cli docs +fetch --api-version v2 \
  --doc "UIYadOd8uoTnMQxc20jcJHsInhh" \
  --as user \
  --scope section --start-block-id "doxcnuzQdQNMLo2e7WlfkdaDp0d" \
  --doc-format markdown

# 步骤 B：str_replace 匹配最后一行，替换为"原最后一行 + 新行"
lark-cli docs +update --api-version v2 \
  --doc "UIYadOd8uoTnMQxc20jcJHsInhh" \
  --as user \
  --command str_replace \
  --doc-format markdown \
  --pattern "| {上一行cat} | {上一行名称} | ... |" \
  --content "| {上一行cat} | {上一行名称} | ... |
| {新cat} | {新名称} | TH自营 | TH FH | MY自营 | MY FH | PH自营 | PH FH | [查看文档]({新文档URL}) |"
```

> 如果不慎用 `block_insert_after` 插入了错误内容，修复方法：
> 1. 用 `docs +fetch --detail with-ids` 找到误插入的段落 block ID
> 2. 逐个执行 `block_delete --block-id {id}` 删除
> 3. 再用上方 `str_replace` 正确追加

总览区块标题 block ID（固定）：`doxcnuzQdQNMLo2e7WlfkdaDp0d`

---

## 场景二：更新已有文档（代码变更后）

### 输入

用户提供 `git diff` 输出。

### 定位规则

1. 解析 diff 中变更的文件名（如 `Th/tasks/punish/FakeMarkRejectionTask.php`）
2. 在对应文档中找 `<!-- src: 文件名 -->` 锚点所在的段落
3. **只更新锚点覆盖的段落**，其余段落不触碰

### 更新步骤

1. 先 `+fetch` 读取目标文档当前内容，找到锚点位置
2. 分析 diff 影响的具体字段/逻辑
3. 用 `replace_range` 或 `insert_after/delete_range` 组合更新对应段落

```bash
# 先读取文档
lark-cli docs +fetch --doc "<doc_id>" --as user

# 更新锚点对应段落
lark-cli docs +update \
  --doc "<doc_id>" \
  --as user \
  --mode replace_range \
  --selection-by-title "<受影响的标题>" \
  --markdown "<更新后的内容>"
```

---

## SQL 条件提取规范

> 写"判定条件"和"数据视角"时，必须先按此规范把**所有**过滤条件挖全，再填模板。
> 核心目标：产出一张 **判定条件全集表**，让测试一眼看清"哪些条件圈数据范围、哪些是处罚判定本身、哪些是豁免"。

### 总览：条件藏在 5 个地方，缺一不可

提取前先建立一张清单，逐层确认是否查过——**漏查任何一层都会导致条件梳理不全**：

| 来源层 | 在哪找 | 最易漏的点 |
|--------|--------|-----------|
| **WHERE** | BLL 的 find/Builder/原生 SQL | 动态分支 `if(){andWhere()}` |
| **JOIN-ON** | leftJoin/innerJoin 的第二参数 | ON 里的过滤条件（≠WHERE 语义） |
| **全局 scope** | Model 基类 `initialize()` / `beforeQuery` | BLL 不写但实际生效的软删除过滤 |
| **子查询/两段取数** | `IN(子查询)`、或先查 A 表拿 id 再 `IN(...)` | 第一段查询的条件被忽略 |
| **PHP 后处理** | `after_get_data()` 的 `if/continue/unset` | 一半判定逻辑在 PHP 里剔除 |

### 第一步：识别 BLL 入口 + 拉全调用链

从 Task 的 `getData()` 追到实际执行查询处，**并记下后处理**：

```
XxxTask::getData()
  → XxxBLL::getXxxData($date, $countryId, ...)        ← SQL 主查询
    → Model::find([...]) / QueryBuilder / $db->fetchAll(...)
  → XxxTask::after_get_data($rows)                     ← PHP 二次过滤，必须一起读
```

完整调用链写进文档 `<!-- src: -->` 注释，**after_get_data 也算源文件**。

### 第二步：识别 PHP SQL 形态并翻译

**形态 A：Model::find() / findFirst()**
```php
MapOrder::find([
    "conditions" => "finish_time >= :start: AND status = :s: AND isdel = 0",
    "bind"       => ["start" => $startDate, "s" => 3],
    "order"      => "finish_time ASC",
]);
```
翻译：
```sql
SELECT * FROM `map_order`
WHERE finish_time >= :start AND status = 3 AND isdel = 0
ORDER BY finish_time ASC
```

**形态 B：QueryBuilder / PHQL（注意 JOIN-ON 与动态分支）**
```php
$b = $this->modelsManager->createBuilder()
    ->from(['m' => 'MapOrder'])
    ->columns(['m.order_id', 'm.rider_id'])
    ->leftJoin('Riders', 'r.id = m.rider_id AND r.isdel = 0', 'r')  // ← ON 里有过滤！
    ->where('m.country_id = :cid:', ['cid' => $countryId])
    ->andWhere('m.finish_time >= :d:', ['d' => $date]);
if ($this->riderType) {                                              // ← 动态分支条件
    $b->andWhere('m.rider_type = :rt:', ['rt' => $this->riderType]);
}
$b->getQuery()->execute();
```
翻译要点：
- `leftJoin` 第二参数整段是 ON 条件，`AND r.isdel=0` 必须登记为 **JOIN-ON 层**，不要并进 WHERE。
- `if` 包裹的 `andWhere` 是**分支条件**，"恒生效?"列标注触发条件（如"仅当 riderType 非空"）。

**形态 C：原生 SQL（$db->fetchAll / query）**
```php
$db->fetchAll("SELECT order_id FROM map_order WHERE ...", \Phalcon\Db::FETCH_ASSOC, [':cid' => $countryId]);
```
翻译：直接照抄，替换 `:param:` 为 `:param`（去掉第二个冒号）。

**形态 D：Repository / DAO 封装** —— 继续追到底层 find/SQL，文档同时给"业务方法名 + 最终 SQL"两层。

**形态 E：子查询 / 两段式取数（最易梳理不清，重点）**
```php
// 第一段：先查违规揽件任务 id
$ids = PickupTask::find(["conditions" => "is_fake = 1 AND country_id = :c:", "bind" => [...]]);
$ids = array_column($ids->toArray(), 'id');
// 第二段：再用 id 列表过滤主表
MapOrder::find(["conditions" => "pickup_id IN ({ids:array}) AND status = 3", "bind" => ["ids" => $ids]]);
```
翻译：**两段查询的条件都要登记**，写成等价子查询并标注来源层"子查询"：
```sql
SELECT order_id FROM map_order
WHERE pickup_id IN (
    SELECT id FROM pickup_task WHERE is_fake = 1 AND country_id = :c   -- 第一段条件不能丢
) AND status = 3
```

### 第三步：排查全局 scope（隐藏条件）

打开主表对应的 Model 基类，确认有没有"BLL 没写但实际生效"的过滤：
- `initialize()` 里的软删除全局条件 / `addBehavior(SoftDelete)`
- `beforeQuery` / 公共 trait 注入的 `country_id`、`isdel`
- 查到的隐藏条件登记为 **全局scope 层**，并注明"由 Model 基类自动附加"。

> 没有就显式写一句"已确认无全局 scope"，避免下次怀疑漏查。

### 第四步：登记判定条件全集表

把前三步 + after_get_data 的所有条件汇成一张表，**每条标 3 个维度**：

| 来源层 | 字段 | 比较符 | 值 / 来源 | 恒生效? | 作用 |
|--------|------|--------|-----------|---------|------|
| WHERE | country_id | = | Task::$countryId | ✅ | 圈范围 |
| WHERE | finish_time | >= / < | 入参 $date 算（前N天） | ✅ | 圈范围 |
| WHERE | status | IN | (1,2) hardcode：1=已完成,2=已签收 | ✅ | 圈范围 |
| JOIN-ON | r.isdel | = | 0 hardcode | ✅ | 圈范围 |
| 全局scope | m.isdel | = | 0（Model 基类自动附加） | ✅ | 圈范围 |
| 子查询 | pickup_id | IN | 子查询：is_fake=1 的任务 | ✅ | **判定** |
| WHERE | amount | > | 阈值（punish_property 配置表） | 分支:仅个人代理 | **判定** |
| PHP后处理 | — | continue | checkFakeComplaint() 命中则跳过 | ✅ | **豁免** |

三个维度的填写规则：
- **来源层**：WHERE / JOIN-ON / 全局scope / 子查询 / PHP后处理 —— 对应总览 5 层，强制挖全。
- **值/来源**：
   - `hardcode`：写死的常量/枚举，**每个枚举值都要注释含义**（如 `IN(1,2) 1=已完成,2=已签收`）。
   - `Task 属性`：写明父类默认值 + 各国是否覆盖。
   - `入参计算`：说明 $date 如何转换（前N天 / 当天 / BETWEEN）。
   - `子查询`：写清第一段查的是哪张表、什么条件。
   - `配置表`：写表名，金额类不写死数值只写"来自配置表"。
- **恒生效?**：恒定 `✅`；分支条件写触发前提（如"仅当 riderType 非空"），区分"取数范围 vs 触发判定"。
- **作用**：`圈范围`（时间/国家/软删除）/ `判定`（处罚业务规则本身）/ `豁免`（剔除不罚）。让测试一眼看清核心判定逻辑。

### 第五步：整理国家差异 + 对齐验证 SQL

1. 同一处罚不同国家 Task 子类可能覆盖不同 BLL 方法或附加条件：
   - 条件相同 → 合并到主 SQL，标注"各国一致"。
   - 条件不同 → 拆"每国差异对比表"，每国一列。
2. **一致性校验**：第四步表里所有"圈范围"条件，必须和「数据视角」的"① 入参验证 SQL"逐条对齐——两处条件不一致说明有遗漏，回查。

---

## 关键约束（写文档时必须体现）

| 约束 | 说明 |
|------|------|
| `abnormal_time` 只能 IN 逐日查询 | 无范围索引，SQL 示例必须用 IN |
| `hr_is_staff_judge` 默认 false | Task 未显式声明时不过滤临时工，写文档前确认 |
| `contract_fh` 默认 false | 默认不处罚承包加盟商 |
| `merge_column` 含义需说明 | 揽件任务ID / 运单号 / 工单ID 需区分 |
| 金额来自 `punish_property` 表 | 文档中不写死金额，只写分档逻辑 |
| `<!-- src: -->` 锚点必须覆盖所有引用文件 | 保证日后 diff 能精准定位 |
