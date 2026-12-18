# IPurr

**A local IP address organizer for Windows, with a slightly overworked cat.**

Designed for networking, IT support and CCTV workflows. Keep frequently used
addresses, ports and notes in one compact desktop application, then open
the desired endpoint in your default browser.

[Español](README.es.md) · [License](LICENSE) · [Changelog](CHANGELOG.md)

![IPurr in dark mode with fictional demo data](docs/preview.png)

## Features

- Organize IPv4 and IPv6 addresses into custom groups and favorites.
- Store names, HTTP/HTTPS ports and notes; search and sort the inventory.
- Create, edit, move and delete entries, with confirmations and single-step undo.
- Open addresses or copy IPs and URLs directly.
- English and Spanish, light and dark themes, and a resizable Windows interface.
- Animated pixel-art mascot with optional bilingual comments and action reactions.
- Local encrypted vault, previous-version recovery and password-encrypted backups.

## Getting started

IPurr is currently a public preview (v0.1.5). Test it with non-sensitive
sample data before relying on it for important inventories.

### Windows executable

Check the repository's **Releases** section for an approved Windows x64 ZIP.
When available, extract the entire archive and run `IPurr.exe`.
A compiled build does not require Python. It requires the Microsoft Visual C++
v14 Redistributable (x64) installed separately, if absent or outdated.
[Official Microsoft download](https://aka.ms/vc14/vc_redist.x64.exe).
Read the Windows binary terms supplied with the release before use.
If no binary is published yet, use the source instructions below.

### Run from source

1. Install Python 3.14.11 x64 with the Windows Python launcher. A separate `.venv314` is created locally.
2. Clone or download this repository.
3. Run `scripts/demo.bat` to explore fictional examples without saving personal data.
4. Run `scripts/run.bat` to open your personal local inventory.

Click the cat for a surprise comment, or right-click it to mute comments.
The demo uses faster spontaneous comments than normal operation.

## Build and test

All Windows entry points live in the `scripts/` directory. They can be run from File Explorer or Command Prompt.

- `scripts/setup.bat` prepares the local Python environment (also called automatically).
- `scripts/test.bat` runs the automated test suite.
- `scripts/build.bat` compiles and verifies `dist/IPurr.exe`.
- `scripts/package.bat` prepares a private binary inventory and review archive.

Internet access is needed to install build dependencies. IPurr itself does
not use a cloud service or send telemetry.

See [QA](docs/QA.md) and [release process](docs/RELEASE.md).
The Windows packaging and system-level tests are required before distributing
an executable.

## Privacy and data

The encrypted vault is stored in `%LOCALAPPDATA%\XYTSOURCE\IPurr`, separately
from the executable. Windows DPAPI protects the local vault at rest for the
current Windows user; it does not protect an unlocked session from other
software running as that user. Non-sensitive UI preferences are stored
separately without encryption.

Portable backups use AES-256-GCM and a password-derived scrypt key.
Keep the backup password safe; IPurr has no password-reset service.
Transfer inventories through encrypted export/import rather than copying the
DPAPI vault between Windows users or computers.

IPurr does not store device login credentials or scan devices. Names, addresses
and notes may still contain sensitive information: do not put passwords in
notes or share real inventories, backups or screenshots publicly. Your browser
may retain its own history.

## License and contributions

MIT License · XYTSOURCE. Third-party components retain their respective
licenses; see [Third-party notices](THIRD_PARTY_NOTICES.md).
Contributions are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).
