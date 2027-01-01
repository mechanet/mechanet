# Addresses of the network

Version 0.1-draft. A draft of a trial network: the contracts may be replaced by a new version, and addresses may change without notice. This file is made by `node net/api.mjs write` from the list in `net/api.mjs`; the sites give the same as `/api.json`.

The money is never here: orders, deposits, pay and disputes live in the contracts, and every payment is signed by a wallet of its owner. These addresses only prepare calls and carry files.

Anybody may write their own program for a customer or for a worker: the contracts do not ask whose program it is, only whether the answers are right. A worker's program runs scenes and code of strangers: do it in a closed room.

Refusals: a status of 400 and above with JSON: error - words in English, e and args - a code where there is one.

## The customer of the render site

Where: the address of the page itself, https://name/

Sign in with `POST /hello`: the wallet signs the text `Sign in to <home>\nThis is not a payment and gives no rights to your money.\nContract: <contract>\nTime: <ISO time>` as an ordinary personal message; the answer sets the cookie `wn`. A program without a wallet uses a pass instead: it makes up 32 random bytes, sends them as hex in the header `x-pass`, and its owner allows their sha256 on the page (`/render#pass=<sha256>`). A pass can never spend money. Every POST needs the header `x-net: 1`. `pay.mjs` is a ready client for JavaScript.

| | Address | What it does | In | Out |
|---|---|---|---|---|
| GET | `/setup.json` | the worker's program for Windows, if the site gives it |  | file - where to take it, v - the version, bytes, sha256, sig - the signature of the owner; or nothing |
| GET | `/pay.js` | the client for JavaScript: a wallet, signing in, every call below |  |  |
| GET | `/api.json` | this list |  | JSON |
| GET | `/state` (pass) | everything about the visitor: scenes with prices, orders with every frame, news, the wallet; without signing in only what is common |  | me, net, limits, wallet (dollars), coins, rate (dollars for a coin), cash, locked (coins), crew, scenes[], orders[], passes[], news[] |
| GET | `/shot/{scene}/{frame}` (pass) | a test frame made for the price |  | PNG |
| GET | `/png/{order}/{frame}` (pass) | a finished frame |  | PNG |
| GET | `/exr/{order}/{frame}` (pass) | the same frame with half-float colours |  | OpenEXR |
| GET | `/zip/{order}/{format}` (pass) | all finished frames in one archive |  | ZIP |
| GET | `/clip/{order}` (pass) | the film of the order, when `film` in /state is not 0 |  | MP4 (H.264), no sound |
| GET | `/addon.zip` | the add-on for Blender, it knows the address of this site |  | ZIP |
| POST | `/hello` | sign in | a, home, t, sig |  |
| POST | `/rpc` | a question of the wallet to the blockchain: gas, the number of a transaction, sending a signed one, its receipt, what a contract knows, the time | method, params | r - the answer, or no - the refusal |
| POST | `/scene` (pass) | send a .blend, packed, up to 300 MB; test frames and the price are free | the file; its name in the header x-name, percent-encoded | scene, tag |
| POST | `/example` | take our example instead of a file |  | scene, tag |
| POST | `/topup` | play money, only in a trial network |  |  |
| POST | `/pay` | prepare the order | scene, offer, free | calls[] - what the wallet has to sign, or order when it was a gift. With enough coins: approve, order. Otherwise approve for dollars and pay of the till, which buys the coins and orders in one transaction |
| POST | `/accept` | take the work, the money is shared out | order | calls[] |
| POST | `/part` | take the finished batches now, their people are paid at once; no complaint about them any more | order | calls[] |
| POST | `/cancel` | the money back after the deadline | order | calls[] |
| POST | `/complain` | this place of the frame is wrong | order, frame, x, y (0..1) | calls[] |
| POST | `/nofiles` | the site does not give the frames | order | calls[] |
| POST | `/take` | take the money that has come back out of the contract |  | calls[] |
| POST | `/pass` | allow a program with a pass | code - sha256 of its secret |  |
| POST | `/unpass` | switch a pass off | code - its first six signs |  |

## A worker of the render site

Where: the address of the site from the contract, https://name/site/

Every request has the header `x-files`: 65 bytes as hex, a recoverable secp256k1 signature (recovery bit first) of keccak256 of `work_network files\n<contract address without 0x>\n<METHOD> <full address of the request>\n<unix time / 300, whole>`. Nothing to register: the address behind the signature decides what is allowed. `render/handover.mjs` (`call`) is a ready client.

| | Address | What it does | In | Out |
|---|---|---|---|---|
| POST | `/guest` | a pass for a worker without money | a, gift - 1: a play deposit is welcome | job, r, vs - call enroll of the contract; or gift - so many millionths of a play coin are on their way, call join; or no - why not yet: trial, queue, wait, full, check, in |
| GET | `/guest/scene` | the scene of the trial |  | .blend |
| POST | `/guest/sums` | fingerprints of all trial frames | sums[] - sha256 | i - which one to send |
| PUT | `/guest/frame` | that frame | float32 numbers |  |
| GET | `/job/{order}` | the description of an order; its sha256 is in the contract |  | the exact text, JSON |
| GET | `/scene/{order}` | the scene of an order; its sha256 is in the description |  | .blend |
| PUT | `/packet/{batch}/{n}` | a frame of the batch drawn for you, n counts from 0 | float32 numbers, height x width x 3 (9 with the layers for denoising); with the header x-pack: 1 the same frame packed without loss as in render/shrink.mjs, about 3/5 of the size |  |
| POST | `/packet/{batch}` | all frames are sent: ask for the receipt | secret, root | r, vs - the site's signature for submit |
| POST | `/letter/{case}` | the numbers of the disputed place, from the one who was asked |  |  |
| GET | `/letter/{case}` | the same for the judges |  | JSON |
| GET | `/result/{order}/{frame}` | a finished frame for a judge |  | PNG |
| POST | `/files/{case}` | does the site still need the files of a batch in court |  | need |
| PUT | `/files/{case}/{n}` | a judge brings a frame from a mailbox |  |  |
| PUT | `/files/{case}/secret` | and the secret of the fingerprint |  | ok |
| POST | `/duty` | service work: I am free. Waits for a task: a look into a scene, trial frames for a price, finished pictures, the film. Paid by the site | a, kinds[]: blender, card, card:windows, card:linux; wait - seconds, at most 20 | t, key, kind, q, in - the files to take, out - the files to bring, beat; or nothing |
| GET | `/duty/{task}/{key}/{name}` | a file of the task |  |  |
| PUT | `/duty/{task}/{key}/{name}` | a file of the answer |  |  |
| POST | `/duty/{task}/{key}` | the answer, or an empty object - I am still computing | r: { out, sec, speed }, or fail - it cannot be computed, or drop: 1 - give it to somebody else |  |

