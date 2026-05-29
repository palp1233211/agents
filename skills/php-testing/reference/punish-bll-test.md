# PunishBLL 集成测试专项（getBaseTask() 依赖）

> 处罚 BLL 项目特定模式：BLL 方法内部依赖 `getBaseTask()`（即 `$this->getDI()->get('baseTask')`）注入的 Task 实例。本文件是 Integration 测试的子专项。
> 前置必读：[integration-test.md](integration-test.md)、[anti-fake-test.md](anti-fake-test.md)、[data-management.md](data-management.md)

---

## 适用范围

BLL 方法内部调用 `getBaseTask()` 的情况。典型场景：

- `WorkOrderBLL::workOrderUrge()`
- `WorkOrderBLL::workOrderUndel()`
- `WorkOrderBLL::workOrderUndelFh()`
- 其他处罚任务 BLL 的数据查询方法

如果被测 BLL **不**调 `getBaseTask()`，按 [integration-test.md](integration-test.md) 通用模板即可，不需要看本文件。

---

## ⛔ 为什么不能自己写 SQL 来测试

```php
// ❌ 错误：自己写 SQL 模拟 BLL 的查询
$rows = $this->db->fetchAll(
    "SELECT order_no FROM work_order WHERE ... AND CONVERT_TZ(NOW(),...) > latest_deal_at"
);
$this->assertContains($testOrderNo, array_column($rows, 'order_no'));
```

测试的是你自己写的 SQL，**不是 BLL 方法里的 SQL**。BLL SQL 有 bug 完全发现不了。

---

## ⛔ 为什么 task 属性不能发明或用 Mock

`getBaseTask()` 返回真实 Task 实例。BLL 用 Task 属性驱动核心逻辑：

| Task 属性 | BLL 内部用途 | 发明后的副作用 |
|-----------|------------|-------------|
| `store_category` | `getStoreInfoByCategory()` 确定查哪些网点 | 网点 ID 列表为空 → BLL 短路 → 永远查不到数据 |
| `abnormal_time` | `workOrderUrge()` 中计算 created_at 时间窗口 | 时间窗口错位 → 插入的测试数据落不进窗口 |
| `punish_money` | 决定返回结果中的罚款金额字段 | 类型不匹配（数组 vs 标量）→ 运行时报错 |
| `task_enums` | 是否追加合同加盟商、是否写 sub_category | 结构缺失时 PHP Notice 或逻辑跳过 |

发明属性最危险的后果：测试数据完全匹配不到，方法返回空数组——如果断言写成 `assertCount(0, ...)` 就会假通过（违反空结果防伪）。

---

## DI 生命周期

正常生产流程（`PunishBaseTask.php`）：

```
L487: $this->getDI()->setShared('baseTask', $this);  // BLL 执行前注入
      ... BLL 方法被调用，内部 getBaseTask() 取到 Task 实例 ...
L522: $this->getDI()->remove('baseTask');            // BLL 执行后移除
```

测试中手动模拟：

```php
$di->setShared('baseTask', $task);
$result = (new WorkOrderBLL())->yourMethod();
$di->remove('baseTask');  // 必须在 finally 中，防止污染后续测试
```

---

## ✅ 正确模式：四步法

### Step 1 — 取真实 store_ids（不能发明）

```php
$storeCategory = 'dc';  // 取自 taskConfig() 或 BeforeGetDataBLL 默认值
$stores = (new \FlashExpress\bi\App\BLL\SysStore())
    ->getStoreInfoByCategory($storeCategory, 'id');
$this->assertNotEmpty($stores, '前置：dc 网点不为空');
$testStoreId = $stores[0]['id'];
```

### Step 2 — 插入覆盖所有场景的测试数据

```php
// 超期工单（latest_deal_at 已过期）
self::$db->execute(
    "INSERT INTO work_order
        (order_no, store_id, status, order_type, handler_type,
         loseparcel_task_id, latest_deal_at, created_at, updated_at)
     VALUES (?, ?, 1, 5, 1, 0, ?, NOW(), NOW())",
    ['T_INT_OVRD', $testStoreId, custom_gmdate(time() - 3600)]
);

// 未超期工单 — 对照组，不应出现在结果中
self::$db->execute(
    "INSERT INTO work_order
        (order_no, store_id, status, order_type, handler_type,
         loseparcel_task_id, latest_deal_at, created_at, updated_at)
     VALUES (?, ?, 1, 5, 1, 0, ?, NOW(), NOW())",
    ['T_INT_NOTDUE', $testStoreId, custom_gmdate(time() + 3600)]
);
```

> ⚠️ 时间窗口类方法（如 `workOrderUrge()` 的 `created_at BETWEEN begin AND end`）：
> 需要同时控制 INSERT 的 `created_at` 字段 **且** 将 `$task->abnormal_time` 设为匹配的日期。

### Step 3 — 构造真实 Task 实例并注入 DI

