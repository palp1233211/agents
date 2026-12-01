# 上线文档（Step 4 · E，写到飞书）

给上线的人看：**上线时要执行什么、在哪个项目、哪个库**。只写有动作的项，没有就整段不写（「无新增 / 无变更」的 env、任务、表结构不写；25392 用户纠正）。

## 位置与命名
- 与技术评审文档同一目录（`根目录 / YYYY / YYYYMM`，定位方法见 `tech-review-template.md` A1）
- 文档名：`{需求号}【国家】{需求名} 上线文档`，同名已存在则更新
- 参考样例：`KV0DdhuR8o6Hf0xWCbAcJX61nIb`（env）、`GYAYdyK2XoG3IDxIbADcVQKxnGc`（SQL）
- 创建：`lark-cli docs +create --as user --parent-token <月目录token> --content '<title>…</title>…'`

## 格式
`<title>` 后，每项一行说明（`项目-类型（执行库 / 执行点）`）+ 一个代码块（SQL 用 `lang="SQL"`，命令用 `Bash`，配置用 `Markdown`）。顺序：SQL → env → 任务 → 上线后命令 → 下线接口。

| 项 | 写什么 | 何时写 |
|----|-------|-------|
| 项目-sql | 上线 SQL（DDL / DML / 翻译），说明执行库（如 PH bi 库、nl 库）；DML 尽量可重复执行（replace / not exists） | 有 SQL |
| 项目-env | 新增或修改的环境变量，带注释说明必配 / 选配、默认值 | 有 env |
| 项目-任务 | 新增或变更的 Task：项目、命令、调度周期 | 有 Task |
| 项目-上线后执行 | 如 `php app/cli.php translation gen`（翻译 SQL 入库后要跑） | 有翻译 SQL 或其他后置命令 |
| 项目-下线接口 | 删除的路由，提醒确认前端 / 其他系统无调用 | 删了接口 |

SQL 与技术评审里的 SQL 必须一致，改一处同步另一处。
