# pvescope

English | [日本語](README.ja.md)

A read-only terminal UI for Proxmox VE, written in Python with `curses`.

> **Distribution mirror.** This repository is a release mirror. Development
> happens in a private upstream repository. Issues are welcome, but code
> changes are applied upstream first and appear in a future release. The Git
> history contains release snapshots rather than the full development history.
> Each release includes a `.pvescope-release.json` manifest with the source
> commit and SHA-256 hashes for the released files.

## Overview

`pvescope` connects directly to the Proxmox VE API over HTTPS and shows the
current state of cluster nodes and their virtual machines and containers. It
refreshes current values every two seconds and is designed for monitoring only:
it never starts, stops, migrates, or reconfigures anything.

The application uses only the Python standard library. No agent or extra
package is required on Proxmox nodes or guests, and no SSH connection is made
to guests.

## Features

- Read-only operation with HTTP `GET` requests only.
- Cluster status and quorum, plus per-node CPU, memory, swap, and storage usage.
- VM and LXC list with CPU and memory, plus VM network and disk I/O.
- Detail view for the selected guest and its storage placement.
- Search by name, VMID, or node; sort by ID, CPU, memory, or name; filter by node.
- Responsive layout that works from 48 columns up.
- TLS verification with support for a private CA certificate. There is no
  insecure mode.
- Token authentication through a hidden prompt, an environment variable, or a
  permission-checked token file.
- Partial-failure handling: the last known value is kept and marked `STALE`
  instead of being silently treated as zero.

## Demo

By default, `--demo` uses `config.example.toml` and does not read
`config.local.toml`. The demo nodes and guests are fixed fictional data; the
`[nodes]` table does not change them. Demo mode does not connect to the network
and does not read token files or any other credentials.

```bash
./bin/pvescope --demo          # interactive TUI
./bin/pvescope --demo --once   # one text snapshot, then exit
```

`--demo --once` is useful for checking that the program starts in a
non-interactive environment.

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

Full example: [`docs/demo.txt`](docs/demo.txt).

## Requirements

- Python 3.11 or newer.
- `curses`, which is part of the Python standard library on Linux and macOS.
- A UTF-8 terminal, for example `xterm-256color`. The layout supports terminals
  from 48 columns by 12 rows.
- Linux or macOS. Windows is not supported.
- Network access from the machine running `pvescope` to the Proxmox VE API on
  port 8006.
- A Proxmox VE cluster with API access enabled for live monitoring.

## Quick start

```bash
git clone https://github.com/MoriTomo1229/pvescope.git
cd pvescope
./bin/pvescope --demo
./bin/pvescope --version
```

To connect to a real cluster, copy the example configuration and edit it:

```bash
cp config.example.toml config.local.toml
# Edit config.local.toml: node URLs, token_id, and optionally ca_file/token_file.
./bin/pvescope
```

`config.local.toml` is ignored by Git. Do not commit it.

## Proxmox VE setup

Use a dedicated API user and a dedicated API token for `pvescope`. Do not reuse
tokens that belong to monitoring systems or other tools, and do not give the
API user a Linux login.

1. Create an API user, for example `pvescope@pve`, in the Proxmox VE
   authentication realm. The user does not need a Linux login or shell access;
   token authentication does not use the user's password.
2. Add a user permission: **Datacenter > Permissions > Add > User Permission**.
   Use Path `/`, User `pvescope@pve`, Role `PVEAuditor`, and enable Propagate.
3. Create a token: **Datacenter > Permissions > API Tokens > Add**. Select the
   user, enter a token ID such as `readonly`, and enable **Privilege
   Separation**. The token secret is displayed only once, at creation time.
4. Add a token permission: **Datacenter > Permissions > Add > API Token
   Permission**. Use Path `/`, Token `pvescope@pve!readonly`, Role `PVEAuditor`,
   and enable Propagate.
5. Store the token secret in a password manager or another secure location.
   Do not paste it into chat, a repository, a shell argument, or a
   configuration file.

Grant `PVEAuditor` to both the user and the token. With Privilege Separation
enabled, the token's effective permissions are limited by both grants; the
token cannot exceed the user's permissions. `PVEAuditor` is the built-in
read-only audit role and does not allow power operations or configuration
changes.

`pvescope` never creates users, tokens, or ACLs. If the user is disabled or
expired, or the token is revoked, live collection stops with an authentication
error.

## Configuration

`config.example.toml` is the template. Copy it to `config.local.toml`, which is
excluded from Git, and adjust the values for your cluster:

```toml
token_id = "pvescope@pve!readonly"
# token_file = "/path/to/token"   # optional
interval = 2.0
timeout = 2.0
discovery_interval = 15.0
ca_file = ""                      # empty: use the OS trust store
expected_offline = []

[nodes]
pve1 = "https://pve1.example.com:8006"
pve2 = "https://pve2.example.com:8006"
```

- `token_id`: The Proxmox VE token identifier in the form
  `user@realm!tokenid`. It is not a secret, but it must match the token you
  created.
