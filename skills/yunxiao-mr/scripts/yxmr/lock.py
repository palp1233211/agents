"""目录锁：mkdir 原子创建，内含持有者 PID；持有者异常退出后可被接管。"""
from __future__ import annotations

import os
import shutil
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Iterator, Optional


class LockTimeout(Exception):
    pass


def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _read_pid(lock_dir: Path) -> Optional[int]:
    try:
        return int((lock_dir / "pid").read_text().strip())
    except (FileNotFoundError, ValueError):
        return None


def _try_take_over(lock_dir: Path, stale_pid: Optional[int], alive: Callable[[int], bool]) -> None:
    """锁属于已死进程时接管：先 rename 走再删，保证同一时刻只有一个接管者成功。"""
    if _read_pid(lock_dir) != stale_pid:
        return  # 已经换了主人
    if stale_pid is not None and alive(stale_pid):
        return
    trash = lock_dir.with_name(f"{lock_dir.name}.stale.{os.getpid()}")
    try:
        os.rename(lock_dir, trash)
    except FileNotFoundError:
        return
    shutil.rmtree(trash, ignore_errors=True)


@contextmanager
def locked(lock_dir: Path, wait: float = 30.0, interval: float = 0.2,
           alive: Callable[[int], bool] = pid_alive) -> Iterator[None]:
    """抢锁。wait=0 表示抢不到立刻抛 LockTimeout。"""
    lock_dir.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + wait
    while True:
        try:
            os.mkdir(lock_dir)
            (lock_dir / "pid").write_text(str(os.getpid()))
            break
        except FileExistsError:
            pid = _read_pid(lock_dir)
            # pid 文件还没写出来：可能刚创建，给一个很短的宽限
            if pid is None and time.monotonic() < deadline:
                time.sleep(interval)
                pid = _read_pid(lock_dir)
            _try_take_over(lock_dir, pid, alive)
            if time.monotonic() >= deadline:
                if lock_dir.exists():
                    raise LockTimeout(f"锁 {lock_dir} 被占用（持有者 PID {pid}）")
                continue
            time.sleep(interval)
    try:
        yield
    finally:
        if _read_pid(lock_dir) == os.getpid():
            shutil.rmtree(lock_dir, ignore_errors=True)
