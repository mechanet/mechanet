// SPDX-License-Identifier: MIT
pragma solidity ^0.8.30;
// §62-63: THE CONTRACT OF THE NETWORK in the real language, for the trial. Order, packets, draw, submission, quiet check, judges, deadlines, complaints, deposits, sharing of the dollar.
// §139: everything here is paid in coins (Coin.sol), and nothing here knows what a coin costs. Of 100 coins of an order: 74 to the worker, 6 for checks, 5 to the site, 2 for upkeep, 3 to the creators, 10 are burned. Nobody outside has audited it: NOT fit for real money. There is no owner and there are no owner's commands.

contract Dollar {                                                   // a practice dollar. In the tests of orders it also stands for the coin
    mapping(address => uint256) public balanceOf; mapping(address => mapping(address => uint256)) public allowance;
    event Transfer(address indexed a, address indexed b, uint256 x);
    function mint(address a, uint256 x) external { balanceOf[a] += x; }
    mapping(address => uint256) public nonces; function DOMAIN_SEPARATOR() public view returns (bytes32) { return keccak256(abi.encode(keccak256("EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)"), keccak256("USD Coin"), keccak256("2"), block.chainid, address(this))); }
    /// a permission by signature, as in the real one (EIP-2612)
    function permit(address a, address b, uint256 x, uint256 end, uint8 v, bytes32 r, bytes32 s) external { require(block.timestamp <= end && a != address(0) && ecrecover(keccak256(abi.encodePacked("\x19\x01", DOMAIN_SEPARATOR(), keccak256(abi.encode(keccak256("Permit(address owner,address spender,uint256 value,uint256 nonce,uint256 deadline)"), a, b, x, nonces[a]++, end)))), v, r, s) == a, "signature"); allowance[a][b] = x; }
    function burn(uint256 x) external { balanceOf[msg.sender] -= x; }
    function approve(address a, uint256 x) external returns (bool) { allowance[msg.sender][a] = x; return true; }
    function transferFrom(address a, address b, uint256 x) external returns (bool) { allowance[a][msg.sender] -= x; balanceOf[a] -= x; balanceOf[b] += x; emit Transfer(a, b, x); return true; }
    function transfer(address b, uint256 x) external returns (bool) { balanceOf[msg.sender] -= x; balanceOf[b] += x; emit Transfer(msg.sender, b, x); return true; }
}

import {IKinds, ICoin, IHub, hashAt} from "./Kinds.sol"; import {People} from "./People.sol";

