from dataclasses import replace
import http.server
import http.client
import json
import os
from pathlib import Path
import re
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pvescope.api import APIError, Client
from pvescope.auth import load_token_file
from pvescope.collect import Collector, DemoCollector, Poller
from pvescope.config import Config, default_path, load
from pvescope.model import Reading, Snapshot, aggregate, number, update
from pvescope.ui import State, cells, fit, render, status


CONFIG = Config({"proxmox":"https://pve1.example.com:8006"})
GIB = 1024**3


def node_data():
    return {"cpu": .25, "cpuinfo":{"cpus":8}, "memory":{"used":4*GIB,"total":16*GIB},
            "swap":{"used":0,"total":8*GIB}, "loadavg":[1,2,3], "uptime":100}


def vm_data():
    return {"status":"running","cpu":.5,"memhost":GIB,"mem":GIB//2,"maxmem":2*GIB,
            "cpus":2,"uptime":100,"netin":1000,"netout":500,"diskread":100,"diskwrite":200}


class FakeClient:
    def __init__(self):
        self.resources = [{"type":"node","node":"proxmox","status":"online"},
                          {"type":"qemu","vmid":100,"name":"demo-web","node":"proxmox",
                           "status":"running","maxmem":2*GIB}]
        self.calls = []
        self.fail = set()
        self.vm = vm_data()
        self.quorate = 1

    def get(self, endpoint, path):
        self.calls.append((endpoint,path))
        if endpoint in self.fail or path in self.fail:
            raise APIError("APIタイムアウト")
        if path == "/cluster/resources":
            return self.resources
        if path == "/cluster/status":
            return [{"type":"cluster","quorate":self.quorate}]
        return node_data() if path.endswith("/status") else dict(self.vm)

    def close(self):
        pass


class ConfigTests(unittest.TestCase):
    def load_text(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"config.toml"
            path.write_text(text)
            return load(path)

    def test_example_domains_interval_and_token_id(self):
        config = load(Path(__file__).resolve().parents[1]/"config.example.toml")
        self.assertEqual(config.interval,2)
        self.assertEqual(len(config.nodes),4)
        self.assertTrue(all(re.fullmatch(r"https://pve\d\.example\.com:8006", x)
                            for x in config.nodes.values()))
        self.assertEqual(config.token_id,"pvescope@pve!readonly")
        self.assertEqual(self.load_text('[nodes]\nproxmox="https://host:8006"\n').token_id,
                         "pvescope@pve!readonly")

    def test_demo_default_ignores_local_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base/"config.example.toml").write_text("example = true\n")
            (base/"config.local.toml").write_text("local = true\n")
            self.assertEqual(default_path(base, demo=True), base/"config.example.toml")
            self.assertEqual(default_path(base, demo=False), base/"config.local.toml")

    def test_reject_secret_unknown_fields_and_invalid_urls(self):
        prefix = '[nodes]\nproxmox="https://host:8006"\n'
        for top in ['secret="value"\n', 'interval=nan\n', 'interval=true\n',
                    'timeout=0\n', 'token_id="root@pam!x=value"\n',
                    'ca_file=false\n', 'expected_offline=[{bad="node"}]\n', 'token_file=123\n']:
            with self.subTest(top=top), self.assertRaises(ValueError):
                self.load_text(top+prefix)
        for url in ["http://host:8006", "https://user:pass@host:8006", "https://host:8006/a",
                    "https://host:8006?token=bad", "https://host:bad", "https://host:8006/#x"]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                self.load_text(f'[nodes]\nproxmox="{url}"')


class TokenFileTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name)/"api-token"
        self.path.write_text("local-test-value\n")
        self.path.chmod(0o600)

    def test_private_file_and_read_only_file(self):
        self.assertEqual(load_token_file(self.path),"local-test-value")
        self.path.chmod(0o400)
        self.assertEqual(load_token_file(self.path),"local-test-value")

    def test_public_symlink_fifo_and_invalid_contents_are_rejected(self):
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):
            load_token_file(self.path)
        self.path.chmod(0o600)
        link=self.path.parent/"link"
        link.symlink_to(self.path)
        with self.assertRaises(ValueError):
            load_token_file(link)
        fifo=self.path.parent/"fifo"
        os.mkfifo(fifo,0o600)
        with self.assertRaises(ValueError):
            load_token_file(fifo)
        for raw in [b"",b"x"*4097,b"test value",b"\xff"]:
            self.path.write_bytes(raw)
            with self.subTest(raw_length=len(raw)), self.assertRaises(ValueError) as caught:
                load_token_file(self.path)
            self.assertNotIn("test value",str(caught.exception))


