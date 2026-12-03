from dataclasses import dataclass
from pathlib import Path
import math
import os
import tomllib
from urllib.parse import urlsplit


def default_path(base: Path, demo: bool = False) -> Path:
    """Return the default config path.

    Demo mode deliberately ignores config.local.toml so synthetic output cannot
    expose local node names. An explicit --config still takes precedence.
    """
    if demo:
        return base / "config.example.toml"
    local = base / "config.local.toml"
    return local if local.exists() else base / "config.example.toml"


@dataclass(frozen=True)
class Config:
    nodes: dict[str, str]
    token_id: str = "pvescope@pve!readonly"
    interval: float = 2.0
    timeout: float = 2.0
    discovery_interval: float = 15.0
    ca_file: str | None = None
    expected_offline: tuple[str, ...] = ()
    token_file: str | None = None


def load(path: Path) -> Config:
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    if set(data) - {"nodes", "token_id", "interval", "timeout", "discovery_interval",
                    "ca_file", "expected_offline", "token_file"}:
        raise ValueError("設定に未対応の項目があります。tokenの値は設定ファイルに書かないでください。")
    nodes = data.get("nodes", {})
    if not isinstance(nodes, dict) or not 1 <= len(nodes) <= 32:
        raise ValueError("nodesには1〜32台のHTTPS接続先を指定してください。")
    for name, url in nodes.items():
        if not name or not all(c.isalnum() or c in "-_" for c in name):
            raise ValueError("ノード名には英数字・ハイフン・アンダースコアを使ってください。")
        try:
            parsed = urlsplit(url)
            valid = (parsed.scheme == "https" and parsed.hostname and parsed.port
                     and not parsed.username and not parsed.password
                     and parsed.path in ("", "/") and not parsed.query and not parsed.fragment)
        except (TypeError, ValueError, AttributeError):
            valid = False
        if not valid:
            raise ValueError("接続先は https://ホスト:ポート の形式で指定してください。")
    token_id = data.get("token_id", "pvescope@pve!readonly")
    if (not isinstance(token_id, str) or "@" not in token_id or "!" not in token_id
            or any(ord(c) < 33 or ord(c) > 126 or c == "=" for c in token_id)):
        raise ValueError("token_idは user@realm!token-name の形式で指定してください。")
    values = {}
    for key, default, low, high in [("interval", 2, 1, 60), ("timeout", 2, .2, 15),
                                    ("discovery_interval", 15, 5, 300)]:
        value = data.get(key, default)
        if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value) or not low <= value <= high:
            raise ValueError(f"{key}は{low}〜{high}秒で指定してください。")
        values[key] = float(value)
    ca = data.get("ca_file")
    if ca is not None and not isinstance(ca, str):
        raise ValueError("ca_fileには公開CA証明書のパスを指定してください。")
    if ca:
        ca = str((path.parent / Path(ca).expanduser()).resolve())
    else:
        ca = None
    offline = data.get("expected_offline", [])
    if not isinstance(offline, list) or any(not isinstance(n,str) or n not in nodes for n in offline):
        raise ValueError("expected_offlineには設定済みのノード名を指定してください。")
    token_file = data.get("token_file")
    if token_file is not None and not isinstance(token_file,str):
        raise ValueError("token_fileにはGit管理外の専用ファイルのパスを指定してください。")
    if token_file:
        # 最終要素のsymlinkは認証ファイルを開く際に拒否するためresolveしない。
        token_file = os.path.abspath(path.parent / Path(token_file).expanduser())
    else:
        token_file = None
    return Config(nodes=dict(nodes), token_id=token_id, ca_file=ca,
                  expected_offline=tuple(offline), token_file=token_file, **values)
