# 单元测试（Unit Test）

> 适用范围：纯函数、工具类、不依赖 DB/DI 的业务逻辑。
> 前置必读：[pyramid.md](pyramid.md) §Unit 判定、[anti-fake-test.md](anti-fake-test.md)

---

## 核心特征

| 维度 | 要求 |
|------|------|
| 速度 | < 100ms / case |
| 依赖 | 零外部依赖（DB / DI / 网络 / 文件） |
| 隔离 | 用 Mock/Stub 替换协作对象 |
| 范围 | 单个类 / 单个函数 |
| 覆盖率 | ≥ 95%（含分支） |

---

## 何时用 Mock vs Stub vs Fake

| 类型 | 用途 | PHPUnit 写法 |
|------|------|------------|
| **Dummy** | 占位参数，不会被调用 | `$this->createStub(SomeInterface::class)` |
| **Stub** | 返回预设值 | `$stub->method('foo')->willReturn('bar')` |
| **Mock** | 验证调用次数/参数 | `$mock->expects($this->once())->method('foo')` |
| **Fake** | 简化但可用的实现（如内存数组替代 DB） | 手写小类 |

**何时用哪个**：
- 只关心返回值 → Stub
- 关心"是否调用 / 调用了几次 / 传了什么" → Mock
- 协作对象很复杂、纯 Stub 写不完 → Fake

> ⚠️ 不要过度 Mock。如果一个测试 Mock 了 5 个协作对象，说明被测代码耦合太高，应先重构。

---

## 测试文件模板

**文件位置**：`tests/Unit/{需求号}/{ClassName}Test.php`

```php
<?php
/**
 * 单元测试 - {ClassName}
 *
 * 需求编号: {需求号}
 * 测试用例：
 * - TC-U-001 [P0] 主路径功能验证
 * - TC-U-002 [P1] 边界条件
 * - TC-U-003 [P2] 异常输入
 */

use PHPUnit\Framework\TestCase;
use FlashExpress\bi\App\Helpers\YourHelper;

class YourHelperTest extends TestCase
{
    /** @var YourHelper */
    private $helper;

    protected function setUp(): void
    {
        $this->helper = new YourHelper();
    }

    /**
     * TC-U-001: 主路径 - 正常重量计算
     */
    public function testCalculateWeight_NormalInput_ReturnsCorrectValue(): void
    {
        $result = $this->helper->calculateWeight(2.5);

        // ✅ 具体值断言，禁止 !empty / count > 0
        $this->assertSame(3.0, $result, '2.5kg 向上取整为 3.0');
    }

    /**
     * TC-U-002: 边界 - 零重量按 1 处理
     */
    public function testCalculateWeight_ZeroInput_ReturnsOne(): void
    {
        $this->assertSame(1.0, $this->helper->calculateWeight(0));
    }

    /**
     * TC-U-002b: 边界 - 临界值（业务规则 >= 5kg 算大件）
     */
    public function testIsLargeParcel_AtThreshold_ReturnsTrue(): void
    {
        $this->assertTrue($this->helper->isLargeParcel(5.0), '临界值 5.0 算大件');
        $this->assertFalse($this->helper->isLargeParcel(4.99), '4.99 不算大件');
    }

    /**
     * TC-U-003: 异常 - 负数抛异常
     */
    public function testCalculateWeight_NegativeInput_ThrowsException(): void
    {
        $this->expectException(\InvalidArgumentException::class);
        $this->expectExceptionMessage('weight must be non-negative');

        $this->helper->calculateWeight(-1);
    }
}
```

---

## 用 Mock 隔离协作对象

```php
use PHPUnit\Framework\TestCase;
use FlashExpress\bi\App\Services\PriceCalculator;
use FlashExpress\bi\App\Contracts\ExchangeRateProvider;

class PriceCalculatorTest extends TestCase
{
    /**
     * TC-U-101: 价格 = 基础价 × 汇率（用 Stub 替换汇率服务）
     */
    public function testCalculate_UsesRateFromProvider(): void
    {
        // Stub：固定返回 7.2
        $rateProvider = $this->createStub(ExchangeRateProvider::class);
        $rateProvider->method('getRate')->willReturn(7.2);

        $calc = new PriceCalculator($rateProvider);
        $this->assertSame(720.0, $calc->calculate(100, 'CNY'));
    }

    /**
     * TC-U-102: 验证汇率服务被调用且参数正确（用 Mock）
     */
    public function testCalculate_CallsProviderWithCorrectCurrency(): void
    {
        $rateProvider = $this->createMock(ExchangeRateProvider::class);
        $rateProvider->expects($this->once())
                     ->method('getRate')
                     ->with('USD')
                     ->willReturn(0.14);

        $calc = new PriceCalculator($rateProvider);
        $calc->calculate(100, 'USD');
    }
}
```

---

## DataProvider 减少重复

```php
/**
 * TC-U-201: 多组重量分档输入
 *
 * @dataProvider weightGradeProvider
 */
public function testGetWeightGrade(float $weight, string $expectedGrade): void
{
    $this->assertSame($expectedGrade, $this->helper->getWeightGrade($weight));
}

public function weightGradeProvider(): array
{
    return [
        '0.5kg => small'   => [0.5, 'small'],
        '1.0kg => small'   => [1.0, 'small'],   // 边界
        '1.01kg => medium' => [1.01, 'medium'], // 边界
        '5.0kg => medium'  => [5.0, 'medium'],  // 边界
        '5.01kg => large'  => [5.01, 'large'],  // 边界
        '100kg => oversized' => [100, 'oversized'],
    ];
}
```

---

## 单元测试常见反模式

| 反模式 | 错在哪 | 怎么改 |
|--------|--------|--------|
| 单元测试里连 DB | 慢、不稳定、变成 Integration | 提取纯逻辑到独立函数，DB 部分移到 Integration |
| 测私有方法 | 私有方法是实现细节，测试反向耦合 | 通过公开方法测；如真的复杂到必须直测，说明该提取成新类 |
| 一个测试断言 10 个值 | 失败时定位困难 | 拆成多个测试方法，每个聚焦一个行为 |
| 用 `@dataProvider` 跑几百组 | 失败时不知道哪组、覆盖率假高 | 控制在 20 组以内，每组有明确语义命名 |
| Mock 自己（`createMock(YourBll::class)`）测自己的方法 | 测试在测 Mock，不在测代码 | 真实 new，Mock 它的协作对象 |

---

## 自检（提交前）

完成 [checklist.md](checklist.md) 的 A、E 两节（编写规范 + 反向破坏性自检）。

数据管理（B 节）、对照实验（C 节）、空结果防伪（D 节）在 Unit 测试中通常不涉及 —— 但如果你的"Unit 测试"里出现了 DB 操作，请回到 [pyramid.md](pyramid.md) 确认它是不是该归到 Integration。
