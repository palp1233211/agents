---
name: php-developer
description: PHP 项目开发与维护：包括代码开发、阅读、分析、优化、重构、问题排查。触发场景：提到 PHP、Phalcon、bi-common、fbi、ard-* 等项目，或涉及内存溢出、性能优化等 PHP 相关问题。
---

# PHP Developer Skill

PHP 项目开发规范和最佳实践。  

## 激活条件

当用户要求开发 PHP 代码、修改 PHP 项目、或提到 PHP 相关开发任务时激活此技能。

---

## 代码规范

### 1. SQL 查询规范

- 所有 SQL 必须使用参数绑定，禁止拼接变量。
- 所有 SQL 查询必须用 `try-catch`，并在异常中附带 SQL 语句。
- 运行时数组生成的动态 `IN` / `NOT IN` 必须先去重、校验并使用 `array_chunk` 分批查询；除非项目已有更严格约定，默认每批最多 500 个值。不能因为当前数据量较小或已有数量告警而跳过分批。
- 分批结果禁止在循环内 `array_merge`；循环内收集各批结果，循环结束后使用 `array_merge([], ...$data_chunks)` 只合并一次。第一个参数必须显式传空数组，保证只有一个结果子集时也使用统一、安全的合并形式。

详见 [SQL 查询规范](references/sql.md)

### 2. 命名空间规范

创建新类时，**直接复制同目录下其他类的命名空间**，保持一致性：

- 检查同目录下现有的类文件
- 使用完全相同的命名空间声明
- 不要自行推断或修改命名空间大小写

### 3. 编码标准

- 尽量遵循 PSR-12/PSR-2（缩进 4 空格、命名风格、花括号位置等）。
- 命名规范：
  - 类：PascalCase
  - 方法/函数：camelCase
  - 常量：UPPER_SNAKE_CASE
- **循环内禁止 `array_merge`**：每次调用都会复制整个目标数组，循环次数多时是 O(n²) 开销。改为循环内把子结果 `[] =` 收集进一个"数组的数组"，循环结束后必须用 `array_merge([], ...$chunks)` 一次性展开合并；禁止省略第一个空数组参数。批量查询分批（`array_chunk` + IN）场景尤其容易踩这个坑，务必检查。详见 [SQL 查询规范](references/sql.md) 的批量合并示例。
- **动态 IN 自检**：提交实现前搜索本次新增/修改 SQL 中的 `IN (`、`NOT IN (`；只要值来自运行时数组，就必须确认已分批、每批独立绑定、空数组提前返回、结果在循环外通过 `array_merge([], ...$data_chunks)` 一次合并。

### 4. 分层约束

- Task / Controller 不直接写 SQL，SQL 下沉到 BLL / Model。
- 禁止使用 `exit()` / `die()` 结束流程，用返回值或异常。
- 项目 CLAUDE.md 有更具体的约束时以项目为准。

## 经验库（learned/）

用户纠正过的代码写法沉淀在本 skill 的 `learned/` 下，是对本规范的补充和修正，冲突时以 learned 为准。

- **读**：开始写代码前，读 `learned/` 下所有存在的文件
- **写**：用户纠正代码写法时，按 `~/.claude/knowledge/README.md`「知识协议」写入对应分类：`SQL.md`、`分层与结构.md`、`命名与风格.md`、`框架与环境.md`、`其他.md`
- 业务规则、指标口径不写这里，写共享知识库 `~/.claude/knowledge/business/`
- 被 demand_development 调用时由它统一记录（先记 STATE「纠正记录」，复盘时升级），这里不重复写

## RESTful API 规范
**这非常重要**：所有API接口开发必须仔细阅读此规范
详见 [RESTful API 规范](references/RESTful_api.md)

---

## 项目结构参考

详见 [项目结构参考](references/project_structure.md)

---

## 注意事项

- 所有不确定的地方，优先查看现有同类文件的实现，再保持一致。
- **时区处理**：使用 `custom_gmdate(time())` 获取时间。
- **模块继承**：不要以为文件名相同就是有继承关系，优先看 `extends`、`implements`，必要时查看父类代码。
- **软删除**：删除操作通常是更新删除字段 `is_del` 状态，而非物理删除。
