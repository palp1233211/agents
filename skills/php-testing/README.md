# php-testing

PHP / Phalcon 项目的测试编写规范：**业界标准测试金字塔**（Unit / Integration / E2E）+ **反伪测试方法论**，全程 Docker 容器内执行。

## 用途

为 PHP/Phalcon 项目提供可执行的测试规范，强制反伪自检，避免"绿色测试 ≠ 真正覆盖"的陷阱。`demand_development` Step 3 也调用本 skill。

## 触发场景

要求"写单元测试 / 集成测试 / E2E 测试 / 补测试 / 覆盖率分析 / 测试 PHPUnit / Phalcon 测试"。

## 核心资产

**[anti-fake-test.md](reference/anti-fake-test.md)** —— 对照实验 / 主动构造 / 空结果防伪 **三件套**，是本 skill 最重要的方法论，所有测试类型都必须先读。

## 激活后第一步

1. 判定测试类型（匹配下方路由表）
2. **必读核心**：无论哪种测试，先 Read `anti-fake-test.md` + `pyramid.md`
3. 按类型读对应 reference
4. 写测试 + 跑测试 + 执行 `checklist.md` 全部 5 类自检
5. 测试报告写入 `workspace/docs/{需求号或模块名}-测试报告.md`

## 测试类型路由表

| 类型 | 适用场景 | 必读 reference |
|------|---------|---------------|
| **Unit** | 纯函数 / 工具类 / 不依赖 DB·DI 的逻辑 | pyramid → unit-test → anti-fake-test |
| **Integration** | BLL/Service 含 DB / Phalcon DI / 多 Model / ETL | pyramid → phpunit-setup → integration-test → anti-fake-test → data-management |
| **E2E** | HTTP Controller / 完整请求链路 / 跨服务 | pyramid → phpunit-setup → e2e-test → anti-fake-test |
| **PunishBLL 专项** | 处罚 BLL（`getBaseTask()` DI 注入） | integration-test + punish-bll-test |

## 覆盖率目标

| 指标 | 阈值 |
|------|------|
| 总体 | ≥ 80% |
| 核心模块（BLL/Service） | ≥ 90% |
| 工具类 / 纯函数 | ≥ 95% |

## 目录结构

```
php-testing/
├── SKILL.md                          # 主入口：路由表 + 覆盖率目标
└── reference/
    ├── anti-fake-test.md             # ⭐ 反伪三件套（所有测试必读）
    ├── pyramid.md                    # 金字塔边界判定 + 选层决策树
    ├── phpunit-setup.md              # PHPUnit + Phalcon 脚手架 / Docker
    ├── first-time-setup.md           # 新项目首次接入（phpunit.xml / bootstrap）
    ├── unit-test.md                  # 单元测试 Mock/Stub/Fake 规范
    ├── integration-test.md           # 集成测试 DB/DI 模板
    ├── punish-bll-test.md            # 处罚 BLL 专项（DI 注入四步法）
    ├── e2e-test.md                   # E2E HTTP / 跨服务 / Guzzle 模板
    ├── data-management.md            # 测试数据 try-finally / 备份还原
    ├── checklist.md                  # 5 类自检 A/B/C/D/E + 破坏性验证
    └── troubleshooting.md            # 10 类高频报错及解法
```

## 强制约定

- ⚠️ 所有测试必须在 Docker 容器中执行（先 `docker ps`）。
- ⛔ 未读 `anti-fake-test.md` 就动手写测试 —— 严禁。所有伪通过的根源都在这里。