- `token_file`: Optional path to a file containing the token secret. The token
  value itself must never be written to the TOML file.
- `interval`: Seconds between current-value refreshes. The default is 2.0.
- `timeout`: Per-request timeout in seconds. The default is 2.0.
- `discovery_interval`: Seconds between cluster/guest-list and storage-capacity
  refreshes. The default is 15.0.
- `ca_file`: Path to a PEM CA certificate or bundle. A relative path is
  resolved from the configuration file. An empty value uses the operating
  system trust store.
- `expected_offline`: Node names that are intentionally offline. Such nodes
  are shown as `EXPECTED`; a node that is online is monitored normally.
- `[nodes]`: A mapping of Proxmox node name to API base URL. The key must
  exactly match the node name returned by the Proxmox VE API; it is also used
  in API paths. At least one node is required. The URL must use a hostname or
  IP address covered by the TLS certificate.

The `[nodes]` keys must be the actual node names. Replace `pve1` and `pve2`
with the names shown in **Datacenter > Nodes** in Proxmox VE:

```toml
[nodes]
pve1 = "https://pve1.example.com:8006"
pve2 = "https://pve2.example.com:8006"
```

If a node is missing from the view, verify that its `[nodes]` key exactly
matches the node name in Proxmox VE and that the token has `Sys.Audit` access.

### Token sources

`pvescope` looks for the token in this order:

1. The `PVESCOPE_TOKEN` environment variable. The legacy `PVETOP_TOKEN` name
   is also accepted.
2. The file specified by `token_file`.
3. A hidden prompt at startup.

If `token_file` is configured but the file cannot be read or validated, startup
fails instead of silently falling back to the prompt. `--demo` does not read
any token source.

For non-interactive use, the environment variable can be supplied without
placing the value in shell history:

```bash
read -rsp 'API token: ' PVESCOPE_TOKEN
printf '\n'
export PVESCOPE_TOKEN
./bin/pvescope --once
unset PVESCOPE_TOKEN
```

The token is sent in the HTTP `Authorization` header. It is not placed in a URL
and is not written to logs by `pvescope`.

### Command-line options

```text
-h, --help          Show help and exit
--version           Show the version and exit
--config PATH       Use an alternate TOML configuration
--demo              Use fictional data; no network or credentials
--once              Collect once, print text, and exit
--no-color          Disable color output
```

`--once` exits with status 0 on success, 1 for collection, permission, or
response-format errors, and 2 for startup/configuration errors. A stopped guest
is not a collection error. Guests on an `expected_offline` node are shown as
`host down` but do not make `--once` fail; an unexpectedly offline node still
does.

## TLS and CA certificates

Proxmox VE commonly uses a private CA. To verify it, copy only the public CA
certificate (for example `/etc/pve/pve-root-ca.pem`) to the machine running
`pvescope`, then point `ca_file` at the copy. Never copy the CA private key or any
other private key.

The certificate must match the hostnames or IP addresses used in `[nodes]`.
If your cluster uses a certificate from a public CA, leave `ca_file` empty and
use the operating system trust store.

TLS verification is always enabled. There is no option to disable certificate
or hostname verification. The token is held in memory for API requests and is
not written to disk by the application.

## Token file

A token file is optional. When used, it must be:

- a regular file,
- owned by the user running `pvescope`,
- readable only by that user, with mode `0400` or `0600`, and
- outside the repository, or at least excluded from Git.

The file contains the token secret. The token ID stays in `token_id` in the
configuration. `pvescope` rejects symlinks, FIFOs, files owned by another user,
and files with group or other permissions. It never writes a token file.

Create the file with your password manager or a secure editor, then verify the
owner and mode:

```bash
ls -l /path/to/token
```

Do not pass the token as a command-line argument, and do not commit the file.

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

CPU and memory start in descending order; ID and name start in ascending order.
Pressing a sort key again, or pressing `r`, reverses the direction. The footer
always shows the sort keys, and the heading shows the current sort field and
direction. Memory sorting uses host-side bytes rather than percentage; missing
values are placed last in both directions.

## How it works

`pvescope` talks directly to the Proxmox VE API over HTTPS. It does not install
an agent on nodes or guests, does not use SSH to guests, and performs no write
requests. Only HTTP `GET` is used; there are no `POST`, `PUT`, `DELETE`, or
`PATCH` requests.

- **Startup:** cluster status, quorum, and the guest list are read from a
  reachable node. Individual node and guest values are then requested directly
  from each node.
- **Refresh:** current values are refreshed every two seconds by default.
  Cluster/guest lists and storage capacities are refreshed every 15 seconds.
  Requests do not pile up; collection waits for the current cycle to finish.
  Up to six requests run in parallel, and HTTPS connections are reused.
- **Retries:** if the server closes a reused keep-alive connection, the
  idempotent read `GET` is retried once on a new connection. Authentication
  errors, certificate errors, timeouts, and malformed JSON are not retried.
- **TLS:** certificate and hostname verification are always enabled.
- **Errors:** response bodies and low-level exception details are not shown in
  the UI or written to logs.
