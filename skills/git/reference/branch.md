# 分支创建与命名规范

## 命名格式

```
feature/YYYYMMDD/{type_or_owner}
```

### YYYYMMDD（日期段）

- 用户**未指定星期几** → 默认取**本周或下周最近的星期四**（即 weekday=4）
- 用户指定星期几（如"周三""周五"）→ 取**未来最近一个**该星期几
- 已经过了当天的截止时间，往后推一周

> 不允许使用过去日期。生成后必须显式告知用户「该日期对应 YYYY 年 MM 月 DD 日 星期X」并等待确认。

### {type_or_owner}（用途段）

| 取值              | 用途        | 示例                            |
|-------------------|-------------|---------------------------------|
| `trunk`           | 测试分支     | `feature/20260430/trunk`        |
| `common`          | 线上分支     | `feature/20260430/common`       |
| `{owner}_{需求号}` | 需求开发分支 | `feature/20260430/lwc_12345`    |

## 创建流程：统一用脚本执行

不再手写内联 git 命令，**统一调用 `scripts/create_branch.sh`**：

```bash
scripts/create_branch.sh <repo_dir> <branch_name>

# 示例
scripts/create_branch.sh ~/sites/fbi feature/20260702/common
```

脚本内部已实现：
1. 校验分支名格式 `feature/YYYYMMDD/{type_or_owner}`，不符合直接拒绝
2. 记录原分支，检查目标分支是否已存在（已存在则 SKIP，exit 0）
3. 检查工作区：
   - `??` 未跟踪文件 → 直接放行，不影响 checkout
   - `M/A/D/R/C` tracked 改动 → **自动 stash**（含未跟踪，`-u`），记录 stash 标记
4. 切到 `master` 并 `pull --ff-only`，从 master 创建新分支、`push -u`
5. 切回原分支
6. 若步骤 3 有 stash → **自动 stash pop** 恢复工作区
7. 退出码：`0` = 成功或跳过，`1` = 失败需人工介入

> **强制约束**：分支必须从最新的 `master` 创建，不允许从其他 feature 分支派生；执行完毕后默认切回操作前的原分支，不停留在新分支。

## 多项目批量创建

当用户要求在多个项目同时创建同名分支，用同一个分支名循环调用脚本：

```bash
for p in fbi bi-common ard-api ard-etl message nl-data report hbi; do
  scripts/create_branch.sh ~/sites/$p feature/20260702/common || { echo "STOPPED at $p"; break; }
done
```

1. **串行执行**，任一项目失败（exit 1）立即停止，不静默跳过继续
2. 用户处理完冲突（stash/commit）后，**重新跑同一个 for 循环**——已成功的项目会因「本地分支已存在」自动 SKIP，不会重复创建或报错
3. 全部完成后汇总：`项目 | 分支名 | 远端推送 | 切回分支`

## 校验规则

执行前必须校验：

- [ ] 格式匹配 `^feature/\d{8}/[a-z][a-z0-9_]*$`
- [ ] 日期不在过去
- [ ] `type_or_owner` 段为 `trunk` / `common` / `{owner}_{number}` 之一
- [ ] 当前所在仓库在 SKILL.md 的 7 项目列表内

任一不通过 → 拒绝执行并向用户说明原因。