/// SHARED: storage and internal actions. The network is split into three contracts because one contract is limited to 24,576 bytes: Work passes what it does not know to Court, and Court to Desk. All three work with the memory of Work
abstract contract Base is People {
    uint constant DELAY = 3; uint constant POINTS = 32;      // the smallest deposit is set by the kind of work, so lists cannot be filled with empty wallets for nothing
    uint constant JURY_ALL = 101; uint constant JURY_SLIP = 21; uint constant SILENCE = 1 days; uint constant ANSWER = 3 hours; uint constant START = 10 minutes; uint immutable SPOT;             // of 10,000 checks, how many must be opened in the blockchain
    uint8 constant DRAW = 0; uint8 constant WORK = 1; uint8 constant LOT = 2; uint8 constant CASE = 3; uint8 constant OK = 4; uint8 constant PAID = 5;      // packet. PAID: the customer took it before the end of the order
    uint8 constant COMMIT = 1; uint8 constant ROOTS = 2; uint8 constant SHOW = 3; uint8 constant END = 4;                                          // case
    uint8 constant CHECKER = 0; uint8 constant DISPUTE = 1; uint8 constant CLAIM = 2; uint8 constant FILES = 3; uint8 constant RECEIPT = 4;            // kinds of cases: check, dispute of the checker, complaint about a packet, "finished work is not handed over", "the site does not sign the receipt"

    struct Order { address who; uint40 price; uint16 n; uint8 st; uint32 job;   address site; uint32 at; uint32 cnt; uint16 done; uint8 dS; uint8 dP;   bytes32 file;   uint32 size; uint40 ready; uint40 end; uint32 dur; uint16 open; uint96 cash;   uint96 bail; bool tried; uint96 spare; uint40 asked; bool silent; bool begun;   uint256 rule; }
    struct Packet { address ex; uint8 st; uint32 at; uint32 cnt; bool redo; bool late; bool tried;   bytes32 root;   address checker; uint40 id; uint40 dl; bool going; uint8 none; }
    struct Case { uint32 o; uint16 k; uint8 kind; uint8 level; uint8 st; uint32 at; uint32 cnt; uint16 place; uint16 roots; uint16 shown; uint32 src; uint8 round; uint8 tries; bool must; bool quiet;   bytes32 seed;   address side; uint40 dl; uint16 yes;   address[] J; }
    struct Paper { bytes32 root; bytes32 shown; }

    Order[] public orders; mapping(uint256 => Packet) public packets; Case[] public cases;
    mapping(uint256 => mapping(address => Paper)) public papers;
    event Drawn(uint256 key, address who); event Judges(uint256 id, address[] who); event Verdict(uint256 id, uint256 yes, uint256 n);
    event Ordered(uint256 id, uint32 job, address who, address site); event Shown(uint256 id, address who);      // so that programs find the needed transaction and do not read all the blocks of a busy network: the first one gives the public key of a wallet, the second one the opened numbers
    constructor(ICoin u, address o, IHub q, IKinds g, uint spot) People(u, o, q, g) { SPOT = spot; }
    /// the site's receipt for the files of one packet: valid for one contract, network, packet, worker and fingerprint. (r, vs) is the short form of a signature, EIP-2098
    function vouch(address site, uint key, address ex, bytes32 root, bytes32 r, bytes32 vs) internal view { seal(site, keccak256(abi.encode(address(this), block.chainid, key, ex, root)), r, vs); }
    // the rule of the kind (Kinds.sol), copied into the order: an order lives by the rule it was made under
    function sameOf(uint R) internal pure returns (uint) { return uint8(R >> 96); }
    function otherOf(uint R) internal pure returns (uint) { return uint8(R >> 104); }
    function fineOf(Order storage O) internal view returns (uint) { return uint16(O.rule >> 128)*uint(O.price); }
    function waitOf(Order storage O) internal view returns (uint) { return uint32(O.rule >> 144); }
    function soon() internal view returns (uint32) { return uint32(block.number+DELAY); }

    function seedOf(uint b) internal view returns (bytes32) { need(block.number > b, "early"); return hashAt(b); }
    // --- people: missed, fined, excluded
    function missed(address a) internal { unlist(a); Man storage w = men[a]; w.busy--; struck(w); }
    function fine(Order storage O, address a) internal { charged(O, a, fineOf(O)); }
    function charged(Order storage O, address a, uint x) internal { unlist(a); Man storage w = men[a]; if (x > w.dep) x = w.dep; w.dep -= uint96(x); skill[O.job][a].good = 0; slashed(O.job, x); emit Fined(a, x); }
    function again(Order storage O, Packet storage p) internal { p.at = soon(); p.cnt = crowd[O.job]; }
    function redo(uint key, Packet storage p) internal { ban(key+1, p.ex); p.redo = true; p.late = false; p.tried = false; p.st = DRAW; p.checker = address(0); again(orders[key >> 16], p); }
    function good(Order storage O, Packet storage p) internal { p.st = OK; Man storage w = men[p.ex]; w.busy--; w.owe++; w.miss = 0; skill[O.job][p.ex].good++; if (++O.done == O.n) O.ready = uint40(block.timestamp); }

    // --- a case: the checker, five judges (level 1) or all of them (level 2, up to 101)
    function open(uint o, uint k, uint8 kind, uint16 place, address side) internal returns (uint id) { id = cases.length; Case storage K = cases.push(); K.o = uint32(o); K.k = uint16(k); K.kind = kind; K.level = kind == CHECKER ? 0 : 1; K.place = place; K.at = soon(); K.cnt = crowd[orders[K.o].job]; if (side != address(0)) K.side = side; orders[o].open++; }
    function pk(Case storage K) internal view returns (Packet storage) { return packets[uint(K.o) << 16 | K.k]; }
    function relot(Case storage K) internal { K.st = DRAW; K.at = soon(); K.cnt = crowd[orders[K.o].job]; }
    /// §85: whoever judged the receipt of a packet has seen its files and could copy the answer, so they never check this packet; the same list holds the checkers who did not come.
    /// If three draws in a row found nobody (a small network), the list is dropped: otherwise an honest worker would wait until the deadline for nothing
    function barOf(uint id, Case storage K) internal view returns (uint) { return K.level == 0 ? (K.tries < 3 ? seen(K) : 0) : K.tries > 0 ? id+(1 << 200) : 0; }
    function seen(Case storage K) internal view returns (uint) { return (1 << 202)+(uint(K.o) << 16 | K.k); }
    function call(uint id, bytes32 h, uint b) internal {
        Case storage K = cases[id]; Order storage O = orders[K.o]; Packet storage p = pk(K); bool f = K.kind == FILES; uint old = K.J.length; uint want = K.level == 0 ? 1 : (K.level == 1 ? JURY : K.kind == RECEIPT ? JURY_SLIP : JURY_ALL)-old;
        address[] memory r = draw(O.job, fineOf(O), h, b, K.cnt, want, [O.who, f ? address(0) : p.ex, K.side, O.site], K.J, barOf(id, K), K.level > 0 ? 250 : 11);
        if (r.length == 0 && old < JURY || (K.level > 0 && old+r.length < JURY)) { for (uint i; i < r.length; i++) men[r[i]].busy--; if (K.tries < 3) K.tries++; if (block.timestamp > O.end || (K.level > 0 && K.tries >= 3)) unsure(K); else relot(K); return; }     // nobody to call: a new draw; no judges three times, or the order's deadline has passed: "no verdict"
        for (uint i; i < r.length; i++) { K.J.push(r[i]); if (K.kind == RECEIPT) ban(seen(K), r[i]); } emit Judges(id, r); K.dl = uint40(block.timestamp+waitOf(O)); K.st = COMMIT; if (r.length == 0) closed(K);
    }
    function closed(Case storage K) internal { if (K.kind >= FILES) { K.st = SHOW; K.round++; K.shown = 0; K.yes = 0; K.dl = uint40(block.timestamp+WAIT); } else { K.st = ROOTS; K.at = soon(); } }
    function shut(Case storage K) internal returns (Order storage O) { K.st = END; O = orders[K.o]; O.open--; }
    /// the packet is rejected: it goes to another worker; after a complaint the deposit of the complaint returns too
    function back(Case storage K, Order storage O, Packet storage p, bool claim) internal { if (claim) { men[p.ex].owe--; O.done--; O.ready = 0; cash[O.who] += O.bail; O.bail = 0; } else men[p.ex].busy--; redo(uint(K.o) << 16 | K.k, p); }
    function deposit(Order storage O) internal view returns (uint) { return JURY*O.price*5/100; }                 // for five judges
    function unsure(Case storage K) internal {
        Order storage O = shut(K); for (uint i; i < K.J.length; i++) men[K.J[i]].busy--; if (K.kind == FILES) { cash[O.who] += O.bail; O.bail = 0; if (block.timestamp <= O.end) O.ready = uint40(block.timestamp); O.tried = false; return; }
        Packet storage p = pk(K); if (K.kind == RECEIPT) { back(K, O, p, false); return; }
        // §123: a complaint without a verdict proves nothing: the packet stays accepted, the deposit returns, and it is possible to complain again while there is time. Otherwise in a small network without judges a customer would take back the money for good frames
        if (K.kind == CLAIM) { p.st = OK; p.tried = false; cash[O.who] += O.bail; O.bail = 0; return; } if (K.kind != CHECKER) skill[O.job][p.ex].good = 0; if (K.src > 0) skill[O.job][K.side].good = 0; back(K, O, p, false);
    }
}
/// PEOPLE, SITES AND THEIR COMPLAINTS: what is needed rarely. Called through the court, works with the memory of the first contract
contract Desk is Base {
    constructor(ICoin u, address o, IHub q, IKinds g, uint spot) Base(u, o, q, g, spot) {}
    function evict(uint32 job, address a) external { evictIt(job, a); }
    function spill(uint32 job) external { spillIt(job); }
    // --- people: a deposit, a pass of a site, a pause, leaving
    function join(uint96 dep, uint32 job) external { need(men[msg.sender].since == 0 && dep >= least(job), "in"); pull(dep); men[msg.sender] = Man(dep, uint32(block.number), 0, 0, 0, 0, 1, false, minute()); people++; emit Joined(msg.sender); enter(job, msg.sender); }
    /// I can do one more kind of work. The deposit is shared: cheating in one excludes from all. evict() is the way out of a kind
    function learn(uint32 job) external { Man storage w = men[msg.sender]; need(w.dep >= least(job) && !w.out && w.left == 0, "in"); unlist(msg.sender); enter(job, msg.sender); }
    /// §107: begin without money, with a pass of a site. Whoever missed a packet or gave a wrong one needs a new pass, and the site decides. §145: whoever has nothing unfinished may go with a new pass to another site or to another kind of work. §200: also whoever came with money and lost it on a fine: otherwise, without coins for a new deposit, that wallet could never work again
    function enroll(address site, uint32 job, bytes32 r, bytes32 vs) external {
        Man storage w = men[msg.sender]; Guest storage g = guests[msg.sender]; need((w.since == 0 || w.dep < least(job)) && !w.out && w.left == 0 && kinds.may(job, msg.sender) && sites[site].dep > 0, "in"); if (g.pos > 0) { need(w.busy == 0 && small[msg.sender].open == 0, "busy"); unlist(msg.sender); } seal(site, passOf(msg.sender, job), r, vs);
        if (w.since == 0) { people++; emit Joined(msg.sender); } wake(w); w.since = uint32(block.number); address[] storage L = freshOf(site, job); L.push(msg.sender); (g.site, g.job, g.pos) = (site, job, uint32(L.length)); g.n++; emit Invited(msg.sender, site, job);
    }
    /// the site sends its guest away and takes the packet back at once: nobody waits hours for a wallet that does nothing
    function dismiss(address a, uint256 key) external { need(guests[a].site == msg.sender && guest(a), "no"); unlist(a); Packet storage p = packets[key]; if (p.ex == a && p.st == WORK && orders[key >> 16].site == msg.sender && orders[key >> 16].st == 0) { missed(a); redo(key, p); } }
    /// add to the deposit: after a fine, or to take more expensive work
    function top(uint96 dep) external { Man storage w = men[msg.sender]; need(w.since > 0 && !w.out && w.left == 0, "no"); pull(dep); w.dep += dep; }
    /// step away or come back. Whoever comes back takes part only in draws whose block is not out yet
    /// §124: 2 - in reserve: checks and judges like everybody, but gets a packet only when nobody else is free. For hired machines that help while people are few and must not take their work
    function ready(uint8 x) external { Man storage w = men[msg.sender]; need(w.since > 0 && !w.out && w.left == 0 && x < 3, "no"); if (x == 0) { if (w.on > 0) sleep(w); return; } bool was = w.on == 2; wake(w); if (x > 1) { w.on = 2; if (!was) w.since = uint32(block.number); } }
    /// the first call is a request; 14 days later, when no work and no unpaid packets are left, the deposit is returned. §200: after 120 days it is returned whatever the counters say: an order lives 90 days at most and its last disputes about a week, so by then anybody could have finished everything, and no mistake in counting may lock the money for ever. This wallet can never come back. §126: the personal wallet of the worker may ask too, and the deposit goes only to it: a thief with the key of the program gets nothing
    function leave(address who) external { address h = hub.home(who); Man storage w = men[who]; need((msg.sender == who || msg.sender == h) && w.since > 0 && !w.out, "no"); if (w.left == 0) { unlist(who); w.left = uint40(block.timestamp); w.on = 0; return; } uint t = block.timestamp-w.left; need(t >= 14 days && (t >= 120 days || w.busy == 0 && w.owe == 0 && small[who].open == 0), "early"); cash[h] += w.dep; w.dep = 0; w.out = true; }
    // --- sites
    function siteJoin(uint96 dep) external { Site storage z = sites[msg.sender]; need(z.left == 0 && dep > 0, "no"); pull(dep); z.dep += dep; emit Joined(msg.sender); }
    function siteLeave(address who) external { address h = hub.home(who); Site storage z = sites[who]; need((msg.sender == who || msg.sender == h) && z.dep > 0, "no"); if (z.left == 0) { z.left = uint40(block.timestamp); return; } need(block.timestamp-z.left >= 14 days && z.lock == 0, "early"); cash[h] += z.dep; z.dep = 0; z.left = 0; }
    /// a separate key for receipts: it lies on the server, and a thief who steals it cannot reach the deposit or the money of the site
    function siteKey(address k) external { need(sites[msg.sender].dep > 0, "no"); signer[msg.sender] = k; }
    function withdraw() external { uint x = cash[msg.sender]; cash[msg.sender] = 0; need(coin.transfer(msg.sender, x), "money"); }
    /// §126: anybody may push somebody's money home: it can only go to the personal wallet of that person, or, if there is none, to the wallet it belongs to. So a lost key of a working wallet does not lock the money
    function send(address who) external { uint x = cash[who]; cash[who] = 0; need(coin.transfer(hub.home(who), x), "money"); }
    // --- the customer's complaints are opened here and judged in Court. They take a deposit for five judges; it returns if the customer is right
    function complain(uint256 o, uint16 k, uint16 place) external {
        Order storage O = orders[o]; Packet storage p = packets[o << 16 | k]; need(O.who == msg.sender && O.st == 0 && k < O.n && p.st == OK && !p.tried && place < 1 << O.dP && O.bail == 0 && block.timestamp <= (O.ready == 0 ? O.end : O.ready)+SILENCE, "no");
        uint x = deposit(O); pull(x); O.bail = uint96(x); p.tried = true; p.st = CASE; uint id = open(o, k, CLAIM, place, p.checker); if (p.checker != address(0) && cases[p.id].place == place) cases[id].src = uint32(p.id)+1;      // whoever checked this very spot answers for their signature
    }
    function nofiles(uint256 o) external { Order storage O = orders[o]; need(O.who == msg.sender && O.st == 0 && O.ready > 0 && !O.tried && O.open == 0 && O.bail == 0 && block.timestamp-O.ready <= SILENCE, "no"); uint x = deposit(O); pull(x); O.bail = uint96(x); O.tried = true; open(o, 0, FILES, 0, address(0)); }
    event Refused(uint256 id, uint256 key, bytes32 root, string where);
    function refused(uint256 key, bytes32 root, string calldata where) external {
        Packet storage p = packets[key]; Order storage O = orders[key >> 16]; need(p.ex == msg.sender && p.st == WORK && block.timestamp <= p.dl && O.st == 0 && root != 0, "not yours");
        need(men[msg.sender].dep >= deposit(O), "deposit"); p.root = root; p.st = CASE; uint id = open(key >> 16, key & 0xffff, RECEIPT, 0, address(0)); cases[id].dl = uint40(block.timestamp+WAIT); emit Refused(id, key, root, where);
    }
    // --- §90: THE SITE HAS DISAPPEARED. The customer asks in the blockchain "are you there?", the site answers with one cheap operation from any computer. No answer for three hours: the order ends at once, nobody waits for its term
    function ask(uint256 o) external { Order storage O = orders[o]; need(O.who == msg.sender && O.st == 0 && O.ready == 0 && !O.silent && block.timestamp-O.asked > 1 days, "no"); O.asked = uint40(block.timestamp); O.silent = true; }
    function here(uint256 o) external { Order storage O = orders[o]; need((O.site == msg.sender || signer[O.site] == msg.sender) && O.silent && O.st == 0, "no"); O.silent = false; O.begun = true; }          // §123: a second machine with the key for receipts can answer too
    /// the customer gets everything back, because without the site there is nobody to hand over the frames. Packets already accepted are paid to the workers by the deposit of the site (settle), as when finished work is hidden. Open cases end first
    function gone(uint256 o) external { Order storage O = orders[o]; need(O.who == msg.sender && O.silent && O.st == 0 && O.ready == 0 && O.open == 0 && block.timestamp-O.asked > ANSWER, "early"); drop(O); }
    // --- §118: anybody can name any site in an order and lock its deposit for 90 days, or keep people busy with work that nobody hands out. So both may say no.
    /// the site does not take this order: the customer gets everything back at once. Only in the first five minutes and until the site has signed for a packet: later it could collect the finished files of everybody and refuse to pay
    function refuse(uint256 o) external { Order storage O = orders[o]; need(O.site == msg.sender && O.st == 0 && !O.begun && O.open == 0 && !O.silent && block.timestamp <= O.asked+1 days+5 minutes, "no"); drop(O); }
    function drop(Order storage O) internal { Site storage z = sites[O.site]; z.dep -= uint96(uint(O.done)*O.price+O.cash-uint(O.n)*O.price); /* without what the customer has already taken */ z.lock -= O.cash+O.spare; cash[O.who] += O.cash; O.cash = 0; O.st = 3; O.done = 0; }
}


