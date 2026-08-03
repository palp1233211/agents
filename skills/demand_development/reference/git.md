## git操作规范

### 分支名称
1. 分支名称格式：feature/[上线日期]/[作者名称]_[需求编号]
2. 上线日期 获取下周星期四的Ymd
3. 作者名称 作者名称首字母
4. 需求编号 根据提供的需求文档中获取，如果没有需求则根据内容创建一个不超过8个字母的英文描述

### 创建分支

**必须调用 `git` skill 的 `scripts/create_branch.sh`，禁止手写内联 git 命令**（如 `git checkout -b xxx origin/master`）。

> ⚠️ 教训（需求24553踩过）：手写 `git checkout -b <branch> origin/master` 会让 Git 默认把新分支设置为**跟踪 `origin/master`**（因为起点是远程跟踪分支）。此后如果执行裸 `git push`，会把 commit 误推到 `origin/master` 上，而不是推到自己的 feature 分支——这是一个容易被忽略、后果却很严重的坑。`create_branch.sh` 从本地 `master` 分支创建新分支并立即 `push -u` 建立正确的远程跟踪关系，天然避免这个问题。

1. 先检查当前分支状态，如果有待处理的事情，提示用户处理。
2. 调用脚本创建分支（分支必须根据最新 master 创建）：
   ```bash
   ~/.claude/skills/git/scripts/create_branch.sh <repo_dir> <branch_name>
   ```
   脚本内部会自动完成：切到最新 master → 创建新分支 → 立即 `push -u origin <branch>` 建立正确跟踪 → 切回执行前的原分支。
3. **demand_development 需要留在新分支上继续开发**（不同于该脚本默认"切回原分支"的批量创建场景），脚本执行完毕后必须显式执行 `git checkout <branch_name>` 切到新分支，再进入 Step 2 开发。
4. 跨仓库需求（涉及多个项目）对每个仓库分别调用一次脚本。
5. 创建后用 `git branch -vv` 确认跟踪关系是 `origin/<branch_name>`，不是 `origin/master`。

### commit 备注格式
1. 必须以需求编号开头：`{需求编号} {type}: {描述}`
2. 示例：`23970 feat: 【PH】个人代理不接单提前通知天数改为配置表可调`
3. type 类型：feat / fix / refactor / docs / test / chore / perf

### 提交内容限制
1. **测试脚本禁止提交到仓库**（`tests/` 目录下所有文件不得 commit）
2. 只提交业务代码变更文件