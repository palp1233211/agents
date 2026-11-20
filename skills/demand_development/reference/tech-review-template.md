# 技术评审文档（Step 4 · A，写到飞书）

技术评审文档写在飞书，给产品、测试、其他开发看。目标：**不了解代码的人 5 分钟看懂"改了什么、为什么、影响谁"**。所以先图后表，代码最少。

开始前读 lark-drive、lark-doc skill（含 `lark-doc-xml.md`、`lark-doc-update.md`），所有命令用 `--as user`。

| 固定资源 | token |
|---------|-------|
| 技术评审根目录 | `fldcnmKqdaMVFmK9DfeAKNbYBwe` |
| 模板文档「BI技术方案评审-XX需求」 | `YArsdFbLpoEb0uxt7zfcZ9U5ncc` |
| 参考样例（25258） | `W68Rdop1eoTgRXxAetQcRDAbnff` |

---

## A1 定位目录：根目录 → `YYYY` → `YYYYMM`

按当前日期取年、月（如 `2026` → `202611`），逐层列目录：

```bash
lark-cli drive files list --as user --params '{"folder_token":"<父目录token>","page_size":200}' --format json
```

在返回的 `data.files` 里找 `type=folder` 且 `name` 完全等于 `YYYY` / `YYYYMM` 的项。不存在就新建，并在汇报里说明：

```bash
lark-cli drive +create-folder --as user --folder-token <父目录token> --name 202611
```

## A2 复制模板

文档名：`BI技术方案评审-{需求文档标题}`，需求文档标题不以需求编号开头时补上编号，例如 `BI技术方案评审-25258【PH】加盟商EPOD拍照不合格处罚优化`。

```bash
lark-cli drive files copy --as user \
  --params '{"file_token":"YArsdFbLpoEb0uxt7zfcZ9U5ncc"}' \
  --data '{"folder_token":"<月目录token>","name":"<文档名>","type":"docx"}'
```

同名文档已存在时不重复复制，直接在已有文档上更新。新文档链接写入 STATE「技术评审」字段。

## A3 填固定信息

先 `docs +fetch --detail with-ids` 拿到副本的 block ID，只用 `str_replace` / `block_replace` / `block_insert_after` 局部修改，**禁止 `overwrite`**（会破坏模板末尾的插件块和提示框）。

| 位置 | 模板占位 | 填什么 | 怎么取 |
|------|---------|-------|-------|
| 开发人 | `@小一` | `<cite type="user" user-id="{openId}"></cite>` | `lark-cli auth status --json --verify` 的 `identities.user.openId` |
| 评审人 | `@小二 @小三` | 用户指定了就换成 @人（`contact +search-user` 反查 open_id），否则保留 | — |
| 迭代周 | `xxxx年x月第x周` | 如 `2026年11月第1周` | 上线日期（需求分支名 `feature/{Ymd}/...` 中的日期）所在月的第 ⌈日÷7⌉ 周 |
| 1.产品需求 | `XX需求` 段落 | `<cite type="doc" doc-id="{需求文档docx token}"></cite>` | STATE「需求文档」；wiki 链接先 `drive +inspect` 拿底层 token |
| 2.3 开发周期 | 提示框里的 `xxxx年x月x日~xxxx年x月x日` | 如 `2026年11月4日~2026年11月5日` | STATE 进度表：Step 1 通过日 ~ Step 3 通过日 |

2.1、2.2 的 📌 提示框保留，正文用 `block_insert_after` 插在各自提示框之后。

---

## A4 写技术方案正文

信息来源以实际 `git diff` 为准，方案文档只提供背景；方案与实现有偏离时以实现为准并注明。

### 2.1 实施流程：让人看懂"改了什么"

按顺序写：

1. **一句话目标**：加粗引导句，如「**本次目标：** 加盟商 EPOD 拍照不合格时，按自营同标准处罚，金额改为 20/40 比索。」
2. **改动总览表**（必有）：

   | # | 改动点 | 类型 | 涉及项目 | 一句话说明 |
   |---|-------|------|---------|-----------|

   「类型」单元格按语义上色：新增 `light-green`、修改 `light-yellow`、删除 `light-red`。