/// THE COURT: checks, judges, complaints. It has no money or storage of its own: it works inside Work, with its storage. A direct call to its own address changes nothing in the network
contract Court is Base {
    address public immutable desk;
    constructor(ICoin u, address o, IHub q, IKinds g, uint spot, address d) Base(u, o, q, g, spot) { need(d.code.length > 0, "desk"); desk = d; }
    fallback() external { address c = desk; assembly ("memory-safe") { let m := mload(64) calldatacopy(m, 0, calldatasize()) let ok := delegatecall(gas(), c, m, calldatasize(), 0, 0) returndatacopy(m, 0, returndatasize()) switch ok case 0 { revert(m, returndatasize()) } default { return(m, returndatasize()) } } }
    function callJudges(uint256 id) external { Case storage K = cases[id]; need(K.st == DRAW, "no"); need(K.kind != RECEIPT || block.timestamp > K.dl, "early"); bytes32 h = seedOf(K.at); if (h == 0) { relot(K); return; } call(id, keccak256(abi.encode(h, id, K.level)), K.at); }
    /// seat is the judge's place in the list, the judge passes it so that the contract does not have to search. For "finished work is not handed over" the fingerprint = hash(wallet, yes/no, salt)
    function commit(uint256 id, uint256 seat, bytes32 root) external { Case storage K = cases[id]; Paper storage x = papers[id][msg.sender]; need(K.st == COMMIT && K.J[seat] == msg.sender && x.root == 0 && root != 0 && block.timestamp <= K.dl, "not called"); x.root = root; if (++K.roots == K.J.length) closed(K); }

    // --- points: a random one in each of 32 equal strips of the spot
    function pointsOf(uint256 id) public view returns (uint256[32] memory q) { Case storage K = cases[id]; uint z = orders[K.o].size; bytes32 s = K.seed; if (K.st == ROOTS) s = keccak256(abi.encode(blockhash(K.at), id, K.round)); for (uint i; i < POINTS; i++) { uint a = i*z/POINTS; q[i] = a+uint(keccak256(abi.encode(s, i)))%((i+1)*z/POINTS-a); } }
    function begin(uint id, Case storage K) internal { if (K.st == ROOTS) { bytes32 h = seedOf(K.at); if (h == 0) { K.at = soon(); K.must = true; return; } K.seed = keccak256(abi.encode(h, id, K.round)); K.round++; K.shown = 0; K.st = SHOW; K.dl = uint40(block.timestamp+(K.kind == CLAIM ? 1 days : WAIT)); } }      // the draw of the points was missed: the quiet way is closed, open them here
    function start(uint256 id) external { begin(id, cases[id]); }
    function spot(Case storage K, bytes32 s) internal view returns (bool) { return K.must || uint(keccak256(abi.encode(s, "spot")))%10_000 < SPOT; }
    /// THE QUIET CHECK: the points were shown to each other directly and matched. The checker answers for the signature with the deposit: their fingerprint lies here
    function agree(uint256 id) external { Case storage K = cases[id]; need(K.kind == CHECKER && K.level == 0 && K.J.length == 1 && K.J[0] == msg.sender, "no"); bytes32 s = K.seed;
        if (K.st == ROOTS) { bytes32 h = seedOf(K.at); if (h == 0) { begin(id, K); return; } s = keccak256(abi.encode(h, id, K.round)); }      // the points are drawn right here and not written down: that is a third cheaper
        else need(K.st == SHOW && K.shown == 0 && block.timestamp <= K.dl, "no");
        need(!spot(K, s), "open it here"); K.quiet = true; approve(K, pk(K)); }
    function approve(Case storage K, Packet storage p) internal { address a = K.J[0]; Order storage O = shut(K); men[a].busy--; men[a].miss = 0; p.checker = a; good(O, p); }
    /// §123: the site may open them for the worker of the packet: it has the files and the secret, and everything is proved by the fingerprint anyway. Otherwise an honest worker whose lights went out would pay a fine of 40 prices
    /// open 32 points with one common proof; the last one also brings all the opened numbers and closes the case
    function show(uint256 id, uint256[32] calldata w, bytes32[] calldata P, uint256 b, address[] calldata who, uint256[32][] calldata all) external {
        Case storage K = cases[id]; begin(id, K); if (K.st != SHOW) return; need(K.kind < FILES && block.timestamp <= K.dl, "late"); Order storage O = orders[K.o]; Packet storage p = pk(K); address me = msg.sender == O.site ? p.ex : msg.sender; Paper storage x = papers[id][me]; bytes32 root; uint base; uint d = O.dS;
        if (me == p.ex) { root = p.root; base = uint(K.place) << d; d += O.dP; } else root = K.src > 0 && me == K.side ? papers[K.src-1][me].root : x.root;
        need(root != 0 && uint8(uint(x.shown)) != K.round, "not called"); need(climb(me, w, P, pointsOf(id), base, d) == root, "not from the answer");
        x.shown = mark(w, K.round); K.shown++; emit Shown(id, me); if (K.level == 0) K.dl = uint40(block.timestamp+WAIT); if (who.length > 0) verdict(id, b, who, all);                       // the checker might open at the last minute: the worker still gets an hour
    }
    function mark(uint256[32] calldata w, uint8 round) internal pure returns (bytes32) { return bytes32((uint(keccak256(abi.encode(w))) >> 8 << 8) | round); }
    function climb(address who, uint256[32] calldata w, bytes32[] calldata P, uint256[32] memory I, uint base, uint d) internal view returns (bytes32) { unchecked {
        bytes32[32] memory h; uint n = POINTS; uint z; for (uint i; i < n; i++) { I[i] += base; h[i] = keccak256(abi.encode(who, I[i], w[i])); }
        for (; d > 0; d--) { uint m; for (uint i; i < n; m++) { uint j = I[i]; bytes32 a = h[i]; bytes32 c; if (i+1 < n && j & 1 == 0 && I[i+1] == j+1) { c = h[i+1]; i += 2; } else { need(z < P.length, "short"); c = P[z++]; if (j & 1 == 1) (a, c) = (c, a); i++; }
            bytes32 q; assembly ("memory-safe") { mstore(0, a) mstore(32, c) q := keccak256(0, 64) } h[m] = q; I[m] = j >> 1; } n = m; }
        need(z == P.length && n == 1, "long"); return h[0]; }
    }
    /// how many of the 32 points match by the rule of the kind; a word holds three numbers of 64 bits and 64 bits of salt
    function alike(uint256[32] calldata a, uint256[32] calldata b, uint R) internal pure returns (uint256 n) { unchecked {
        uint tol = uint32(R); uint low = uint64(R >> 32); bool each = R >> 176 & 1 == 1;
        for (uint i; i < POINTS; i++) { uint x = a[i]; uint y = b[i]; uint x1 = x >> 192; uint x2 = uint64(x >> 128); uint x3 = uint64(x >> 64); uint t1 = max(x1, low); uint t2 = max(x2, low); uint t3 = max(x3, low); if (!each) t1 = t2 = t3 = max(t1, max(t2, t3));
            if (far(x1, y >> 192)*1e6 <= t1*tol && far(x2, uint64(y >> 128))*1e6 <= t2*tol && far(x3, uint64(y >> 64))*1e6 <= t3*tol) n++; } }
    }
    function max(uint a, uint b) internal pure returns (uint) { return a > b ? a : b; }
    function far(uint a, uint b) internal pure returns (uint) { unchecked { return a > b ? a-b : b-a; } }
    // --- the verdict. The caller brings the numbers, the contract compares them with the records. b is whom we compare with: if 2/3 agree with them, that is the majority
    function verdict(uint256 id, uint256 b, address[] calldata who, uint256[32][] calldata all) public {
        Case storage K = cases[id]; need(K.st == SHOW && K.kind < FILES, "no"); Packet storage p = pk(K); uint n = K.J.length; bool side = K.src > 0;
        need(who.length == n+(side ? 2 : 1) && K.shown == who.length && all.length == who.length && who[0] == p.ex && (!side || who[n+1] == K.side), "not all");
        for (uint i; i < who.length; i++) { if (i > 0 && i <= n) need(who[i] == K.J[i-1], "order"); need(papers[id][who[i]].shown == mark(all[i], K.round), "changed"); }
        if (K.level == 0) {
            if (alike(all[0], all[1], orders[K.o].rule) >= sameOf(orders[K.o].rule)) { approve(K, p); return; }
            if (guests[p.ex].site != address(0) && men[p.ex].dep == 0 && men[p.ex].owe == 0) { Order storage O = shut(K); address c = who[1]; men[c].busy--; men[c].miss = 0; pay(O.job, c, uint(O.price)*5/100); unlist(p.ex); skill[O.job][p.ex].good = 0; back(K, O, p, false); return; }      // a guest who has earned nothing yet has nothing to pay judges with: no court, somebody else does the packet. Otherwise a crowd of empty wallets would spend the money for checks on judges
            shut(K); men[who[1]].busy--; uint x = open(K.o, K.k, DISPUTE, K.place, who[1]); cases[x].src = uint32(id+1); return;                                        // the one who disputes also opens the points that will be drawn for the judges
        }
        need(n >= JURY, "few"); need(b > 0 && b <= n, "judge"); uint R = orders[K.o].rule; uint yes; uint no; uint[] memory q = new uint[](who.length); for (uint i; i < q.length; i++) { q[i] = i == b ? 32 : alike(all[b], all[i], R); if (i > 0 && i <= n) { if (q[i] >= sameOf(R)) yes++; else if (q[i] < otherOf(R)) no++; } }
        if (K.level == 1 && (no > 0 || yes*2 <= n)) { K.level = 2; relot(K); return; }
        need(yes*3 >= n*2, "no majority"); emit Verdict(id, yes, n); finish(K, p, who, q);
    }
    function finish(Case storage K, Packet storage p, address[] calldata who, uint[] memory q) internal {
        Order storage O = shut(K); uint fee = uint(O.price)*5/100; uint n = K.J.length; bool claim = K.kind == CLAIM; uint OTHER = otherOf(O.rule); bool fair = q[0] >= sameOf(O.rule);
        if (q[0] < OTHER) { out(O.job, p.ex); if (claim && K.src > 0 && cases[K.src-1].quiet) q[n+1] = 0; }                                                                  // signed "it matches" under somebody else's cheating: lied, even if their own submitted answer was right
        for (uint i = 1; i < q.length; i++) { if (i <= n) { men[who[i]].busy--; men[who[i]].miss = 0; } if (q[i] < OTHER) out(O.job, who[i]); }
        if (claim && fair) { slashed(O.job, O.bail); O.bail = 0; }                                                                                                 // a groundless complaint: the deposit goes to the judges
        // §118: "almost right" is not cheating, but the one whose answer was wrong pays for the court. Otherwise a vandal would spend the common money for checks with such answers, at no cost
        if (!fair) { if (q[0] >= OTHER) charged(O, p.ex, (q.length-1)*fee); } else if (!claim && q.length > n+1 && q[n+1] >= OTHER && q[n+1] < sameOf(O.rule)) charged(O, who[n+1], n*fee);
        for (uint i = 1; i < q.length; i++) if (q[i] >= (i > n ? sameOf(O.rule) : OTHER)) pay(O.job, who[i], fee);
        if (fair) { if (claim) p.st = OK; else good(O, p); } else { skill[O.job][p.ex].good = 0; back(K, O, p, claim); }      // a newcomer again, everything of theirs is checked
    }

    // --- deadlines. Anybody may push, and it pays the one who is waiting to
    /// nobody to wait for: everybody who has not answered yet is excluded. They have no deposit left and their programs have ended, so the deadline (a day in a complaint) would pass for nothing
    function idle(uint id, Case storage K) internal view returns (bool r) {
        address[] storage J = K.J; uint n = J.length; uint m = n; if (K.st == SHOW && K.kind < FILES) m += K.src > 0 ? 2 : 1;
        for (uint i; i < m; i++) { address a = i < n ? J[i] : i == n ? pk(K).ex : K.side; Paper storage x = papers[id][a]; if (K.st == COMMIT ? x.root == 0 : uint8(uint(x.shown)) != K.round) { if (!men[a].out) return false; r = true; } }
    }
    function late(uint256 id) external {
        Case storage K = cases[id]; need((K.st == COMMIT || K.st == SHOW) && (block.timestamp > K.dl || idle(id, K)), "early"); bool c = K.st == COMMIT; Order storage O = orders[K.o]; uint fee = uint(O.price)*5/100; bool f = K.kind >= FILES; Packet storage p = pk(K);
        if (!c && !f && K.shown == K.J.length+(K.src > 0 ? 2 : 1)) { need(block.timestamp > uint(K.dl)+1 days, "decide"); unsure(K); return; }                               // everybody has opened and there is no majority: a day to decide, and then "no verdict"
        bool ex = c || f || uint8(uint(papers[id][p.ex].shown)) == K.round; address[] storage J = K.J;
        if (!ex && K.level == 0 && uint8(uint(papers[id][J[0]].shown)) != K.round) ex = true;                                                                        // both are silent: nobody asked the worker to open anything, so the checker is to blame
        for (uint i = J.length; i > 0; i--) { address a = J[i-1]; Paper storage x = papers[id][a]; if (c ? x.root == 0 : uint8(uint(x.shown)) != K.round) { missed(a); ban(K.level == 0 ? seen(K) : id+(1 << 200), a); if (!c) K.roots--; J[i-1] = J[J.length-1]; J.pop(); } }
        if (!ex) { for (uint i; i < J.length; i++) { men[J[i]].busy--; pay(O.job, J[i], fee); } if (K.src > 0 && uint8(uint(papers[id][K.side].shown)) == K.round) pay(O.job, K.side, fee); shut(K); fine(O, p.ex); bool cl = K.kind == CLAIM; if (!cl) struck(men[p.ex]); back(K, O, p, cl); return; }      // submitted a fingerprint but refused to open: a fine of 40 prices, the packet goes to somebody else
        if (!c && K.src > 0 && uint8(uint(papers[id][K.side].shown)) != K.round) { fine(O, K.side); K.src = 0; }
        if (J.length >= (K.level == 0 ? 1 : JURY)) { if (c) closed(K); else if (f) files(id, K); return; }
        if (K.level > 0 && ++K.tries >= 3) { unsure(K); return; } relot(K);
    }

    // --- the answers of the judges about files
    /// a judge opens their "downloaded / not downloaded"
    function tell(uint256 id, bool yes, bytes32 salt) external { Case storage K = cases[id]; Paper storage x = papers[id][msg.sender]; need(K.kind >= FILES && K.st == SHOW && block.timestamp <= K.dl && uint8(uint(x.shown)) != K.round && x.root == keccak256(abi.encode(msg.sender, yes, salt)), "not called"); x.shown = bytes32(uint(yes ? 256 : 0) | K.round); if (yes) K.yes++; K.shown++; if (K.shown == K.J.length && K.shown >= JURY) files(id, K); }
    /// the minority is not punished, only not paid: the site could deliberately serve some and refuse others
    function files(uint id, Case storage K) internal {
        uint n = K.J.length; uint y = K.yes; if (K.level == 1 && y > 0 && y < n) { K.level = 2; relot(K); return; } bool there = y*3 >= n*2; if (!there && (n-y)*3 < n*2) { unsure(K); return; }
        Order storage O = shut(K); emit Verdict(id, y, n); if (K.kind == RECEIPT) { slip(id, K, O, there, there ? y : n-y); return; } uint96 x = O.cash; if (there) { slashed(O.job, O.bail); O.ready = uint40(block.timestamp); } else { cash[O.who] += uint(O.bail)+x; Site storage z = sites[O.site]; z.dep -= x; z.lock -= x+O.spare; O.st = 3; O.done = 0; O.cash = 0; } O.bail = 0;      // not handed over: all the money returns to the customer, and the site's deposit pays the workers
        uint fee = uint(O.price)*5/100; for (uint i; i < n; i++) { address a = K.J[i]; men[a].busy--; if ((uint(papers[id][a].shown) >> 8 == 1) == there) pay(O.job, a, fee); }
    }

    // --- §83: the site does not sign the receipt. The worker publishes the address of the files. The site has an hour to download them and sign: then nobody pays. After it the judges download the files themselves, and the loser pays them.
    // §122: the worker answers with the deposit earned here and brings no money, otherwise a dishonest site could take the work of everybody who has none in the wallet. Only the very first packet of a guest has nothing behind it: they give it back (decline)
    /// anybody may deliver the receipt until the judges have submitted. Once they are called nobody can tell who was late, so the worker and the site pay them half each: making trouble costs as much as it harms
    function signed(uint256 id, bytes32 r, bytes32 vs) external {
        Case storage K = cases[id]; need(K.kind == RECEIPT && K.st <= COMMIT && K.level == 1, "no"); Order storage O = orders[K.o]; Packet storage p = pk(K); vouch(O.site, uint(K.o) << 16 | K.k, p.ex, p.root, r, vs); shut(K);
        uint n = K.J.length; if (n > 0) { uint half = deposit(O)/2; share(id, K, take(p.ex, half)+charge(O, half), n, 0); } taken(O, p);
    }
    /// from the deposit of a worker who has lost
    function take(address a, uint x) internal returns (uint) { Man storage w = men[a]; if (x > w.dep) x = w.dep; w.dep -= uint96(x); return x; }
    function taken(Order storage O, Packet storage p) internal { p.st = LOT; if (!O.begun) O.begun = true; again(O, p); }
    /// the site pays from the part of its deposit kept for this order; when it is used up the judges get less, the common money is never touched
    function charge(Order storage O, uint x) internal returns (uint) { if (x > O.spare) x = O.spare; O.spare -= uint96(x); Site storage z = sites[O.site]; z.dep -= uint96(x); z.lock -= uint96(x); return x; }
    /// x is shared equally by n judges: those who answered w (1 - yes, 2 - no), or all of them (0)
    function share(uint id, Case storage K, uint x, uint n, uint w) internal { uint each = x/n; slashed(orders[K.o].job, x-each*n); for (uint i; i < K.J.length; i++) { address a = K.J[i]; men[a].busy--; if (w == 0 || (uint(papers[id][a].shown) >> 8 == 1) == (w == 1)) cash[a] += each; } }
    /// the verdict: the files are there - the packet is taken without a signature and the site pays; they are not - the worker pays and the packet goes to somebody else
    function slip(uint id, Case storage K, Order storage O, bool there, uint n) internal {
        Packet storage p = pk(K); uint x = deposit(O); share(id, K, there ? charge(O, x) : take(p.ex, x), n, there ? 1 : 2); if (there) taken(O, p); else { missed(p.ex); redo(uint(K.o) << 16 | K.k, p); }
    }
}

