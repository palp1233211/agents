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