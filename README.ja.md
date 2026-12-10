# pvescope

[English](README.md) | 日本語

Python と `curses` で作られた、Proxmox VE 向けの読み取り専用 TUI です。

> **配布ミラーについて**
> このリポジトリはリリース用の配布ミラーです。
> 開発は非公開の upstream リポジトリで行っています。
> Git 履歴は開発履歴ではなく、リリース時点のスナップショットです。
> 各リリースには `.pvescope-release.json` が含まれ、元のコミットと各ファイルの SHA-256 ハッシュを記録します。

## 概要

`pvescope` は Proxmox VE の API へ HTTPS で直接接続し、クラスタノードと、その上で動作する仮想マシンやコンテナの現在値を表示します。
現在値は既定で 2 秒ごとに更新されます。
監視だけを目的としており、ゲストの起動、停止、移動、設定変更は行いません。

Python の標準ライブラリだけで動作します。
Proxmox のノードやゲストへエージェントや追加パッケージを入れる必要はなく、ゲストへ SSH 接続することもありません。

## 機能

- HTTP の `GET` だけを使う読み取り専用動作。
- クラスタの状態と quorum、ノードごとの CPU、メモリ、swap、最も高いストレージ使用率、および横幅に応じたロード値の表示。
- VM と LXC の一覧表示（CPU、メモリ、VM のネットワークとディスク I/O）。
- 選択したゲストと配置先ストレージの詳細表示。
- 名前、VMID、ノード名による検索、ID / CPU / メモリ / 名前での並べ替え、ノードによる絞り込み。
- 48 列 × 12 行から使えるレスポンシブなレイアウト。
- 独自 CA 証明書に対応した常時有効の TLS 検証（検証を無効化するモードはありません）。
- 環境変数、権限を検査する token ファイル、非表示入力による認証。
- 部分障害時は直前の値を保持して `STALE` と表示し、0 として扱わない設計。

## デモ

既定では、`--demo` は `config.example.toml` を使い、`config.local.toml` を読み取りません。
デモの収集データは固定の架空データであり、ネットワークへ接続せず、token ファイルやその他の認証情報も読み取りません。
ただし、明示的に `--config PATH` を付けた場合は、そのファイルの `[nodes]` の名前がノード絞り込みや見出しに表示されることがあります。
共有用の出力には既定のデモ設定を使ってください。

```bash
./bin/pvescope --demo          # 対話 TUI
./bin/pvescope --demo --once   # テキストを 1 回出力して終了
```

`./bin/pvescope --demo --once` は、非対話環境で起動を確認したいときに使えます。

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

完全な出力例は [`docs/demo.txt`](docs/demo.txt) にあります。

## 動作要件

- Python 3.11 以降。
- `curses`（Linux と macOS では Python 標準ライブラリに含まれます）。
- UTF-8 を使う端末（例: `xterm-256color`）。48 列 × 12 行から表示でき、詳細ペインの表示には高さ 22 行以上が必要です。
- Linux または macOS。Windows は非対応です。主な検証対象は Linux であり、macOS は CI の対象外です。
- 実機監視を行う場合は、API アクセスを有効にした Proxmox VE クラスタと、実行マシンからポート 8006 へのネットワーク到達性。

## クイックスタート

```bash
git clone https://github.com/MoriTomo1229/pvescope.git
cd pvescope
./bin/pvescope --demo
./bin/pvescope --version
```

`./bin/pvescope --version` は現在のバージョン（`pvescope 0.1.0`）を表示します。

実機のクラスタへ接続する場合は、テンプレート設定をコピーして編集します。

```bash
cp config.example.toml config.local.toml
# config.local.toml を編集する: [nodes] の名前と URL、token_id、必要なら ca_file / token_file
./bin/pvescope
```

`config.local.toml` は Git 管理外です。
コミットしないでください。

## Proxmox VE 側の準備

