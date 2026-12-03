# pvescope

[English](README.md) | 日本語

Python と `curses` で作られた、Proxmox VE 向けの読み取り専用ターミナル UI です。

> **配布ミラーについて。** このリポジトリはリリース用の配布ミラーです。開発は
> 非公開の upstream リポジトリで行っています。Issue は受け付けますが、コード
> の変更は upstream に取り込んだうえで次回リリースに反映します。Git 履歴は
> 開発履歴ではなく、リリース時点のスナップショットです。各リリースには
> `.pvescope-release.json` が含まれ、元のコミットと各ファイルの SHA-256 を
> 記録します。

## 概要

`pvescope` は Proxmox VE の API へ HTTPS で直接接続し、クラスタノードと、
その上で動作する仮想マシン・コンテナの現在値を表示します。現在値は既定で
2 秒ごとに更新され、監視だけを目的としています。ゲストの起動・停止・移動・
設定変更は行いません。

Python の標準ライブラリだけで動作します。Proxmox のノードやゲストへ
エージェントや追加パッケージを入れる必要はなく、ゲストへ SSH 接続することも
ありません。

## 機能

- HTTP の `GET` だけを使う読み取り専用動作。
- クラスタの状態と quorum、ノードごとの CPU・メモリ・swap・ストレージ使用率。
- VM / LXC 一覧と、CPU・メモリ、VM のネットワーク・ディスク I/O。
- 選択したゲストと配置先ストレージの詳細表示。
- 名前・VMID・ノード名による検索、ID / CPU / メモリ / 名前による並べ替え、
  ノードによる絞り込み。
- 48 列から使えるレスポンシブなレイアウト。
- 専用 CA 証明書に対応した TLS 検証。検証を無効化するモードはありません。
- 非表示入力、環境変数、権限を検査する token ファイルによる認証。
- 部分障害時は直前の値を保持して `STALE` と表示し、0 として扱いません。

## デモ

既定では、`--demo` は `config.example.toml` を使い、`config.local.toml` を
読み取りません。デモのノードとゲストは固定の架空データで、`[nodes]` の設定に
よって変わりません。ネットワークへ接続せず、token ファイルやその他の認証情報
も読み取りません。

```bash
./bin/pvescope --demo          # 対話 TUI
./bin/pvescope --demo --once   # テキストを 1 回出力して終了
```

`--demo --once` は、非対話環境で起動確認したいときに便利です。

`./bin/pvescope --demo --once` の出力例:

```text
 pvescope  Proxmox VE    DEMO - SYNTHETIC DATA   2s
 Nodes 4/4 fresh   Quorum OK   Fetch 20ms
 CPU [||||||||||                             ] 26.6%  RAM [|||||||||||||||||||||                   ] 36.6G/69.0G (fresh nodes only)
 NODES   CPU / MEMORY (host)    SWAP / DSK(max) / LOAD
 pve1       ONLINE   CPU [||||             ] 25.3% MEM [||||||            ]   5.2G/15.0G  swap     0B DSK 53.3% load  2.02 -
 pve2       ONLINE   CPU [|||||            ] 31.7% MEM [||||||||          ]   6.7G/15.0G  swap     0B DSK 53.3% load  2.54 -
 pve3       ONLINE   CPU [|||||            ] 29.2% MEM [||||||||||        ]   4.4G/8.0G   swap     0B DSK 53.3% load  2.34 -
 pve4       ONLINE   CPU [|||              ] 20.1% MEM [||||||||||||      ]  20.2G/31.0G  swap     0B DSK 53.3% load  1.61 _
 VMs 10  sort:cpu desc  node:all  /
  ID    NAME                   NODE        STATE    CPU%                 MEM(host)/MAX              RX/s    TX/s    READ/s  WRITE/s
> 108   demo-home              pve2        RUN      [||         ]  18.0% [|||||     ]   2.0G/4.0G        --      --      --      --
  102   demo-cache             pve1        RUN      [||         ]  17.8% [|||||     ]   2.0G/4.0G        --      --      --      --
  101   demo-db                pve4        RUN      [||         ]  15.8% [|||||     ]   2.0G/4.0G        --      --      --      --
  109   demo-app               pve4        RUN      [||         ]  14.7% [|||||     ]   2.0G/4.0G        --      --      --      --
  107   demo-ci                pve2        RUN      [||         ]  14.0% [|||||     ]   2.0G/4.0G        --      --      --      --
  103   demo-worker            pve1        RUN      [|          ]  12.7% [|||||     ]   2.0G/4.0G        --      --      --      --
  100   demo-web               pve1        RUN      [|          ]   8.4% [|||||     ]   2.0G/4.0G        --      --      --      --
  104   demo-media             pve2        RUN      [|          ]   5.1% [|||||     ]   2.0G/4.0G        --      --      --      --
  105   demo-lab               pve3        STOP     [           ]   0.0% [          ]     0B/4.0G        --      --      --      --
  106   demo-win               pve3        STOP     [           ]   0.0% [          ]     0B/4.0G        --      --      --      --
...
 1-10/10 VMs | DEMO / synthetic
 1: ID  2: CPU  3: Memory  4: Name  | Same key / r: reverse order
 j/k: select  /: search  s: sort  n: node  Enter: details
 r: reverse  h: help  c: clear  q: quit | portrait: compact / landscape: more
```