/// THE NETWORK: people, orders, packets, sharing of money. What is not here is passed to the court. The address of the court is set at creation forever: it cannot be replaced
contract Work is Base {
    address public immutable court; address public immutable bits;
    constructor(ICoin u, address o, IHub q, IKinds g, uint spot, address c, address b) Base(u, o, q, g, spot) { need(c.code.length > 0 && b.code.length > 0, "parts"); court = c; bits = b; }
    /// SMALL PIECES (Bits.sol): data is a ready call of that part. It works with the same people and the same money
    function pieces(bytes calldata data) external { address c = bits; assembly ("memory-safe") { let m := mload(64) calldatacopy(m, data.offset, data.length) let ok := delegatecall(gas(), c, m, data.length, 0, 0) returndatacopy(m, 0, returndatasize()) switch ok case 0 { revert(m, returndatasize()) } default { return(m, returndatasize()) } } }
    fallback() external { address c = court; assembly ("memory-safe") { let m := mload(64) calldatacopy(m, 0, calldatasize()) let ok := delegatecall(gas(), c, m, calldatasize(), 0, 0) returndatacopy(m, 0, returndatasize()) switch ok case 0 { revert(m, returndatasize()) } default { return(m, returndatasize()) } } }

    /// the draw of a guest: only a free one, only for a cheap packet. Those who have already given a good packet are called 10 times more often: a crowd of empty wallets does not push them out
    function visitor(Order storage O, uint key, bytes32 h) internal returns (address) {
        address[] storage L = freshOf(O.site, O.job); uint n = L.length; uint b = packets[key].at; if (b == 0) b = O.at; if (n == 0 || fineOf(O) > 2*leastOf(O.rule)) return address(0);
        for (uint t; t < 60; t++) { uint x = uint(keccak256(abi.encode(h, "guest", t))); address a = L[(x >> 32)%n]; Man storage W = men[a]; Man memory q = W; if (q.on == 0 || quiet(q) || q.busy > 0 || q.dep >= leastOf(O.rule) || a == O.who || (t < LAST && skill[O.job][a].good == 0 && uint32(x)%10 != 0) || barred[keccak256(abi.encode(key+1, a))]) continue; W.busy = 1; return a; }
        return address(0);
    }
    /// job is the number of the kind of work. time is the expected time of one packet in seconds: three times as much is given for the work, but at least 2 hours
    /// §104: who is the customer, 0 means the caller. Anybody may pay for another person: a gift of the site, a bank card; the order and the refunds belong to who. vow is the promised time in seconds, 0 means no promise: when it is broken, the share of the site goes to the customer by itself
    function order(address who, uint32 vow, uint32 job, address site, bytes32 file, uint16 n, uint64 price, uint32 size, uint8 dS, uint8 dP, uint32 time, uint32 term) external returns (uint256) {
        uint x = uint(n)*price; uint R = kinds.rule(job); need(R != 0, "kind"); Site storage z = sites[site]; need(n > 0 && price <= type(uint40).max && uint(price)*uint16(R >> 128) >= leastOf(R) && size >= POINTS && dS < 25 && dP < 11 && size <= 1 << dS && time <= 10 days && term <= 90 days, "bad"); uint dur = time*3 > 2 hours ? time*3 : 2 hours; need(term >= 2*(dur+uint32(R >> 144)) && vow < term, "term"); uint extra = x/4; need(z.left == 0 && z.lock+x+extra <= z.dep, "pledge"); young(z.lock += uint96(x+extra));      // a quarter more: for the judges of receipts
        pull(x); Order storage O = orders.push(); O.who = who == address(0) ? msg.sender : who; O.price = uint40(price); O.n = n; O.site = site; O.at = soon(); O.job = job; O.cnt = crowd[job]; O.rule = uint(uint216(R)) | (vow > 0 ? uint(term-vow) << 216 : 0); O.dS = dS; O.dP = dP; O.file = file; O.size = size; O.end = uint40(block.timestamp+term); O.asked = uint40(block.timestamp-1 days-1); O.dur = uint32(dur); O.cash = uint96(x); O.spare = uint96(extra); emit Ordered(orders.length-1, job, O.who, site); return orders.length-1;
    }

    // --- a packet. Anybody may push, but it pays the one who needs the step: the drawn worker, the drawn checker, and the unchecked worker, for the money
    function step(uint256[] calldata keys) external { for (uint i; i < keys.length; i++) one(keys[i]); }
    function one(uint key) internal {
        uint o = key >> 16; uint k = key & 0xffff; Order storage O = orders[o]; Packet storage p = packets[key]; need(k < O.n && O.st == 0, "no"); uint b = p.at == 0 ? O.at : p.at;
        if (p.st == DRAW) {
            bytes32 h = seedOf(b); address a; if (h != 0) {                                                                                                          // every fifth packet is for guests, and also the one for which nobody with a deposit is free
                h = keccak256(abi.encode(h, key, "ex")); bool g = !p.redo && uint(h)%5 == 0; if (g) a = visitor(O, key, h);
                if (a == address(0)) { address[] memory r = draw(O.job, fineOf(O), h, b, p.cnt == 0 ? O.cnt : p.cnt, 1, [O.who, address(0), address(0), address(0)], none, p.redo && p.none < 3 ? key+1 : 0, 3); if (r.length > 0) a = r[0]; else if (!g) a = visitor(O, key, h); }
            }
            if (a == address(0)) { if (p.none < 3) p.none++; again(O, p); return; }                              // §123: three draws in a row found nobody: those who have already had this packet may get it too, otherwise in a small network it would wait for the deadline
            p.none = 0; p.ex = a; p.st = WORK; p.going = false; p.dl = uint40(block.timestamp+START); emit Drawn(key, a);
        } else if (p.st == WORK) { need(block.timestamp > p.dl, "early"); missed(p.ex); redo(key, p); }
        else if (p.st == LOT) {
            bytes32 h = seedOf(b); if (h == 0) { p.late = true; again(O, p); return; } h = keccak256(abi.encode(h, key, "check"));                                 // whoever missed the draw gets a new one, but the check becomes mandatory
            if (p.late || skill[O.job][p.ex].good < NEWBIE || guest(p.ex) || uint(h)%10_000 < uint16(O.rule >> 112)) { p.st = CASE; uint id = open(o, k, CHECKER, uint16(uint(keccak256(abi.encode(h, "place")))%(1 << O.dP)), address(0)); p.id = uint40(id); call(id, h, b); }
            else good(O, p);
        } else need(false, "nothing");
    }
    /// §119: "I am here and I have begun": only from now on does the worker have the whole time. Whoever does not say it in ten minutes is not there, and the packet goes to another one
    function take(uint256 key) external { Packet storage p = packets[key]; Order storage O = orders[key >> 16]; need(p.ex == msg.sender && p.st == WORK && !p.going && block.timestamp <= p.dl && O.st == 0, "not yours"); p.going = true; p.dl = uint40(block.timestamp+O.dur); sign(men[msg.sender]); }
    /// §81: work can be submitted only with the site's receipt "I have received the files of this packet from this worker and compared the fingerprint". Without it a worker could submit a fingerprint and not hand over the files, and the site would pay for the complaint.
    function submit(uint256 key, bytes32 root, bytes32 r, bytes32 vs) external {
        Packet storage p = packets[key]; Order storage O = orders[key >> 16]; need(p.ex == msg.sender && p.st == WORK && block.timestamp <= p.dl && O.st == 0, "not yours"); vouch(O.site, key, msg.sender, root, r, vs); p.root = root; p.st = LOT; if (!O.begun) O.begun = true; again(O, p);
    }


    // --- acceptance and sharing of the dollar; in parts, so that a large order fits
    function accept(uint256 o) external { Order storage O = orders[o]; need(O.ready > 0 && O.st == 0 && O.open == 0 && (O.who == msg.sender || block.timestamp-O.ready > SILENCE), "no"); end(O); }
    /// the deadline has passed and not everything is ready: money for the unfinished part returns, the finished part is paid for. If the customer has vanished, anybody may do it three days later, otherwise the workers would not get theirs
    function cancel(uint256 o) external { Order storage O = orders[o]; need(O.ready == 0 && O.st == 0 && O.open == 0 && block.timestamp > O.end && (O.who == msg.sender || block.timestamp-O.end > SILENCE), "no"); end(O); }
    /// the worker does not take this packet (an unknown site, the computer is needed for something else): it goes to another one at once, without waiting for the deadline and without a mark for the worker
    function decline(uint256 key) external { Packet storage p = packets[key]; need(p.ex == msg.sender && p.st == WORK && orders[key >> 16].st == 0, "not yours"); men[msg.sender].busy--; redo(key, p); }
    function end(Order storage O) internal { O.st = 1; sites[O.site].lock -= O.cash+O.spare; O.done = 0; }
    /// not ready by the promised time. The upper bits of the rule keep how long before the deadline that was
    function tardy(Order storage O) internal view returns (bool) { uint g = O.rule >> 216; return g > 0 && (O.ready == 0 ? block.timestamp : O.ready) > O.end-g; }
    /// the 74 coins of a guest stay here as the deposit. An excluded guest gets nothing: they go to the money for checks
    function settle(uint256 o, uint16 m) external {
        Order storage O = orders[o]; bool bad = O.st == 3; need(O.st == 1 || bad, "no"); uint a = O.done; uint z = a+m > O.n ? O.n : a+m; need(z > a, "all"); O.done = uint16(z); uint[] memory L = new uint[](z-a); for (uint i; i < L.length; i++) L[i] = a+i; divide(o, O, L, bad, false); if (z == O.n) O.st = 2;
    }
    /// §121: the customer takes some of the finished packets now, without waiting for the rest: their people are paid at once and the site's deposit for them is free. Otherwise the more orders there are, the more money a site must keep locked.
    /// What is taken is taken: no complaint about it any more. For everything else nothing changes. When all is taken, the order is over
    function part(uint256 o, uint256[] calldata ks) external {
        Order storage O = orders[o]; need(O.who == msg.sender && O.st == 0 && ks.length > 0 && !(O.tried && O.bail > 0), "no"); divide(o, O, ks, false, true);
        uint s = O.cash/4; uint free = ks.length*O.price; if (s < O.spare) { free += O.spare-s; O.spare = uint96(s); } sites[O.site].lock -= uint96(free); if (O.cash == 0) O.st = 2;
    }
    function divide(uint o, Order storage O, uint[] memory ks, bool bad, bool some) internal {
        uint P = O.price; uint work = P*74/100; uint five = P*5/100; uint f; uint done; uint none; uint given;
        for (uint i; i < ks.length; i++) {
            uint k = ks[i]; need(k < O.n, "no"); Packet storage p = packets[o << 16 | k]; address w = p.ex; Man storage W = men[w]; if (p.st != OK) { need(!some, "not ready"); if (p.st == PAID) continue; none++; if (p.st == WORK || p.st == LOT) W.busy--; continue; } if (some) p.st = PAID; done++; W.owe--;
            if (!guest(w)) { cash[w] += work; given += work; } else if (!W.out) { W.dep += uint96(work); given += work; }
            if (p.checker != address(0)) { cash[p.checker] += five; f += five; }
        }
        if (bad) { slashed(O.job, done*P-given-f); return; }
        O.cash -= uint96((done+none)*P); cash[O.who] += none*P; slashed(O.job, done*work-given); if (done > 0) spread(O.job, tardy(O) ? O.who : O.site, done*P, done*work, f);
    }
    function count() external view returns (uint256, uint256, uint256) { return (people, orders.length, cases.length); }
    function seats(uint256 id) external view returns (address[] memory) { return cases[id].J; }
}

