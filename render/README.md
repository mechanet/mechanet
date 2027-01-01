# The path of a Blender customer (trial, the money is not real)
Start: `work_network_net_start.bat`, page http://127.0.0.1:8796/. The site and the tests of the whole path are in `../net`.

Path: a .blend file → check of the file and three test frames → price → payment into the contract → frames as they become ready → download → accept, or complain about a spot in a frame.

| File | What it does |
|---|---|
| `customer.html` | the customer's page; its texts in seven languages are in `i18n/` |
| `shop.py`, `inner.py` | one Blender run; what is executed inside Blender |
| `packet.mjs`, `keccak.mjs` | columns for the check, fingerprint of a batch of frames |
| `handover.mjs` | the court of receipts: the worker puts the encrypted files into two mailboxes, the key is sealed for the site and for each called judge, requests are signed by the wallet |
| `zip.mjs` | the archive for downloading |
| `spot_measure.py` | measurement: which shape of a piece to check |

Tests: `keccak_test.mjs`, `packet_test.mjs`, `handover_test.mjs` (seconds), `../i18n/i18n_test.mjs`.