class ModelTests(unittest.TestCase):
    def test_counter_rates_reset_and_first_sample(self):
        r = Reading("qemu/100","qemu","demo-web","proxmox","running")
        first = update(r,vm_data(),10)
        self.assertIsNone(first.rates["netin"])
        next_data = dict(vm_data(),netin=5000,uptime=102)
        second = update(first,next_data,12)
        self.assertEqual(second.rates["netin"],2000)
        self.assertIsNone(update(second,dict(next_data,netin=10),14).rates["netin"])
        self.assertIsNone(update(second,dict(next_data,uptime=1),14).rates["netin"])

    def test_cluster_is_weighted_and_excludes_stale_nodes(self):
        a = Reading("node/a","node","a","a","online",node_data(),100)
        b = replace(a,key="node/b",name="b",node="b",stats=dict(node_data(),cpu=.75,cpuinfo={"cpus":4}))
        snapshot = Snapshot({a.key:a,b.key:b})
        result = aggregate(snapshot,101,2)
        self.assertAlmostEqual(result[2],(8*.25+4*.75)/12)
        snapshot = replace(snapshot,readings={a.key:a,b.key:replace(b,error="timeout")})
        self.assertEqual(aggregate(snapshot,101,2)[:2],(1,2))
        self.assertEqual(aggregate(snapshot,110,2)[0],0)

    def test_invalid_numbers_and_terminal_injection(self):
        for value in [True,False,float("nan"),float("inf"),-1,"123",None]:
            self.assertIsNone(number(value))
        self.assertNotIn("\x1b",fit("evil\x1b[2J\nname",80))
        self.assertNotIn("\n",fit("evil\x1b[2J\nname",80))
        self.assertEqual(cells(fit("日本語e\u0301",8)),8)

    def test_paused_qemu_uses_qmp_state(self):
        r = Reading("qemu/100","qemu","demo-web","proxmox","running")
        self.assertEqual(update(r,dict(vm_data(),qmpstatus="paused"),100).state,"paused")


