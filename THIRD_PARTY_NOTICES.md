# Third-party notices

IPurr's original source is provided under the MIT license. Its dependencies
are separate works under their own license terms.

| Component | License or licensing reference |
|---|---|
| Python | Python Software Foundation license and bundled notices |
| Tcl/Tk | Tcl/Tk license terms |
| Pillow | HPND; separate notices apply to its bundled libraries |
| cryptography | Apache-2.0 or BSD-3-Clause; separate native dependency notices |
| cffi | MIT; additional libffi notices may apply |
| pycparser | BSD-3-Clause |
| OpenSSL | Apache-2.0 (3.x and later); verify the exact bundled versions |
| Expat | MIT |
| zlib / zlib-ng | zlib license; retain applicable notices |
| PyInstaller | GPL-2.0 with its bootloader exception; some files Apache-2.0 |

The pinned versions are listed in `requirements.txt` and
`requirements-build.txt`. Transitive dependencies also retain their original
licenses.

A source checkout does not contain the compiled Python runtime or dependency
binaries. The Windows build may include DLLs, extension modules and
statically linked libraries not visible as separate files. Before distributing
a compiled release, inspect that actual executable and collect the complete
applicable licenses and notices, including OpenSSL, native image codecs, libffi,
and the conditions for Microsoft code embedded by linking where applicable.

The Windows executable excludes standalone Visual C++ runtime DLLs from
its binary archive. Users obtain the required x64 runtime directly from
[Microsoft](https://aka.ms/vc14/vc_redist.x64.exe). The additional Windows
conditions in the Python license continue to apply to any embedded Microsoft
Distributable Code; the source code remains MIT licensed. Review the binary
terms before use or redistribution.

Reference documentation:

- [Python license](https://docs.python.org/3/license.html)
- [Pillow documentation](https://pillow.readthedocs.io/)
- [cryptography licensing and source](https://github.com/pyca/cryptography)
- [PyInstaller licensing](https://www.pyinstaller.org/en/stable/license.html)
- [Microsoft Visual C++ redistribution](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files)

The release review script inventories a verified build and copies available
notices. Optional native notice downloads use the upstream version tags and
record their source URLs and file hashes. It does not determine redistribution permission or prove that every
statically linked library has been identified. Complete the manual audit
before sharing the binary.