- **Partial failure:** the last known value is retained and marked `STALE`, and
  it is excluded from aggregate usage. A value that has never been collected is
  shown as `NO DATA` or `WAIT`. A node that explicitly reports itself offline
  is distinguished from a node that cannot be reached.

### Metric semantics

- Node CPU is relative to the whole host. Guest CPU is relative to the
  allocated vCPUs.
- Aggregate CPU is weighted by the number of logical CPUs on online nodes with
  fresh data. Aggregate RAM sums only online nodes with fresh data. The label
  `Nodes n/N fresh` shows how many nodes contributed; missing nodes are not
  counted as 0%.
- Guest `MEM` in the list is Proxmox's `memhost` (host-side cgroup memory).
  `Guest MEM` in the detail view is `mem`, which depends on guest reporting and
  ballooning.
- `DSK` is the highest utilization among available storage on that node.
  Capacities are not summed, and same-named pools such as `local` or
  `local-lvm` are treated per node.
- Network and disk I/O are per-second rates derived from cumulative counters.
  The value is `--` on the first sample, after a counter reset, and immediately
  after a guest restart or migration.
- Proxmox aggregates CPU values on its own schedule. The displayed value is not
  guaranteed to be an exact two-second average, and the first sample may be 0.
- A collection cycle that takes longer than two seconds does not queue another
  cycle; the next cycle starts after the current one finishes.

## Limitations

- The TUI labels are in English. The CLI `--help` text and error messages are
  in Japanese in v0.1.x. Documentation is available in English and Japanese.
- The detail pane (`Enter` / `d`) requires a terminal height of at least 22
  rows. Below that, the key has no visible effect.
- Linux and macOS are supported. Windows is not supported. Linux is the
  primary tested platform; macOS is not covered by CI.
- The application is read-only. It cannot start, stop, migrate, or reconfigure
  guests, and it does not provide a console.
- `pvescope` is not distributed on PyPI. Run it from a source checkout.
- Live mode requires a reachable Proxmox VE API. Demo mode is the only offline
  mode.
- The tool monitors the API only. It does not check physical disk SMART data,
  service availability, or guest-internal health.
- API-derived CPU values are subject to Proxmox's collection interval and
  worker scheduling. The first CPU sample can be 0.
- A terminal of at least 48 columns by 12 rows. Narrower terminals may not
  render correctly.
- Exiting may wait briefly for in-flight read requests to finish.
- Users, tokens, ACLs, and CA files must be prepared manually; the application
  does not manage them.

## Security

- Use a dedicated API user and token with the `PVEAuditor` role only. Do not
  reuse credentials from other monitoring tools.
- Keep `config.local.toml`, token files, and private keys out of Git. The
  included `.gitignore` covers common names, but always review `git status`
  before publishing.
- Do not put a token in a URL, a command-line argument, a screenshot, a log, or
  a public issue.
- Token files should be owned by you and have mode `0400` or `0600`. `pvescope`
  rejects symlinks, FIFOs, other owners, and group/other-readable files.
- TLS verification cannot be disabled. Use `ca_file` for a private CA instead
  of weakening verification.
- `--demo` never reads credentials and never connects to the network.
- If a token is exposed, revoke or rotate it in Proxmox VE immediately and
  review the audit log.
- Report security issues through GitHub Security Advisories as described in
  [SECURITY.md](SECURITY.md), not in a public issue.

## Development and tests

The project uses only the Python standard library. Run the checks from the
repository root:

```bash
python3 -m unittest discover -s tests -v
python3 main.py --demo --once
python3 -m compileall -q .
```

The unit tests use a loopback HTTPS server and temporary test certificates;
they do not require a real cluster or real credentials. GitHub Actions runs the
same checks on Python 3.11 and 3.12. Recorded validation results are available
in [validation.md](validation.md) (written in Japanese).

An optional terminal smoke test uses `tmux`:

```bash
python3 tests/smoke_terminal.py
```

When changing the code, keep the read-only design: do not add write HTTP
methods, do not disable TLS verification, and add tests for new behavior. See
[CONTRIBUTING.md](CONTRIBUTING.md) for the contribution workflow.

## Similar projects and trademark

An unrelated project named
[berocorpdotnet/pvetop](https://github.com/berocorpdotnet/pvetop) is a Go
implementation of a Proxmox VE terminal UI. This project is an independent
Python/`curses` implementation named `pvescope` and shares no code with it. The
earlier working name `pvetop` was changed to avoid confusion with that project.

Proxmox VE is a trademark of Proxmox Server Solutions GmbH. This project is
unofficial and is not affiliated with, endorsed by, or sponsored by Proxmox
Server Solutions GmbH.

## Contributing

Issues are welcome. This repository is a distribution mirror, so pull requests
may be reviewed but are applied to the upstream repository first and included
in a later release. See [CONTRIBUTING.md](CONTRIBUTING.md) for details.

## License

MIT. See [LICENSE](LICENSE).
