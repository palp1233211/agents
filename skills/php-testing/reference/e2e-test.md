# 端到端测试（E2E Test）

> **唯一目的**：调用 API 接口，断言响应是否正确。修改类接口还要查 DB 验证数据是否落库正确。
> 前置必读：[pyramid.md](pyramid.md) §E2E 判定、[anti-fake-test.md](anti-fake-test.md)

---

## 项目 API 约定

基于 fbi/bi-common 类项目（Phalcon + `/api/:controller/:action` 路由）。

| 项 | 约定 |
|---|------|
| URL | `/api/{controller_lowercase}/{action}` 例：`/api/abnormalcustomercomplaint/customer_complaints_authentic_callback_detail` |
| 鉴权 | 请求参数 `fbid={员工ID}`（不是 Header / Bearer） |
| 入参 | `$this->request->get('xxx')` 既读 query 也读 body |
| 响应 | `{"code": 1, "msg": "ok", "data": [...] }` |
| 成功 | `code == 1` |
| 失败 | `code <= 0`（-1 业务错 / -400 参数错 / -403 未登录） |

---

## 两种接口写两种 E2E

### 类型 A：查询接口（只读）

调接口 → 断言 `code=1` + 数据结构关键字段。

### 类型 B：修改接口（增删改）

调接口 → 断言 `code=1` + **SELECT DB 验证数据真实落库**。
> 只看 `code=1` 是伪通过：接口可能返回成功但实际没写库。

---

## 模板

**文件位置**：`tests/E2E/{需求号}/{Feature}ApiTest.php`