完全な出力例: [`docs/demo.txt`](docs/demo.txt)。

## 動作要件

- Python 3.11 以降。
- `curses`。Linux と macOS では Python 標準ライブラリに含まれます。
- UTF-8 を使う端末（例: `xterm-256color`）。48 列 × 12 行から表示できます。
- Linux または macOS。Windows は非対応です。
- `pvescope` を実行するマシンから、Proxmox VE の API（ポート 8006）への
  ネットワーク到達性。
- 実機監視を行う場合は、API アクセスを有効にした Proxmox VE クラスタ。

## クイックスタート

```bash
git clone https://github.com/MoriTomo1229/pvescope.git
cd pvescope
./bin/pvescope --demo
./bin/pvescope --version
```

実機のクラスタへ接続する場合は、サンプル設定をコピーして編集します。

```bash
cp config.example.toml config.local.toml
# config.local.toml を編集する: ノード URL、token_id、必要なら ca_file / token_file
./bin/pvescope
```

`config.local.toml` は Git の管理対象外です。コミットしないでください。

## Proxmox VE 側の準備

`pvescope` 専用の API ユーザーと API token を用意してください。監視システムや
他のツールが使っている token を流用せず、API ユーザーに Linux のログイン
アカウントも作りません。

1. Proxmox VE の認証領域に、API 用ユーザーを作成します（例:
   `pvescope@pve`）。Linux のログインやシェルは不要です。token 認証では
   ユーザーのパスワードを使いません。
2. **Datacenter > Permissions > Add > User Permission** で権限を追加します。
   Path は `/`、User は `pvescope@pve`、Role は `PVEAuditor`、Propagate を
   有効にします。
3. **Datacenter > Permissions > API Tokens > Add** で token を作成します。
   ユーザーを選び、token ID を入力し（例: `readonly`）、**Privilege
   Separation** を有効にします。token の secret は作成時に一度だけ表示
   されます。
4. **Datacenter > Permissions > Add > API Token Permission** で token の
   権限を追加します。Path は `/`、Token は `pvescope@pve!readonly`、Role は
   `PVEAuditor`、Propagate を有効にします。
5. token の secret はパスワード管理ツールなどの安全な場所へ保管します。
   チャット、リポジトリ、シェルの引数、設定ファイルへ貼り付けないでください。

`PVEAuditor` はユーザーと token の両方へ付与します。Privilege Separation を
有効にすると、token の実効権限はユーザーと token の両方の権限で制限されます。
`PVEAuditor` は Proxmox VE 組み込みの読み取り専用監査ロールで、電源操作や
設定変更はできません。

`pvescope` がユーザー、token、ACL を自動作成することはありません。ユーザーが
無効化・期限切れになった場合や、token が失効した場合は、認証エラーで取得が
止まります。

## 設定

`config.example.toml` がテンプレートです。`config.local.toml` へコピーし、
クラスタに合わせて値を変更してください。`config.local.toml` は Git の管理
対象外です。

```toml
token_id = "pvescope@pve!readonly"
# token_file = "/path/to/token"   # 任意
interval = 2.0
timeout = 2.0
discovery_interval = 15.0
ca_file = ""                      # 空: OS の信頼ストアを使う
expected_offline = []

[nodes]
pve1 = "https://pve1.example.com:8006"
pve2 = "https://pve2.example.com:8006"
```

- `token_id`: `user@realm!tokenid` 形式の Proxmox VE token 識別子です。
  秘密情報ではありませんが、作成した token と一致させる必要があります。
