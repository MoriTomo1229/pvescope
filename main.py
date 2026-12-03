#!/usr/bin/env python3
import argparse
import curses
import getpass
import locale
import os
from pathlib import Path
import ssl
import sys

from pvescope import __version__
from pvescope.api import Client
from pvescope.auth import load_token_file
from pvescope.collect import Collector, DemoCollector, Poller
from pvescope.config import default_path, load
from pvescope.ui import State, render, run


def main():
    base = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(prog="pvescope", add_help=False,
                                     description="Proxmoxクラスタの読み取り専用TUI")
    parser.add_argument("-h", "--help", action="help", help="使い方を表示して終了")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}",
                        help="バージョンを表示して終了")
    parser.add_argument("--config", type=Path, default=None,
                        help="接続先などのTOML設定（既定: config.local.toml、--demoではconfig.example.toml）")
    parser.add_argument("--demo", action="store_true", help="架空データで起動。通信・認証なし")
    parser.add_argument("--once", action="store_true", help="1回取得してテキスト出力。終了コードで取得失敗も通知")
    parser.add_argument("--no-color", action="store_true", help="モノクロ表示")
    args = parser.parse_args()
    try:
        config = load((args.config or default_path(base, args.demo)).resolve())
        if not args.once and (not sys.stdin.isatty() or not sys.stdout.isatty()):
            raise ValueError("対話端末で起動してください。非対話確認には --once を使えます。")
        if args.demo:
            collector = DemoCollector(config)
        else:
            token = (os.environ.get("PVESCOPE_TOKEN", "")
                     or os.environ.get("PVETOP_TOKEN", ""))
            if not token and config.token_file:
                token = load_token_file(config.token_file)
            if not token:
                if not sys.stdin.isatty() or not sys.stderr.isatty():
                    raise ValueError("API token未設定。対話端末で入力するかPVESCOPE_TOKEN（旧PVETOP_TOKEN）を設定してください。--demoで試せます。")
                token = getpass.getpass("Proxmox API token（保存しません）: ")
            collector = Collector(config, Client(config, token))
            del token
    except (OSError, ValueError, ssl.SSLError) as exc:
        # 設定検証の自前エラーだけ表示。外部例外の本文は表示しない。
        message = (str(exc) if type(exc) is ValueError else
                   "設定ファイル・公開CA証明書の存在と形式を確認してください。")
        print("起動できません。" + message, file=sys.stderr)
        print("手順: README.md | 試用: --demo", file=sys.stderr)
        return 2
    if args.once:
        try:
            snapshot = collector.poll()
            for text, _ in render(snapshot, State(), config, 132, 40):
                print(text.rstrip())
            return int(bool(snapshot.errors or any(r.error for r in snapshot.readings.values())))
        finally:
            collector.close()
    poller = Poller(collector, config.interval)
    try:
        locale.setlocale(locale.LC_ALL, "")
        poller.start()
        curses.wrapper(run, poller, config, args.no_color or "NO_COLOR" in os.environ)
    except (curses.error, locale.Error):
        print("端末を初期化できません。TERMとUTF-8ロケールを確認してください。", file=sys.stderr)
        return 2
    finally:
        poller.close()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
