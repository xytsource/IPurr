# QA — IPurr 0.1.5

## Development test result

Python 3.12.16, Pillow 13.0.0, cryptography 50.0.0.
Executed in a Linux environment without an accessible graphical desktop.
These are source regression results using the available older dependency versions;
Python 3.14.11, cryptography 51.0.1, and the new Windows build still require
verification on the target platform.

- 142 discovered tests
- 132 passed
- 0 failed
- 10 skipped (2 Windows DPAPI integration tests; 8 desktop tests, including native taskbar and maximize/restore)

The automated model tests cover malformed IPs and ports, protocol restrictions,
duplicate handling, editing, group deletion/migration, search, sorting, Unicode,
10,000 records, randomized operation sequences, serialization and undo. Storage
tests cover authenticated ciphertext, interrupted writes, external changes,
previous-version recovery, invalid backups, password verification, tampering,
instance locking and damaged preferences. Linux storage tests inject an
authenticated test codec; the production vault always requires Windows DPAPI.

The action tests exercise confirmation/cancellation callbacks without a desktop.
Geometry tests exercise rectangle clamping, taskbar work areas, smaller screens,
negative-monitor coordinates, and disconnected-monitor recovery logic.

Heading regressions use Tkinter's real option serialization through a Tcl
interpreter and verify all headers in both languages. This is not a
substitute for a live desktop test.

The Windows build script now checks actual application startup with demo data,
both before compilation and with the resulting executable. The self-test
also verifies the footer, maximizes/restores the custom window on Windows,
and rebuilds the table when switching theme and language. It checks the minimum
port heading width using the actual font. An unsuccessful
compiled startup is reported in `frozen_startup.log` and the failed executable
is removed. These desktop and frozen checks remain to be executed on Windows.

The mascot tests cover shuffled decks without immediate repeats, bilingual
phrases, asset integrity, pause/resume and idle timing, action priority,
muting, and compact layout across DPI scales. The Windows startup test also
checks comment visibility, language switching, spacing, and muting before
and after packaging. Those graphical checks are pending on Windows.

Release preparation tests verify PE architecture checks using synthetic
headers, version consistency, build fingerprints, safe archive names,
license notice collection/deduplication and exclusion of unrelated Python modules, candidate-vs-final gating, checksum
generation and exclusion of private artifacts. Native notice tests use simulated
downloads to verify version-specific selection, provenance, error handling,
validation, and preservation of existing local notices. They do not establish
that the upstream download URLs or license texts have been verified end to end.
Six external-runtime checks cover archive filtering, source/destination aliases,
spec execution with simulated build objects, runtime exclusion gating, test
environment isolation, and release instructions. The actual Windows spec build
and startup with the separately installed runtime remain to be verified.
Five additional checks cover
the Windows script layout, project-relative entry points, command references,
script fingerprints, and documentation paths. Those checks validate source
structure; execution of the batch scripts requires Windows. The Windows PyInstaller
build, actual CArchiveReader inventory, GitHub Actions dependency audit and
manual licensing review are pending. A Python dependency audit is not a
complete audit of statically linked native libraries.

## Windows acceptance

Run `scripts/test.bat` on Windows from the extracted project. The desktop suite
creates temporary demo windows; it does not open external websites or use the
personal vault. Do not count skipped cases as passes.

Use `scripts/demo.bat` first for the following manual checks. Then repeat persistence
and backup checks with fictitious entries in the normal app.

