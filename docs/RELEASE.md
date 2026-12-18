# Windows release process

## 1. Prepare the source

Use Python 3.14.11 x64 (or a later final 3.14 maintenance release) and a clean checkout.
The batch scripts use a separate local `.venv314` environment. Keep the current version consistent
in `ipurr/__init__.py`, the Windows manifest, the version resource, README files
and changelog. Use only fictional test data.

Run `scripts/test.bat` and complete the applicable Windows cases in [QA.md](QA.md).
The GitHub Actions workflow runs automated tests, a Python dependency audit
and attempts a verified Windows build. Review any audit finding before release. A green workflow is not a substitute for a clean-PC test.

## 2. Verify the executable

Install or update the official [Microsoft Visual C++ v14 x64 runtime](https://aka.ms/vc14/vc_redist.x64.exe)
if required on the build machine. Obtain it directly from Microsoft, not from
third-party DLL download sites. The runtime package is not included with IPurr.

Run `scripts/build.bat`. It installs the pinned build requirements, checks
dependency consistency, runs tests, verifies source startup, compiles a
single-file Windows x64 executable using the tracked `scripts/ipurr.spec` file.
The spec removes the external Microsoft runtime DLLs from the collection;
the actual executable archive is inspected to reject any such entries.
Startup is checked with a system-only PATH and a separate working directory.
This does not replace a clean-PC test.
The build saves a fingerprint of the executable and source files in
`dist/build-info.json`. Do not change the source or build environment between
compiling and preparing the release. Rebuild if anything changes.

The executable is not digitally signed. Verify the checksum and run it from
a trusted source. Do not instruct users to disable security software.

## 3. Review the actual binary inventory

From a Command Prompt at the project root, run:

```bat
scripts\package.bat --fetch-native
```

This optional flag requests version-specific license texts from the upstream
OpenSSL, Expat and zlib/zlib-ng repositories on GitHub. Downloads are plain text,
not executable files. The origin and SHA-256 are recorded beside each notice.
If a download fails, obtain that exact version's license manually and review it.
The script does not overwrite existing license files. Run without the flag to
package entirely offline using the notices already available. The tool checks the build fingerprint, collects
available third-party notices, inventories bundled native binary filenames,
records available native dependency versions (including Expat and zlib-ng) and creates:

- `release/IPurr-v0.1.5-windows-x64-REVIEW.zip`
- `release/Revision_release.txt`

Both are private review artifacts, not files to upload to GitHub.

Review the complete binary and static dependency inventory. Ensure full
license texts, attribution and any required redistribution rights are
available for the actual versions, including cryptography's embedded OpenSSL,
Pillow's embedded image libraries, libffi, and Python/Tcl/Tk. Although the
Microsoft runtime itself is installed separately, the Python Windows binary
license still has additional conditions for Microsoft code embedded by linking. The automated inventory and downloaded notices cannot
establish those rights or guarantee completeness. In particular, review any
additional copyright/NOTICE terms, liblzma/XZ, bzip2, libffi, and the Microsoft
redistributable terms for the actual interpreter build.

Place any additional verified notice files under
`release/notices-extra/<component>/`. If an installed package's license was not
found, use its package name as the component directory. For manually obtained
runtime notices, use `Python` or `Tcl-Tk`. For the native licenses reported as
missing, use the exact component/version directory and `LICENSE.txt` filename
listed in the report. Keep the upstream source reference with each notice. Do not add customer data, private
reports or unverified material.

Test the extracted executable on a clean Windows x64 computer without Python
after installing the official x64 Microsoft runtime independently if needed.
Perform the critical manual QA cases, including backup/restore, language and
theme switches, minimize/restore, and resizing.

## 4. Finalize only after review

After the manual checks and license review are complete, open Command Prompt
in the project root and run:

```bat
scripts\package.bat --final
```

Confirm with `REVIEWED` only if the applicable redistribution permissions and
license notices are verified and the clean-PC tests passed. Automatic missing
license notices will block finalization.

The resulting `release/IPurr-v0.1.5-windows-x64.zip` and its `.sha256` companion
are the release assets. The README, Windows binary terms and build information are included.
Release notes must identify the separate official runtime requirement and
direct users to read the binary terms before use or redistribution.
The source remains in the repository, and the build environment and review
files remain local.

## 5. Publish

Create a release from the exact reviewed source commit with tag `v0.1.5`.
For an initial public preview, mark it as a pre-release. Attach only the
final ZIP and its checksum file. Review the release notes, download the
published ZIP and compare the hash before sharing the link.

GitHub automatically provides source archives. Never commit `dist/`,
`build/`, `.venv/`, `.venv314/`, `release/`, real inventories, local settings or backups.
