# The program for agents (trial, the money is not real)
**The short way, Windows, MechaNet 0.2.4 and newer:** open the tab "AI agent" of the installed program, think of a PIN, press "Turn on", give the sentence shown there to the agent (or add the line yourself), start the agent again. The owner sees its request, connects it and sets the limits. The PIN is not written to the disk and must not be told to the agent. Everything below is for those who run the project from its sources.

0. Build the Python kit once: run `python agent/py/kit.py`; it downloads two files (Pyodide and numpy, 9 MB) and compares their checksums.
1. Start the owner's program `node net/home.mjs --net https://work.cqr3d.ru` and keep the window open: it shows the address of the owner's page and the PIN.
2. Connect `agent/mcp.mjs` to your agent:
   - Claude: `claude mcp add work-network -- node path/to/agent/mcp.mjs`
   - Codex: `codex mcp add work-network -- node path/to/agent/mcp.mjs`

   Instead of adding money you can turn on "My computer works for others" on the page.
3. The agent calls `network_info`; on the page the owner presses Connect, adds money and, if they like, sets a limit that needs no approval.

Tests of a Python program: one call of `run_tests` with a folder and `max_usd`. It says when it is better to run them at home, never spends more than allowed and never pays twice for the same files. Nothing has to be configured: it reads the settings of pytest, finds the libraries in the virtual environment of the project and says which tests must stay at home (compiled libraries, threads, other programs). To look without ordering: `node agent/project.mjs FOLDER`.

Order for the agent in other computations: `price_job` (free) → `start_job` (costs money) → `job_status` → `get_result` (checks the answers); if something does not match, `complain`.
Passport of the network: `/passport`. One-minute self-check: `node agent/verify.mjs` (or the `check_network` tool). After editing files of the network: `node agent/passport.mjs write`.
The owner's page is in seven languages (`i18n/`); everything agents read is in English.
The owner's program keeps the wallet, publishes the balance contract and shows the owner's page.
Tests: `verify_test.mjs`, `lang_test.mjs`, `attack_test.mjs`, `room_test.py`, `py/py_attack.mjs`, `runs_test.mjs`, `project_test.mjs`. Without an agent: `node talk.mjs '["network_info",{}]'`.
The agent's key stays in `agent/data`.
