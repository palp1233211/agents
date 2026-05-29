# 测试数据管理

> 测试数据的准备 / 清理 / 隔离规范。
> Integration / E2E 测试必读；Unit 测试通常不涉及（如涉及说明测试归错层）。

---

## 核心原则

1. **每个测试方法负责准备和清理自己的数据** —— 不依赖其他测试的遗留
2. **使用 try-finally 确保清理执行** —— 即使断言失败也要清理
3. **标记测试数据**（如 `T_INT_*` / `E2E_*` 前缀）—— 便于灾难恢复时批量清理
4. **优先使用不存在的 ID 或特定测试记录** —— 避免污染真实业务数据

---

## 基础模板：修改已有记录

```php
public function testMethod(): void
{
    $testId = 99999;  // 使用特定测试 ID（确保该 ID 在测试库存在）

    // SELECT 原值备份（⚠️ 禁止硬编码假设原值）
    $orig = $this->db->fetchOne(
        "SELECT field FROM table WHERE id = ?",
        \Phalcon\Db::FETCH_ASSOC,
        [$testId]
    );
    $this->assertNotEmpty($orig, '前置：目标记录存在');

    $this->db->execute(
        "UPDATE table SET field = ? WHERE id = ?",
        ['TEST_VALUE', $testId]
    );

    try {
        $result = $this->bll->method(['id' => $testId]);
        $this->assertSame('EXPECTED', $result);
    } finally {
        // 还原真实原值
        $this->db->execute(
            "UPDATE table SET field = ? WHERE id = ?",
            [$orig['field'], $testId]
        );
    }
}
```

---

## 基础模板：插入新记录

```php
public function testMethod_WithNewRecord(): void
{
    $testOrderNo = 'T_INT_' . uniqid();

    self::$db->execute(
        "INSERT INTO orders (order_no, status, created_at)
         VALUES (?, ?, NOW())",
        [$testOrderNo, 1]
    );

    try {
        $result = $this->bll->process($testOrderNo);
        $this->assertSame('OK', $result);
    } finally {
        // 即使断言失败也要清理
        self::$db->execute("DELETE FROM orders WHERE order_no = ?", [$testOrderNo]);
    }
}
```

---

## 构造数据的优先级

1. **修改已有记录的某个字段**（最简单，try-finally 还原）
   - 优点：还原干净，不会污染表结构相关的索引/统计
   - 缺点：需要找到合适的已有记录

2. **插入新测试记录**（需了解完整表结构，finally 中 DELETE 清理）
   - 优点：可以精确控制所有字段
   - 缺点：要补齐 NOT NULL / FK 字段；可能触发表上的 trigger

3. **绝不能**：
   - 硬编码 ID `99999` 假设它存在
   - 依赖某条特定的生产数据（如"用户 ID = 100"）
   - 修改完不还原（"反正测试库……"）

---

## 测试数据前缀规范

| 测试类型 | 前缀 | 示例 |
|---------|------|------|
| Unit | 不涉及 DB | — |
| Integration | `T_INT_` | `T_INT_OVRD`、`T_INT_001` |
| E2E | `E2E_` | `E2E_1716729600`、`E2E_X_001` |
| ETL 源数据 | `T_ETL_` | `T_ETL_SRC_001` |

灾难恢复脚本可以批量清理：

```sql
DELETE FROM work_order WHERE order_no LIKE 'T_INT_%';
DELETE FROM orders WHERE order_no LIKE 'E2E_%';
```

---

## 按维度整批备份还原（ETL 类）

> 适用：被测方法是 ETL 任务（`run()` 内部 `DELETE FROM result WHERE stat_month=X` + `INSERT ...`），调用一次就会覆盖该维度下的全部已有数据。

普通 BLL 改的是单条记录，try-finally 就够；ETL 改的是整个维度的全部行，必须**整批备份 + 整批还原**：

```php
class EtlBLLTest extends TestCase
{
    private const STAT_MONTH = '2025-08';

    /** @var \Phalcon\Db\Adapter\Pdo */
    private static $dbResult;
    /** @var array */
    private static $backup = [];

    public static function setUpBeforeClass(): void
    {
        $di = \Phalcon\Di::getDefault();
        self::$dbResult = $di->get('db_bi_result_w');

        // 整批备份该维度全部行
        self::$backup = self::$dbResult->fetchAll(
            "SELECT * FROM result_table WHERE stat_month = ?",
            \Phalcon\Db::FETCH_ASSOC,
            [self::STAT_MONTH]
        );
    }

    public static function tearDownAfterClass(): void
    {
        // 整批还原（PHPUnit 保证此方法执行，等价 try-finally）
        self::$dbResult->execute(
            "DELETE FROM result_table WHERE stat_month = ?",
            [self::STAT_MONTH]
        );
        foreach (self::$backup as $row) {
            $cols         = array_keys($row);
            $placeholders = implode(',', array_fill(0, count($cols), '?'));
            self::$dbResult->execute(
                "INSERT INTO result_table (" . implode(',', $cols) . ") VALUES ({$placeholders})",
                array_values($row)
            );
        }
    }
}
```

**关键点**：
- 用 `setUpBeforeClass` / `tearDownAfterClass`（整套测试一备一还原），不是 `setUp` / `tearDown`
- 用**预编译参数**（`?` + 数组），不要 `addslashes` 拼接 —— 防注入也防 NULL/二进制丢失
- 备份失败必须 fail，禁止用空数组继续跑测试

> 这种 ETL 的方法体跟普通 BLL 的测试写法没区别，归 Integration 测试即可。本节只是数据管理上的一个特殊模式。

---

## 全局 DI 不要替换

```php
// ❌ 错误：替换全局 DI，污染后续所有测试
\Phalcon\Di::setDefault($myMockedDi);

// ✅ 正确：只设置/移除某个 service
$di = \Phalcon\Di::getDefault();
$di->setShared('baseTask', $task);
try {
    // ...
} finally {
    $di->remove('baseTask');
}
```

---

## 状态污染排查

**现象**：单跑某个测试通过，整套跑就有用例失败。

**常见原因**：
- 上一个测试改了源数据未还原
- 全局 DI 状态被污染
- ETL 测试覆盖了结果表但未还原

**解决**：
- 数据修改一律 try-finally 还原
- ETL 类用 `setUpBeforeClass` + `tearDownAfterClass` 做全套备份还原（见本文件 §按维度整批备份还原）
- 不在测试中替换全局 DI

---

## 时间敏感数据

涉及"今天 / 当前时间"的方法，测试时要稳定：

```php
// ❌ 直接用 NOW()，每次跑结果可能不同
$this->db->execute(
    "INSERT INTO t (created_at) VALUES (NOW())"
);

// ✅ 控制具体时间，便于断言
$fixedTime = '2025-05-27 10:00:00';
$this->db->execute(
    "INSERT INTO t (created_at) VALUES (?)",
    [$fixedTime]
);
```

对于"时间窗口"类逻辑（如 `created_at BETWEEN ? AND ?`），要同时控制：
- INSERT 的时间字段
- BLL 用到的窗口起止时间（通过 Task 属性 / 参数注入）