`pvescope` 専用の API ユーザーと API token を用意してください。
他の監視システムやツールで使っている token は流用せず、API ユーザーに Linux のログインアカウントも作りません。

1. Proxmox VE の認証領域に API 用ユーザーを作成します（例: `pvescope@pve`）。Linux のログインやシェルは不要で、token 認証ではユーザーのパスワードを使いません。
2. **Datacenter > Permissions > Add > User Permission** で権限を追加します。Path に `/`、User に `pvescope@pve`、Role に `PVEAuditor` を指定し、Propagate を有効にします。
3. **Datacenter > Permissions > API Tokens > Add** で token を作成します。作成したユーザーを選び、token ID（例: `readonly`）を入力して **Privilege Separation** を有効にします。token secret は作成時に一度だけ表示されます。
4. **Datacenter > Permissions > Add > API Token Permission** で token の権限を追加します。Path に `/`、Token に `pvescope@pve!readonly`、Role に `PVEAuditor` を指定し、Propagate を有効にします。
5. token secret はパスワード管理ツールなどの安全な場所へ保管します。TOML ファイル、URL、コマンドライン引数、ログ、Issue には書かないでください。

Privilege Separation を有効にすると、token の実効権限はユーザーと token の両方の権限で制限されるため、`PVEAuditor` は両方へ付与します。
`PVEAuditor` は Proxmox VE 組み込みの読み取り専用監査ロールであり、電源操作や設定変更はできません。

`pvescope` はユーザー、token、ACL を自動作成しません。
ユーザーが無効化や期限切れになった場合、または token が失効した場合は、認証エラーで取得が止まります。

## 設定

`config.example.toml` がテンプレートです。
`config.local.toml`（Git 管理外）へコピーし、クラスタに合わせて編集してください。

```toml
token_id = "pvescope@pve!readonly"
# token_file = "~/.config/pvescope/api-token"   # 任意
interval = 2.0
timeout = 2.0
discovery_interval = 15.0
ca_file = ""                                    # 空: OS の信頼ストアを使う
expected_offline = []

[nodes]
pve1 = "https://pve1.example.com:8006"
pve2 = "https://pve2.example.com:8006"
pve3 = "https://pve3.example.com:8006"
pve4 = "https://pve4.example.com:8006"
```

- `token_id`: `user@realm!tokenid` 形式の Proxmox VE token 識別子です（既定: `pvescope@pve!readonly`）。秘密情報ではありませんが、作成した token と一致させる必要があります。
- `token_file`: token secret を格納したファイルのパス（任意）。`~` を展開し、相対パスは設定ファイルのあるディレクトリ基準で解決します。token の値そのものは TOML ファイルへ書かないでください。
- `interval`: 現在値の更新間隔（秒）。既定は `2.0`、指定範囲は `1`〜`60` です。
- `timeout`: 1 リクエストのタイムアウト（秒）。既定は `2.0`、指定範囲は `0.2`〜`15` です。
- `discovery_interval`: クラスタ一覧、quorum、ゲスト一覧、ストレージ容量の更新間隔（秒）。既定は `15.0`、指定範囲は `5`〜`300` です。
- `ca_file`: PEM 形式の公開 CA 証明書または証明書バンドルのパス。`~` を展開し、相対パスは設定ファイルのあるディレクトリ基準で解決します。空の場合は OS の信頼ストアを使います。
- `expected_offline`: 意図的に停止しているノード名の一覧（`[nodes]` に定義済みの名前のみ）。該当ノードは `EXPECTED` と表示され、online なら通常どおり監視されます。
- `[nodes]`: Proxmox のノード名と API ベース URL（`https://ホスト:ポート`）の対応です。1 件以上 32 件以下で指定します。キーは Proxmox VE API が返すノード名（**Datacenter > Nodes** に表示される名前）と完全に一致させる必要があり、API パスにも使われます。例の `pve1`〜`pve4` は実際のノード名へ置き換えてください。URL のホスト名または IP アドレスは、TLS 証明書に含まれる名前と一致させる必要があります。

