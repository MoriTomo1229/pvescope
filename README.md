# pvescope

English | [日本語](README.ja.md)

A read-only terminal UI for Proxmox VE, written in Python with `curses`.

> **Distribution mirror.** This repository is a release mirror. Development
> takes place in a private upstream repository, so the Git history contains
> release snapshots rather than the full development history. Each release
> includes a `.pvescope-release.json` manifest recording the source commit and
> SHA-256 hashes for the released files.

## Overview

`pvescope` connects directly to the Proxmox VE API over HTTPS and displays
current metrics for cluster nodes, virtual machines, and LXC containers. By
default, it refreshes current values every two seconds. It is strictly
read-only: it never starts, stops, migrates, or reconfigures guests.

The tool uses only the Python standard library. It requires no agent or extra
packages on Proxmox nodes or guests, and makes no SSH connections to guests.

## Features

- Read-only monitoring using HTTP `GET` requests only.
- Cluster quorum status and per-node CPU, memory, swap, load, and highest
  storage utilization.
- VM and LXC list with CPU and memory usage, plus VM network and disk I/O
  rates.
- Detail pane for the selected guest and its node's storage usage.
- Interactive search by name, VMID, or node; sorting by ID, CPU, memory, or
  name; filtering by node.
- Responsive layout starting at 48 columns by 12 rows.
- Strict TLS certificate and hostname verification with support for a private
  CA certificate; there is no insecure mode.
- Token authentication via environment variable, permission-checked token file,
  or hidden prompt.
- Partial-failure handling that retains the last known value as `STALE` and
  excludes it from cluster totals instead of treating it as zero.

## Demo

Try `pvescope` without a cluster or credentials using `--demo`:

```bash
./bin/pvescope --demo          # interactive TUI
./bin/pvescope --demo --once   # one text snapshot, then exit
```

By default, `--demo` uses `config.example.toml`, ignores `config.local.toml`,
makes no network connections, and never reads token files or other
credentials. The collected demo node and guest data are fixed fictional data.
If you explicitly pass `--config PATH` with `--demo`, names from that file's
`[nodes]` table may appear in the node filter and heading; for shareable
output, use the default demo configuration. `--demo --once` is useful for
checking startup in a non-interactive environment.

Example output from `./bin/pvescope --demo --once`:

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

Full snapshot: [`docs/demo.txt`](docs/demo.txt).

## Requirements

- Python 3.11 or newer.
- `curses` (included in the Python standard library on Linux and macOS).
- Linux or macOS. Windows is not supported. Linux is the primary tested
  platform; macOS is not covered by CI.
- A UTF-8 terminal (for example `xterm-256color`) with at least 48 columns by
  12 rows (at least 22 rows to open the guest detail pane).
- For live monitoring: a Proxmox VE cluster with API access over HTTPS on port
  8006 reachable from the host running `pvescope`.

## Quick start

```bash
git clone https://github.com/MoriTomo1229/pvescope.git
cd pvescope
./bin/pvescope --demo
./bin/pvescope --version
```

`./bin/pvescope --version` prints the current version (for example
`pvescope 0.1.0`).

To connect to a live Proxmox VE cluster, copy the example configuration and
edit it for your nodes:

```bash
cp config.example.toml config.local.toml
# Edit config.local.toml: node URLs, token_id, and optionally ca_file/token_file.
./bin/pvescope
```

`config.local.toml` is ignored by Git. Do not commit it.

## Proxmox VE setup

Create a dedicated API user and API token for `pvescope`. Do not reuse tokens
from other monitoring systems, and do not grant the API user a Linux login.

1. Create an API user (for example `pvescope@pve`) in the Proxmox VE (`pve`)
   realm. No Linux login or shell is needed, and token authentication does not
   use the user's password.
2. Add a user permission: **Datacenter > Permissions > Add > User Permission**.
   Use Path `/`, User `pvescope@pve`, Role `PVEAuditor`, and enable
   **Propagate**.
3. Create an API token: **Datacenter > Permissions > API Tokens > Add**.
   Select the user, enter a token ID such as `readonly`, and enable **Privilege
   Separation**. The token secret is shown only once at creation.
4. Add a token permission: **Datacenter > Permissions > Add > API Token Permission**.
   Use Path `/`, Token `pvescope@pve!readonly`, Role `PVEAuditor`, and enable
   **Propagate**.