- `token_file`: token の secret を格納したファイルのパス（任意）。token の
  値そのものを TOML ファイルへ書かないでください。
- `interval`: 現在値の更新間隔（秒）。既定は 2.0 です。
- `timeout`: 1 リクエストのタイムアウト（秒）。既定は 2.0 です。
- `discovery_interval`: クラスタ・ゲスト一覧とストレージ容量の更新間隔
  （秒）。既定は 15.0 です。
- `ca_file`: PEM 形式の CA 証明書または証明書バンドルのパス。相対パスは
  設定ファイルからの相対パスとして解決されます。空の場合は OS の信頼
  ストアを使います。
- `expected_offline`: 意図的に停止しているノード名の一覧です。該当ノードは
  `EXPECTED` と表示され、online なら通常どおり監視されます。
- `[nodes]`: Proxmox のノード名と API のベース URL の対応です。キーは
  Proxmox VE API が返すノード名と完全に一致させる必要があり、API のパスにも
  使われます。1 件以上必要です。URL のホスト名または IP アドレスは、TLS
  証明書に含まれる名前と一致させる必要があります。

`[nodes]` のキーには実際のノード名を指定します。`pve1` と `pve2` は、
Proxmox VE の **Datacenter > Nodes** に表示される名前に置き換えてください。

```toml
[nodes]
pve1 = "https://pve1.example.com:8006"
pve2 = "https://pve2.example.com:8006"
```

ノードが表示されない場合は、`[nodes]` のキーが Proxmox VE のノード名と一致
しているか、token に `Sys.Audit` 権限があるかを確認してください。

### token の取得元

`pvescope` は次の順で token を探します。

1. 環境変数 `PVESCOPE_TOKEN`。旧名の `PVETOP_TOKEN` も受け付けます。
2. 設定の `token_file` が指すファイル。
3. 起動時の非表示入力。

`token_file` を設定しているのに読み取りや検証に失敗した場合は、非表示入力へ
黙って切り替えず、起動エラーになります。`--demo` はどの token 取得元も
読みません。

非対話で使う場合は、シェル履歴に値を残さず環境変数を渡せます。

```bash
read -rsp 'API token: ' PVESCOPE_TOKEN
printf '\n'
export PVESCOPE_TOKEN
./bin/pvescope --once
unset PVESCOPE_TOKEN
```

token は HTTP の `Authorization` ヘッダーで送信します。URL には含めず、
`pvescope` がログへ書き出すこともありません。

### コマンドラインオプション

```text
-h, --help          ヘルプを表示して終了
--version           バージョンを表示して終了
--config PATH       別の TOML 設定ファイルを使う
--demo              架空データを使う。通信・認証なし
--once              1 回取得してテキスト出力し、終了
--no-color          色を使わない
```

`--once` の終了コードは、成功が 0、取得・権限・応答形式のエラーが 1、
起動設定のエラーが 2 です。停止中のゲストは取得エラーとして扱いません。
`expected_offline` のノード上のゲストは `host down` と表示されますが、
`--once` を失敗させません。意図せず offline になったノードは失敗扱いです。

## TLS と CA 証明書

Proxmox VE は独自 CA を使うことがあります。その場合は公開 CA 証明書
（例: `/etc/pve/pve-root-ca.pem`）だけを `pvescope` の実行環境へコピーし、
`ca_file` にそのパスを指定します。CA の秘密鍵やその他の秘密鍵はコピーしないで
ください。

証明書に含まれるホスト名または IP アドレスは、`[nodes]` の接続先と一致させる
必要があります。公開 CA が発行した証明書を使う場合は、`ca_file` を空にして
OS の信頼ストアを使います。

TLS 検証は常に有効です。証明書検証やホスト名検証を無効化するオプションは
ありません。token は API 要求のためにメモリ上に保持されますが、アプリが
ディスクへ書き出すことはありません。

## token ファイル

token ファイルの利用は任意です。使う場合は次の条件を満たしてください。

- 通常ファイルであること。
- `pvescope` を実行するユーザーが所有していること。
- そのユーザーだけが読める権限（`0400` または `0600`）であること。
- リポジトリの外に置くか、少なくとも Git の管理対象外にすること。

ファイルには token の secret を書きます。token ID は設定の `token_id` に
書きます。`pvescope` は symlink、FIFO、他のユーザーが所有するファイル、
グループまたはその他のユーザーに読み取りを許すファイルを拒否します。
token ファイルを書き出すこともありません。

