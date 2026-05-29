# 反伪测试方法论（核心 reference）

> ⚠️ 本文件是 php-testing skill 的**核心资产**。所有测试类型（Unit/Integration/E2E）都必须遵守。
> 写测试前必读，写完测试后到 [checklist.md](checklist.md) 逐项自检。

---

## 为什么需要这套方法论

"绿色测试"≠ 真正覆盖。最常见的伪通过：

| 反模式 | 表面通过的原因 | 真实问题 |
|--------|--------------|---------|
| 只验"剔除后 count=0" | count=0 也可能是数据本来就不存在 | 规则是否生效不可知 |
| `if (empty($rows)) skip()` | SKIP 不算失败，CI 绿 | 数据没准备好、SQL 写错被掩盖 |
| `assertEmpty($filtered)` | 输入为空时永远通过 | 过滤函数完全没跑也通过 |
| 复制代码片段自己 assert | 自己写的逻辑一定符合自己的断言 | 实际代码 bug 完全发现不了 |
| 硬编码"原值"再还原 | 还原后看起来"无副作用" | 真实数据被破坏，污染了其他测试 |

这三件套是经验沉淀，**禁止省略**。

---

## 1. 对照实验（Comparative Experiment）

> 适用范围：**任何"条件生效"类规则** —— 剔除/过滤、权限校验、黑白名单、开关、降级路由、计次规则等。

### ⛔ 禁止只验证"条件触发后的结果"

每条规则的测试用例**必须同时包含对照组与实验组**，并锁定同一条目标记录做增量断言：

| 阶段 | 操作 | 预期 | 证明 |
|------|------|------|------|
| 基线 | 规则执行前读取 count | `baseline` | 记录初始状态 |
| 对照组 | 目标记录**不触发**规则条件 | `count == baseline + 1` | 该条记录在正常情况下被计次 |
| 实验组 | 目标记录**触发**规则条件 | `count == baseline`（差值正好 1） | 规则生效且只影响了这一条 |

### ❌ 反例

```php
// ❌ 只有实验组，没有对照组
$this->db->execute("UPDATE t SET field = 'EXCLUDED' WHERE id = {$id}");
$this->runBll();
$this->assertSame(0, $this->getCount(), '被剔除');
// 问题：count=0 也可能是 id 根本不满足其它 WHERE 条件
```

```php
// ❌ 对照组断言太弱（count > 0）
$this->assertGreaterThan(0, $this->getCount(), '正常数据被计次');
// 问题：表里任意一条命中的记录都能让断言通过，无法证明"目标 id"被计次
```

### ✅ 正确写法

```php
public function testExclusionRule(): void
{
    // 1. 挑选/构造目标记录（如无满足条件的数据，参见"主动构造"节）
    $id = $this->pickTargetId();

    // 2. 先查出原值（⚠️ 不要硬编码 ORIGINAL_VALUE）
    $origField = $this->db->fetchColumn("SELECT field FROM t WHERE id = ?", [$id]);
    $this->assertNotFalse($origField, '前置：目标记录存在');

    try {
        // ---- 基线 ----
        $this->resetResult();
        $baseline = $this->getCount();

        // ---- 对照组：确保目标记录不触发剔除条件 ----
        $this->db->execute("UPDATE t SET field = ? WHERE id = ?", ['NORMAL_VALUE', $id]);
        $this->resetResult();
        $this->runBll();
        $this->assertSame($baseline + 1, $this->getCount(), '对照组：目标记录被计次');

        // ---- 实验组：触发剔除条件 ----
        $this->db->execute("UPDATE t SET field = ? WHERE id = ?", ['EXCLUDED_VALUE', $id]);
        $this->resetResult();
        $this->runBll();
        $this->assertSame($baseline, $this->getCount(), '实验组：剔除规则生效');

    } finally {
        // 还原真实原值，而非硬编码字面量
        $this->db->execute("UPDATE t SET field = ? WHERE id = ?", [$origField, $id]);
    }
}
```

### 复合条件必须拆项

真实规则通常是 `WHERE A AND B AND C`。只测"整条规则命中"会漏掉单条件写错的场景。对每个条件各起一个 TC：

| TC | A | B | C | 预期 |
|----|---|---|---|------|
| TC-only-A | ✔ | ✘ | ✘ | 被计次 |
| TC-A-B | ✔ | ✔ | ✘ | 被计次 |
| TC-all | ✔ | ✔ | ✔ | 被剔除 |

**边界值单独测**：条件是 `>=` 还是 `>`？临界点（如 `= N`）必须有独立 TC。

---

## 2. 主动构造（Proactive Data Construction）

> 适用范围：测试运行时发现"没有满足条件的数据"，禁止跳过。

### ⛔ 禁止：因数据不存在就 SKIP

SKIP 等同于没有测试，无法证明功能正确。

```php
// ❌ 错误：数据不存在就跳过
$record = $this->db->fetchOne($sql);
if (empty($record)) {
    $this->markTestSkipped('无数据，跳过');   // SKIP 等同于没测试
    return;
}
```

### ✅ 正确：找到可用记录修改，或主动 INSERT 测试数据

```php
$record = $this->db->fetchOne(
    "SELECT id, field FROM table WHERE ... LIMIT 1",
    \Phalcon\Db::FETCH_ASSOC
);
$this->assertNotEmpty($record, '前置：找到可用记录（找不到则主动 INSERT）');

$origField = $record['field'];   // ⚠️ 必须先备份真实原值，禁止硬编码
$this->db->execute(
    "UPDATE table SET field = ? WHERE id = ?",
    ['TEST_STATE', $record['id']]
);
try {
    // 执行测试...
} finally {
    // 还原真实原值
    $this->db->execute(
        "UPDATE table SET field = ? WHERE id = ?",
        [$origField, $record['id']]
    );
}
```

