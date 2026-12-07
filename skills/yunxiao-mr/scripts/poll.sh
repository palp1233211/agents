#!/bin/bash
# 定时任务每次触发时执行：跑一轮检查后退出。不是常驻进程。
set -u
DIR="$(cd "$(dirname "$0")" && pwd)"
exec "${YUNXIAO_MR_PYTHON:-/usr/bin/python3}" "$DIR/yxmr.py" poll
