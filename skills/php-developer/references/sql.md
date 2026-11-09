## SQL 查询规范

### 1. 参数绑定语法

在 Phalcon/PHP 中使用参数绑定时，**不要使用双冒号**：

错误写法：

```php
$where .= ' AND menu_id = :menu_id:';
$bind['menu_id'] = $value;
```

正确写法：

```php
$where .= ' AND menu_id = :menu_id';
$bind['menu_id'] = $value;
```

### 2.执行方法使用
- 查询
```php
// 多条记录 fetchAll
$this->getDI()->get('db_bi_center_r')->fetchAll($sql, \Phalcon\Db::FETCH_ASSOC, $bind);

// 单条记录
$this->getDI()->get('db_bi_center_r')->fetchOne($sql, \Phalcon\Db::FETCH_ASSOC, $bind);

// 获取单列值：如获取总条数
$this->getDI()->get('db_bi_center_r')->fetchColumn($sql, \Phalcon\Db::FETCH_ASSOC, $bind);

```
- 修改
```php
$this->getDI()->get('db_bi_center')->updateAsDict(
    'table',
    ['status' => $status],
    [
        'conditions' => 'id = ?',
        'bind'       => [$id],
    ]
);
```
-  删除
```php
$this->getDI()->get('db_bi_center')->delete('table', $where, $bind);
```
### 3.所有 SQL 查询必须使用 `try-catch` 
在catch中通过RuntimeException上抛错误 **必须将 SQL 语句拼接到错误内容中**：
上抛内容应包含：
- 异常消息 (`$e->getMessage()`)
- SQL 语句 (`$sql`)
- 绑定参数（可选，便于调试）

```php
try {
    $sql = "SELECT * FROM table WHERE id = :id";
    $result = $this->getDI()->get('db_bi_center_r')->fetchAll(
        $sql,
        \Phalcon\Db::FETCH_ASSOC,
        ['id' => $id]
    );
} catch (\Throwable $e) {
    throw new \RuntimeException($e->getMessage() . ' sql:' . ($sql ?? ''));
}
```

### 4. LIMIT / OFFSET 禁止绑定参数

MySQL/PDO 在非模拟预处理模式下**不支持**给 `LIMIT`（含 `LIMIT ... OFFSET ...`）绑定命名/问号参数，会报 `SQLSTATE[42000]: Syntax error`。而 `BaseBLL::_querySql`/`_executeSql` 内部 catch 住异常后**静默返回空结果**（`[]` / `0`），不会报错抛出，非常容易误判成"查询正常但没数据"，排查成本很高。

错误写法（会在运行时静默查不到数据，且不报错）：
```php
$sql = "SELECT * FROM table WHERE status = :status LIMIT :limit";
$this->_querySql($sql, 'db_bi_center_r', ['status' => 0, 'limit' => 20]);
```

正确写法：`LIMIT`/`OFFSET` 的值直接强制转 `(int)` 后拼接进 SQL 字符串（转型后无注入风险），其余条件正常走 bind：
```php
$sql = "SELECT * FROM table WHERE status = :status LIMIT " . (int)$limit;
$this->_querySql($sql, 'db_bi_center_r', ['status' => 0]);
```

### 5. SQL 语句中的表名/字段名禁止用 PHP 常量拼接

不要写 `'UPDATE ' . self::TABLE . ' SET ...'` 这种把表名用 PHP 常量拼进 SQL 字符串的写法——IDE（PhpStorm 等）的 SQL 方言解析/自动补全依赖字符串字面量识别表名和字段，用常量替换后 IDE 无法解析，排查和补全体验会变差。表名/字段名一律用字面量直接写在 SQL 字符串里：

错误写法：
```php
const TABLE = 'video_compress_task';
$sql = 'UPDATE ' . self::TABLE . ' SET status = :status WHERE id = :id';
```

正确写法：
```php
$sql = 'UPDATE video_compress_task SET status = :status WHERE id = :id';
```

### 6.安全相关规范
- 所有外部输入必须经过过滤/校验。
- 返回给前端的字符串需要考虑 XSS（特别是富文本/HTML 场景）。
- 禁止在日志中记录敏感信息（密码、token 等）。

### 7. 动态 `IN` / `NOT IN` 必须分批，且禁止在循环内 `array_merge`

只要 `IN` / `NOT IN` 的值来自运行时数组，就必须先去重和校验，再使用 `array_chunk` 分批查询。除非项目已有更严格的批次规范，默认每批最多 500 个值。

这是硬性规则，不能因为以下原因省略分批：

- 当前环境估算只有几百或几千条；
- 上游已经过滤了部分数据；
- 超过一定数量时已有日志或告警；
- 当前数据库暂时能够执行一次性大 `IN`。

每个分片必须独立生成占位符并参数绑定。空数组应在查询前直接返回，避免生成 `IN ()`。数量告警只用于观测，不能代替分批保护。

循环外合并结果时必须写成 `array_merge([], ...$data_chunks)`，第一个参数必须显式传空数组；即使当前只有一个结果子集，也不省略该参数，确保合并形式统一。

`array_merge` 每次调用都会把左边整个数组复制一遍，放进循环里随着 chunk 数增多是 O(n²) 开销。正确写法是循环内只收集，循环结束后一次性合并：

错误写法（循环内合并，规模大时明显变慢）：
```php
$ids = [];
foreach (array_chunk($pnos, 300) as $pno_chunk) {
    $rows = $this->getDI()->get('db_bi')->fetchAll($sql, \Phalcon\Db::FETCH_ASSOC, $binds);
    $ids = array_merge($ids, array_column($rows, 'id'));  // 错误：循环内 array_merge
}
```

正确写法（循环内收集，循环外一次性合并）：
```php
$row_chunks = [];
foreach (array_chunk($pnos, 500) as $pno_chunk) {
    $rows = $this->getDI()->get('db_bi')->fetchAll($sql, \Phalcon\Db::FETCH_ASSOC, $binds);
    $row_chunks[] = $rows;
}
$rows = empty($row_chunks) ? [] : array_merge([], ...$row_chunks);
```

如果每次循环产出的是关联数组且要按 key 合并（如 `[pno => cnt]` 这种映射，不是列表拼接），用 `+=`（数组并集运算符）而不是 `array_merge`，同样不要在语义上等价于"list拼接"的场景下混用：
```php
$count_map = [];
foreach (array_chunk($pnos, 300) as $pno_chunk) {
    $rows = ...;
    $count_map += array_column($rows, 'cnt', 'pno');  // 按key合并，不是array_merge
}
```
