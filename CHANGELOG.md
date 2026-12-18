# Changelog

## 0.1.5 — Public preview preparation

- Retained the tested IPurr interface, mascot and local vault format.
- Added Windows executable version metadata and verified build fingerprints.
- Added a binary inventory, licensing review archive and checksum generator.
- Updated the Windows build environment to Python 3.14.11, cryptography 51.0.1, and GitHub Actions checkout/setup-python v7.
- Changed Windows packaging to require the external Microsoft Visual C++ v14 x64 runtime, with archive verification and isolated startup checks.
- Added version-specific native license retrieval and review checks for OpenSSL, Expat, and zlib/zlib-ng.
- Restricted license collection to actual notice files, excluding Python modules and bytecode.
- Expanded automated release tests and GitHub Actions build verification.
- Added bilingual project documentation, contribution guidance and a security policy.
- Organized Windows entry points under `scripts/` with English names and root-relative execution.

## 0.1.4 — Mascot personality preview

- Added four illustrated mascot poses: coffee, sleep, skeptical look and frustration.
- Added bilingual shuffled comments, action reactions and click-to-talk behavior.
- Added a right-click setting to mute comments.
- Kept validation details and explicit destructive-action confirmations.
- Adapted mascot layout to available window space; comments pause while minimized or during modal dialogs.
- Extended mascot asset, timing, translation and Windows startup tests.

## 0.1.3 — Header and animation refinements

- Measured localized table headings and reserved extra width for the port column.
- Replaced the short typing loop with randomized sequences lasting at least eleven seconds, including variable typing speeds and pauses.
- Paused the typing timeline when the window is minimized or an action pose is displayed.
- Fixed singular record count in both languages.
- Added heading-width and animation regression tests.

## 0.1.2 — Window and visual refinements

- Reserved the footer and resize grip in the window layout.
- Added custom maximize and restore controls respecting the monitor work area.
- Replaced ambiguous glyphs with DPI-scaled icons and hid unnecessary scrollbars.
- Increased typing animation from approximately 5.6 to 12.5 frames per second.
- Simplified demo to three groups and one example record.
- Extended startup and layout regression tests.

## 0.1.1 — Startup fix

- Fixed invalid empty Tk heading command on startup.
- Added Tcl argument regression tests for both languages.
- Added source and compiled startup checks to the Windows build.

## 0.1.0 — Development preview

- Initial bilingual light/dark desktop interface.
- Animated IPurr mascot and illustrated confirmations.
- Address and group management, favorites, search, sorting and undo.
- Local DPAPI vault, previous-version recovery and encrypted portable backups.
- Windows custom chrome and build scripts.
- Automated model, storage, action and geometry tests.
