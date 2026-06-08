# php-developer

PHP / Phalcon 项目的**开发规范与最佳实践** Skill：SQL 参数绑定、命名空间、PSR、RESTful API。

## 用途

PHP 项目的代码开发、阅读、分析、优化、重构、问题排查。覆盖 bi-common / fbi / ard-* 等项目。

## 触发场景

提到 PHP、Phalcon、bi-common、fbi、ard-* 等项目，或涉及内存溢出、性能优化等 PHP 相关问题。

## 核心规范

### SQL 查询
- 所有 SQL **必须参数绑定**，禁止拼接变量。
- 所有 SQL 必须 `try-catch`，异常中附带 SQL 语句。
- 详见 `references/sql.md`。

### 命名空间
创建新类时**直接复制同目录其他类的命名空间**，不自行推断或修改大小写。

### 编码标准
- 遵循 PSR-12 / PSR-2（4 空格缩进、花括号位置等）。
- 类 PascalCase / 方法 camelCase / 常量 UPPER_SNAKE_CASE。

### RESTful API
所有接口开发**必须**仔细阅读 `references/RESTful_api.md`。

## 注意事项

- **时区处理**：使用 `custom_gmdate(time())` 获取时间。
- **模块继承**：不要以为文件名相同就有继承关系，优先看 `extends` / `implements`。
- **软删除**：删除通常是更新 `is_del` 状态，而非物理删除。
- 不确定的地方，优先查看现有同类文件实现再保持一致。

## 目录结构

```
php-developer/
├── SKILL.md                          # 主入口：规范概览 + 注意事项
└── references/
    ├── sql.md                        # SQL 参数绑定 / 异常处理规范
    ├── RESTful_api.md                # RESTful API 规范（必读）
    ├── project_structure.md          # 项目结构参考
    └── down_excel.md                 # Excel 导出规范
```

> 注：本 skill reference 目录名为 `references/`（复数），与其他 skill 的 `reference/` 略有差异。
