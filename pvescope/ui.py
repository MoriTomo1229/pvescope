from collections import deque
from dataclasses import dataclass, field
import curses
import time
import unicodedata

from .model import aggregate, cpu, memory, number, safe


def cells(text):
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def fit(text, width):
    result, count = [], 0
    for c in safe(text)[:1000]:
        n = 0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1
        if count + n > width:
            break
        if n or result:
            result.append(c)
            count += n
    return "".join(result) + " " * max(0, width-count)


def amount(value):
    value = number(value)
    if value is None:
        return "--"
    for suffix in ("B", "K", "M", "G", "T", "P"):
        if value < 1024 or suffix == "P":
            return f"{value:.1f}{suffix}" if suffix != "B" else f"{value:.0f}B"
        value /= 1024


def percent(value):
    return f"{value*100:5.1f}%" if value is not None else "   -- "


def ratio(used, total):
    return used / total if used is not None and total else None


def bar(value, width=10):
    if value is None:
        return "[" + "-"*width + "]"
    full = min(width, max(0, round(value * width)))
    return "[" + "|"*full + " "*(width-full) + "]"


def age(reading, now):
    return f"{max(0,now-reading.updated):.0f}s" if reading.updated else "never"


def status(reading, config, now):
    if reading.error:
        return "NO DATA" if not reading.updated else "STALE"
    if reading.state == "offline":
        return "EXPECTED" if reading.node in config.expected_offline else "OFFLINE"
    if reading.kind in ("qemu", "lxc") and reading.state == "stopped":
        return "STOP" if reading.updated and now-reading.updated <= config.discovery_interval*2 else "STALE"
    if not reading.live(now, config.interval):
        return "WAIT" if not reading.updated else "STALE"
    return {"online":"ONLINE", "running":"RUN", "stopped":"STOP", "paused":"PAUSED"}.get(reading.state, reading.state.upper())


