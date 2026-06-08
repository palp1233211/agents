# bi-iteration-docs

创建 **BI 周迭代上线文档套件**（飞书），并通过云效创建上线分支。

## 用途

一键生成一次 BI 迭代所需的飞书文档（汇总 + 各国家任务），并按规范创建对应上线分支。

## 触发场景

- 说"创建迭代文档 / 上线文档 / 周迭代 / 下周文档"；
- 提到 BI 迭代、上线 SQL、上线任务；
- 要求创建多国家任务文档模板。

## 固定配置

| 配置项 | 值 |
|--------|-----|
| 迭代日期 | 下一个周四 |
| 目标文件夹 | `UrcNfhwkalLeaKd1GRqcfKcSnvh` |
| 国家列表 | 泰国、菲律宾 |

## 模板文档

| 模板 | Token | 用途 |
|------|-------|------|
| 汇总文档 | `Nzoxd1LrPoCwQaxFOAdcXMm4nMh` | 迭代上线汇总 |
| 任务文档 | `Ou8tdObXMolH8VxQ0yzcd5K6nQh` | 各国家 SQL 及任务 |

## 命名规范

- 汇总：`BI YYYYMMDD 迭代上线文档`
- 任务：`BI YYYYMMDD 迭代上线SQL及任务 -- XX国家`
- 分支：`feature/{日期}/common`（如 `feature/20260418/common`）

## 操作步骤

1. 计算日期（下一个周四，`YYYYMMDD`）
2. 飞书 cli 读取模板内容
3. 创建各国家任务文档（泰国、菲律宾），替换 `YYYYxxxx` → 实际日期
4. 创建汇总文档并关联任务文档
5. 创建上线分支

> ⚠️ `+fetch` 获取模板时会丢失 callout 的 `background-color` 等样式，创建后需手动补充。

## 目录结构

```
bi-iteration-docs/
└── SKILL.md     # 配置 + 模板 token + 命名规范 + 操作步骤
```