| Area | Test | Expected |
|---|---|---|
| Startup | Open Demo twice, then exit | Grupo A, Grupo B and Grupo C, one example in Grupo A, no persistent demo data |
| Startup | Open normal app twice | Second instance reports that IPurr is running |
| Startup | Reopen on clean profile | Empty General group |
| Window | Click minimize in IPurr 20 times; restore from taskbar | Same size/position, no black borders |
| Window | Click active taskbar icon, then click again | Minimizes and restores normally |
| Window | Switch by Alt+Tab | Correct icon, only one main window |
| Window | Double-click the title bar | Toggles maximize/restore |
| Window | Click the custom maximize/restore icon | Fills the current monitor work area and restores the exact previous normal rectangle |
| Window | Minimize while maximized; restore from taskbar | Maximized geometry is preserved |
| Window | Open at default size | Footer, backup, undo, status, signature and resize grip visible |
| Window | Drag bottom-right handle | Layout reflows, top-left stays anchored, window stays inside its current work area |
| Window | Move across monitors | Correct position, no flicker or clipping |
| Window | Move to monitor left of primary; close/reopen | Valid position, including negative coordinates |
| Window | Disconnect external monitor | Window becomes visible on an available display |
| Window | Change taskbar location, resolution or RDP session | Controls remain reachable |
| Window | DPI 100%, 125%, 150%, 200% on 720p, 1080p, 1440p and 4K | Sharp text, no overlapping controls |
| Window | Alt+F4, close button, taskbar close | No stray process |
| Dialog | Open delete confirmation; cancel and close with Esc/X | Record unchanged |
| Dialog | Minimize/restore with dialog open | Dialog remains accessible, no extra taskbar entry |
| Dialog | Invalid port then correct it | Error visible; saving works without duplicate dialog |
| Dialog | Enter extremely long data | Validations shown, no overflow |
| Dialog | Try moving, cancel, then confirm | No accidental move; correct destination |
| Groups | Add, rename, reorder, delete empty group | Changes persist |
| Groups | Delete group with records | Requires destination; all records preserved |
| Groups | Delete last group | Prevented |
| Records | Add IPv4 and IPv6 with custom port, edit and copy | Correct canonical address and browser URL |
| Records | Add duplicate with same endpoint | Explicit second confirmation |
| Records | Same IP different port | Allowed |
| Records | Select HTTP/HTTPS with blank port | Uses 80/443 respectively |
| Records | Search by name, IP, port, note | Correct results |
| Records | Mark favorite; view Favorites; remove star | Correct results |
| Records | Sort hosts with IPv4 and IPv6 | Numerically ordered by family/address |
| Records | Delete, move or edit then Undo | Last modification restored |
| Navigation | Click IR | Default browser opens exactly the generated URL |
| Navigation | Copy IP and URL | Correct clipboard text |
| Language | Switch EN/ES | All app labels and new dialogs use selected language |
| Language | Change while records exist | User data unchanged |
| Themes | Alternate light/dark 20 times | All panels switch, selection and search remain |
| Themes | Close/reopen | Last theme and language restored |
| Table | Switch ES/EN at different window sizes and DPI settings | Port/Puerto heading is fully visible; column width respects font measurement |
| Mascot | Click cat repeatedly; switch language and theme during a comment | Different remarks, localized text, clear bubble and stable mascot position |
| Mascot | Wait in demo; minimize, restore and open a confirmation | Spontaneous comments while visible; no new comments while hidden or modal |
| Mascot | Right-click, mute, close and reopen normal app | No comments or automatic poses; setting persists |
| Mascot | Resize to minimum, change DPI, add several groups | Footer and group scrolling remain usable; cat and comment do not overlap |
| Animation | Watch idle cat; save/move/delete/search | Variable sequences of at least 11 seconds, with typing bursts and pauses; status poses remain consistent |
| Animation | Minimize; restore | Animation pauses while minimized, resumes after restore |
| Storage | Add record; close/reopen | Exact encrypted data retained |
| Storage | Read vault using text editor | No plaintext IP or note |
| Storage | Copy vault to different Windows account | Not readable without original DPAPI protection |
| Storage | Simulate denied writes in a disposable test profile | Error, no uncommitted modification visible |
| Recovery | In a disposable test profile, damage primary after two saves | Previous valid copy offered; damaged file preserved |
| Recovery | Damage both vault files in a disposable test profile | Error; no silent reset |
| Backup | Export with password; import on another profile | Data recovered with correct password |
| Backup | Wrong password / altered backup | Error, existing records unchanged |
| Backup | Merge twice | Identical records not duplicated |
| Backup | Replace and cancel final confirmation | Existing data unchanged |
| Performance | Add/import 100, 1,000 and 10,000 synthetic records | No crash, search usable; record observed timings |
| Package | Run compiled EXE on Windows 10 and 11 x64 without Python | App launches without missing DLL |
| Package | Check EXE icon and running taskbar icon | IPurr cat icon visible |
| Package | Run standard user without admin | App remains functional |
| Release | Inventory compiled DLLs, dependencies and all notices | License audit complete before public release |

## Release gate

No public release until all critical Windows acceptance cases pass, the actual
binary is tested on a clean machine, and complete license notices for the
compiled distribution have been reviewed. Native title-bar fallback is only a
recovery path if Windows rejects the custom frame; it is not an accepted visual
result for release.