未対応のキーを含む設定ファイルは起動エラーになります。
ノードが表示されない場合は、`[nodes]` のキーが Proxmox VE のノード名と一致しているか、ユーザーと token に `PVEAuditor`（`Sys.Audit` を含む読み取り権限）が付与されているかを確認してください。

### token の取得元

`pvescope` は次の順で token secret を探します。

1. 空でない環境変数 `PVESCOPE_TOKEN`（正式）。
2. 空でない旧名の環境変数 `PVETOP_TOKEN`。
3. 設定の `token_file` で指定したファイル。
4. 起動時の非表示入力（標準入力と標準エラーの両方が TTY のときのみ）。

空でない `PVESCOPE_TOKEN` または旧名 `PVETOP_TOKEN` が設定されている場合は、`token_file` を開きません。
`token_file` が取得元として選ばれたときに読み取りや検証に失敗した場合は、非表示入力へ黙って切り替えず起動エラーになります。
環境変数も `token_file` も未設定で、標準入力と標準エラーの両方が TTY でない場合も起動エラーになります。
`--demo` はどの token 取得元も読みません。

手動で対話的に `--once` を試す場合は、シェル履歴に値を残さず環境変数へ渡せます。
無人実行では、事前に環境変数または `token_file` を設定してください。

```bash
read -rsp 'API token: ' PVESCOPE_TOKEN
printf '\n'
export PVESCOPE_TOKEN
./bin/pvescope --once
unset PVESCOPE_TOKEN
```

token は HTTP の `Authorization` ヘッダーで送信します。
URL には含めず、`pvescope` がログやディスクへ書き出すこともありません。

### コマンドラインオプション

```text
-h, --help          使い方を表示して終了
--version           バージョンを表示して終了
--config PATH       別の TOML 設定ファイルを使う
--demo              架空データを使う。通信・認証なし
--once              1 回取得してテキスト出力し、終了
--no-color          色を使わない（NO_COLOR 環境変数でも有効）
```

`--once` の終了コードは、成功が `0`、取得・権限・応答形式のエラーが `1`、起動設定のエラーが `2` です。
停止中のゲストは取得エラーにしません。
意図せず offline になっているノード上にゲストがある場合、`--once` は `1` で失敗します。
ゲストがいない offline ノード自体は収集エラーではないため、`--once` が `0` を返す場合があります（ノード単位の状態は `OFFLINE` 表示で確認します）。
また、`--once` は 132×40 の固定サイズで描画するため、ノード数が多いと `+N nodes (increase terminal height)` のような案内とともにノード行が省略されることがあります。
そのため、ゲストがいない offline ノードは `--once` の出力に表示されない場合があり、終了コードも `0` のままになることがあります。
`expected_offline` に指定したノードが offline のときはノードに `EXPECTED` と表示され、配下のゲストは取得されずに初回出力では `WAIT` と表示されることがありますが、`--once` は失敗しません。

## TLS と CA 証明書

Proxmox VE は独自 CA を使う場合があります。
その場合は公開 CA 証明書（例: `/etc/pve/pve-root-ca.pem`）だけを `pvescope` の実行環境へコピーし、`ca_file` にパスを指定してください。
CA の秘密鍵やその他の秘密鍵はコピーしないでください。

証明書に含まれるホスト名または IP アドレスは、`[nodes]` に書いた接続先と一致させる必要があります。
公開 CA が発行した証明書を使う場合は、`ca_file` を空にして OS の信頼ストアを使います。

TLS の証明書検証とホスト名検証は常に有効です。
検証を無効化するオプションはありません。

## token ファイル

token ファイルの利用は任意です。
使う場合は次の条件をすべて満たしてください。

- 通常ファイルであること。
- `pvescope` を実行するユーザー本人が所有していること。
- 権限が `0400` または `0600` であること。
- リポジトリの外に置くか、少なくとも Git の管理対象外にすること。

