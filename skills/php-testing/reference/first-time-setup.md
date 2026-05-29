# 项目首次接入测试（一次性配置）

> ⚠️ 本文件只在**新项目首次接入 PHPUnit** 时需要。现有项目已有 `phpunit.xml` 和 `tests/bootstrap.php`，不要重复读。

---

## phpunit.xml 推荐配置

```xml
<phpunit bootstrap="tests/bootstrap.php"
         colors="true"
         verbose="true"
         stopOnFailure="false">
    <testsuites>
        <testsuite name="Unit">
            <directory>tests/Unit</directory>
        </testsuite>
        <testsuite name="Integration">
            <directory>tests/Integration</directory>
        </testsuite>
        <testsuite name="E2E">
            <directory>tests/E2E</directory>
        </testsuite>
    </testsuites>
    <filter>
        <whitelist processUncoveredFilesFromWhitelist="true">
            <directory suffix=".php">app/</directory>
            <exclude>
                <directory>vendor/</directory>
                <directory>tests/</directory>
            </exclude>
        </whitelist>
    </filter>
</phpunit>
```

> PHP 7.2 项目用 PHPUnit 8.5，禁止用 `<coverage>` 元素（那是 9+ 语法）。

---

## tests/bootstrap.php 模板

```php
<?php
/**
 * Phalcon 项目测试引导文件
 */

define('BASE_PATH', '/mnt/www');
define('APP_PATH', BASE_PATH . '/app');
define('RUNTIME', 'dev');

require BASE_PATH . '/vendor/autoload.php';

// CLI 环境变量预设（解决 CLI 模式缺少 Web 变量问题）
$_SERVER['REQUEST_METHOD'] = $_SERVER['REQUEST_METHOD'] ?? 'CLI';
$_SERVER['REQUEST_URI']    = $_SERVER['REQUEST_URI']    ?? '/test';
$_SERVER['HTTP_HOST']      = $_SERVER['HTTP_HOST']      ?? 'localhost';

// 按国家代码加载对应环境配置
$countryCode = getenv('country_code') ?: 'Th';
$envFile     = 'env.' . strtolower($countryCode);

if (file_exists(BASE_PATH . '/' . $envFile)) {
    $dotenv = new Dotenv\Dotenv(BASE_PATH, $envFile);
} else {
    $dotenv = new Dotenv\Dotenv(BASE_PATH);
}
$dotenv->load();

// 初始化 DI
$di = new Phalcon\Di\FactoryDefault();
include APP_PATH . '/config/services.php';
include APP_PATH . '/config/loader.php';
Phalcon\Di::setDefault($di);

return $di;
```

---

## 接入步骤

1. 确认 `composer.json` 含 `phpunit/phpunit: ^8.5`，没有则 `composer require --dev phpunit/phpunit:^8.5`
2. 在项目根创建 `phpunit.xml`（上方模板）
3. 在 `tests/` 创建 `bootstrap.php`（上方模板）
4. 创建 `tests/Unit/`、`tests/Integration/`、`tests/E2E/` 三个目录
5. 在 Docker 容器内验证：
   ```bash
   docker exec {container} ./vendor/bin/phpunit --version
   docker exec {container} ./vendor/bin/phpunit --list-tests
   ```

完成后回到 [phpunit-setup.md](phpunit-setup.md) 继续日常使用。