3. **业务流程图**（必有）：用 Mermaid 画板画出数据从哪来 → 怎么判断 → 产出什么，本次新增节点标绿、修改节点标黄，图下一行写图例。

   ```xml
   <whiteboard type="mermaid">
   flowchart LR
     A[包裹妥投] --> B{EPOD 审核结果}
     B -- 不合格 --> C[生成处罚]
     B -- 合格 --> D[结束]
     C --> E{同月已有丢失处罚?}
     E -- 是 --> F[不再处罚]
     E -- 否 --> G[按来源取金额]
     style E fill:#d9f5d6
     style G fill:#fff3c4
   </whiteboard>
   <p><span text-color="green">绿色</span>为本次新增，<span text-color="yellow">黄色</span>为本次修改</p>
   ```

4. **规则对比表**（有规则或口径变化时必有）：

   | 场景 | 改动前 | 改动后 | 举例 |
   |------|-------|-------|------|

   「改动后」列用 `light-green` 背景。
5. **跨项目调用时序图**（涉及多个项目或外部接口时）：Mermaid `sequenceDiagram`，参与方写项目名（ard-api / fbi / bi-common 等）。

### 2.2 详细设计：给评审的开发看细节

先表后码，每块都先写一句"这部分做什么"：

| 小节 | 形式 | 何时写 |
|------|------|-------|
| 接口改动 | 表：接口（Method + Path）/ 类型 / 说明 / 入参出参变化（`+新增 -删除 ~变化`） | 有接口改动 |
| Task 改动 | 表：Task / 类型 / 调度周期 / 说明 | 有 Task 改动 |
| 数据变更 | 表：库.表 / 字段或配置项 / 变更 / 说明；下面跟上线 SQL 代码块 | 有表、字段、配置变更 |
| 核心逻辑 | 判定表（条件 → 结果）优先；判定表说不清再用 ≤ 15 行伪代码，标注 `【新增】` / `【修改：原逻辑是…】` | 逻辑有变动 |
| 影响面与风险 | 表：影响项 / 范围（国家、模块）/ 风险 / 应对与回滚，风险单元格 `light-red` | 必有 |

**SQL 规则**：收录本次新增或修改的全部 SQL（DDL、上线 DML、业务代码里的查询按等价 SQL 收录），每条带两行头注释：`-- [用途] …`、`-- [执行点] 哪个接口 / Task / 上线脚本`，WHERE / JOIN 关键条件写行内注释说明业务含义。

### 易懂性规则（交付前逐条自检）

- [ ] 至少 1 张流程图；规则变化有对比表
- [ ] 每节先结论后细节，没有超过 5 行的纯文字段落
- [ ] 业务术语首次出现加括号解释，如 EPOD（电子签收凭证）、DNR（客户声称未收到）
- [ ] 不贴原始 PHP 源码；确需展示时单段 ≤ 20 行，前面一句话说明作用
- [ ] 全文代码块（不含上线 SQL）总计 ≤ 60 行
- [ ] 颜色只表达语义：新增绿、修改黄、风险或删除红，不为装饰上色
- [ ] 流程图、对比表里的边界词与实际取数条件一致：`>=` 写「不早于」、`>` 写「晚于」、`<=` 写「不晚于」、`<` 写「早于」，时间边界带上时分秒（如「不早于 2026-11-04 00:00」）；逐条对照 SQL 或配置的运算符核对，不凭印象写

---

## A5 校验

1. `docs +fetch` 全文读一遍，确认占位符（`@小一`、`xxxx`、`XX需求`）都已替换
2. 每个画板用 `docs +media-download --type whiteboard` 下载缩略图查看，确认渲染正常；Mermaid 渲染不理想的图，按 lark-doc 的画板指南改用 SVG
3. 汇报里给出文档链接，并标出用户需要手动补的项（如评审人）
