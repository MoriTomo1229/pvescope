# Contributing

Thank you for your interest in `pvescope`.

## This is a distribution mirror

This repository is a release mirror. Development happens in a private upstream
repository. Issues are welcome, but pull requests may not be merged directly
here. A change that is accepted is applied upstream first and then included in
a later release. The Git history contains release snapshots rather than the
full development history.

Because of this workflow:

- Open an issue before starting a large change, so the design can be discussed.
- A pull request may be reviewed, closed, or reimplemented upstream.
- A fix may take until the next release to appear in this repository.

## Reporting issues

Before opening an issue:

1. Check the existing issues and the latest release notes.
2. Reproduce the problem with the latest release if possible.
3. Run `./bin/pvescope --demo --once` to confirm that the problem is not caused
   by cluster connectivity or credentials.

Please include:

- The `pvescope` version or commit.
- The operating system, Python version, and terminal type.
- The terminal size when the problem is layout-related.
- Steps to reproduce, expected behavior, and actual behavior.
- Relevant error messages with secrets removed.

Do not include API tokens, token files, private keys, internal IP addresses,
hostnames, or the contents of `config.local.toml`. Use placeholders such as
`pve.example.com` and `<redacted>`.

Security issues must follow [SECURITY.md](SECURITY.md), not the public issue
tracker.

## Development

The project uses only the Python standard library and supports Python 3.11 and
newer. Run the checks from the repository root:

```bash
python3 -m unittest discover -s tests -v
python3 main.py --demo --once
python3 -m compileall -q .
```

The optional terminal smoke test requires `tmux`:

```bash
python3 tests/smoke_terminal.py
```

When changing the code:

- Keep the application read-only. Do not add `POST`, `PUT`, `DELETE`, or
  `PATCH` requests.
- Do not disable TLS certificate or hostname verification.
- Do not write tokens or other credentials to disk, logs, or error messages.
- Add or update tests for new behavior, including failure paths where relevant.
- Keep the layout usable at 48 columns and at wider terminal sizes.
- Follow the existing style and keep changes focused.

## License

By contributing, you agree that your contribution is licensed under the MIT
License, as described in [LICENSE](LICENSE).
