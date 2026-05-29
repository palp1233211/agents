# 集成测试（Integration Test）

> 适用范围：BLL/Service 含 DB 查询 / Phalcon DI 注入 / 多 Model 协作。
> 前置必读：[pyramid.md](pyramid.md) §Integration 判定、[phpunit-setup.md](phpunit-setup.md)、[anti-fake-test.md](anti-fake-test.md)、[data-management.md](data-management.md)

---

## 核心特征

| 维度 | 要求 |
|------|------|
| 速度 | < 2s / case |
| 依赖 | 真实 DB（测试库）、Phalcon DI |
| 隔离 | try-finally 保证数据还原；TestCase 间互不污染 |
| 范围 | 单个 BLL / Service 方法，含其下游 Model |
| 覆盖率 | ≥ 80% |

---

## 基础模板

**文件位置**：`tests/Integration/{需求号}/{ClassName}Test.php`

```php
<?php
/**
 * 集成测试 - {ClassName}
 *
 * 需求编号: {需求号}
 * 测试用例：
 * - TC-I-001 [P0] 主路径功能验证（对照实验）
 * - TC-I-002 [P1] 边界条件
 *
 * 编写规则：
 * - 必须 extends TestCase
 * - 断言用具体值（assertSame / assertEquals / assertCount），禁止弱断言
 * - 条件类规则按 anti-fake-test.md §对照实验
 * - 空结果按 anti-fake-test.md §空结果防伪
 */

use PHPUnit\Framework\TestCase;
use FlashExpress\bi\App\Modules\Th\BLL\YourBLL;

class YourBLLTest extends TestCase
{
    /** @var YourBLL */
    private $bll;
    /** @var \Phalcon\Db\Adapter\Pdo */
    private $db;

    /**
     * setUpBeforeClass 只跑一次，比每个测试都注册命名空间更经济
     */
    public static function setUpBeforeClass(): void
    {
        $loader = new \Phalcon\Loader();
        $loader->registerNamespaces([
            'FlashExpress\bi\App\Modules\Th\BLL'    => APP_PATH . '/modules/Th/BLL/',
            'FlashExpress\bi\App\Modules\Th\Models' => APP_PATH . '/modules/Th/models/',
        ])->register();
    }

    protected function setUp(): void
    {
        $di        = \Phalcon\Di::getDefault();
        $this->db  = $di->get('db_bi_center_r');
        $this->bll = new YourBLL();
    }

    /**
     * TC-I-001: 主路径功能验证
     */
    public function testYourMethod_HappyPath(): void
    {
        $testId = 99999;

        // 先 SELECT 真实原值备份，禁止硬编码
        $orig = $this->db->fetchOne(
            "SELECT test_field FROM your_table WHERE id = ?",
            \Phalcon\Db::FETCH_ASSOC,
            [$testId]
        );
        $this->assertNotEmpty($orig, '前置：测试基础数据存在（不存在则主动构造）');

        $this->db->execute(
            "UPDATE your_table SET test_field = ? WHERE id = ?",
            ['TEST_VALUE', $testId]
        );

        try {
            $result = $this->bll->yourMethod(['id' => $testId]);

            // ✅ 用具体值断言
            $this->assertIsArray($result, '返回值类型为数组');
            $this->assertArrayHasKey('expected_field', $result);
            $this->assertSame('EXPECTED_VALUE', $result['expected_field']);
        } finally {
            // 还原真实原值
            $this->db->execute(
                "UPDATE your_table SET test_field = ? WHERE id = ?",
                [$orig['test_field'], $testId]
            );
        }
    }
}
```

> **无需** `require_once bootstrap.php` — `phpunit.xml` 自动加载。
> **无需** `exit(...)` — PHPUnit 自动按 fail/error 数量给退出码。
> **无需** 自己写 `assert()` / `passCount` — 用 PHPUnit 内置断言。

---

## DB 选择规范

| 场景 | 用哪个连接 |
|------|-----------|
| 只读查询 | `db_*_r`（读库） |
| 写入（INSERT/UPDATE/DELETE） | `db_*_w`（写库） |
| 测试数据准备/清理 | `db_*_w` |
| 结果验证 | `db_*_r` |

> ⚠️ 测试中**不要**在 `setUp()` 里 `\Phalcon\Di::setDefault(...)` 替换全局 DI，会污染后续测试。

---

## 对照实验在 Integration 测试中的应用

完整规范见 [anti-fake-test.md](anti-fake-test.md) §对照实验。Integration 测试中最典型的应用：

```php
public function testExclusionRule_OnlyAffectsTargetRecord(): void
{
    $targetId = $this->pickTargetId();
    $origField = $this->db->fetchColumn("SELECT field FROM t WHERE id = ?", [$targetId]);
    $this->assertNotFalse($origField, '前置：目标记录存在');

    try {
        // 基线
        $this->resetResult();
        $baseline = $this->getCount();

        // 对照组：不触发条件
        $this->db->execute("UPDATE t SET field = ? WHERE id = ?", ['NORMAL', $targetId]);
        $this->resetResult();
        $this->bll->run();
        $this->assertSame($baseline + 1, $this->getCount(), '对照组：目标被计次');

        // 实验组：触发条件
        $this->db->execute("UPDATE t SET field = ? WHERE id = ?", ['EXCLUDED', $targetId]);
        $this->resetResult();
        $this->bll->run();
        $this->assertSame($baseline, $this->getCount(), '实验组：规则生效');
    } finally {
        $this->db->execute("UPDATE t SET field = ? WHERE id = ?", [$origField, $targetId]);
    }
}
```

---

## 项目特定专项

| 场景 | 专项 reference |
|------|---------------|
| 处罚 BLL（依赖 `getBaseTask()` DI 注入） | [punish-bll-test.md](punish-bll-test.md) |
| ETL 任务（DELETE+INSERT 整批写入，需按维度备份还原） | [data-management.md](data-management.md) §按维度整批备份还原 |

---

## 自检（提交前）

完成 [checklist.md](checklist.md) 全部 A/B/C/D/E 5 节。
