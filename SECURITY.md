# Security policy

## Supported versions

Security fixes are provided for the `v0.1.x` release line. Older versions and
unreleased snapshots are not supported.

## Reporting a vulnerability

Please report security issues through **GitHub Security Advisories** for this
repository:

1. Open the **Security** tab.
2. Select **Advisories**.
3. Click **Report a vulnerability**.

Do not open a public issue for a suspected vulnerability. Public disclosure
before a fix is available can expose users of the tool.

Include as much of the following as you can:

- The affected version or commit.
- The impact and the conditions required to reproduce it.
- Steps to reproduce, or a minimal proof of concept.
- The operating system, Python version, and terminal type.
- Any suggested fix or mitigation.

## Do not include secrets

Never include any of the following in a report, issue, pull request, or
screenshot:

- Proxmox VE API tokens or token secrets.
- Private keys, CA private keys, or certificates containing private data.
- Internal IP addresses, hostnames, or inventory details.
- The contents of `config.local.toml` or token files.
- Logs that contain `Authorization` headers or other credentials.

Use placeholders such as `pve.example.com`, `192.0.2.10`, and
`PVEAPIToken=user@realm!tokenid=<redacted>`.

If a token may have been exposed, revoke or rotate it in Proxmox VE
immediately and review the audit log. A token that has appeared in a public
place should be treated as compromised.

## Scope

This policy covers the `pvescope` code in this repository. Vulnerabilities in
Proxmox VE itself should be reported to Proxmox Server Solutions GmbH through
its own security process. Vulnerabilities in Python or the operating system
should be reported to the corresponding vendor.

This is a small, volunteer-maintained project. Reports are handled on a
best-effort basis, and no bug bounty is offered.