/// for tests only: a registry of kinds without limits, so that checks can be switched off
contract LooseKinds { uint256[] r; function put(uint256 x) external { r.push(x); } function rule(uint256 id) external view returns (uint256) { return id < r.length ? r[id] : 0; } function may(uint256 id, address) external view returns (bool) { return id < r.length; } }
contract Probe is Court { constructor(ICoin u, address o, IHub q, IKinds g, uint spot, address d) Court(u, o, q, g, spot, d) {} function probe(uint o, uint want, uint lim, bytes32 h) external { address[] memory r = draw(orders[o].job, fineOf(orders[o]), h, block.number, crowd[orders[o].job], want, [address(0), address(0), address(0), address(0)], none, 0, lim); emit Judges(o, r); } }      // the bare draw, for the test of a big network (big.mjs)
contract Guard { mapping(address => bool) public may; function put(address a, bool x) external { may[a] = x; } }      // a pass, for tests

/// "Head-on", as in the practice contract: every point with its own proof, all numbers are stored in the contract
contract Naive {
    mapping(address => bytes32) root; mapping(address => uint256[32]) pts;
    function set(bytes32 r) external { root[msg.sender] = r; }
    function show(uint256[32] calldata I, uint256[32] calldata w, bytes32[][] calldata P) external { bytes32 r = root[msg.sender]; for (uint i; i < 32; i++) { bytes32 h = keccak256(abi.encode(msg.sender, I[i], w[i])); uint j = I[i]; for (uint d; d < P[i].length; d++) { h = j & 1 == 1 ? keccak256(abi.encode(P[i][d], h)) : keccak256(abi.encode(h, P[i][d])); j >>= 1; } require(h == r, "no"); pts[msg.sender][i] = w[i]; } }
}
