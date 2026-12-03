from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import replace
import math
import threading
import time
from urllib.parse import quote

from .api import APIError
from .model import Reading, Snapshot, update, safe


class Collector:
    def __init__(self, config, client, clock=time.monotonic):
        self.config, self.client, self.clock = config, client, clock
        self.pool = ThreadPoolExecutor(max_workers=6, thread_name_prefix="pvescope-api")
        self.preferred = ""
        self.snapshot = Snapshot(readings={
            f"node/{n}": Reading(f"node/{n}", "node", n, n, "unknown") for n in config.nodes
        })

    def _cluster(self, path):
        endpoints = list(self.config.nodes.values())
        if self.preferred in endpoints:
            endpoints.remove(self.preferred)
            endpoints.insert(0, self.preferred)

        def fetch(endpoint):
            data = self.client.get(endpoint, path)
            if not isinstance(data, list) or any(not isinstance(x, dict) for x in data):
                raise APIError("クラスタ一覧の形式が不正")
            return data, endpoint

        try:
            result = fetch(endpoints[0])
        except APIError as first_error:
            last_error = str(first_error)
            futures = [self.pool.submit(fetch, ep) for ep in endpoints[1:]]
            result = None
            for future in as_completed(futures):
                try:
                    result = future.result()
                    break
                except APIError as exc:
                    last_error = str(exc)
            for future in futures:
                future.cancel()
            if result is None:
                raise APIError(f"クラスタ一覧を取得不可: {last_error}") from None
        self.preferred = result[1]
        return result

    def _inventory(self, previous, resources, now):
        result = {}
        for row in resources:
            kind = row.get("type")
            node = row.get("node")
            if not isinstance(node, str) or node not in self.config.nodes:
                continue
            if kind == "node":
                key = f"node/{node}"
                old = previous.get(key, Reading(key, "node", node, node, "unknown"))
                state = "online" if row.get("status") == "online" else "offline"
                result[key] = (replace(old, state=state) if state == "online" else
                               replace(old, state=state, stats={}, rates={}, updated=now, error=""))
            elif kind in ("qemu", "lxc"):
                vmid = row.get("vmid")
                if isinstance(vmid, bool) or not isinstance(vmid, int) or vmid <= 0:
                    continue
                key = f"{kind}/{vmid}"
                state = safe(row.get("status", "unknown"))
                old = previous.get(key, Reading(key, kind, str(vmid), node, state))
                if old.node != node:
                    old = replace(old, stats={}, updated=0, rates={})
                if not old.stats:
                    old = replace(old, stats={"maxmem": row.get("maxmem")})
                result[key] = replace(old, name=safe(row.get("name", vmid)), node=node, state=state)
            elif kind == "storage" and isinstance(row.get("storage"), str):
                name = safe(row["storage"])
                key = f"storage/{node}/{name}"
                result[key] = Reading(key, kind, name, node, safe(row.get("status", "unknown")),
                                      {"disk": row.get("disk"), "maxdisk": row.get("maxdisk")}, now)
        for node in self.config.nodes:
            key = f"node/{node}"
            if key not in result:
                old = previous.get(key, Reading(key, "node", node, node, "unknown"))
                result[key] = replace(old, error="一覧にノードなし: [nodes] のキーが Proxmox のノード名と一致するか、Sys.Audit権限を確認", state="unknown")
        for key, reading in list(result.items()):
            if reading.kind not in ("qemu", "lxc"):
                continue
            host = result[f"node/{reading.node}"]
            if host.state != "online":
                expected = reading.node in self.config.expected_offline
                result[key] = replace(reading, state="host down",
                                      error="" if expected else "ホスト情報を取得不可")
            elif reading.state == "stopped":
                result[key] = replace(reading, stats={"cpu": 0, "mem": 0, "memhost": 0,
                                                     "maxmem": reading.stats.get("maxmem")},
                                      rates={}, updated=now, error="")
        return result

    def poll(self):
        start = self.clock()
        prev = self.snapshot
        readings = dict(prev.readings)
        errors = []
        discovery_at, source = prev.discovery_at, prev.source
        quorum, quorum_at = prev.quorum, prev.quorum_at
        if not discovery_at or start - discovery_at >= self.config.discovery_interval:
            try:
                resources, source = self._cluster("/cluster/resources")
                # 空一覧を正常扱いして前回のVMを消さない。
                if not any(x.get("type") == "node" for x in resources):
                    raise APIError("ノード一覧が空: Sys.Audit権限を確認")
                discovery_at = self.clock()
                readings = self._inventory(readings, resources, discovery_at)
            except APIError as exc:
                errors.append(str(exc))
        if not errors and (not quorum_at or start - quorum_at >= self.config.discovery_interval):
            try:
                status, _ = self._cluster("/cluster/status")
                row = next((x for x in status if x.get("type") == "cluster"), {})
                if row.get("quorate") not in (0, 1):
                    raise APIError("quorum情報が不明")
                quorum, quorum_at = bool(row["quorate"]), self.clock()
            except APIError as exc:
                errors.append(str(exc))
        futures = {}
        for key, reading in readings.items():
            if reading.kind == "node" and reading.state in ("online", "unknown"):
                path = f"/nodes/{quote(reading.node, safe='')}/status"
            elif reading.kind in ("qemu", "lxc") and reading.state != "stopped":
                host = readings.get(f"node/{reading.node}")
                if not host or host.state != "online":
                    continue
                vmid = key.split("/")[1]
                path = f"/nodes/{quote(reading.node, safe='')}/{reading.kind}/{vmid}/status/current"
            else:
                continue
            endpoint = self.config.nodes[reading.node]
            futures[self.pool.submit(self._fetch, endpoint, path)] = key
        for future in as_completed(futures):
            key = futures[future]
            try:
                data, received_at = future.result()
                readings[key] = update(readings[key], data, received_at)
            except APIError as exc:
                readings[key] = replace(readings[key], error=str(exc))
        self.snapshot = Snapshot(readings, quorum, quorum_at, discovery_at, tuple(errors),
                                 source, self.clock() - start)
        return self.snapshot

    def _fetch(self, endpoint, path):
        data = self.client.get(endpoint, path)
        if not isinstance(data, dict):
            raise APIError("現在値の形式が不正")
        if path.endswith("/status"):
            if not isinstance(data.get("memory"), dict) or not isinstance(data.get("cpuinfo"), dict):
                raise APIError("ノード現在値の必須項目が欠落")
            if "swap" in data and not isinstance(data["swap"], dict):
                raise APIError("swap情報の形式が不正")
        elif data.get("status") not in ("running", "stopped", "paused"):
            raise APIError("VM現在値の必須項目が欠落")
        return data, self.clock()

    def close(self):
        self.pool.shutdown(wait=True, cancel_futures=True)
        self.client.close()


