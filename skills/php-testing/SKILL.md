---
name: php-testing
description: PHP/Phalcon 项目测试编写规范：业界标准测试金字塔（Unit / Integration / E2E）+ 反伪测试方法论 + Docker 容器内执行。当用户要求"写单元测试 / 集成测试 / E2E 测试 / 补测试 / 覆盖率分析 / 测试 PHPUnit / Phalcon 测试"时使用；demand_development Step 3 也调用本 skill。
version: 1.0.0
---

## 本 skill 的作用

为 PHP/Phalcon 项目提供**业界标准测试金字塔**的可执行规范，强制反伪通过自检，避免"绿色测试 ≠ 真正覆盖"的陷阱。

**核心资产**：[anti-fake-test.md](reference/anti-fake-test.md) —— 对照实验 / 主动构造 / 空结果防伪 三件套，是本 skill 最重要的方法论，所有测试类型都必须遵守。

---

## 激活后第一步（必须按顺序执行）

1. **判定测试类型**：根据用户请求或被测代码性质，匹配下方"测试类型路由表"
2. **必读核心**：无论哪种测试，都必须先 Read [reference/anti-fake-test.md](reference/anti-fake-test.md)（反伪三件套）和 [reference/pyramid.md](reference/pyramid.md)（金字塔边界判定）
3. **按类型读 reference**：根据测试类型读对应的 reference 文件
4. **写测试 + 跑测试 + 自检**：完成后强制执行 [reference/checklist.md](reference/checklist.md) 全部 5 类自检
5. **落盘文档**：测试报告写入 `workspace/docs/{需求号或模块名}-测试报告.md`

---

## 测试类型路由表

| 测试类型 | 适用场景 | 必读 reference |
|---------|---------|---------------|
| **Unit** 单元测试 | 纯函数 / 工具类 / 不依赖 DB/DI 的业务逻辑 | [pyramid.md](reference/pyramid.md) → [unit-test.md](reference/unit-test.md) → [anti-fake-test.md](reference/anti-fake-test.md) |
| **Integration** 集成测试 | BLL/Service 含 DB 查询 / Phalcon DI 注入 / 多 Model 协作（含 ETL 任务） | [pyramid.md](reference/pyramid.md) → [phpunit-setup.md](reference/phpunit-setup.md) → [integration-test.md](reference/integration-test.md) → [anti-fake-test.md](reference/anti-fake-test.md) → [data-management.md](reference/data-management.md) |
| **E2E** 端到端 | HTTP Controller / 完整请求链路 / 跨服务调用 | [pyramid.md](reference/pyramid.md) → [phpunit-setup.md](reference/phpunit-setup.md) → [e2e-test.md](reference/e2e-test.md) → [anti-fake-test.md](reference/anti-fake-test.md) |
| **PunishBLL 专项** | 处罚 BLL（依赖 `getBaseTask()` DI 注入） | [integration-test.md](reference/integration-test.md) + [punish-bll-test.md](reference/punish-bll-test.md) |

> ETL 任务（`run()` 内 DELETE+INSERT 整批写入）归 Integration 测试，备份还原模式见 [data-management.md](reference/data-management.md) §按维度整批备份还原。

> ⛔ **严禁**：未读 [anti-fake-test.md](reference/anti-fake-test.md) 就动手写测试。所有伪通过的根源都在这里。

---

## 执行环境（强制）

**所有测试必须在 Docker 容器中执行，本机环境不可用。** 详见 [reference/phpunit-setup.md](reference/phpunit-setup.md) §Docker。

```bash
# 执行前必须检查
docker ps

# 执行测试
docker exec {container} ./vendor/bin/phpunit tests/Unit/{需求号}
```

---

## 覆盖率目标

| 指标 | 阈值 |
|------|------|
| 总体覆盖率 | ≥ 80% |
| 核心模块（BLL/Service） | ≥ 90% |
| 工具类/纯函数 | ≥ 95% |

---

## 与其他 skill 的协作

- **demand_development**：Step 3 调用本 skill，传入需求号与被测模块路径
- **api-analyzer**：API 改动后，本 skill 的 E2E 测试可作为接口契约验证
- **punish-knowledge-base**：处罚任务 BLL 测试遵循本 skill 的 [punish-bll-test.md](reference/punish-bll-test.md)

---

## 产物位置

| 类型 | 路径 |
|------|------|
| 测试报告 | `workspace/docs/{需求号或模块名}-测试报告.md` |
| 测试代码 | 被测项目的 `tests/Unit/` / `tests/Integration/` / `tests/E2E/` 目录 |