class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.fake = FakeClient()
        self.now = 100
        self.collector = Collector(CONFIG,self.fake,clock=lambda:self.now)
        self.addCleanup(self.collector.close)

    def test_initial_poll_partial_failure_and_recovery(self):
        snapshot = self.collector.poll()
        self.assertEqual(snapshot.readings["qemu/100"].stats["memhost"],GIB)
        self.assertTrue(snapshot.quorum)
        self.now = 102
        self.fake.fail.add("/nodes/proxmox/qemu/100/status/current")
        failed = self.collector.poll().readings["qemu/100"]
        self.assertEqual(failed.updated,100)
        self.assertTrue(failed.error)
        self.assertEqual(failed.stats["memhost"],GIB)
        self.assertFalse(self.collector.snapshot.readings["node/proxmox"].error)
        self.fake.fail.clear()
        self.now = 104
        self.assertFalse(self.collector.poll().readings["qemu/100"].error)

    def test_discovery_not_polled_each_cycle_and_quorum_loss(self):
        self.collector.poll()
        self.now = 102
        self.collector.poll()
        self.assertEqual(sum(path=="/cluster/resources" for _,path in self.fake.calls),1)
        self.fake.quorate = 0
        self.now = 116
        self.assertFalse(self.collector.poll().quorum)

    def test_offline_host_does_not_invent_stopped_vm_usage(self):
        self.fake.resources[0]["status"] = "offline"
        snapshot = self.collector.poll()
        self.assertEqual(snapshot.readings["qemu/100"].state,"host down")
        self.assertFalse(any("/nodes/" in path for _,path in self.fake.calls))
        self.assertEqual(aggregate(snapshot,100,2)[0],0)

    def test_expected_offline_guest_is_not_an_error(self):
        self.fake.resources[0]["status"] = "offline"
        config = replace(CONFIG, expected_offline=("proxmox",))
        collector = Collector(config, self.fake, clock=lambda:100)
        self.addCleanup(collector.close)
        r = collector.poll().readings["qemu/100"]
        self.assertEqual(r.state,"host down")
        self.assertEqual(r.error,"")

    def test_unexpected_offline_guest_is_an_error(self):
        self.fake.resources[0]["status"] = "offline"
        r = self.collector.poll().readings["qemu/100"]
        self.assertEqual(r.state,"host down")
        self.assertTrue(r.error)

    def test_stopped_vm_is_not_queried(self):
        self.fake.resources[1]["status"] = "stopped"
        r = self.collector.poll().readings["qemu/100"]
        self.assertEqual(r.stats["memhost"],0)
        self.assertEqual(r.stats["maxmem"],2*GIB)
        self.assertFalse(any("/qemu/" in path for _,path in self.fake.calls))

    def test_failover_uses_other_endpoint(self):
        config = Config({"proxmox":"https://bad:8006","pve2":"https://good:8006"})
        self.fake.fail.add("https://bad:8006")
        collector = Collector(config,self.fake,clock=lambda:100)
        self.addCleanup(collector.close)
        snapshot = collector.poll()
        self.assertEqual(snapshot.source,"https://good:8006")
        self.assertTrue(snapshot.readings["node/proxmox"].error)
        self.assertTrue(snapshot.quorum)

    def test_empty_inventory_keeps_previous_vms(self):
        self.collector.poll()
        self.fake.resources = []
        self.now = 116
        snapshot = self.collector.poll()
        self.assertIn("qemu/100",snapshot.readings)
        self.assertTrue(snapshot.errors)
        self.assertEqual(snapshot.discovery_at,100)

    def test_migration_resets_counter_history(self):
        old = self.collector.poll().readings
        config = Config({"proxmox":CONFIG.nodes["proxmox"],"pve2":"https://other:8006"})
        collector = Collector(config,self.fake,clock=lambda:100)
        self.addCleanup(collector.close)
        self.fake.resources[1]["node"] = "pve2"
        inventory = collector._inventory(old,self.fake.resources,102)
        self.assertEqual(inventory["qemu/100"].updated,0)
        self.assertFalse(inventory["qemu/100"].rates)


class DemoTests(unittest.TestCase):
    def test_demo_uses_fixed_fictional_nodes(self):
        config = Config({"secret-node":"https://secret-node.example:8006"})
        snapshot = DemoCollector(config).poll()
        node_keys = sorted(k for k in snapshot.readings if k.startswith("node/"))
        self.assertEqual(node_keys,["node/pve1","node/pve2","node/pve3","node/pve4"])
        self.assertFalse(any("secret-node" in r.name or "secret-node" in r.node
                             for r in snapshot.readings.values()))


