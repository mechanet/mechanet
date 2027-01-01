# Kinds of work: how to add your own (trial, the money is not real)
Nobody's permission is needed. A kind is a number and a rule in the registry `evm/Kinds.sol`; nobody can change or delete it afterwards. The network does not have to be stopped.

## First check whether you need a new kind at all
| Your task | What to use |
|---|---|
| one function over many rows of numbers | `python` (numpy is there) or `language` (a part of JavaScript) |
| any program that turns bytes into bytes: C, C++, Rust, Go, Zig | `wasm`: compile it to WebAssembly and place an order. No new kind, no new program for the workers |
| run the tests of a Python program | `tests`: a ZIP and a list of tests; `agent/suite.mjs` makes the order from a folder |
| a program that cannot be WebAssembly: a graphics card, a huge library | a new kind with a module of its own |
| the answer cannot be compared with the answer of another computer: taste, a service in time | a new contract next to these; it may use the same registry and coin |

## A program for the kind `wasm`
It imports nothing and exports three things:
- `memory`, at most 256 MB;
- `alloc(i32 size) -> i32 address`: where the input will be put;
- `run(i32 address, i32 size) -> i64`: `address << 32 | size` of the answer.

One input is one piece of work, best between 5 and 60 seconds. The order: `{"program": base64, "inputs": [base64, ...], "steps": limit for one input, "most": longest answer in bytes}`.
The answer is byte 0 and your bytes, or a single byte 1 if the program stopped by itself, ran out of steps or answered with too much. No threads, no relaxed SIMD; do not write the inside of a NaN into the answer.
`sample.mjs` is a tiny program made by hand. We have not tried compilers of real languages yet.

## Running tests: the kind `tests`
`suite(folder)` from `agent/suite.mjs` gives the order: a ZIP of `.py` and small data files, one piece for every file `test_*.py`. Hidden files, virtual environments and names that look like keys or wallets stay at home.
- `unittest` and plain functions `def test_...` work at once. pytest 9.2 is in the room: `runner: "pytest"`; a ZIP with a pytest of its own uses that one. Fixtures, parameters, marks, `conftest.py` and the settings of the project work; `project(folder)` from `agent/project.mjs` finds the tests and libraries by itself; options that need absent plugins are dropped.
- Starting the room takes 1.5 to 3 seconds for every piece: join short files into one piece (`per`).
- The world is the same on every computer: time moves only by `sleep`, randomness is computed. So a test that depends on chance gives everybody one answer.
- No network, no threads, no other programs, 128 MB of files in memory. A test that needs them is reported as failed, the others go on. About half the speed of ordinary Python.
- The answer of a piece: one JSON line `[name, result, text]` for every test, the last one is `["", "end", ""]`. Without that line the piece was cut off.
- Workers see the program. Do not send what must stay secret.

## A module of your own
One file in this folder and one line in `index.mjs`. `wasm.mjs` is a complete example. The module exports:

| Field | Meaning |
|---|---|
| `name`, `engine: "bits"` | the name in options and in the window; small pieces with an exact answer |
| `about` | the full description: the format of an order, how it is computed, what the fingerprint of an answer is. Its keccak256 goes to the registry |
| `rule` | the rule of comparison (`evm/rules.mjs`); for this engine the answers must be equal to the last bit |
| `check(j)` | throws if the order is wrong. The site, the worker and the customer all call it |
| `pieces(j)` | how many different pieces there are |
| `ask(j, i)` | the task for the locked room for piece i |
| `size(j, i)` | the exact length of the answer, or `null` |
| `plan(j, go, piece)` | tries a few pieces: `{ add, sec, wait }` - what to add to the order, seconds per piece |
| `ready()` | optional: why this computer cannot do it, or `null` |

Then add the rule: `Kinds.add([tol, floor, each, same, other, check, fine, wait], gate, about, where)`. `gate` is 0, or a contract that decides who may work in this kind.
Programs find the number by the fingerprint of the description **and** the rule, so a lookalike with another rule catches nobody.

What you need besides the module:
- at least eight workers who have switched the kind on: one computes, one checks, five judge, and somebody to spare;
- a site that takes orders: `net/bitsite.mjs --kinds yourkind`, with a deposit of at least $100;
- the trust of the workers: a module runs on their computers, so the program offers only modules that came with it.

Numbers may differ between computers in your kind? The engine of large packets (`evm/Work.sol`) compares with a tolerance, but its worker is written only for Blender so far.

Try it: `node net/bits_test.mjs 2` - a stranger adds the kind `wasm` to a living network.