5. Save the token secret in a password manager or another secure store. Never
   place it in a TOML file, URL, command-line argument, log, or issue.

`PVEAuditor` must be granted to both the user and the token. With Privilege
Separation enabled, effective permissions are the intersection of both grants,
so the token cannot exceed the user's permissions. `PVEAuditor` is Proxmox VE's
built-in read-only audit role and does not permit power actions or
configuration changes.

`pvescope` never creates users, tokens, or ACLs. If the user is disabled or
expired, or the token is revoked, live polling fails with an authentication
error.

## Configuration

`config.example.toml` is the configuration template. Copy it to
`config.local.toml` (ignored by Git) and replace the example values with your
cluster settings:

```toml
token_id = "pvescope@pve!readonly"
# token_file = "~/.config/pvescope/api-token"   # optional
interval = 2.0
timeout = 2.0
discovery_interval = 15.0
ca_file = ""                                    # empty: use the OS trust store
expected_offline = []

[nodes]
pve1 = "https://pve1.example.com:8006"
pve2 = "https://pve2.example.com:8006"
pve3 = "https://pve3.example.com:8006"
pve4 = "https://pve4.example.com:8006"
```

- `token_id`: Proxmox VE token identifier in `user@realm!tokenid` format
  (default: `pvescope@pve!readonly`). Not a secret, but must match the token
  created in Proxmox VE.
- `token_file`: Optional path to a file containing the token secret (`~` is
  expanded; relative paths resolve from the configuration file). Never put the
  token secret directly in the TOML file; unknown keys are rejected at startup.
- `interval`: Seconds between current-metric refreshes (default `2.0`, range
  `1` to `60`).
- `timeout`: Per-request timeout in seconds (default `2.0`, range `0.2` to `15`).
- `discovery_interval`: Seconds between cluster inventory, quorum, and storage
  capacity refreshes (default `15.0`, range `5` to `300`).
- `ca_file`: Path to a PEM CA certificate or bundle (`~` is expanded; relative
  paths resolve from the configuration file). Empty uses the OS trust store.
- `expected_offline`: List of configured node names that are intentionally
  offline. Those nodes are shown as `EXPECTED` when offline and monitored
  normally when online.
- `[nodes]`: Maps each Proxmox node name to its HTTPS API base URL
  (`https://host:port`, 1 to 32 nodes). Each key must exactly match the node
  name returned by the Proxmox VE API (as shown in **Datacenter > Nodes**),
  because it is also used in API request paths. Replace `pve1`..`pve4` with
  your actual node names. Each URL's host or IP must match the node's TLS
  certificate.

If a configured node is missing from the display, verify that its `[nodes]` key
exactly matches the node name in Proxmox VE and that the user and token have
`Sys.Audit` / `PVEAuditor` access.

### Token sources

In live mode, `pvescope` looks for the token secret in this order:

1. Non-empty `PVESCOPE_TOKEN` environment variable.
2. Non-empty legacy `PVETOP_TOKEN` environment variable.
3. The file configured in `token_file`.
4. A hidden prompt at startup (requires both `stdin` and `stderr` to be a TTY;
   otherwise startup fails).

When `token_file` is the selected token source and the file cannot be read or
validated, startup fails rather than falling back to the prompt. If a non-empty
`PVESCOPE_TOKEN` or legacy `PVETOP_TOKEN` is set, `token_file` is not opened.
`--demo` does not read any token source.

For manual interactive use without recording the token in shell history:

```bash
read -rsp 'API token: ' PVESCOPE_TOKEN
printf '\n'
export PVESCOPE_TOKEN
./bin/pvescope --once
unset PVESCOPE_TOKEN
```

For unattended runs, set `PVESCOPE_TOKEN` or configure `token_file` before
starting.

The token is sent in the HTTP `Authorization` header, held only in memory, and
never placed in a URL or written to disk or logs by `pvescope`.

### Command-line options

```text
-h, --help          Show help and exit
--version           Show the version and exit
--config PATH       Use an alternate TOML configuration
--demo              Use fictional data; no network or credentials
--once              Collect once, print text, and exit
--no-color          Disable color output (also enabled if NO_COLOR is set)
```

`--once` exit codes:

- `0`: Collection succeeded.
- `1`: Collection, permission, or response-format error.
- `2`: Startup or configuration error.

A stopped guest is not a collection error. Guests on an unexpectedly offline
node cause `--once` to exit `1`, whereas an offline node with no guests is not
itself a collection error. `--once` renders at a fixed 132x40 size; when many
nodes are configured, excess node rows may be omitted with a message such as
`+N nodes (increase terminal height)`, so a guestless offline node may not
appear in the text output and `--once` may still exit `0` (otherwise the node
is shown as `OFFLINE`). For a node listed in `expected_offline`, the node is
shown as `EXPECTED`, its guests are not fetched and may appear as `WAIT` in the
initial output, and this does not cause `--once` to fail.

## TLS and CA certificates

Proxmox VE clusters commonly use a private CA. Copy only the public CA
certificate (for example `/etc/pve/pve-root-ca.pem`) to the machine running
`pvescope` and set `ca_file` to its path. Never copy a CA private key or any
other private key.

The server certificate must match the hostname or IP address configured in
`[nodes]`. If your nodes use certificates issued by a publicly trusted CA,
leave `ca_file` empty to use the operating system trust store.

TLS certificate and hostname verification are always enabled. There is no
option to disable or weaken verification.

## Token file

Using a token file is optional. When configured via `token_file`, the file must
be:

- a regular file,
- owned by the user running `pvescope`,
- readable only by that user (mode `0400` or `0600`), and
- stored outside the repository, or at least ignored by Git.

Store only the token secret in the file; keep the token ID in `token_id`.
`pvescope` rejects symlinks, FIFOs, files owned by another user, and files with
group or other permissions. It never writes or creates a token file.

Create the file with a password manager or secure editor, then verify its
ownership and permissions:

```bash
ls -l /path/to/token
```

Never pass the token as a command-line argument and never commit the file.

## Key bindings

| Key | Action |
| --- | --- |
| `j` / `k`, Up / Down | Move the selection; scrolls when the selection leaves the visible rows |
| Enter / `d` | Show details for the selected guest and its storage |
| `/` | Search by name, VMID, or node; press Enter to apply |
| `s` | Cycle sort: CPU, memory, ID, name |
| `1` / `2` / `3` / `4` | Sort by ID / CPU / memory / name; press the same key again to reverse |
| `r` | Reverse the current sort order |
| `n` | Filter by node |
| `c` / Esc | Clear search and node filter |
| `h` / `?` | Help |
| `q` | Quit. While search input is active, `q` is treated as text |

CPU and memory sorts start descending; ID and name sorts start ascending.
Pressing the active sort key again, or pressing `r`, reverses the order. The
footer always lists the sort keys, and the section heading shows the active
sort field and direction. Memory sorting compares bytes rather than percentages
using the same value as the list `MEM` (`memhost`, or `mem` when `memhost` is
absent), and missing values always sort last in both directions.

## How it works

`pvescope` communicates with the Proxmox VE API over HTTPS using HTTP `GET`
only (`POST`, `PUT`, `DELETE`, and `PATCH` are never sent, and redirects are
not followed).

- **Startup and discovery:** Cluster resources, quorum, and guest inventory are
  fetched from the first reachable node (failing over to other configured nodes
  if needed). Per-node and per-guest current stats are then fetched directly
  from each node.
- **Polling:** Current metrics refresh every `interval` seconds (default `2.0`).
  Inventory, quorum, and storage capacities refresh every `discovery_interval`
  seconds (default `15.0`). Cycles do not overlap: if a poll runs long, the
  next cycle waits for it to finish. Up to six requests run concurrently over
  reused HTTPS connections.
- **Retries:** If a known disconnection-type error occurs (for example, a
  closed connection or `IncompleteRead`), the read-only `GET` is retried once
  on a new connection. Authentication errors, certificate errors, timeouts,
  malformed JSON, and other response errors are not retried.
- **Error sanitization:** Raw response bodies and low-level exception details
  are not displayed in the UI or written to logs.
- **Partial failures:** When a node or guest poll fails, the last known reading
  is kept and marked `STALE`, and excluded from aggregate cluster totals.
  Values that have never been collected appear as `NO DATA` or `WAIT`. Nodes
  explicitly reporting `offline` are distinguished from unreachable nodes.

