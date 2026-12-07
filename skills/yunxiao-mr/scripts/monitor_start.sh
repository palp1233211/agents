#!/bin/bash
# 安装并启动监控任务（launchd 定时触发，不是常驻进程）。幂等：已加载则直接成功。
# 调用方必须已得到用户同意，并且已持有锁（见 reference/pipeline-design.md）。
# 用法：monitor_start.sh [--dry-run]    环境变量：YUNXIAO_MR_INTERVAL（秒，默认 300）
set -euo pipefail

LABEL="com.yunxiao-mr.poll"
DIR="$(cd "$(dirname "$0")" && pwd)"
STATE_HOME="${YUNXIAO_MR_HOME:-$HOME/.yunxiao-mr}"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
INTERVAL="${YUNXIAO_MR_INTERVAL:-300}"
PYTHON="$(command -v python3 || true)"
DRY_RUN=0
[ "${1:-}" = "--dry-run" ] && DRY_RUN=1

[ -n "${PYTHON}" ] || { echo "找不到 python3" >&2; exit 1; }
case "${INTERVAL}" in ''|*[!0-9]*) echo "YUNXIAO_MR_INTERVAL 必须是整数秒" >&2; exit 1;; esac

is_loaded() { launchctl print "gui/$(id -u)/$LABEL" >/dev/null 2>&1; }

render_plist() {
  cat <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>/bin/bash</string><string>$DIR/poll.sh</string></array>
  <key>StartInterval</key><integer>$INTERVAL</integer>
  <key>RunAtLoad</key><true/>
  <key>EnvironmentVariables</key>
  <dict>
    <key>HOME</key><string>$HOME</string>
    <key>YUNXIAO_MR_HOME</key><string>$STATE_HOME</string>
    <key>YUNXIAO_MR_PYTHON</key><string>$PYTHON</string>
  </dict>
  <key>StandardOutPath</key><string>$STATE_HOME/state/launchd.log</string>
  <key>StandardErrorPath</key><string>$STATE_HOME/state/launchd.log</string>
</dict>
</plist>
PLIST
}

if [ "$DRY_RUN" = 1 ]; then
  echo "[dry-run] 将写入 ${PLIST}，内容："
  render_plist
  echo "[dry-run] 然后执行：launchctl bootstrap gui/$(id -u) ${PLIST}"
  exit 0
fi

if is_loaded; then
  echo "监控任务已在运行"
  exit 0
fi

mkdir -p "$STATE_HOME/state" "$(dirname "$PLIST")"
render_plist > "${PLIST}"
launchctl bootstrap "gui/$(id -u)" "$PLIST"
is_loaded || { echo "launchctl bootstrap 后任务仍未加载" >&2; exit 1; }
echo "监控任务已安装并启动（每 ${INTERVAL} 秒检查一次）：${PLIST}"