DEMO_NODES = ("pve1", "pve2", "pve3", "pve4")


class DemoCollector:
    def __init__(self, config):
        self.config = config
        self.snapshot = Snapshot(demo=True)
        self.step = 0

    def poll(self):
        self.step += 1
        now, readings = time.monotonic(), {}
        # Demo data is deliberately fixed so a real config.local.toml cannot
        # leak local node names into screenshots or shared output.
        for i, node in enumerate(DEMO_NODES):
            key = f"node/{node}"
            total = (31 if i == 3 else 8 if i == 2 else 15) * 1024**3
            value = .12 + .1 * (1 + math.sin(self.step / 3 + i))
            stats = {"cpu": value, "cpuinfo": {"cpus": 8},
                     "memory": {"used": total * (.35 + i * .1), "total": total},
                     "swap": {"used": 0, "total": 8*1024**3},
                     "loadavg": [round(value * 8, 2), .6, .5], "uptime": 86400+self.step*2}
            readings[key] = Reading(key, "node", node, node, "online", stats, now)
            skey = f"storage/{node}/local-lvm"
            readings[skey] = Reading(skey, "storage", "local-lvm", node, "available",
                                      {"disk": 80*1024**3, "maxdisk": 150*1024**3}, now)
        names = [(100,"demo-web",0),(101,"demo-db",3),(102,"demo-cache",0),
                 (103,"demo-worker",0),(104,"demo-media",1),(105,"demo-lab",2),
                 (106,"demo-win",2),(107,"demo-ci",1),(108,"demo-home",1),
                 (109,"demo-app",3)]
        nodes = list(DEMO_NODES)
        for vmid, name, index in names:
            node = nodes[index % len(nodes)]
            state = "stopped" if vmid in (105,106) else "running"
            key = f"qemu/{vmid}"
            old = self.snapshot.readings.get(key, Reading(key, "qemu", name, node, state))
            stats = {"status": state, "cpu": 0 if state == "stopped" else .1 + .08*math.sin(self.step/3+vmid),
                     "memhost": 0 if state == "stopped" else 2*1024**3,
                     "mem": 0 if state == "stopped" else 1.6*1024**3,
                     "maxmem": 4*1024**3, "cpus": 2, "uptime": 0 if state == "stopped" else 86400+self.step*2,
                     "netin": self.step*30000, "netout": self.step*10000,
                     "diskread": self.step*1000, "diskwrite": self.step*6000}
            readings[key] = update(old, stats, now)
        self.snapshot = Snapshot(readings, True, now, now, (), "DEMO / synthetic", .02, True)
        return self.snapshot

    def close(self):
        pass


class Poller:
    """ポーリングを重ねず、メインスレッドのキー操作をブロックしない。"""
    def __init__(self, collector, interval):
        self.collector, self.interval = collector, interval
        self.stop = threading.Event()
        self.snapshot = collector.snapshot
        self.thread = threading.Thread(target=self._run, name="pvescope-poll", daemon=True)

    def _run(self):
        while not self.stop.is_set():
            start = time.monotonic()
            try:
                self.snapshot = self.collector.poll()
            except Exception:
                # 不明な例外に含まれ得る機微情報をUIやログへ出さない。
                self.snapshot = replace(self.snapshot, errors=("収集処理に異常。終了して設定を確認してください。",))
            elapsed = time.monotonic() - start
            self.stop.wait(self.interval - elapsed if elapsed < self.interval else self.interval)

    def start(self):
        self.thread.start()

    def close(self):
        self.stop.set()
        if self.thread.ident is not None:
            self.thread.join()
        self.collector.close()
