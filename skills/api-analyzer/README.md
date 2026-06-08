# api-analyzer

PHP/Phalcon 接口**逆向分析**：给一个路由，自动产出参数语义、SQL 链路、字段翻译的完整文档，并写入飞书知识库 + 更新 FAQ 索引。

## 用途

输入一个路由（如 `/api/storeabnormalapi/store_abnormal_list`），自动定位代码、分析逻辑、生成 markdown 草稿，确认后上传飞书。适用于 fbi / bi-common / ard-* 等项目。

## 触发场景

给出 API 路由并要求"分析接口 / 接口文档化 / 接口逻辑梳理 / 这个接口干了什么"。

## 工作方式

全程自动执行，仅有**两个用户确认点**：

1. **草稿生成后**：展示本地 markdown 路径 + 关键摘要，用户确认内容正确。
2. **发飞书前**：用户回"发飞书"后才调用飞书 API。

## 激活后立即执行（无需等待）

1. 读 `reference/checklist.md`（强制规则）
2. 读 `workspace/config.md`（token / repo 路径），不存在则按 `config-template.md` 创建并询问用户
3. 创建草稿 `workspace/docs/{接口路径kebab}.md`
4. 连续执行 Step 0 → 5，每步读对应 reference

## 流程

| 阶段 | 步骤 | 说明 | 必读文件 |
|------|:---:|------|----------|
| 自动 | 0 | FAQ 反查路由，决定 create / update | `reference/preexist-check.md` |
| 自动 | 1 | 路由 → Controller@action 入口定位 | `reference/locate-entry.md` |
| 自动 | 2 | 入参清单 + SQL 条件映射 | `reference/param-analysis.md` |
| 自动 | 3 | 主 SQL 链路拆解 | `reference/sql-extraction.md` |
| 自动 | 4 | 后处理 + 二次查询 + 外部调用 | `reference/post-processing.md` |
| 自动 | 5 | 字段翻译 key + locale 含义 | `reference/translation-extraction.md` |
| ⏸ 确认点 1 | — | 展示草稿路径 + 摘要 | — |
| 自动 | 6 self-check | 按 checklist 验收草稿完整性 | `reference/checklist.md` |
| ⏸ 确认点 2 | — | 展示上传计划，等"发飞书" | `reference/feishu-output.md` |
| 自动 | 6 上传 | create / update 分支执行 | `reference/feishu-output.md` |

## 目录结构

```
api-analyzer/
├── SKILL.md                          # 主入口：流程 + 确认点
├── reference/
│   ├── checklist.md                  # R1-R7 强制规则 + Step 6 self-check
│   ├── config-template.md            # token / repo 路径模板
│   ├── preexist-check.md             # Step 0 FAQ 反查
│   ├── locate-entry.md               # Step 1 入口定位（4 种策略）
│   ├── param-analysis.md             # Step 2 入参 + SQL 条件映射
│   ├── sql-extraction.md             # Step 3 SQL 提取（4 种形态）
│   ├── post-processing.md            # Step 4 二次 SQL / N+1 / RPC
│   ├── translation-extraction.md     # Step 5 翻译 key 含义
│   └── feishu-output.md              # Step 6 飞书上传（create/update 分支）
└── workspace/
    ├── config.md                     # 实际 token / repo 配置
    └── docs/                         # 接口文档草稿 + FAQ 缓存
```

## 强制约定

- ⛔ 未读 config 就动飞书 API / 未跑 Step 0（FAQ 反查）就分析（会重复建文档）/ 未定位入口就臆造参数表 / SQL 只看一层就当全部 —— 均严禁。