### Metric semantics

- **CPU:** Node CPU is relative to the whole host. Guest CPU is relative to its
  allocated vCPUs. Aggregate CPU is weighted by logical CPU count across online
  nodes with fresh data; aggregate RAM sums only online nodes with fresh data.
  `Nodes n/N fresh` shows how many nodes are included, and missing nodes are
  never counted as 0%.
- **Memory:** Guest `MEM` in the table (also used for memory sorting) is
  Proxmox's `memhost` (host-side cgroup memory, falling back to `mem` when
  absent). `Guest MEM` in the detail pane is `mem`, which depends on guest
  reporting and ballooning.
- **Storage (`DSK`):** Shows the highest utilization among available storage
  pools on that node. Capacities are not summed across pools, and same-named
  pools such as `local` or `local-lvm` are tracked per node.
- **Network and disk I/O:** Per-second rates calculated from cumulative
  counters. Displayed as `--` on the first sample, after a counter reset, or
  immediately after a guest restart or migration.
- **Proxmox sampling:** Proxmox aggregates CPU metrics on its own schedule, so
  displayed values are not guaranteed to be an exact two-second average, and
  the first sample may be 0.

## Limitations

- In v0.1.x, TUI labels are in English, while CLI option descriptions and
  application-specific error messages are in Japanese (some
  `argparse`-generated headings may remain in English). Documentation is
  provided in English and Japanese.
- The detail pane (`Enter` / `d`) requires a terminal height of at least 22
  rows; below that height, the key has no visible effect.
- Requires a terminal of at least 48 columns by 12 rows; smaller terminals show
  a resize notice instead of the dashboard.
- Linux and macOS are supported; Windows is not supported. Linux is the primary
  tested platform, and macOS is not covered by CI.
- Read-only by design: cannot start, stop, migrate, or reconfigure guests, and
  does not provide a console.
- Not distributed on PyPI; run directly from a source checkout.
- Live mode requires a reachable Proxmox VE API; demo mode is the only offline
  mode.
- Monitors the Proxmox VE API only; it does not check physical disk SMART
  health, service reachability, or guest-internal state.
- API-reported CPU values depend on Proxmox's internal aggregation schedule, so
  the first CPU sample can be 0.
- Exiting may wait briefly for in-flight read requests to finish.
- Proxmox users, API tokens, ACLs, and CA certificate files must be created and
  maintained manually.

## Security

- Use a dedicated API user and token restricted to `PVEAuditor`; do not reuse
  credentials from other tools.
- Keep `config.local.toml`, token files, and private keys out of Git. The
  included `.gitignore` covers common filenames, but always check `git status`
  before publishing.
- Never place a token in a URL, command-line argument, screenshot, log, or
  public issue.
- Token files must be owned by you with mode `0400` or `0600`; symlinks, FIFOs,
  other owners, and group/other-readable files are rejected.
- TLS verification cannot be disabled; use `ca_file` for a private CA instead.
- `--demo` never reads credentials and never connects to the network.
- If a token is exposed, revoke or rotate it immediately in Proxmox VE and
  review the audit log.
- Report suspected vulnerabilities via GitHub Security Advisories as described
  in [SECURITY.md](SECURITY.md), not in a public issue.

## Development and tests

No third-party Python packages are required; running the test suite requires
Python 3.11 or newer and the `openssl` command to generate temporary test
certificates. Run the test suite and checks from the repository root:

```bash
python3 -m unittest discover -s tests -v
python3 main.py --demo --once
python3 -m compileall -q .
```

The unit tests run against a loopback HTTPS server with temporary test
certificates and require no Proxmox cluster or real credentials. GitHub Actions
runs these checks on Python 3.11 and 3.12. The v0.1.0 validation record
(35 unit tests plus terminal smoke checks) is in
[validation.md](validation.md) (in Japanese).

An optional terminal smoke test requires `tmux`:

```bash
python3 tests/smoke_terminal.py
```

When modifying the code, preserve the read-only design: do not add write HTTP
methods, do not disable TLS verification, and add tests for new behavior.

## License

MIT. See [LICENSE](LICENSE).

Proxmox VE is a trademark of Proxmox Server Solutions GmbH. This project is
unofficial and is not affiliated with, endorsed by, or sponsored by Proxmox
Server Solutions GmbH.
