# What is inside MechaNetSetup.exe
Everything of our own is made from this repository (GPL-3.0-or-later). The other parts are taken unchanged from their official releases, except where it is said.

| Part | License | Source |
|---|---|---|
| Node.js 24.24.0, `node/node.exe` | MIT, the text with the licenses of its libraries is in `node/LICENSE` | https://github.com/nodejs/node |
| CPython 3.11, folder `python`: the interpreter and a part of its library, compiled by us without dates. From the official Blender 4.5.18 | PSF license, `python/LICENSE.txt` | https://github.com/python/cpython |
| libffi, bzip2, liblzma inside the modules of CPython | MIT; bzip2 license; public domain | https://github.com/libffi/libffi, https://sourceware.org/bzip2, https://github.com/tukaani-project/xz |
| `python/vcruntime140.dll`, `vcruntime140_1.dll` | runtime library of Microsoft Visual C++, which comes with the compiler. **The only part without open sources** | https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist |
| @ethereumjs/rlp, tx, util 10.2.0 | MPL-2.0 | https://github.com/ethereumjs/ethereumjs-monorepo |
| @ethereumjs/common 10.2.0 | MIT | the same |
| @noble/curves 2.5.2, @noble/hashes 2.5.1 | MIT | https://github.com/paulmillr/noble-curves, https://github.com/paulmillr/noble-hashes |
| eventemitter3 5.0.4 | MIT | https://github.com/primus/eventemitter3 |
| the Python of the locked room: Pyodide, numpy, pytest | see `agent/py/LICENSES.md`, changed as said there | the same file |

Blender is not inside. If the person chooses video, the program downloads the official file from blender.org and compares its sum.
