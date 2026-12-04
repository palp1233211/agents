# Step 3 测试验证（入口文件）

> 测试方法论已抽取到独立 skill `php-testing`。本文件是 Step 3 的**入口指引**：说明如何调用 php-testing，以及本流程在它之上追加的三件事：需求覆盖矩阵、独立用例清单、失败处理规则。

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

### 3. 需求覆盖矩阵与独立用例清单

代码覆盖率说明不了「需求有没有被验证」：测试和实现出自同一个 agent，可能带着同一个误解，测试全绿功能却不对。所以先从需求出发，而不是从代码出发。

**3.1 读评分依据**：读 `workspace/docs/{需求号}-需求拆解.md` 的「功能点规则明细」。没有这个文件，说明 Step 0 没落盘，先补写并让用户确认。

**3.2 独立用例清单**（标准模式；轻量模式跳过本节，只做 3.3）：用 Agent tool 起一个全新上下文的 `general-purpose` agent，让它只凭需求写验收用例：
- 只给它：需求文档正文（飞书文档用 lark-doc 读出）、需求拆解文件、被测入口（类名与方法签名 / CLI 命令 / 接口路径）。**不给**实现代码、方案文档、已写的测试
- 要求输出用例清单表：功能点 / 前置数据 / 操作 / 期望结果 / 期望依据（需求原文位置或示例）。每个功能点至少一个正常用例和一个边界或反例，条件类规则要有「条件满足 / 不满足」的对照
- 期望结果必须有需求依据；需求没写明的标「需求未写明」，不要猜，这些转入「待你决定」
- 只出清单，不写测试代码，不运行任何东西

**3.3 覆盖矩阵**：把「功能点规则明细」每一行和独立用例清单对应到测试用例，写进测试报告：

| 功能点 / 规则 | 需求依据 | 对应用例 | 来源（主测 / 独立清单） | 结果 | 反向验证（E） |
|---------------|----------|----------|--------------------------|------|----------------|

- 每个功能点至少有一个用例；独立清单里的每一条要么落成测试用例，要么写明不落的具体原因（如测试环境无法构造）
- 独立清单里的用例失败：先对照需求依据，判定是实现错了，还是清单理解错了；清单理解错了要写出依据，不能直接改期望值让它变绿
- 「需求未写明」的用例，以及需求本身有歧义、实现与依据对不上的，列入「待你决定」，既不算缺陷也不算通过

这一步抓的是「输出和需求对不上」的误解（如需求示例写的是单号，实现却返回了文案）；「配置放哪」这类设计取舍抓不到，要靠方案阶段问清。

### 4. 写测试

按 php-testing 各 reference 模板写测试。**禁止跳过反伪三件套**。覆盖矩阵里的用例都要落成测试。

### 5. 执行测试（Docker 容器内）

```bash
# 检查容器
docker ps

# 跑测试（按需求号）
docker exec {container} ./vendor/bin/phpunit tests/Unit/{需求号}
docker exec {container} ./vendor/bin/phpunit tests/Integration/{需求号}
docker exec {container} ./vendor/bin/phpunit tests/E2E/{需求号}
```

容器清单详见 [docker-containers.md](docker-containers.md)。

### 6. 失败处理

测试失败先判定原因，三选一，写进报告：

| 判定 | 依据 | 处理 |
|------|------|------|
| 真失败（实现错） | 对照需求依据，期望成立，实现不符 | 改实现，重跑 |
| 测试写错 | 期望值与需求依据不符，或断言有误 | 改测试，报告里写明改了什么、依据是什么 |
| 环境互扰 | 单独跑能过，并行或和别的用例一起跑才失败；多个进程共用同一测试库或同一组测试数据前缀 | 先确认没有别的测试进程在跑，串行重跑；报告里写明是环境互扰以及如何避免 |

**禁止靠下面这些手段变绿**：反复重跑直到通过、加 sleep、跳过（skip）、放宽断言、删用例。重跑只用于诊断，每个失败最多重跑 1 次，且重跑前先写出怀疑的原因。

判定不出根因的，保留失败，写进报告「未解决的失败」，附现象和已排除的原因，交给用户决定；不删用例，不标跳过。

### 7. 强制自检

完成 [php-testing/reference/checklist.md](../../php-testing/reference/checklist.md) **全部 5 类自检**，特别是 **E 节反向破坏性自检**（注释规则代码 → 实验组必须 FAIL）。

### 8. 落盘测试报告

```bash
# 路径（固定）
workspace/docs/{需求号}-测试报告.md
```

按 [php-testing/reference/checklist.md](../../php-testing/reference/checklist.md) §验收输出模板填写，并追加三节：「需求覆盖矩阵」「未解决的失败」「待你决定」。

---

## Step 3 验收标准

| 检查点 | 通过条件 |
|--------|---------|
| 测试覆盖率 | ≥ 80%（核心 BLL ≥ 90%） |
| 需求覆盖矩阵 | 拆解表每个功能点都有用例且通过；标准模式下独立清单每条已落成用例或写明原因 |
| 关键用例 | 全部通过（0 失败、0 错误），或剩余失败已列入「未解决的失败」并由用户确认 |
| 失败处理 | 没有靠重跑、sleep、跳过、放宽断言变绿；「待你决定」已有结论 |
| 反伪自检 | A/B/C/D/E 5 类全部勾选完成 |
| 反向破坏性自检 E | 已实际执行"注释规则代码"和"WHERE 1=0"两步验证 |
| 测试报告落盘 | `workspace/docs/{需求号}-测试报告.md` 已通过 Write 工具创建 |

---

## 每步验收确认语

> "以上测试是否通过？请回复「通过」进入 Step 4（收尾文档），或指出需要调整的地方。"
