# 测试金字塔（业界标准）

> 决定"这段代码该写哪一层测试"的判定依据。所有测试编写前必读。

---

## 金字塔结构

```
        /\
       /  \      E2E (5-10%)           慢、贵、脆弱
      /----\     真实 HTTP / 完整链路
     /      \
    /--------\   Integration (20-30%)  中速、有依赖
   /          \  含 DB / DI / 多模块
  /------------\
 /              \ Unit (60-75%)         快、便宜、稳定
/________________\纯函数 / 无外部依赖
```

**比例参考**（Google Testing Blog / Martin Fowler 主流共识）：
- Unit ≈ 70%
- Integration ≈ 20%
- E2E ≈ 10%

> ⚠️ 这个比例是**输出建议**，不是硬指标。重要的是"为什么这段代码归这一层"——边界搞错，会变成"花 Integration 的钱跑 Unit 的事"或"用 Unit 验证只能 E2E 发现的 bug"。

---

## 三层边界判定

### Unit 测试（单元）

**判定**：被测代码满足 **全部** 条件：
- 无 DB 访问（无 `db->execute` / `Model::find` 等）
- 无 DI 容器依赖（无 `getDI()->get(...)`）
- 无外部服务调用（无 HTTP 请求 / RPC / 消息队列）
- 无文件系统读写

**典型场景**：
- 工具类 / Helper 函数
- 数据转换 / 校验函数
- 纯算法（如计费、汇率换算）
- 数据结构操作

**框架**：PHPUnit 8.5 + 直接 new 被测类，或用 Mock 隔离依赖。

**详细规范**：[unit-test.md](unit-test.md)

---

### Integration 测试（集成）

**判定**：被测代码涉及 **任一** 条件：
- 真实 DB 查询（Phalcon Model / Builder / 原生 SQL）
- Phalcon DI 容器注入（如 `baseTask`、`db_*`）
- 多个 Model/BLL 协作
- ETL 任务（DELETE + INSERT 幂等写入）

**典型场景**：
- BLL/Service 方法（处罚 BLL、报表 BLL）
- ETL 任务
- 含复杂 JOIN/子查询的数据查询
- 跨 Module 调用

**框架**：PHPUnit 8.5 + Phalcon DI bootstrap + 真实测试数据库。

**详细规范**：[integration-test.md](integration-test.md)

---

### E2E 测试（端到端）

**判定**：被测代码涉及 **任一** 条件：
- HTTP Controller（完整请求 → 响应链路）
- 跨服务调用（A 服务调 B 服务的 HTTP API）
- 用户视角的完整业务流程（如"下单 → 支付 → 履约"）

**典型场景**：
- API 接口契约验证
- 核心业务流程端到端
- 关键回归用例

**框架**：PHPUnit Feature suite + HTTP 客户端（`Guzzle` 或 Phalcon `Phalcon\Http\Client`），或 Codeception。

**详细规范**：[e2e-test.md](e2e-test.md)

---

## 边界冲突的常见错误

| 错误 | 表现 | 正确做法 |
|------|------|---------|
| **Unit 测试塞了 DB** | 单元测试跑得慢、CI 偶发失败 | 提取纯逻辑到独立函数测 Unit，DB 查询走 Integration |
| **Integration 测试塞了 HTTP Mock** | 测试一改接口就崩 | 升级到 E2E，跑真实 HTTP；或降级为 Unit，把 HTTP 客户端做成接口注入 |
| **E2E 测试覆盖业务规则** | 一个规则改动要改一堆 E2E | 业务规则下沉到 BLL，写 Integration；E2E 只验"接口活着" |
| **所有测试都写成 Integration** | 跑得慢、CI 阻塞、调试痛苦 | 按金字塔重分层，纯逻辑必须能独立 Unit 测 |

---

## 覆盖率目标（重申）

| 层级 | 覆盖率阈值 | 速度要求 |
|------|----------|---------|
| Unit | ≥ 95% 核心逻辑 | < 100ms / case |
| Integration | ≥ 80% BLL/Service | < 2s / case |
| E2E | ≥ 关键业务流程 100% 覆盖 | < 10s / case |

> 覆盖率只是必要条件，**通过反伪自检才是充分条件**。详见 [anti-fake-test.md](anti-fake-test.md)。

---

## 选层决策树

```
被测代码涉及 HTTP / 跨服务?
  ├─ 是 → E2E
  └─ 否 → 涉及 DB / DI / 多模块?
            ├─ 是 → Integration
            └─ 否 → Unit
```

如果一段代码同时混合多种依赖（如 BLL 既查 DB 又调 HTTP），优先**重构成可测形态**（依赖注入），而不是写一个"什么都测的混合测试"。