class UITests(unittest.TestCase):
    def setUp(self):
        self.config = load(Path(__file__).resolve().parents[1]/"config.example.toml")
        self.snapshot = DemoCollector(self.config).poll()

    def test_sizes_help_search_and_details(self):
        for width,height in [(200,60),(168,50),(132,40),(120,35),(100,30),(80,24),(60,28),(48,24),(48,12),(30,8)]:
            for help_mode,details in [(False,False),(False,True),(True,False)]:
                with self.subTest(size=(width,height),help=help_mode,details=details):
                    lines = render(self.snapshot,State(help=help_mode,details=details),self.config,width,height)
                    self.assertLessEqual(len(lines),height)
                    self.assertTrue(all(cells(text)<width for text,_ in lines))
                    if width>=48 and height>=12:
                        self.assertIn("q:"," ".join(t for t,_ in lines))
                    if width >= 132 and not help_mode:
                        selected = next(t for t,_ in lines if t.startswith("> "))
                        self.assertEqual(selected.count("["),2)
                        self.assertEqual(cells(selected.rstrip()),width-1)

    def test_selection_follows_id_when_cpu_sort_changes(self):
        state = State()
        state.rows(self.snapshot)
        state.key("j",self.snapshot,self.config)
        chosen = state.selected
        key = "qemu/100"
        r = self.snapshot.readings[key]
        self.snapshot.readings[key] = replace(r,stats=dict(r.stats,cpu=1))
        state.rows(self.snapshot)
        self.assertEqual(state.selected,chosen)

    def test_normal_keys_and_search_does_not_quit_on_q(self):
        state = State()
        self.assertTrue(state.key("/",self.snapshot,self.config))
        self.assertTrue(state.key("q",self.snapshot,self.config))
        self.assertEqual(state.query,"q")
        state.key("\x1b",self.snapshot,self.config)
        for key in ["n","n","s","3","d","h","h","c"]:
            self.assertTrue(state.key(key,self.snapshot,self.config))
        self.assertEqual(state.node,"")
        self.assertEqual(state.sort,"mem")
        self.assertFalse(state.key("q",self.snapshot,self.config))

    def test_memory_bytes_and_numeric_id_orders_keep_selection_and_unknown_last(self):
        readings = {}
        # 使用率とバイト数の順序が異なるケース。同量なら数値ID順。
        for vmid, used, total in [(9,3*GIB,6*GIB),(10,GIB,GIB),
                                  (100,3*GIB,4*GIB),(101,None,2*GIB)]:
            key = f"qemu/{vmid}"
            readings[key] = Reading(key,"qemu",str(vmid),"proxmox","running",
                                    {"memhost":used,"maxmem":total})
        snapshot = Snapshot(readings)
        state = State(selected="qemu/9")
        for key, expected in [("3",[9,100,10,101]),("3",[10,9,100,101]),
                              ("r",[9,100,10,101]),("1",[9,10,100,101]),
                              ("1",[101,100,10,9])]:
            with self.subTest(key=key,expected=expected):
                state.key(key,snapshot,self.config)
                rows = state.rows(snapshot)
                self.assertEqual([int(r.key.split("/")[1]) for r in rows],expected)
                self.assertEqual(state.selected,"qemu/9")

    def test_sort_cycle_starts_with_expected_direction_and_shows_portrait_reverse_key(self):
        state = State()
        for field, descending in [("mem",True),("id",False),("name",False),("cpu",True)]:
            state.key("s",self.snapshot,self.config)
            self.assertEqual((state.sort,state.descending),(field,descending))
        state.key("r",self.snapshot,self.config)
        lines = render(self.snapshot,state,self.config,48,24)
        text = "\n".join(t for t,_ in lines)
        self.assertIn("sort:cpu asc",text)
        self.assertIn("r: reverse",text)
        self.assertIn("1:ID 2:CPU 3:MEM 4:NAME",text)

    def test_unknown_expected_offline_and_stale_are_distinct(self):
        r = Reading("node/proxmox","node","proxmox","proxmox","offline")
        self.assertEqual(status(r,CONFIG,100),"OFFLINE")
        self.assertEqual(status(r,replace(CONFIG,expected_offline=("proxmox",)),100),"EXPECTED")
        r = replace(r,state="online",updated=90)
        self.assertEqual(status(r,CONFIG,100),"STALE")

    def test_portrait_keeps_refresh_and_detail_shortcut_visible(self):
        text = "\n".join(t for t,_ in render(self.snapshot,State(),self.config,48,24))
        self.assertIn("2s",text)
        self.assertIn("Enter:info",text)
        self.assertIn("q: quit",text)

    def test_stopped_vm_uses_discovery_freshness(self):
        r = Reading("qemu/100","qemu","demo-web","proxmox","stopped",updated=100)
        self.assertEqual(status(r,CONFIG,110),"STOP")
        self.assertEqual(status(r,CONFIG,140),"STALE")


