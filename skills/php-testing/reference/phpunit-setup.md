# PHPUnit + Phalcon 脚手架

> 测试环境与执行规范。所有测试类型共用。

---

## 选型说明

**项目标准：PHPUnit 8.5（已安装并配置）**

| 项 | 实际值 |
|---|---|
| PHP | 7.2.34 |
| Phalcon | 3.3.2 |
| PHPUnit | 8.5.52（`vendor/bin/phpunit`） |
| 配置文件 | `phpunit.xml`（已配 testsuites = `Unit` + `Feature`，bootstrap = `tests/bootstrap.php`） |
| 启动方式 | `docker exec {container} ./vendor/bin/phpunit` |

### 强制规范

1. **新测试一律 `extends PHPUnit\Framework\TestCase`** — 使用标准断言 `assertSame / assertEquals / assertCount / assertContains` 等，禁止手写 `$passCount / $failCount` 计数器
2. **测试目录与命名遵循 `phpunit.xml`** — Unit 测试放 `tests/Unit/{需求号}/`，类名以 `Test.php` 结尾
3. **bootstrap 不重复** — `tests/bootstrap.php` 已由 `phpunit.xml` 自动加载（无需在测试文件 `require_once`），自定义命名空间在测试类内部用 `\Phalcon\Loader` 注册即可
4. **遗留手写风格用例**（自己维护 `passCount/failCount` 的）— 后续触动时迁移到 PHPUnit，不再新增此风格

### 关于 PHPUnit 8.5 而非 9+

PHP 7.2 锁定了 PHPUnit 上限，**不要升级**。这意味着：
- 用 `assertEquals` 而非 `assertEqualsCanonicalizing`（9+ 才有）
- 用 `expectException` 替代 `@expectedException` 注解
- `phpunit.xml` 的 `<coverage>` 是 PHPUnit 9+ 语法，8.5 会报 warning（功能不影响）；遗留写法应迁回 `<filter><whitelist>`

---

## Docker 环境（⚠️ 强制）

**所有测试必须在 Docker 容器中执行，本机环境不可用。**

### 执行前必须检查

```bash
# 1. 确认容器运行状态
docker ps

# 2. 进入容器
docker exec -it {container_name} bash

# 3. 确认国家配置正确
docker exec {container} cat /mnt/www/.env | grep country_code
```

> 容器清单详见 demand_development skill 的 `reference/docker-containers.md`。

---

## 目录结构

```
project/
├── tests/
│   ├── bootstrap.php                # 测试引导文件
│   ├── Unit/                        # 单元测试（无 DB / 无 DI）
│   │   └── {需求号}/
│   │       └── ExampleHelperTest.php
│   ├── Integration/                 # 集成测试（含 DB / DI）
│   │   └── {需求号}/
│   │       └── ExampleBLLTest.php
│   └── E2E/                         # 端到端测试（HTTP / 跨服务）
│       └── {需求号}/
│           └── ExampleApiTest.php
```

> **命名规范**：测试文件按需求号分目录存放，类名以 `Test.php` 结尾。`phpunit.xml` 中需声明对应 testsuite。

> 现有项目已配好 `phpunit.xml` 和 `tests/bootstrap.php`，无需重复配置。新项目首次接入参见 [first-time-setup.md](first-time-setup.md)。

---

## 国家配置切换

Phalcon 项目按国家区分配置文件：

| 文件 | 说明 |
|------|------|
| `env.th` | 泰国环境配置 |
| `env.ph` | 菲律宾环境配置 |
| `env.my` | 马来西亚环境配置 |
| `.env` | 当前生效配置 |

> ⚠️ 国家配置不仅是 `country_code`，连同数据库地址、外部服务域名等都按文件整体切换。**必须 `cp` 整个文件**，禁止只改单个变量。

### 测试前必须确认

```bash
# 1. 检查当前国家配置
docker exec {container} cat /mnt/www/.env | grep country_code

# 2. 切换到目标国家配置（如泰国）
docker exec {container} cp /mnt/www/env.th /mnt/www/.env

# 3. 验证数据库配置
docker exec {container} cat /mnt/www/.env | grep database
```

---

## 执行命令

```bash
# 跑指定需求所有用例（推荐，最常用）
docker exec {container} ./vendor/bin/phpunit tests/Unit/{需求号}

# 跑指定文件
docker exec {container} ./vendor/bin/phpunit tests/Unit/{需求号}/YourBLLTest.php

# 跑指定方法
docker exec {container} ./vendor/bin/phpunit --filter testYourMethod tests/Unit/{需求号}

# 跑指定 testsuite
docker exec {container} ./vendor/bin/phpunit --testsuite Unit
docker exec {container} ./vendor/bin/phpunit --testsuite Integration
docker exec {container} ./vendor/bin/phpunit --testsuite E2E

# 输出更详细信息（testdox 风格）
docker exec {container} ./vendor/bin/phpunit --testdox tests/Unit/{需求号}

# 覆盖率报告（需 xdebug 或 pcov）
docker exec {container} ./vendor/bin/phpunit --coverage-html coverage/ tests/Unit/{需求号}
```

> **退出码**：PHPUnit 自动汇总，0 = 全部通过，>0 = 有失败/错误。脚本里直接 `if ! ./vendor/bin/phpunit ...; then ...` 即可，无需手动聚合。
>
> **首次运行新测试目录**：确认 `phpunit.xml` 的 `<testsuite>` 路径已覆盖。
>
> **挂载**：Docker 容器已挂载整个项目目录，测试文件修改后直接生效，无需同步。