ファイルには token secret だけを書き、token ID は設定ファイルの `token_id` に書きます。
`pvescope` は symlink、FIFO、他人所有のファイル、グループまたはその他のユーザーが読めるファイルを拒否します。
また、`pvescope` が token ファイルを書き出すことはありません。

パスワード管理ツールや安全なエディタでファイルを作成したあと、所有者と権限を確認してください。

```bash
ls -l /path/to/token
```

token をコマンドライン引数で渡したり、token ファイルをコミットしたりしないでください。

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

CPU とメモリは使用量の多い順（降順）、ID と名前は昇順から始まります。
同じ並べ替えキーをもう一度押すか `r` を押すと向きが反転します。
画面下部には並べ替えキー、見出しには現在の項目と向きが常に表示されます。
メモリの並べ替えは使用率ではなく一覧の `MEM` と同じ値（ホスト側の `memhost` のバイト数、`memhost` がない場合は `mem`）を使い、欠測値は昇順・降順とも末尾に置きます。
詳細ペイン（`Enter` / `d`）の表示には、端末の高さが 22 行以上必要です。

## 動作の仕組み

`pvescope` は Proxmox VE の API へ HTTPS で直接接続します。
ノードやゲストへのエージェント導入、ゲストへの SSH 接続、書き込み要求は行いません。
HTTP は `GET` だけを使い、`POST`、`PUT`、`DELETE`、`PATCH` は使いません。
HTTP リダイレクトも追従しません。

- **起動時:** 到達できるノードからクラスタ状態、quorum、ゲスト一覧を取得します。その後、ノードと実行中ゲストの現在値を各ノードへ直接要求します。
- **更新:** 現在値は `interval`（既定 2 秒）ごと、クラスタ・ゲスト一覧、quorum、ストレージ容量は `discovery_interval`（既定 15 秒）ごとに更新します。要求を積み重ねず、現在の収集が終わってから次の周期に入ります。最大 6 要求を並列実行し、HTTPS 接続を再利用します。
- **再試行:** 接続が閉じた場合（再利用中の keep-alive 接続を含む）や `IncompleteRead` など所定の切断系エラーを検出した場合に、読み取り専用の `GET` を新しい接続で 1 回だけ再試行します。認証エラー、証明書エラー、タイムアウト、不正な JSON、その他の応答エラーは再試行しません。
- **TLS:** 証明書とホスト名の検証は常に有効です。
- **エラー:** レスポンス本文や低レベルの例外詳細は、UI にもログにも表示しません。
- **部分障害:** 直前の値を保持して `STALE` と表示し、全体集計から除外します。一度も取得できていない値は `NO DATA` または `WAIT` と表示します。明示的に offline と報告されたノードと、到達できないノードは区別します。

### 値の意味

- ノード CPU はホスト全体、ゲスト CPU は割り当てられた vCPU 全体を 100% とします。
- 全体 CPU は、新しい値を取得できた online ノードの論理 CPU 数による加重平均です。全体 RAM も、新しい値を取得できた online ノードだけを合計します。`Nodes n/N fresh` は集計に参加したノード数を示し、欠測ノードを 0% として扱いません。
- 一覧のゲスト `MEM` は Proxmox の `memhost`（ホスト側 cgroup メモリ）で、`memhost` がない場合は `mem` を使います（メモリ順の並べ替えも同じ値を使います）。詳細ペインの `Guest MEM` は `mem` で、ゲスト側の報告や ballooning に依存します。
- `DSK` は、そのノードで利用可能なストレージのうち最も高い使用率です。容量は合算せず、`local` や `local-lvm` のような同名ストレージもノードごとに扱います。
- ネットワークとディスク I/O は累積カウンタの差分から求めた毎秒値です。初回、カウンタの巻き戻り、ゲストの再起動や移動の直後は `--` になります。
- Proxmox は独自の周期で CPU 値を集計するため、表示値が厳密に直近 2 秒の平均になるとは限らず、最初の値が 0 になる場合があります。
- 1 回の収集が更新間隔を超えても要求を積み重ねず、収集が終わってから次の周期を開始します。