class LauncherTests(unittest.TestCase):
    def test_launcher_follows_symlink(self):
        launcher = Path(__file__).resolve().parents[1]/"bin"/"pvescope"
        with tempfile.TemporaryDirectory() as tmp:
            link = Path(tmp)/"pvescope"
            link.symlink_to(launcher)
            result = subprocess.run([str(link),"--version"],capture_output=True,
                                    text=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn("pvescope 0.1.0",result.stdout)


class HTTPSIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cert,key = root/"public.crt",root/"test-key.pem"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1",
                        "-keyout",str(key),"-out",str(cert),"-subj","/CN=localhost",
                        "-addext","subjectAltName=IP:127.0.0.1,DNS:localhost"],
                       check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        cls.public_cert = str(cert)
        cls.seen = []
        cls.response_status = 200
        cls.response_data = None

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self):
                cls.seen.append((self.path,self.headers.get("Authorization")))
                fake = FakeClient()
                path = self.path.removeprefix("/api2/json")
                data = fake.get("local",path)
                payload = cls.response_data if cls.response_data is not None else {"data":data}
                body = json.dumps(payload).encode()
                self.send_response(cls.response_status)
                self.send_header("Content-Length",str(len(body)))
                self.send_header("Content-Type","application/json")
                self.end_headers()
                self.wfile.write(body)

            def log_message(self,*args):
                pass

        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert,key)
        cls.server.socket = context.wrap_socket(cls.server.socket,server_side=True)
        cls.thread = threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.tmp.cleanup()

    def setUp(self):
        type(self).response_status = 200
        type(self).response_data = None
        self.seen.clear()
        self.config = Config({"proxmox":f"https://127.0.0.1:{self.server.server_port}"},
                             ca_file=self.public_cert)
        self.client = Client(self.config,"test-value")
        self.addCleanup(self.client.close)

    def test_real_https_collection_and_read_only_auth(self):
        collector = Collector(self.config,self.client)
        self.addCleanup(collector.close)
        snapshot = collector.poll()
        self.assertFalse(snapshot.errors)
        self.assertEqual(snapshot.readings["qemu/100"].stats["cpu"],.5)
        self.assertTrue(all(auth=="PVEAPIToken=pvescope@pve!readonly=test-value" for _,auth in self.seen))
        self.assertEqual(len(self.seen),4)

    def test_untrusted_tls_is_rejected_before_token_sent(self):
        untrusted = Client(replace(self.config,ca_file=None),"test-value")
        self.addCleanup(untrusted.close)
        with self.assertRaisesRegex(APIError,"TLS"):
            untrusted.get(next(iter(self.config.nodes.values())),"/cluster/status")
        self.assertFalse(self.seen)

    def test_auth_redirect_and_server_failure_are_not_followed_or_echoed(self):
        for code in (401,403,302,500):
            type(self).response_status = code
            type(self).response_data = {"error":"do-not-echo-test-value"}
            with self.subTest(code=code), self.assertRaises(APIError) as caught:
                self.client.get(next(iter(self.config.nodes.values())),"/cluster/status")
            self.assertNotIn("test-value",str(caught.exception))

    def test_bad_payload(self):
        type(self).response_data = {"unexpected":"body"}
        with self.assertRaisesRegex(APIError,"形式"):
            self.client.get(next(iter(self.config.nodes.values())),"/cluster/status")

    def test_timeout_closes_connection_without_leaking_exception(self):
        connection = MagicMock()
        connection.request.side_effect = socket.timeout("private-test-value")
        with patch.object(self.client,"_connection",return_value=connection):
            with self.assertRaisesRegex(APIError,"タイムアウト") as caught:
                self.client.get("https://host:8006","/cluster/status")
        self.assertNotIn("private",str(caught.exception))
        connection.close.assert_called()
        self.assertEqual(connection.request.call_count,1)

    def test_closed_keepalive_is_retried_once_and_persistent_failure_is_sanitized(self):
        connection=MagicMock()
        response=MagicMock(status=200)
        response.read.return_value=b'{"data":{"ok":true}}'
        connection.getresponse.side_effect=[http.client.RemoteDisconnected("private-value"),response]
        with patch.object(self.client,"_connection",return_value=connection):
            self.assertEqual(self.client.get("https://host:8006","/cluster/status"),{"ok":True})
        self.assertEqual(connection.request.call_count,2)
        connection.reset_mock()
        connection.getresponse.side_effect=http.client.RemoteDisconnected("private-value")
        with patch.object(self.client,"_connection",return_value=connection):
            with self.assertRaises(APIError) as caught:
                self.client.get("https://host:8006","/cluster/status")
        self.assertEqual(connection.request.call_count,2)
        self.assertNotIn("private",str(caught.exception))


class PollerTests(unittest.TestCase):
    def test_slow_poll_does_not_overlap_and_stops_cleanly(self):
        class Slow:
            snapshot = Snapshot()
            calls = 0
            closed = False
            entered = threading.Event()

            def poll(self):
                self.calls += 1
                self.entered.set()
                time.sleep(.06)
                return self.snapshot

            def close(self):
                self.closed = True
        collector = Slow()
        poller = Poller(collector,.01)
        poller.start()
        self.assertTrue(collector.entered.wait(1))
        poller.close()
        self.assertEqual(collector.calls,1)
        self.assertTrue(collector.closed)


if __name__ == "__main__":
    unittest.main()
