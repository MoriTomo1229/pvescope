from dataclasses import dataclass, field, replace
import math
import unicodedata


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value if math.isfinite(value) and value >= 0 else None


def safe(value) -> str:
    """外部文字列から制御文字・双方向制御・結合不能文字を除く。"""
    return "".join(c for c in str(value) if not unicodedata.category(c).startswith("C"))


@dataclass(frozen=True)
class Reading:
    key: str
    kind: str
    name: str
    node: str
    state: str
    stats: dict = field(default_factory=dict)
    updated: float = 0.0
    error: str = ""
    rates: dict = field(default_factory=dict)

    def live(self, now: float, interval: float) -> bool:
        return self.updated > 0 and not self.error and now - self.updated <= max(6, interval * 3)


@dataclass(frozen=True)
class Snapshot:
    readings: dict[str, Reading] = field(default_factory=dict)
    quorum: bool | None = None
    quorum_at: float = 0.0
    discovery_at: float = 0.0
    errors: tuple[str, ...] = ()
    source: str = ""
    elapsed: float = 0.0
    demo: bool = False


def update(old: Reading, data: dict, now: float) -> Reading:
    rates = {}
    dt = now - old.updated
    continuous = (old.updated > 0 and dt > 0 and old.state == "running"
                  and number(data.get("uptime")) is not None
                  and number(old.stats.get("uptime")) is not None
                  and data["uptime"] >= old.stats["uptime"])
    for key in ("netin", "netout", "diskread", "diskwrite"):
        current, previous = number(data.get(key)), number(old.stats.get(key))
        rates[key] = ((current - previous) / dt if continuous and current is not None
                      and previous is not None and current >= previous else None)
    state = "online" if old.kind == "node" else safe(data.get("status", old.state))
    if old.kind == "qemu" and data.get("qmpstatus") in ("paused", "suspended"):
        state = "paused"
    return replace(old, stats=data, updated=now, error="", rates=rates, state=state)


def cpu(reading: Reading):
    return number(reading.stats.get("cpu"))


def memory(reading: Reading):
    if reading.kind == "node":
        mem = reading.stats.get("memory", {})
        return number(mem.get("used")), number(mem.get("total"))
    return number(reading.stats.get("memhost", reading.stats.get("mem"))), number(reading.stats.get("maxmem"))


def aggregate(snapshot: Snapshot, now: float, interval: float):
    nodes = [r for r in snapshot.readings.values() if r.kind == "node"]
    live = [r for r in nodes if r.state == "online" and r.live(now, interval)]
    weighted = [(cpu(r), number(r.stats.get("cpuinfo", {}).get("cpus"))) for r in live]
    valid = [(c, n) for c, n in weighted if c is not None and n]
    overall_cpu = sum(c*n for c, n in valid) / sum(n for _, n in valid) if valid else None
    mem = [memory(r) for r in live]
    valid_mem = [(u, t) for u, t in mem if u is not None and t]
    return len(live), len(nodes), overall_cpu, sum(u for u, _ in valid_mem), sum(t for _, t in valid_mem)
