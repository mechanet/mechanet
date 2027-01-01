# What is inside the sealed Python (folder kit)
| Part | Licence | Source |
|---|---|---|
| Pyodide 314.0.8 | MPL-2.0, https://mozilla.org/MPL/2.0/ | https://github.com/pyodide/pyodide |
| CPython 3.14 and its standard library, compiled by Pyodide | PSF licence, https://docs.python.org/3/license.html | https://github.com/python/cpython |
| numpy 2.4.6 | BSD-3-Clause, the text is inside `numpy.zip`, folder `dist-info` | https://github.com/numpy/numpy |
| pytest 9.2.0, pluggy 1.7.0, iniconfig 2.3.1 | MIT, the texts are inside `pytest.zip`, folders `dist-info` | https://github.com/pytest-dev |
| packaging 26.4 | Apache-2.0 or BSD-2-Clause, in the same place | https://github.com/pypa/packaging |
| Pygments 2.21.1 | BSD-2-Clause, in the same place | https://github.com/pygments/pygments |

Changed by us: a step counter is inserted into the `.wasm` files (`meter.mjs`), and one line of `pyodide.asm.mjs` is switched off. `kit.py` makes these changes from the official files and contains all of them.
