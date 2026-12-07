"""路径、令牌配置、仓库映射。令牌只从配置文件读取，不进命令行、不进日志。"""
from __future__ import annotations

import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Tuple

SKILL_DIR = Path(__file__).resolve().parents[2]
REPOS_DOC = SKILL_DIR / "reference" / "repos.md"
DEFAULT_API_BASE = "https://openapi-rdc.aliyuncs.com"


class ConfigError(Exception):
    """配置缺失或不安全。消息直接给用户看，不含令牌。"""


@dataclass(frozen=True)
class Repo:
    name: str
    repository_id: str
    local_path: str = ""      # repos.md 里的"本地目录"列，如 ~/sites/fbi

    @property
    def local_dir(self) -> Path:
        """项目本地目录。优先级：环境变量 YUNXIAO_MR_SITES（测试用，根目录）> repos.md 的本地目录列 > ~/sites/{name}。"""
        root = os.environ.get("YUNXIAO_MR_SITES")
        if root:
            return Path(root) / self.name
        if self.local_path:
            return Path(os.path.expanduser(self.local_path))
        return Path.home() / "sites" / self.name


@dataclass(frozen=True)
class Credentials:
    token: str
    api_base: str


def home() -> Path:
    """运行时数据目录（收件箱、登记、状态等），默认 ~/.yunxiao-mr。"""
    override = os.environ.get("YUNXIAO_MR_HOME")
    return Path(override) if override else Path.home() / ".yunxiao-mr"


def config_path() -> Path:
    override = os.environ.get("YUNXIAO_MR_CONFIG")
    return Path(override) if override else Path.home() / ".config" / "yunxiao-mr" / "config.env"


def parse_env(text: str) -> Dict[str, str]:
    values: Dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def load_credentials(path: Path = None) -> Credentials:
    path = path or config_path()
    if not path.is_file():
        raise ConfigError(
            f"没有找到令牌配置 {path}。请自己创建该文件（权限 600），"
            "写入 YUNXIAO_TOKEN=... 和 YUNXIAO_API_BASE=...，创建方法见 reference/safety.md 第五节。"
        )
    mode = stat.S_IMODE(path.stat().st_mode)
    if mode & 0o077:
        raise ConfigError(f"{path} 权限过宽（{oct(mode)}），请执行 chmod 600 后重试。")
    values = parse_env(path.read_text(encoding="utf-8"))
    token = values.get("YUNXIAO_TOKEN", "")
    if not token or token.startswith("<"):
        raise ConfigError(f"{path} 里没有有效的 YUNXIAO_TOKEN。")
    return Credentials(token=token, api_base=values.get("YUNXIAO_API_BASE") or DEFAULT_API_BASE)


_REPO_ROW = re.compile(r"^\|\s*([A-Za-z0-9_.-]+)\s*\|\s*(\d+)\s*\|(.*)$")
_LOCAL_DIR = re.compile(r"`(~?/[^`]+)`")
_ORG_ROW = re.compile(r"organizationId\s*\|\s*`([0-9a-f]+)`")


def load_repos(doc: Path = None) -> Dict[str, Repo]:
    """从 reference/repos.md 的仓库表解析映射（该文件是唯一来源）。"""
    doc = doc or REPOS_DOC
    repos: Dict[str, Repo] = {}
    for line in doc.read_text(encoding="utf-8").splitlines():
        m = _REPO_ROW.match(line)
        if m:
            # 行里第一个以 ~/ 或 / 开头的反引号路径就是本地目录（云效全路径不以 / 开头，不会误匹配）
            path = _LOCAL_DIR.search(m.group(3))
            repos[m.group(1)] = Repo(name=m.group(1), repository_id=m.group(2),
                                     local_path=path.group(1) if path else "")
    if not repos:
        raise ConfigError(f"{doc} 里解析不到仓库表。")
    return repos


def load_org_id(doc: Path = None) -> str:
    doc = doc or REPOS_DOC
    m = _ORG_ROW.search(doc.read_text(encoding="utf-8"))
    if not m:
        raise ConfigError(f"{doc} 里解析不到 organizationId。")
    return m.group(1)


def resolve_repo(name: str, repos: Dict[str, Repo] = None) -> Repo:
    repos = repos if repos is not None else load_repos()
    if name not in repos:
        raise ConfigError(f"未知仓库 {name!r}，可用：{', '.join(sorted(repos))}。")
    return repos[name]


def dirs(base: Path = None) -> Tuple[Path, ...]:
    base = base or home()
    return tuple(base / n for n in ("watch", "inbox", "claimed", "done", "state"))
