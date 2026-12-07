#!/bin/bash
# 卸载监控任务：再次确认没有登记 → 删除 plist → launchctl bootout（最后一步，任务随之结束）。
# 调用方必须持锁。可能是被定时任务自己调用的，bootout 会杀掉调用者，这是预期的。
# 用法：monitor_stop.sh [--dry-run]
set -euo pipefail

LABEL="com.yunxiao-mr.poll"
STATE_HOME="${YUNXIAO_MR_HOME:-$HOME/.yunxiao-mr}"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
DRY_RUN=0
[ "${1:-}" = "--dry-run" ] && DRY_RUN=1

if ls "$STATE_HOME"/watch/*.json >/dev/null 2>&1; then
  echo "跳过：仍有登记的 MR，不卸载"
  exit 0
fi

loaded=0
launchctl print "gui/$(id -u)/$LABEL" >/dev/null 2>&1 && loaded=1

if [ "$DRY_RUN" = 1 ]; then
  echo "[dry-run] 将删除 ${PLIST}"
  [ "${loaded}" = 1 ] && echo "[dry-run] 任务已加载，将执行 launchctl bootout gui/$(id -u)/${LABEL}"
  exit 0
fi

rm -f "$PLIST"
if [ "$loaded" = 1 ]; then
  echo "监控任务已卸载"   # bootout 可能杀掉自己，所以先输出
  launchctl bootout "gui/$(id -u)/$LABEL"
else
  echo "监控任务本就未加载，已清理 plist"
fi
