import http.client
import json
import socket
import ssl
import threading
from urllib.parse import urlsplit


class APIError(Exception):
    pass


DISCONNECTED = (http.client.RemoteDisconnected, http.client.CannotSendRequest,
                http.client.IncompleteRead, ConnectionResetError, BrokenPipeError,
                ConnectionAbortedError, ssl.SSLEOFError)


class Client:
    """接続をスレッドごとに再利用。GET以外・redirect・レスポンス本文のログ出力なし。"""

    def __init__(self, config, token):
        if not token or any(ord(c) < 33 or ord(c) > 126 for c in token):
            raise ValueError("API tokenの値が空、または形式が不正です。")
        self.config = config
        self._authorization = f"PVEAPIToken={config.token_id}={token}"
        self._context = ssl.create_default_context(cafile=config.ca_file)
        self._local = threading.local()
        self._connections = []
        self._lock = threading.Lock()

    def _connection(self, endpoint):
        if not hasattr(self._local, "connections"):
            self._local.connections = {}
        if endpoint not in self._local.connections:
            url = urlsplit(endpoint)
            conn = http.client.HTTPSConnection(url.hostname, url.port,
                                               timeout=self.config.timeout, context=self._context)
            self._local.connections[endpoint] = conn
            with self._lock:
                self._connections.append(conn)
        return self._local.connections[endpoint]

    def get(self, endpoint, path):
        # サーバー側がidle接続を閉じた場合だけ、読み取りGETを1回再試行する。
        # 認証・TLS検証・タイムアウト・JSONエラーは再試行しない。
        for attempt in range(2):
            try:
                return self._get_once(endpoint,path)
            except DISCONNECTED:
                if attempt:
                    raise APIError("API接続が切断されました。次の周期で再取得します。") from None

    def _get_once(self, endpoint, path):
        conn = self._connection(endpoint)
        try:
            conn.request("GET", "/api2/json" + path,
                         headers={"Authorization": self._authorization, "Accept": "application/json"})
            response = conn.getresponse()
            # 非成功レスポンスの本文にtoken等が反射されても表示しない。
            if response.status != 200:
                status = response.status
                conn.close()
                if status in (401, 403):
                    raise APIError(f"HTTP {status}: tokenまたは読み取り権限を確認")
                raise APIError(f"HTTP {status}: API取得失敗")
            raw = response.read(4 * 1024 * 1024 + 1)
            if len(raw) > 4 * 1024 * 1024:
                raise APIError("API応答が上限を超過")
            payload = json.loads(raw)
            if not isinstance(payload, dict) or "data" not in payload:
                raise APIError("API応答の形式が不正")
            return payload["data"]
        except ssl.SSLCertVerificationError:
            conn.close()
            raise APIError("TLS検証失敗: 公開CA証明書と接続先の名前を確認") from None
        except (TimeoutError, socket.timeout):
            conn.close()
            raise APIError("APIタイムアウト") from None
        except APIError:
            conn.close()
            raise
        except DISCONNECTED:
            conn.close()
            raise
        except (OSError, http.client.HTTPException, ValueError, TypeError):
            conn.close()
            raise APIError("API接続失敗または不正なJSON応答") from None

    def close(self):
        with self._lock:
            for conn in self._connections:
                conn.close()