パスワード管理ツールや安全なエディタでファイルを作成し、所有者と権限を
確認してください。

```bash
ls -l /path/to/token
```

token をコマンドライン引数で渡したり、ファイルをコミットしたりしないで
ください。

## キーバインド

| キー | 操作 |
| --- | --- |
| `j` / `k`、上下矢印 | 選択を移動。表示範囲を超えると一覧をスクロール |
| Enter / `d` | 選択したゲストと配置先ストレージの詳細を表示 |
| `/` | 名前、VMID、ノード名で検索。Enter で確定 |
| `s` | CPU、メモリ、ID、名前の並べ替えを順に切り替え |
| `1` / `2` / `3` / `4` | ID / CPU / メモリ / 名前で並べ替え。同じキーを再度押すと昇順・降順を反転 |
| `r` | 現在の並べ替えの昇順・降順を反転 |
| `n` | ノードで絞り込み |
| `c` / Esc | 検索とノード絞り込みを解除 |
| `h` / `?` | ヘルプ |
| `q` | 終了。検索入力中は `q` を検索文字として扱う |

CPU とメモリは使用量の多い順、ID と名前は昇順から始まります。並べ替えキーを
もう一度押すか `r` を押すと、向きが反転します。画面下部には並べ替えキーが、
見出しには現在の項目と向きが常に表示されます。メモリの並べ替えは使用率では
なくホスト側のバイト数を使い、欠測値は昇順・降順とも末尾に置きます。

## 動作の仕組み

`pvescope` は Proxmox VE の API へ HTTPS で直接接続します。ノードやゲストへ
エージェントを導入せず、ゲストへ SSH 接続せず、書き込み要求も行いません。
HTTP は `GET` だけを使い、`POST`、`PUT`、`DELETE`、`PATCH` は使いません。

- **起動時:** 到達できるノードからクラスタ状態、quorum、ゲスト一覧を取得
  します。その後、ノードとゲストの現在値を各ノードへ直接要求します。
- **更新:** 現在値は既定で 2 秒ごとに更新します。クラスタ・ゲスト一覧と
  ストレージ容量は 15 秒ごとに更新します。要求を積み重ねず、現在の収集が
  終わってから次を開始します。最大 6 要求を並列実行し、HTTPS 接続を再利用
  します。
- **再試行:** サーバーが再利用中の keep-alive 接続を閉じた場合は、冪等な
  読み取り `GET` を新しい接続で 1 回だけ再試行します。認証エラー、証明書
  エラー、タイムアウト、不正な JSON は再試行しません。
- **TLS:** 証明書とホスト名の検証は常に有効です。
- **エラー:** レスポンス本文や低レベルの例外詳細は、UI にもログにも表示
  しません。
- **部分障害:** 直前の値を保持して `STALE` と表示し、全体の使用率から除外
  します。一度も取得できていない値は `NO DATA` または `WAIT` と表示します。
  ノードが明示的に offline と報告した状態と、到達できない状態は区別します。

### 値の意味

- ノード CPU はホスト全体、ゲスト CPU は割り当てられた vCPU 全体を 100% と
  します。
- 全体 CPU は、新しい値を取得できた online ノードの論理 CPU 数で加重平均
  します。全体 RAM も、新しい値を取得できた online ノードだけを合計します。
  `Nodes n/N fresh` は集計に参加したノード数を示します。欠測ノードを 0% と
  して扱うことはありません。
- 一覧のゲスト `MEM` は Proxmox の `memhost`（ホスト側 cgroup メモリ）です。
  詳細の `Guest MEM` は `mem` で、ゲスト側の報告や ballooning に依存します。
- `DSK` は、そのノードで利用可能なストレージのうち最も高い使用率です。容量は
  合算せず、`local` や `local-lvm` のような同名ストレージもノードごとに扱い
  ます。
- ネットワークとディスク I/O は、累積カウンタの差分から求めた毎秒値です。
  初回、カウンタの巻き戻り、ゲストの再起動・移動の直後は `--` になります。
- Proxmox は独自の周期で CPU 値を集計します。表示値が厳密に直近 2 秒の平均で
  ある保証はなく、最初の値が 0 になる場合もあります。
- 1 回の収集が 2 秒を超えても要求を積み重ねず、収集が終わってから次の周期を
  開始します。

## 制約