```php
<?php

use PHPUnit\Framework\TestCase;
use Phalcon\Http\Client\Request;

class CustomerComplaintApiE2ETest extends TestCase
{
    /** @var Request */
    private $http;
    /** @var \Phalcon\Db\Adapter\Pdo */
    private $db;

    /** 测试员工 fbid（测试库固定测试账号） */
    private const TEST_FBID = 10001;

    protected function setUp(): void
    {
        $this->http = Request::getProvider();
        $this->http->setBaseUri(getenv('TEST_API_BASE') ?: 'http://localhost');

        $this->db = \Phalcon\Di::getDefault()->get('db_bi_center_w');
    }

    // -------------------------------------------------------------
    // 类型 A：查询接口
    // -------------------------------------------------------------

    /**
     * TC-E-001: 详情接口返回 code=1，data 含关键字段
     */
    public function testCallbackDetail_ReturnsExpectedStructure(): void
    {
        $id = $this->pickExistingComplaintId();   // 取一条已存在的投诉记录 ID

        $resp = $this->http->get(
            '/api/abnormalcustomercomplaint/customer_complaints_authentic_callback_detail',
            ['id' => $id, 'fbid' => self::TEST_FBID]
        );

        $this->assertSame(200, $resp->header->statusCode);

        $body = json_decode($resp->body, true);
        $this->assertSame(1, $body['code'], 'msg=' . ($body['msg'] ?? ''));
        $this->assertSame('ok', $body['msg']);

        // data 是数组（详情接口返回 dataList）
        $this->assertIsArray($body['data']);
        $this->assertNotEmpty($body['data'], '详情数据非空');

        // 关键字段断言（按 BLL 实际返回结构调整）
        $first = $body['data'][0];
        $this->assertSame($id, (int) $first['id']);
        $this->assertArrayHasKey('mobile', $first);
        $this->assertArrayHasKey('callback_state', $first);
        $this->assertArrayHasKey('submit_period', $first);
    }

    /**
     * TC-E-002: 不存在的 id 返回 code=1 但 data 为空（按 controller 实际行为）
     */
    public function testCallbackDetail_NonExistentId_ReturnsEmptyData(): void
    {
        $resp = $this->http->get(
            '/api/abnormalcustomercomplaint/customer_complaints_authentic_callback_detail',
            ['id' => 999999999, 'fbid' => self::TEST_FBID]
        );

        $body = json_decode($resp->body, true);
        // 该 controller 即使无数据也返回 code=1，data 为含一个空详情的数组
        $this->assertSame(1, $body['code']);
    }

    // -------------------------------------------------------------
    // 类型 B：修改接口（必须查 DB 验证）
    // -------------------------------------------------------------

    /**
     * TC-E-101: 确认回访接口写入后 DB 状态变更
     */
    public function testCallback_UpdatesDbCorrectly(): void
    {
        $id = $this->pickExistingComplaintId();

        // 1. 备份原值（禁止硬编码假设）
        $orig = $this->db->fetchOne(
            "SELECT callback_state, qaqc_callback_at FROM customer_complaints WHERE id = ?",
            \Phalcon\Db::FETCH_ASSOC,
            [$id]
        );
        $this->assertNotEmpty($orig, '前置：测试记录存在');

        // 2. 调接口
        try {
            $resp = $this->http->post(
                '/api/abnormalcustomercomplaint/customer_complaints_authentic_callback',
                http_build_query([
                    'fbid' => self::TEST_FBID,
                    'data' => [
                        'id'                   => $id,
                        'callback_state'       => 2,          // 已回访
                        'qaqc_callback_result' => 'satisfied',
                    ],
                ])
            );

            // 3. 断言接口返回
            $body = json_decode($resp->body, true);
            $this->assertSame(1, $body['code'], 'msg=' . ($body['msg'] ?? ''));

            // 4. 查 DB 验证数据真的落库（关键！只看 code=1 是伪通过）
            $after = $this->db->fetchOne(
                "SELECT callback_state, qaqc_callback_at FROM customer_complaints WHERE id = ?",
                \Phalcon\Db::FETCH_ASSOC,
                [$id]
            );
            $this->assertSame('2', (string) $after['callback_state'], 'DB callback_state 已更新为 2');
            $this->assertNotSame(
                $orig['qaqc_callback_at'],
                $after['qaqc_callback_at'],
                'DB qaqc_callback_at 时间戳已刷新'
            );
        } finally {
            // 5. 还原真实原值
            $this->db->execute(
                "UPDATE customer_complaints SET callback_state = ?, qaqc_callback_at = ? WHERE id = ?",
                [$orig['callback_state'], $orig['qaqc_callback_at'], $id]
            );
        }
    }

    /**
     * TC-E-102: 缺失 fbid 返回 -403 未登录
     */
    public function testCallback_MissingFbid_Returns403(): void
    {
        $resp = $this->http->post(
            '/api/abnormalcustomercomplaint/customer_complaints_authentic_callback',
            http_build_query(['data' => ['id' => 1]])
        );

        $body = json_decode($resp->body, true);
        $this->assertSame(-403, $body['code']);
        $this->assertStringContainsString('need login', $body['msg']);
    }

    // -------------------------------------------------------------
    // 辅助
    // -------------------------------------------------------------

    private function pickExistingComplaintId(): int
    {
        $row = $this->db->fetchOne(
            "SELECT id FROM customer_complaints ORDER BY id DESC LIMIT 1",
            \Phalcon\Db::FETCH_ASSOC
        );
        $this->assertNotEmpty($row, '前置：customer_complaints 表非空');
        return (int) $row['id'];
    }
}
```

---

## 断言规范

| 必断（所有接口） | 怎么断 |
|---|---|
| HTTP 状态码 | `assertSame(200, $resp->header->statusCode)` |
| 业务 code | `assertSame(1, $body['code'])`（带上 msg 作失败提示） |
| 关键字段存在 | `assertArrayHasKey('field', $body['data'])` |
| 关键字段值 | `assertSame($expected, $body['data']['field'])` |

| 修改类接口额外必断 | 怎么断 |
|---|---|
| DB 数据落库 | 接口后 SELECT 对应记录，断言字段确实变更 |
| 还原现场 | finally 中按备份原值还原 |

---

## 禁止的弱断言

```php
// ❌ 仅 200 / 仅 code=1 不够
$this->assertSame(200, $resp->header->statusCode);

// ❌ 修改接口只看返回，不查 DB
$this->assertSame(1, $body['code']);

// ❌ 弱断言
$this->assertNotEmpty($body['data']);
$this->assertTrue(isset($body['data']['field']));
```

---

## 自检

完成 [checklist.md](checklist.md) 的 A 节（编写规范）+ B 节（数据管理：修改类接口的 try-finally 还原）。