### 构造数据优先级

1. **修改已有记录的某个字段**（最简单，try-finally 还原）
2. **插入新测试记录**（需了解完整表结构，finally 中 DELETE 清理）
   - 测试数据标记前缀：`T_INT_*` / `TEST_*`，便于灾难恢复时批量清理
3. **绝不能**：硬编码 ID `99999` 假设它存在，或者依赖某条特定的生产数据

---

## 3. 空结果防伪（Empty Result Anti-Pattern）

> 适用范围：所有"查询 / 过滤 / 聚合"类断言。

### ⛔ 三大反模式

```php
// ❌ 反模式 A：fetch 为空直接 PASS / SKIP
$rows = $this->db->fetchAll($sql);
if (empty($rows)) {
    $this->markTestSkipped('无异常数据');   // 可能是规则生效，也可能 SQL 写错了
    return;
}

// ❌ 反模式 B：断言"非法数据为空"，但样本本身可能为空
$bad = array_filter($all, fn ($x) => $this->isInvalid($x));
$this->assertEmpty($bad);   // $all 为空时永远 PASS

// ❌ 反模式 C：用 count == 0 断言"全部被剔除"，没确认基线数据存在
$this->runBll();
$this->assertSame(0, $this->getCount(), '剔除生效');   // 输入压根没有候选数据时也是 0
```

这三种写法都会让"数据没准备好 / SQL 写错 / 表结构改了"被错误地标记成通过，是最危险的 false-positive。

### ✅ 强制规则

**规则 1**：任何"空 → 通过"分支必须改为"空 → FAIL 或主动构造"

```php
$rows = $this->db->fetchAll($sql);
if (empty($rows)) {
    // 选项 1：算失败（数据是测试前提）
    $this->fail('查询到候选数据为空，测试前提不成立');

    // 选项 2：按"主动构造"节 INSERT 测试数据，再继续
}
```

> ⛔ 禁止用 `markTestSkipped` 当兜底 — SKIP 等同于没测试。

**规则 2**：任何过滤/筛选类断言，必须先断言"样本非空"

```php
$all = $this->db->fetchAll($sql);
$this->assertNotEmpty($all, '前置：样本非空');

$bad = array_filter($all, fn ($x) => $this->isInvalid($x));
$this->assertEmpty($bad, '无非法数据');
```

**规则 3**：任何 count/数量类断言必须有"基线 + 实验"两点

参见对照实验节：必须先证明"对照组下目标记录被计入"，再证明"实验组下被剔除"。孤立的 `assertSame(0, $count)` 一律视为伪测试。

**规则 4**：写入型 BLL（ETL/聚合）测试，必须验证"实际写入行数 > 0 且包含目标记录"

```php
$this->runBll();
$written = $this->dbResult->fetchAll(
    "SELECT * FROM result_table WHERE stat_month = ?",
    \Phalcon\Db::FETCH_ASSOC,
    [$month]
);
$this->assertNotEmpty($written, '结果表实际写入数据');
$this->assertTrue(
    $this->containsTargetId($written, $targetId),
    '目标记录在结果中'
);
```

---

## 4. 反向破坏性自检（最重要）

> 写完所有测试后**必跑**，证明测试真的触达了规则。

### 检查 A：注释规则代码

临时把被测的规则代码注释掉（或替换成 `return $rows;` 跳过过滤），重跑测试：
- **实验组用例必须 FAIL** —— 证明测试真的依赖规则
- 若仍 PASS，说明用例从未触达规则，必须重写

### 检查 B：源表 WHERE 1=0

临时把测试中的源 SQL `WHERE` 改成 `WHERE 1=0` 让查询永远返回空，重跑测试：
- **所有用例必须 FAIL** —— 证明空数据不会被误判通过
- 若仍 PASS，说明用例落入"空结果反模式"，必须按规则 1 重写

---

## 5. 其他强制规则

### 调用真实方法，禁止复制代码

```php
// ❌ 复制代码片段进行"模拟验证"
$effective_weight = ($weight == 0) ? 1 : $weight;
$this->assertSame(1, $effective_weight);

// ✅ 调用实际方法验证行为
$bll = new YourBLL();
$result = $bll->yourMethod($params);
$this->assertSame($expected, $result, '返回值等于期望值');
```

### 弱断言禁用

```php
// ❌ 弱断言
$this->assertNotEmpty($result);
$this->assertGreaterThan(0, count($result));
$this->assertTrue(!empty($result['field']));

// ✅ 具体值断言
$this->assertCount(3, $result);
$this->assertSame('EXPECTED', $result['field']);
$this->assertArrayHasKey('field', $result);
```

### 硬编码字面量禁用

```php
// ❌ 假设原值是 'NORMAL'
$this->db->execute("UPDATE t SET field = 'TEST' WHERE id = ?", [$id]);
// ...
$this->db->execute("UPDATE t SET field = 'NORMAL' WHERE id = ?", [$id]);  // 还原成假设值

// ✅ 先 SELECT 真实原值再还原
$orig = $this->db->fetchColumn("SELECT field FROM t WHERE id = ?", [$id]);
$this->db->execute("UPDATE t SET field = 'TEST' WHERE id = ?", [$id]);
// ...
$this->db->execute("UPDATE t SET field = ? WHERE id = ?", [$orig, $id]);  // 还原真实值
```

---

## 总结：一句话记忆

| 三件套 | 一句话 |
|--------|--------|
| 对照实验 | 没有对照组的断言都是伪测试 |
| 主动构造 | 没有数据就造，不能 SKIP |
| 空结果防伪 | 空集合 PASS 是最危险的绿色 |
| 反向自检 | 注释规则代码，FAIL 才算真测过 |
