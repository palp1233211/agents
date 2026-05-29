# Step 3 测试验证（入口文件）

> 测试方法论已抽取到独立 skill `php-testing`。本文件是 Step 3 的**入口指引**，仅说明如何调用 php-testing skill 完成测试。

---

## Step 3 流程

### 1. 必读 php-testing skill

进入 Step 3 时，**必须先按以下顺序 Read php-testing skill 的核心文件**：

| 顺序 | 文件 | 用途 |
|------|------|------|
| 1 | [../../php-testing/SKILL.md](../../php-testing/SKILL.md) | skill 入口与路由表 |
| 2 | [../../php-testing/reference/pyramid.md](../../php-testing/reference/pyramid.md) | 判定测试该归 Unit / Integration / E2E |
| 3 | [../../php-testing/reference/anti-fake-test.md](../../php-testing/reference/anti-fake-test.md) | 反伪三件套（核心） |

### 2. 按需读对应类型的 reference

根据 Step 0 / Step 1 / Step 2 的改动内容，判定本次需求要写哪几层测试：

| 改动类型 | 测试层级 | 必读 reference |
|---------|---------|---------------|
| 工具类 / 纯函数 | Unit | [php-testing/reference/unit-test.md](../../php-testing/reference/unit-test.md) |
| BLL / Service（含 DB） | Integration | [php-testing/reference/phpunit-setup.md](../../php-testing/reference/phpunit-setup.md) + [integration-test.md](../../php-testing/reference/integration-test.md) + [data-management.md](../../php-testing/reference/data-management.md) |
| ETL 任务 | Integration | 上述（备份还原模式见 [data-management.md](../../php-testing/reference/data-management.md) §按维度整批备份还原） |
| 处罚 BLL（依赖 baseTask DI） | Integration | [integration-test.md](../../php-testing/reference/integration-test.md) + [punish-bll-test.md](../../php-testing/reference/punish-bll-test.md) |
| API / Controller 改动 | E2E + Integration | [phpunit-setup.md](../../php-testing/reference/phpunit-setup.md) + [e2e-test.md](../../php-testing/reference/e2e-test.md) |

> 通常一个需求需要**多层组合**（如修了 BLL 也改了 Controller，要 Integration + E2E）。

### 3. 写测试

按 php-testing 各 reference 模板写测试。**禁止跳过反伪三件套**。

### 4. 执行测试（Docker 容器内）

```bash
# 检查容器
docker ps

# 跑测试（按需求号）
docker exec {container} ./vendor/bin/phpunit tests/Unit/{需求号}
docker exec {container} ./vendor/bin/phpunit tests/Integration/{需求号}
docker exec {container} ./vendor/bin/phpunit tests/E2E/{需求号}
```

容器清单详见 [docker-containers.md](docker-containers.md)。

### 5. 强制自检

完成 [php-testing/reference/checklist.md](../../php-testing/reference/checklist.md) **全部 5 类自检**，特别是 **E 节反向破坏性自检**（注释规则代码 → 实验组必须 FAIL）。

### 6. 落盘测试报告

```bash
# 路径（固定）
workspace/docs/{需求号}-测试报告.md
```

按 [php-testing/reference/checklist.md](../../php-testing/reference/checklist.md) §验收输出模板填写。

---

## Step 3 验收标准

| 检查点 | 通过条件 |
|--------|---------|
| 测试覆盖率 | ≥ 80%（核心 BLL ≥ 90%） |
| 关键用例 | 全部通过（0 失败、0 错误） |
| 反伪自检 | A/B/C/D/E 5 类全部勾选完成 |
| 反向破坏性自检 E | 已实际执行"注释规则代码"和"WHERE 1=0"两步验证 |
| 测试报告落盘 | `workspace/docs/{需求号}-测试报告.md` 已通过 Write 工具创建 |

---

## 每步验收确认语

> "以上测试是否通过？请回复「通过」进入 Step 4（Yapi 文档同步），或指出需要调整的地方。"