```php
$task = new \FlashExpress\bi\App\Modules\Th\Tasks\punish\WorkOrderTask();
$task->store_category = $storeCategory;
$task->abnormal_time  = date('Y-m-d');
$task->punish_money   = ['pri' => 100, 'other' => 50];   // 参考 taskConfig()
$task->task_enums     = [];

$di = \Phalcon\Di::getDefault();
$di->setShared('baseTask', $task);
```

### Step 4 — 调用真实 BLL，断言（双向），清理

```php
try {
    $result   = (new WorkOrderBLL())->workOrderUndel();
    $orderNos = array_column($result, 'work_order_no');

    // 对照组 + 实验组双向验证
    $this->assertContains('T_INT_OVRD', $orderNos, '超期工单应在结果中');
    $this->assertNotContains('T_INT_NOTDUE', $orderNos, '未超期工单不应在结果中');
} finally {
    $di->remove('baseTask');
    self::$db->execute(
        "DELETE FROM work_order WHERE order_no IN ('T_INT_OVRD', 'T_INT_NOTDUE')"
    );
}
```

---

## 完整模板

```php
use PHPUnit\Framework\TestCase;
use FlashExpress\bi\App\BLL\punish\WorkOrderBLL;
use FlashExpress\bi\App\BLL\SysStore;
use FlashExpress\bi\App\Modules\Th\Tasks\punish\WorkOrderTask;

class WorkOrderIntegrationTest extends TestCase
{
    /** @var \Phalcon\Db\Adapter\Pdo */
    private static $db;
    private static $testStoreId;

    public static function setUpBeforeClass(): void
    {
        self::$db = \Phalcon\Di::getDefault()->get('db_rbi');
        self::$db->execute("DELETE FROM work_order WHERE order_no LIKE 'T_INT_%'");

        $stores = (new SysStore())->getStoreInfoByCategory('dc', 'id');
        self::$testStoreId = $stores[0]['id'];
    }

    public static function tearDownAfterClass(): void
    {
        self::$db->execute("DELETE FROM work_order WHERE order_no LIKE 'T_INT_%'");
    }

    private function setupBaseTask(array $overrides = []): WorkOrderTask
    {
        $task = new WorkOrderTask();
        $task->store_category = $overrides['store_category'] ?? 'dc';
        $task->abnormal_time  = $overrides['abnormal_time']  ?? date('Y-m-d');
        $task->punish_money   = $overrides['punish_money']   ?? ['pri' => 100, 'other' => 50];
        $task->task_enums     = $overrides['task_enums']     ?? [];
        return $task;
    }

    public function testWorkOrderUndel_OverdueVsNotDue(): void
    {
        $overdueNo = 'T_INT_OVRD';
        $notDueNo  = 'T_INT_NOTDUE';

        self::$db->execute(
            "INSERT INTO work_order
                (order_no, store_id, status, order_type, handler_type,
                 loseparcel_task_id, latest_deal_at, created_at, updated_at)
             VALUES (?, ?, 1, 5, 1, 0, ?, NOW(), NOW())",
            [$overdueNo, self::$testStoreId, custom_gmdate(time() - 3600)]
        );
        self::$db->execute(
            "INSERT INTO work_order
                (order_no, store_id, status, order_type, handler_type,
                 loseparcel_task_id, latest_deal_at, created_at, updated_at)
             VALUES (?, ?, 1, 5, 1, 0, ?, NOW(), NOW())",
            [$notDueNo, self::$testStoreId, custom_gmdate(time() + 3600)]
        );

        $di   = \Phalcon\Di::getDefault();
        $task = $this->setupBaseTask();
        $di->setShared('baseTask', $task);

        try {
            $result   = (new WorkOrderBLL())->workOrderUndel();
            $orderNos = array_column($result, 'work_order_no');

            $this->assertNotEmpty($result, '前置：结果集非空');
            $this->assertContains($overdueNo, $orderNos, '超期工单应在结果中');
            $this->assertNotContains($notDueNo, $orderNos, '未超期工单不应在结果中');
        } finally {
            $di->remove('baseTask');
            self::$db->execute(
                "DELETE FROM work_order WHERE order_no IN (?, ?)",
                [$overdueNo, $notDueNo]
            );
        }
    }
}
```

---

## 关键规则速查

| 规则 | 正确 | 错误 |
|------|------|------|
| 查询逻辑 | 调用真实 BLL 方法 | 自己写 SQL 模拟 |
| store_category | 取自 taskConfig()，用它查真实 store_ids | 发明一个字符串 |
| 测试数据 store_id | 从真实 store_ids 中取 | 随机填 1 或 999 |
| punish_money 结构 | 与方法预期的数组/标量一致 | 统一填 100（类型不匹配会报错） |
| DI 清理 | `finally` 中 `$di->remove('baseTask')` | 不清理（污染后续测试） |
| 断言方向 | 双向：`assertContains` + `assertNotContains` | 只断言一侧（伪通过风险） |

---

## 自检

完成 [checklist.md](checklist.md) 全部 A/B/C/D/E 5 节。
