"""隔離tmuxサーバーでSSH用TUIの描画・操作・回転・終了を確認する。"""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="pvescope-smoke-") as tmp:
        socket = str(Path(tmp)/"tmux.sock")

        def tmux(*cmd):
            return subprocess.run(["tmux","-S",socket,*cmd],check=True,
                                  capture_output=True,text=True).stdout

        def capture():
            return tmux("capture-pane","-p","-t","pvescope:0.0")

        def wait_for(needle, min_vm_width=0):
            end = time.monotonic()+5
            while time.monotonic()<end:
                text = capture()
                wide_enough = (not min_vm_width or any(
                    line.startswith("> ") and len(line.rstrip()) >= min_vm_width
                    for line in text.splitlines()))
                if needle in text and wide_enough:
                    return text
                time.sleep(.05)
            raise AssertionError(f"端末表示に {needle!r} がありません")

        def save(name,text):
            if args.output:
                args.output.mkdir(parents=True,exist_ok=True)
                (args.output/name).write_text(text)

        try:
            tmux("-f","/dev/null","new-session","-d","-s","pvescope","-x","120","-y","35",
                 "-c",str(repo),"env TERM=xterm-256color ./bin/pvescope --config config.example.toml --demo")
            tmux("set-option","-t","pvescope","remain-on-exit","on")
            save("landscape.txt",wait_for("VMs 10"))
            for width in (132,168):
                tmux("resize-window","-t","pvescope:0","-x",str(width),"-y","40")
                text = wait_for("VMs 10", min_vm_width=width-1)
                selected = next(line for line in text.splitlines() if line.startswith("> "))
                assert selected.count("[") == 2
                save(f"tablet-{width}.txt",text)
            # メモリの昇降順とIDの数値順を実際のキー操作・表示で確認。
            for key, label, expected_first, expected_last in [
                ("3","sort:mem desc",100,106), ("r","sort:mem asc",105,109),
                ("1","sort:id asc",100,109), ("1","sort:id desc",109,100)]:
                tmux("send-keys","-t","pvescope",key)
                text = wait_for(label)
                ids = [int(match.group(1)) for line in text.splitlines()
                       if (match := re.match(r"^[> ] (\d+)\s",line))]
                assert len(ids) == 10, ids
                assert (ids[0],ids[-1]) == (expected_first,expected_last), ids
            for key, label in [("2","sort:cpu desc"),("4","sort:name asc")]:
                tmux("send-keys","-t","pvescope",key)
                wait_for(label)
            assert "1: ID  2: CPU  3: Memory  4: Name" in capture()
            tmux("send-keys","-t","pvescope","/demo-web","Enter")
            filtered = wait_for("VMs 1 ")
            assert "demo-web" in filtered and "demo-db" not in filtered
            tmux("send-keys","-t","pvescope","Enter")
            save("details.txt",wait_for("Guest MEM:"))
            tmux("send-keys","-t","pvescope","Enter","c")
            wait_for("VMs 10")
            tmux("resize-window","-t","pvescope:0","-x","48","-y","24")
            text = wait_for("MEM%")
            assert "q: quit" in text
            assert "1:ID 2:CPU 3:MEM 4:NAME" in text
            save("portrait.txt",text)
            tmux("send-keys","-t","pvescope","h")
            save("help.txt",wait_for("HELP / SSH terminal"))
            tmux("send-keys","-t","pvescope","h","j","n","s","c")
            wait_for("VMs 10")
            tmux("resize-window","-t","pvescope:0","-x","80","-y","24")
            wait_for("MEM(host)/MAX")
            tmux("send-keys","-t","pvescope","q")
            end=time.monotonic()+5
            while time.monotonic()<end:
                dead=tmux("display-message","-p","-t","pvescope:0.0","#{pane_dead} #{pane_dead_status}").strip()
                if dead.startswith("1"):
                    assert dead == "1 0",dead
                    break
                time.sleep(.05)
            else:
                raise AssertionError("qで正常終了しませんでした")
            print("端末スモーク成功: 120x35 / 132x40 / 168x40 / 48x24 / 80x24、検索、詳細、ヘルプ、選択、終了")
        finally:
            subprocess.run(["tmux","-S",socket,"kill-server"],capture_output=True)


if __name__ == "__main__":
    main()
