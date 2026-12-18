# Contributing

Contributions to IPurr are welcome.

1. Fork the repository and create a focused branch.
2. Use Python 3.12 in an isolated virtual environment.
3. Install dependencies with `python -m pip install -r requirements.txt`.
4. Run `python -m unittest discover -s tests -v`.
5. Open a pull request describing the change and relevant test results.

Preserve both English and Spanish labels, keep the compact interface and
mascot identity consistent, and add regression tests for behavioral changes.
Changes to the vault format or encryption require explicit migration and
compatibility tests.

Never commit real inventories, credentials, vaults, backups, logs containing
private data, virtual environments or generated executables. Use fictional
addresses and names when sharing test cases. Refer to [QA](docs/QA.md) and
[the release process](docs/RELEASE.md) for Windows verification.
