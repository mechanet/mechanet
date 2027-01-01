# MechaNet

A network where people's computers do paid work for other people: today it renders Blender scenes and runs small computations for programs and AI agents. The money of an order is held by a contract, not by a site. Every result is checked by other people before it is paid for.

**State: a trial at https://work.cqr3d.ru. The contracts are published only in the test network Base Sepolia, the coins are play coins and are worth nothing. No outside audit has been made.** Anybody can compare the published contracts with these sources: `node net/same.mjs net.json`, where `net.json` is https://work.cqr3d.ru/net.json.

## Download the worker program
**[MechaNetSetup.exe](https://github.com/mechanet/mechanet/releases/latest/download/MechaNetSetup.exe)** (51 MB), Windows 10 or 11. The same file is on the site, with explanations in seven languages: https://work.cqr3d.ru/work. The versions are in [Releases](https://github.com/mechanet/mechanet/releases).

1. Compare the sum of the file with the one written in the release. In PowerShell: `Get-FileHash MechaNetSetup.exe`.
2. Run it. **The program is not signed yet**, so Windows may warn about an unknown publisher: "More info", then "Run anyway". Do this only if the sum is the same.
3. Administrator rights are not needed: the program goes into your own folder, `%LOCALAPPDATA%\Programs\MechaNet`, and is removed in the ordinary way in the settings of Windows. The folder with your wallet stays.
4. Choose the kinds of work. Computations need only a processor. Video needs an NVIDIA card and Blender 4.5.18: with your consent the program downloads it from blender.org (400 MB).

You receive play coins of the trial, they are worth nothing.

## What is open here, and what is not
Open is everything that works on somebody else's computer or moves somebody else's money: the worker's program with its locked rooms and its updates, the build of the installer, the contracts, the program for owners of AI agents, the add-on for Blender, the kinds of work, and the tests of all this.

**The program of the site's server is not published for now**: how it is set up and protected, and how we rent machines in clouds when there are not enough people. None of it is in the installer. What this means for you: the server never receives the key of your wallet, it cannot change a contract that is already published, and the worker's program takes no update without the author's signature.

## What is in the folders

| Folder | What is inside |
|---|---|
| `evm` | the contracts (Solidity) and their tests on a local virtual machine |
| `net` | the worker, its window, its updates, the way to the contracts; `API.md` for programs of customers |
| `render` | Blender: the locked room, comparing of frames, handing over of files |
| `agent`, `kinds` | small computations and their kinds; the program for owners of AI agents |
| `addon` | the add-on for Blender |
| `app` | the installer for Windows |
| `tests` | the tests: `npm install` in `evm`, build the Python kit (`agent/README.md`), then `node tests/all.mjs --jobs 2 --only contracts,agents,network,base` |

## What the worker's program does on your computer
- Other people's scenes and programs run in a locked room: no internet, no access to your files. Windows: AppContainer, `work_network_node_sandbox.py`. Linux: bubblewrap and a filter of system calls, `work_network_node_linux.py`; try it with `python3 work_network_node_linux_test.py`. **On Linux only computations have been tried in it, not Blender with a graphics card. There is no room for macOS.**
- The key of its wallet is an ordinary file in the program's folder. Keep there only what the deposit needs.
- It updates itself: once an hour it asks its site, and GitHub if the site is silent, for a newer version, checks the author's signature (Ed25519, `net/update.mjs`), waits until nothing is being computed and installs it. The signing key is neither on the site nor on GitHub. An older version is never taken; a version that does not start is taken back. One tick in the window switches this off.
- When the computer works for others, the installed program starts together with Windows, only as an icon near the clock (the line `MechaNet` in `HKCU\...\Run`). A tick in the window switches this off, and removing the program removes the line.
- You can join without money: the deposit grows from what you earn, and until it is full small tasks come one at a time and every one is checked. The deposit is lost for false answers and comes back when you leave.

## Check the installer
The build puts in no dates and no random numbers. The same sources, the same Node, the same Blender and the same compiler of Windows give the same file:

`node --experimental-import-meta-resolve app/build.mjs --card net.json`

Take the sources of that very release, for example `git checkout v0.2.4`: newer sources give another sum. `net.json` is the card of the network, it is attached to the release. Take the official Node 24.24.0 for Windows and Blender 4.5.18 (its folder has the Python that goes into the installer; give the path to `blender.exe` in the variable `NODE_BLENDER`), and build the Python kit first, see `agent/README.md`.

`app.json` in the release holds the same sum and the author's signature. The build prints two sums. The sum of the contents does not depend on how the file was compressed, compare it first.

## License
GPL-3.0-or-later. Libraries keep their own licenses, see `agent/py/LICENSES.md`.