def vm_columns(width):
    """横長端末の余白を名前とメーターに配分し、見出しと行で共有する。"""
    columns = [("id", "ID", 5), ("name", "NAME", 20), ("node", "NODE", 10),
               ("state", "STATE", 8), ("cpu", "CPU%", 6),
               ("memory", "MEM(host)/MAX", 13), ("netin", "RX/s", 7),
               ("netout", "TX/s", 7), ("diskread", "READ/s", 7),
               ("diskwrite", "WRITE/s", 7)]
    sizes = {key: size for key, _, size in columns}
    extra = width - 2 - (len(columns)-1) - sum(sizes.values())
    # 8文字のバーに括弧・空白を足すため11列が必要。
    for key in ("cpu", "memory"):
        if extra >= 11:
            sizes[key] += 11
            extra -= 11
    for key, growth in (("name", min(16, extra//3)), ("node", min(6, extra//6))):
        sizes[key] += growth
        extra -= growth
    if sizes["cpu"] > 6:
        cpu_extra = (extra+1)//2 if sizes["memory"] > 13 else extra
        sizes["cpu"] += cpu_extra
        extra -= cpu_extra
    if sizes["memory"] > 13:
        sizes["memory"] += extra
    else:
        sizes["name"] += extra
    return [(key, label, sizes[key]) for key, label, _ in columns]


def wide_vm_line(reading, config, now, selected, columns):
    used, total = memory(reading)
    values = {"id": reading.key.split("/")[1], "name": reading.name,
              "node": reading.node, "state": status(reading, config, now)}
    result = []
    for key, _, size in columns:
        if key == "cpu":
            text = percent(cpu(reading))
            if size >= 17:
                text = bar(cpu(reading), size-9) + " " + text
        elif key == "memory":
            text = f"{amount(used):>6}/{amount(total):<6}"
            if size >= 24:
                text = bar(ratio(used,total), size-16) + " " + text
        elif key in values:
            text = values[key]
        else:
            text = amount(reading.rates.get(key)).rjust(size)
        result.append(fit(text, size))
    return ("> " if reading.key == selected else "  ") + " ".join(result)


@dataclass
class State:
    selected: str = ""
    index: int = 0
    query: str = ""
    searching: bool = False
    sort: str = "cpu"
    descending: bool = True
    node: str = ""
    details: bool = False
    help: bool = False
    history: dict = field(default_factory=dict)
    last_update: dict = field(default_factory=dict)

    def choose_sort(self, field):
        if self.sort == field:
            self.descending = not self.descending
        else:
            self.sort = field
            self.descending = field in ("cpu", "mem")

    def rows(self, snapshot):
        rows = [r for r in snapshot.readings.values() if r.kind in ("qemu", "lxc")
                and (not self.node or r.node == self.node)
                and self.query.casefold() in f"{r.key} {r.name} {r.node}".casefold()]
        # 同値の行は常にID昇順。使用率が同じ場合の不要な入れ替わりを防ぐ。
        rows.sort(key=lambda r: (int(r.key.split("/")[1]), r.kind))
        if self.sort in ("cpu", "mem"):
            value = cpu if self.sort == "cpu" else lambda r: memory(r)[0]
            known = [r for r in rows if value(r) is not None]
            unknown = [r for r in rows if value(r) is None]
            known.sort(key=value, reverse=self.descending)
            rows = known + unknown
        elif self.sort == "id":
            rows.sort(key=lambda r: int(r.key.split("/")[1]), reverse=self.descending)
        else:
            rows.sort(key=lambda r: r.name.casefold(), reverse=self.descending)
        keys = [r.key for r in rows]
        if self.selected in keys:
            self.index = keys.index(self.selected)
        else:
            self.index = min(self.index, max(0, len(rows)-1))
        self.selected = rows[self.index].key if rows else ""
        return rows

    def observe(self, snapshot, config, now):
        for key, r in snapshot.readings.items():
            if r.kind != "node" or not r.live(now, config.interval):
                continue
            if self.last_update.get(key) != r.updated:
                self.history.setdefault(key, deque(maxlen=20)).append(cpu(r))
                self.last_update[key] = r.updated

    def key(self, key, snapshot, config):
        if self.searching:
            if key in ("\n", "\r", "KEY_ENTER"):
                self.searching = False
            elif key == "\x1b":
                self.searching, self.query = False, ""
            elif key in ("\x7f", "\b", "KEY_BACKSPACE"):
                self.query = self.query[:-1]
            elif len(key) == 1 and key.isprintable() and len(self.query) < 80:
                self.query += key
            self.selected, self.index = "", 0
            return True
        if key in ("q", "\x03"):
            return False
        if key in ("h", "?"):
            self.help = not self.help
        elif self.help:
            if key in ("\x1b", "\n", "\r"):
                self.help = False
        elif key == "/":
            self.searching = True
        elif key in ("j", "KEY_DOWN", "k", "KEY_UP", "KEY_NPAGE", "KEY_PPAGE"):
            rows = self.rows(snapshot)
            step = 5 if key in ("KEY_NPAGE", "KEY_PPAGE") else 1
            step *= -1 if key in ("k", "KEY_UP", "KEY_PPAGE") else 1
            self.index = max(0, min(len(rows)-1, self.index+step))
            self.selected = rows[self.index].key if rows else ""
        elif key == "s":
            sorts = ["cpu", "mem", "id", "name"]
            self.choose_sort(sorts[(sorts.index(self.sort)+1) % len(sorts)])
        elif key in ("1", "2", "3", "4"):
            self.choose_sort({"1":"id", "2":"cpu", "3":"mem", "4":"name"}[key])
        elif key == "r":
            self.descending = not self.descending
        elif key == "n":
            nodes = [""] + sorted(config.nodes)
            self.node = nodes[(nodes.index(self.node)+1) % len(nodes)] if self.node in nodes else ""
            self.selected, self.index = "", 0
        elif key in ("\n", "\r", "KEY_ENTER", "d"):
            self.details = not self.details
        elif key in ("c", "\x1b"):
            self.query, self.node = "", ""
            self.searching = False
        return True


def render(snapshot, state, config, width, height, now=None):
    now = time.monotonic() if now is None else now
    if height < 12 or width < 48:
        return [(fit("pvescope: 48 columns x 12 rows required", max(0,width-1)), "warn"),
                (fit("Resize / reduce font size. q: quit", max(0,width-1)), "normal")][:height]
    width -= 1  # 右下セルでの折り返し・curses.errorを避ける。
    lines = []

    def add(text="", tone="normal"):
        lines.append((fit(text, width), tone))

    mode = "DEMO - SYNTHETIC DATA" if snapshot.demo else "LIVE / READ ONLY"
    title = (f" pvescope  {'DEMO' if snapshot.demo else 'READ ONLY'}  {config.interval:g}s"
             if width < 70 else f" pvescope  Proxmox VE    {mode}   {config.interval:g}s")
    add(title, "title")
    live, total, overall, used, memtotal = aggregate(snapshot, now, config.interval)
    quorum_fresh = snapshot.quorum_at and now-snapshot.quorum_at <= config.discovery_interval*2
    quorum = "OK" if snapshot.quorum else "LOST"
    if not quorum_fresh or snapshot.quorum is None:
        quorum = "UNKNOWN"
    add(f" Nodes {live}/{total} fresh   Quorum {quorum}   Fetch {snapshot.elapsed*1000:.0f}ms",
        "warn" if quorum != "OK" or live != total else "good")
    if width >= 112:
        suffix = f" {amount(used)}/{amount(memtotal)} (fresh nodes only)"
        fixed = cells(f" CPU []{percent(overall)}  RAM []" + suffix)
        space = max(0, width-fixed)
        cpu_width, mem_width = space//2, space-space//2
        add(f" CPU {bar(overall,cpu_width)}{percent(overall)}  RAM {bar(ratio(used,memtotal),mem_width)}" + suffix)
    else:
        add(f" CPU {bar(overall, 10)}{percent(overall)}  RAM {amount(used)}/{amount(memtotal)}"
            + (" (fresh nodes only)" if width >= 90 else ""))
    if state.help:
        add(" HELP / SSH terminal: no function keys or mouse required", "title")
        for text in [" j / k or arrows   select VM", " Enter / d         toggle details",
                     " /                 search name, VMID or node",
                     " Enter             finish search (q is text while searching)",
                     " c / Esc           clear search and node filter",
                     " s                 cycle CPU / memory / ID / name sort",
                     " 1:ID 2:CPU 3:MEM 4:NAME (repeat: reverse)",
                     " r                 reverse ascending / descending",
                     " n                 cycle node filter", " h / ?             help", " q                 quit",
                     " CPU%: fraction of assigned vCPUs; 100%=all assigned CPUs.",
                     " MEM: host cgroup memory; guest estimate is in details.",
                     " DSK: highest usage among node-local storages; Enter for sizes.",
                     " STALE: last value retained; excluded from cluster totals.",
                     " Rates: counter delta / elapsed time; -- after start/reset.",
                     " Quorum and inventory refresh less often than usage.",
                     " Portrait: fewer columns. Landscape: I/O columns added.",
                     " Terminal scroll belongs to your SSH client; use j/k in VM list."]:
            add(text)
        lines = lines[:height-1]
        while len(lines)<height-1:
            add()
        add(" h: back   q: quit", "title")
        return lines
    add(" NODES   CPU / MEMORY (host)" + ("    SWAP / DSK(max) / LOAD" if width >= 93 else ""), "title")
    state.observe(snapshot, config, now)
    nodes = sorted((r for r in snapshot.readings.values() if r.kind == "node"), key=lambda r:r.name)
    # 小さい高さでもVM一覧に最低1行を残す。
    node_limit = max(1, height-11)
    for r in nodes[:node_limit]:
        label = status(r, config, now)
        u, t = memory(r)
        value = cpu(r)
        tone = "warn" if label not in ("ONLINE", "EXPECTED") else "normal"
        if width >= 76:
            text = f" {fit(r.name,10)} {fit(label,8)} {bar(value,8)}{percent(value)}  {amount(u):>6}/{amount(t):<6}"
        else:
            text = f" {fit(r.name,9)} {fit(label,7)} CPU{percent(value)} MEM{percent(ratio(u,t))}"
        if width >= 76:
            swap = r.stats.get("swap", {})
            text += f" swap {amount(swap.get('used')):>6}"
        if width >= 93:
            disks = [ratio(number(s.stats.get("disk")), number(s.stats.get("maxdisk")))
                     for s in snapshot.readings.values() if s.kind == "storage" and s.node == r.node
                     and s.state == "available" and now-s.updated <= config.discovery_interval*2]
            disks = [v for v in disks if v is not None]
            disk = max(disks) if disks and r.state == "online" else None
            text += f" DSK{percent(disk)}"
        if width >= 110:
            load = r.stats.get("loadavg", ["--"])
            first_load = safe(load[0]) if isinstance(load, list) and load else "--"
            levels = "._-=+*#@"
            trend = "".join(levels[min(7,int(v*8))] if v is not None else " " for v in state.history.get(r.key, []))
            text += f" load {first_load:>5}  {trend[-8:]}"
        if label in ("STALE", "NO DATA"):
            text += f" age {age(r,now)}"
        if width >= 120:
            prefix = f" {fit(r.name,10)} {fit(label,8)} CPU "
            suffix = f" swap {amount(swap.get('used')):>6} DSK{percent(disk)} load {first_load:>5} {trend[-8:]:<8}"
            if label in ("STALE", "NO DATA"):
                suffix += f" age {age(r,now)}"
            fixed = cells(prefix + f"[]{percent(value)} MEM [] {amount(u):>6}/{amount(t):<6}" + suffix)
            space = max(0,width-fixed)
            cpu_width, mem_width = space//2, space-space//2
            text = (prefix + f"{bar(value,cpu_width)}{percent(value)} MEM {bar(ratio(u,t),mem_width)}"
                    + f" {amount(u):>6}/{amount(t):<6}" + suffix)
        add(text, tone)
    if len(nodes) > node_limit:
        # 一行を差し替え、画面高さは増やさない。
        lines[-1] = (fit(f" +{len(nodes)-node_limit+1} nodes (increase terminal height)", width), "warn")
    rows = state.rows(snapshot)
    direction = "desc" if state.descending else "asc"
    add(f" VMs {len(rows)}  sort:{state.sort} {direction}  node:{state.node or 'all'}  /{state.query}", "title")
    columns = vm_columns(width) if width >= 112 else None
    if columns:
        add("  " + " ".join(fit(label,size) for _, label, size in columns))
    elif width >= 93:
        add("  ID    NAME                 NODE       STATE      CPU%   MEM(host)/MAX     RX/s    TX/s")
    elif width >= 70:
        add("  ID    NAME               NODE       STATE      CPU%   MEM(host)/MAX")
    else:
        add("  ID    NAME           STATE    CPU%   MEM%")
    detail_count = 4 if state.details and height >= 22 else 0
    available = max(0, height-len(lines)-4-detail_count)
    offset = max(0, state.index-available+1)
    for r in rows[offset:offset+available]:
        label = status(r, config, now)
        u, t = memory(r)
        marker = ">" if r.key == state.selected else " "
        vmid = r.key.split("/")[1]
        if columns:
            text = wide_vm_line(r, config, now, state.selected, columns)
        elif width >= 93:
            text = f"{marker} {vmid:<5} {fit(r.name,20)} {fit(r.node,10)} {fit(label,8)} {percent(cpu(r))} {amount(u):>6}/{amount(t):<6}"
            text += f" {amount(r.rates.get('netin')):>7} {amount(r.rates.get('netout')):>7}"
        elif width >= 70:
            text = f"{marker} {vmid:<5} {fit(r.name,18)} {fit(r.node,10)} {fit(label,7)} {percent(cpu(r))} {amount(u):>5}/{amount(t):<5}"
        else:
            text = f"{marker} {vmid:<5} {fit(r.name,14)} {fit(label,7)}{percent(cpu(r))} {percent(ratio(u,t))}"
        add(text, "select" if r.key == state.selected else "warn" if r.error else "normal")
    if not rows and available:
        add(" No VMs yet / no matches. c: clear filters", "warn")
    body_end = height-4-detail_count
    while len(lines)<body_end:
        add()
    if detail_count:
        r = snapshot.readings.get(state.selected)
        if r:
            add(f" {r.key} {r.name} @ {r.node}  age:{age(r,now)}  {r.error}", "title")
            add(f" vCPU:{r.stats.get('cpus','--')}  Host MEM:{amount(memory(r)[0])}"
                f"  Guest MEM:{amount(r.stats.get('mem'))}  Uptime:{r.stats.get('uptime','--')}s")
            add(" Storage: " + "  ".join(f"{s.name} {amount(s.stats.get('disk'))}/{amount(s.stats.get('maxdisk'))}"
                for s in snapshot.readings.values() if s.kind == "storage" and s.node == r.node))
            add(" CPU=assigned vCPU%; MEM=host cgroup; --=unknown. Enter: close")
        else:
            for _ in range(detail_count):
                add(" No VM selected" if _ == 0 else "")
    issues = list(snapshot.errors)
    failed = [r for r in snapshot.readings.values() if r.error]
    if failed:
        issues.append(f"{len(failed)} failed: {failed[0].name} {failed[0].error}")
    if snapshot.discovery_at and now-snapshot.discovery_at > config.discovery_interval*2:
        issues.append("Inventory stale")
    info = " / ".join(issues) or f" {offset+1 if rows else 0}-{min(len(rows),offset+available)}/{len(rows)} VMs | {safe(snapshot.source)}"
    add(info, "warn" if issues else "muted")
    add(" 1:ID 2:CPU 3:MEM 4:NAME (repeat: reverse)" if width < 70 else
        " 1: ID  2: CPU  3: Memory  4: Name  | Same key / r: reverse order", "title")
    actions = (" j/k:move /:find s:sort n:node Enter:info" if width < 70 else
               " j/k: select  /: search  s: sort  n: node  Enter: details")
    add(" /"+state.query+"_  Enter: apply  Esc: clear" if state.searching else actions, "title")
    add(" r: reverse  h: help  c: clear  q: quit" + (" | portrait: compact / landscape: more" if width >= 90 else ""), "title")
    return lines[:height]


def run(screen, poller, config, no_color=False):
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    screen.keypad(True)
    screen.timeout(150)
    curses.set_escdelay(50)
    colors = {}
    if not no_color and curses.has_colors():
        curses.start_color()
        background = curses.COLOR_BLACK
        try:
            curses.use_default_colors()
            background = -1
        except curses.error:
            pass
        for i, (name, fg) in enumerate([("title",curses.COLOR_CYAN), ("good",curses.COLOR_GREEN),
                                        ("warn",curses.COLOR_YELLOW)], 1):
            curses.init_pair(i, fg, background)
            colors[name] = curses.color_pair(i)
    colors["select"] = curses.A_REVERSE
    colors["title"] = colors.get("title",0) | curses.A_BOLD
    colors["muted"] = curses.A_DIM
    state = State()
    while True:
        height, width = screen.getmaxyx()
        screen.erase()
        for y, (text, tone) in enumerate(render(poller.snapshot, state, config, width, height)):
            try:
                screen.addstr(y, 0, text, colors.get(tone, 0))
            except curses.error:
                # 端末回転直後、描画中にサイズが変わっても次フレームへ進む。
                pass
        screen.refresh()
        try:
            key = screen.get_wch()
        except curses.error:
            continue
        if isinstance(key, int):
            key = curses.keyname(key).decode("ascii", errors="replace")
        if not state.key(key, poller.snapshot, config):
            break