## 制約

- TUI のラベルは英語です。v0.1.x では CLI のオプション説明とアプリ独自のエラーメッセージは日本語ですが、`argparse` が生成する見出しの一部は英語のままです。ドキュメントは英語と日本語で提供します。
- 詳細ペイン（`Enter` / `d`）の表示には、端末の高さが 22 行以上必要です。それ未満ではキーを押しても表示は変わりません。
- Linux と macOS に対応します。Windows は非対応です。主な検証対象は Linux で、macOS は CI の対象外です。
- 読み取り専用です。ゲストの起動、停止、移動、設定変更はできず、コンソール機能もありません。
- PyPI では配布していません。ソースチェックアウトから `./bin/pvescope` で実行します。
- 実機監視には到達可能な Proxmox VE API が必要です。オフラインで使えるのは `--demo` だけです。
- API だけを監視します。物理ディスクの SMART、サービスの疎通、ゲスト内部の状態は確認しません。
- API から取得する CPU 値は Proxmox 側の集計周期やワーカーの影響を受け、最初の値が 0 になる場合があります。
- 端末は 48 列 × 12 行以上が必要です。それより狭い端末では警告だけを表示します。
- 終了時、実行中の読み取り要求の完了を短く待つ場合があります。
- ユーザー、token、ACL、CA ファイルは手動で準備する必要があります。`pvescope` はこれらを管理しません。

## セキュリティ

- `PVEAuditor` だけを持つ専用の API ユーザーと token（Privilege Separation 有効）を使ってください。他の監視ツールの認証情報は流用しないでください。
- `config.local.toml`、token ファイル、秘密鍵を Git へ入れないでください。同梱の `.gitignore` で一般的なファイル名を除外していますが、公開前に `git status` を確認してください。
- token を TOML ファイル、URL、コマンドライン引数、スクリーンショット、ログ、公開 Issue へ書かないでください。
- token ファイルは本人所有の通常ファイルとし、権限を `0400` または `0600` にしてください。symlink、FIFO、他人所有、グループまたはその他のユーザーが読めるファイルは拒否されます。
- TLS 検証は無効化できません。独自 CA は `ca_file` で指定してください。
- `--demo` は認証情報を読まず、ネットワークへも接続しません。
- token が漏えいした場合は、Proxmox VE 側で直ちに失効・再発行し、監査ログを確認してください。
- セキュリティ上の問題は公開 Issue ではなく、[SECURITY.md](SECURITY.md) に従って GitHub Security Advisories で報告してください。

## 開発とテスト

追加の Python パッケージは不要ですが、テストの実行には Python 3.11 以降と、一時テスト証明書の生成に使う `openssl` コマンドが必要です。
リポジトリのルートで次を実行します。

```bash
python3 -m unittest discover -s tests -v
python3 main.py --demo --once
python3 -m compileall -q .
```

単体テストはループバック HTTPS サーバーと一時的なテスト証明書を使うため、実際のクラスタや認証情報は不要です。
GitHub Actions の CI では Python 3.11 と 3.12（Linux）で同じチェックを実行します。
v0.1.0 の検証記録（単体テスト 35 件を含む）は [validation.md](validation.md) にあります。

任意の端末スモークテストには `tmux` が必要です。

```bash
python3 tests/smoke_terminal.py
```

コードを変更するときは読み取り専用の設計を維持してください。
書き込み系の HTTP メソッドを追加せず、TLS 検証を無効化せず、新しい挙動にはテストを追加してください。

## ライセンス

MIT。詳細は [LICENSE](LICENSE) を参照してください。

Proxmox VE は Proxmox Server Solutions GmbH の商標です。
本プロジェクトは非公式であり、同社と提携しておらず、承認や後援も受けていません。
