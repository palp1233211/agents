# 测试常见问题排查

> 写测试或跑测试时的高频错误及解决方案。

---

## 1. 复制代码而非调用实际方法

**症状**：测试通过但实际代码有 bug 没被发现。

**错误做法**：
```php
// ❌ 复制代码片段进行"模拟验证"
$effective_weight = ($weight == 0) ? 1 : $weight;
$this->assertSame(1, $effective_weight);
```

**正确做法**：
```php
// ✅ 调用实际方法验证行为
$bll = new YourBLL();
$result = $bll->yourMethod(['weight' => 0]);
$this->assertSame(1, $result['effective_weight']);
```

---

## 2. CLI 模式缺少 Web 环境变量

**报错**：
```
Undefined index: REQUEST_METHOD
Undefined index: REQUEST_URI
```

**原因**：CLI 跑 PHPUnit 时，Phalcon 某些组件依赖 `$_SERVER` 里的 Web 变量。

**解决**：在 `tests/bootstrap.php` 中预设：
```php
$_SERVER['REQUEST_METHOD'] = $_SERVER['REQUEST_METHOD'] ?? 'CLI';
$_SERVER['REQUEST_URI']    = $_SERVER['REQUEST_URI']    ?? '/test';
$_SERVER['HTTP_HOST']      = $_SERVER['HTTP_HOST']      ?? 'localhost';
```

完整 bootstrap.php 模板见 [first-time-setup.md](first-time-setup.md)。

---

## 3. 数据库连接指向错误环境

**报错**：
```
Table 'wrong_db.your_table' doesn't exist
SQLSTATE[HY000] [2002] Connection refused
```

**原因**：`.env` 切到了别的国家配置，数据库地址不对。

**解决**：
1. 确认当前国家配置：`docker exec {container} cat /mnt/www/.env | grep country_code`
2. 切换到正确的国家配置：`docker exec {container} cp env.th /mnt/www/.env`
3. 在 bootstrap.php 中按国家代码加载配置

> ⚠️ 国家配置必须 `cp` 整个文件，不能只改 `country_code`，详见 [phpunit-setup.md](phpunit-setup.md)。

---

## 4. PHPUnit 找不到被测类（命名空间未注册）

**报错**：
```
Error: Class 'FlashExpress\bi\App\Modules\Th\BLL\YourBLL' not found
```

**原因**：`tests/bootstrap.php` 只注册了 Phalcon 的全局自动加载，没有按国家/模块注册子命名空间。

**解决**：在测试类的 `setUpBeforeClass()` 中显式注册，不要去改全局 bootstrap：

```php
public static function setUpBeforeClass(): void
{
    $loader = new \Phalcon\Loader();
    $loader->registerNamespaces([
        'FlashExpress\bi\App\Modules\Th\BLL'    => APP_PATH . '/modules/Th/BLL/',
        'FlashExpress\bi\App\Modules\Th\Models' => APP_PATH . '/modules/Th/models/',
    ])->register();
}
```

---

## 5. phpunit.xml `<coverage>` 配置导致 warning

**报错**（不影响测试结果）：
```
Warning - The configuration file did not pass validation!
Element 'coverage': This element is not expected.
```

**原因**：`<coverage>` 是 PHPUnit 9+ 语法，本项目使用 8.5。

**解决**：把 `phpunit.xml` 里的 `<coverage>` 改回 8.5 风格的 `<filter><whitelist>`（参考 [first-time-setup.md](first-time-setup.md) §phpunit.xml 推荐配置）。

---

## 6. 测试间状态污染

**现象**：单跑某个测试通过，整套跑就有用例失败。

**原因 & 解决**：见 [data-management.md](data-management.md) §状态污染排查。

---

## 7. 时间窗口测试数据匹配不到

**现象**：测试插入数据成功，但 BLL 返回空数组。

**原因**：BLL 的 `WHERE created_at BETWEEN ? AND ?` 窗口边界不匹配你 INSERT 的时间。

**解决**：同时控制两端时间：
- INSERT 的 `created_at` 字段值
- BLL 用到的窗口起止（通过 Task 属性 / 方法参数注入）

详见 [punish-bll-test.md](punish-bll-test.md) Step 2 备注。

---

## 8. baseTask 未注入或属性发明

**报错**：
```
Notice: Undefined property: WorkOrderTask::$store_category
```

或返回空结果但不报错。

**原因**：
- 没有 `$di->setShared('baseTask', $task)`
- Task 属性发明值（如 `store_category = 'fake_cat'`），导致 `getStoreInfoByCategory()` 返回空

**解决**：见 [punish-bll-test.md](punish-bll-test.md)四步法。

---

## 9. Mock 没有调用预期方法

**报错**：
```
Expected method call 'foo' on Mock_X_xxx, but never called.
```

**原因**：被测代码改了，不再调用该协作方法；或者 Mock 设置的 `with()` 参数不匹配。

**解决**：
- 检查被测代码是否真的需要调那个方法
- 把 `with($specific)` 改成 `with($this->anything())` 调试一下，看是否调用次数本身就对
- 如果只关心返回值，改 Mock 为 Stub（`createStub` + `willReturn`）

---

## 10. assertContains 在关联数组上失败

**报错**：
```
Failed asserting that Array(...) contains 'T_INT_OVRD'.
```

**原因**：`assertContains('T_INT_OVRD', $result)` 是在 `$result` 的**值**中找；如果 `$result` 是关联数组，要先取列：

```php
// ✅ 先取出 order_no 列
$orderNos = array_column($result, 'order_no');
$this->assertContains('T_INT_OVRD', $orderNos);
```