## The site for small pieces: customers and workers

Where: the address of the site from the contract, https://name/bits/

Every request has the header `x-files`: 65 bytes as hex, a recoverable secp256k1 signature (recovery bit first) of keccak256 of `work_network files\n<contract address without 0x>\n<METHOD> <full address of the request>\n<unix time / 300, whole>`. Nothing to register: the address behind the signature decides what is allowed. `render/handover.mjs` (`call`) is a ready client.

| | Address | What it does | In | Out |
|---|---|---|---|---|
| GET | `/state` | kinds of work of this site |  | bits, site, kinds[], orders, active |
| GET | `/load` | for our own cloud: how many pieces nobody has taken yet, for how many seconds of work, how many people compute |  |  |
| GET | `/api.json` | this list |  | JSON |
| POST | `/quote?kind=name[&twice=1]` | price a job. use - how many steps one row takes, if your program has counted them: then the price comes at once; otherwise a few pieces are computed first | the job: source, rows, steps | what to pay for and how much; time - in how many seconds everything would be ready with the computers which are at work now, other orders counted. What would take longer than three days is refused, with the size that fits. rented: 1 - people are too few, rented machines will compute, and their rent is in the price; calm { price, usd, time } - the same order only for the computers of people: time in seconds or null, nobody knows; what is not done in three days is refunded. cloud { price, usd, time } - only for rented machines, when they can come. The price which is paid tells the site what was chosen. This is no secrecy: the trial pieces behind the price and the disputes are computed by whoever is at work. Pay by the call order of the contract. Or { wait: true }: still trying the pieces, send the same again |
| GET | `/order/{order}` | how the order is going |  | n, done, sure, ready, closed, stuck, usd |
| GET | `/result/{order}/{piece}` | the answer of a piece with the signature of its worker |  | who, a, z, sig, h, rep, out (base64) |
| POST | `/guest` | a pass for a worker without money | a, kinds[], gift | job, r, vs or gift or no |
| POST | `/fuel` | a little test ETH for somebody who wants to order. Only in a trial network, one a day | a | ok |
| POST | `/guest/sums` | the answer of the trial | a, out[] |  |
| GET | `/job/{hash}` | the text of a job; its fingerprint is in the contract |  | JSON |
| POST | `/take` | a piece to compute | kinds[] |  |
| POST | `/answer` | the answer, signed | o, k, a, z, sig, out (base64) |  |
| POST | `/fail` | the piece cannot be computed | o, k |  |
| POST | `/chore/{task}/{key}` | service work given out by /take: the answer, or an empty object - I am still computing | r: { out, sec, speed } or fail |  |
| POST | `/report` | the site signs the list of your answers for the contract | seq, root |  |

## A helper of a site

Where: the address of the site, both sites have it

Every request has the header `x-files`: 65 bytes as hex, a recoverable secp256k1 signature (recovery bit first) of keccak256 of `work_network files\n<contract address without 0x>\n<METHOD> <full address of the request>\n<unix time / 300, whole>`. Nothing to register: the address behind the signature decides what is allowed. `render/handover.mjs` (`call`) is a ready client., and the owner of the site has named your address

| | Address | What it does | In | Out |
|---|---|---|---|---|
| POST | `/help/take` | wait for a task | can[]: room, blender, card | t, key, q, in, out, beat |
| POST | `/help/beat/{task}/{key}` | I am still here |  |  |
| GET | `/help/in/{task}/{key}/{name}` | a file of the task |  |  |
| PUT | `/help/out/{task}/{key}/{name}` | a file of the answer |  |  |
| POST | `/help/done/{task}/{key}` | the task is done or failed | r or fail |  |

## A mailbox for encrypted files of batches in court

Where: the address of the mailbox from the card of the network

Every request has the header `x-files`: 65 bytes as hex, a recoverable secp256k1 signature (recovery bit first) of keccak256 of `work_network files\n<contract address without 0x>\n<METHOD> <full address of the request>\n<unix time / 300, whole>`. Nothing to register: the address behind the signature decides what is allowed. `render/handover.mjs` (`call`) is a ready client.

| | Address | What it does | In | Out |
|---|---|---|---|---|
| PUT | `/{batch}/job` | the description of the order |  |  |
| PUT | `/{batch}/{n}` | an encrypted frame |  |  |
| GET | `/{batch}/{n}` | the same for the judges and the site |  |  |
| PUT | `/{batch}/k{person}` | the key, sealed for one person |  |  |
| GET | `/{batch}/k{person}` | your own key |  |  |