- TUI のラベルは英語です。CLI の `--help` とエラーメッセージは v0.1.x では
  日本語です。ドキュメントは英語と日本語で提供します。
- 詳細ペイン（`Enter` / `d`）の表示には、端末の高さが 22 行以上必要です。
  それ未満ではキーを押しても表示は変わりません。
- Linux と macOS に対応します。Windows は非対応です。主な検証対象は Linux
  で、macOS は CI の対象外です。
- 読み取り専用です。ゲストの起動・停止・移動・設定変更はできず、コンソール
  機能もありません。
- `pvescope` は PyPI で配布していません。ソースチェックアウトから実行します。
- 実機監視には到達可能な Proxmox VE API が必要です。オフラインで使えるのは
  デモモードだけです。
- API だけを監視します。物理ディスクの SMART、サービスの疎通、ゲスト内部の
  状態は確認しません。
- API から取得する CPU 値は、Proxmox 側の集計周期やワーカーの影響を受けます。
  最初の CPU 値が 0 になる場合があります。
- 端末は 48 列 × 12 行以上が必要です。それより狭い端末では正しく表示できない
  場合があります。
- 終了時に、実行中の読み取り要求の完了を短く待つ場合があります。
- ユーザー、token、ACL、CA ファイルは手動で準備する必要があります。
  アプリケーションはこれらを管理しません。

## セキュリティ

- `PVEAuditor` だけを持つ専用の API ユーザーと token を使ってください。他の
  監視ツールの認証情報を流用しないでください。
- `config.local.toml`、token ファイル、秘密鍵を Git へ入れないでください。
  同梱の `.gitignore` は一般的な名前を除外しますが、公開前に必ず `git status`
  を確認してください。
- token を URL、コマンドライン引数、スクリーンショット、ログ、公開 Issue へ
  書かないでください。
- token ファイルは本人所有で、権限は `0400` または `0600` にしてください。
  `pvescope` は symlink、FIFO、他の所有者、グループ・その他のユーザーが読める
  ファイルを拒否します。
- TLS 検証は無効化できません。検証を弱める代わりに、独自 CA は `ca_file` で
  指定してください。
- `--demo` は認証情報を読まず、ネットワークへも接続しません。
- token が漏えいした場合は、Proxmox VE 側で直ちに失効・再発行し、監査ログを
  確認してください。
- セキュリティ上の問題は公開 Issue ではなく、[SECURITY.md](SECURITY.md) に
  従って GitHub Security Advisories で報告してください。

## 開発とテスト

追加の Python パッケージは使いません。リポジトリのルートで次を実行します。

```bash
python3 -m unittest discover -s tests -v
python3 main.py --demo --once
python3 -m compileall -q .
```

単体テストはループバック HTTPS サーバーと一時的なテスト証明書を使うため、
実際のクラスタや実際の認証情報は不要です。GitHub Actions では Python 3.11 と
3.12 で同じチェックを実行します。検証記録は
[validation.md](validation.md) にあります。

任意の端末スモークテストには `tmux` を使います。

```bash
python3 tests/smoke_terminal.py
```

コードを変更するときは読み取り専用の設計を維持してください。書き込み系の
HTTP メソッドを追加せず、TLS 検証を無効化せず、新しい挙動にはテストを追加
してください。貢献の手順は [CONTRIBUTING.md](CONTRIBUTING.md) を参照して
ください。

## 類似プロジェクトと商標

`pvetop` という名前の無関係なプロジェクト
[berocorpdotnet/pvetop](https://github.com/berocorpdotnet/pvetop) は、Go で
実装された Proxmox VE 向けターミナル UI です。本プロジェクトは `pvescope` と
いう名前の Python/`curses` による独立した読み取り専用監視の実装で、コードを
共有していません。旧作業名 `pvetop` は、このプロジェクトとの混同を避けるため
変更しました。

Proxmox VE は Proxmox Server Solutions GmbH の商標です。本プロジェクトは
非公式であり、Proxmox Server Solutions GmbH と提携しておらず、承認や後援も
受けていません。

## コントリビューション

Issue は歓迎します。このリポジトリは配布ミラーであるため、Pull Request は
レビューしても、変更を upstream へ取り込んでから次回リリースに反映する場合が
あります。詳細は [CONTRIBUTING.md](CONTRIBUTING.md) を参照してください。

## ライセンス

MIT。詳細は [LICENSE](LICENSE) を参照してください。
