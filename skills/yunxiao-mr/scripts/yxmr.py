#!/usr/bin/env python3
"""yunxiao-mr 命令行入口。用法：python3 scripts/yxmr.py --help"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from yxmr.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
