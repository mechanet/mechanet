// SPDX-License-Identifier: MIT
pragma solidity ^0.8.30;
// §72: SMALL PIECES, a trial contract. Exact computation: a correct answer has one fingerprint. The site hands out pieces without the blockchain, and a worker submits ONE report a day for all of their pieces.
// §95: any kind of work whose correct answer is always the same to the last digit (Kinds.sol: tol 0, all 32 of 32). It works inside Work.sol, with its people and its money (People.sol); only orders, reports and cases are its own. Nobody outside has audited it: NOT fit for real money. There is no owner and there are no owner's commands.
import {IKinds, ICoin, IHub, hashAt} from "./Kinds.sol"; import {People} from "./People.sol";

/// SHARED: storage and what both halves do. Split into two contracts because one contract is limited to 24,576 bytes (§122), the same way as Work.sol
abstract contract BitBase is People {
    uint[32] gap;                                                   // the memory of Work.sol lies here: orders, packets, cases, papers
    uint constant DELAY = 10; uint constant QUIET = 3 days; uint constant NOTICE = 2 days; uint constant ALL = 21;
    uint constant JFEE = 500;                                       // a judge gets one 500th of the smallest deposit of the kind
    uint constant TRY = 10;                                         // §107: a guest's daily report may be worth a tenth of the smallest deposit more than what they have already earned
    uint8 constant LOT = 1; uint8 constant LEAF = 2; uint8 constant PICK = 3; uint8 constant CALL = 4; uint8 constant SHOW = 5; uint8 constant COURT = 6; uint8 constant GOOD = 7; uint8 constant VOID = 8; uint8 constant BACK = 9;      // report
    uint8 constant DRAW = 1; uint8 constant COMMIT = 2; uint8 constant TELL = 3; uint8 constant END = 4;                                   // court
    uint8 constant CHECK = 0; uint8 constant BLAME = 1; uint8 constant FILES = 2;                                                          // dispute with the checker; complaint about a signed answer; "answers are not handed over"

    struct Order { address who; uint64 price; uint32 n; address site; uint32 used; uint40 end; uint8 open; bool shut; bool freed; bool bad; bool tried; uint32 job; uint32 wait; bytes32 file; uint40 closed; }
    struct Report { address who; uint8 st; uint8 late; uint32 cnt; uint32 crowd; address site; uint40 dl; uint32 at; address checker; uint32 o; uint32 k; uint32 job; uint96 sum; bytes32 root; bytes32 lines; bytes32 seed; bytes32 h; bytes32 c; bytes32 ac; }
    struct Case { uint8 kind; uint8 st; uint8 level; uint8 tries; uint8 roots; uint8 shown; uint32 at; uint32 crowd; uint40 dl; uint32 o; uint32 k; uint32 rep; address who; address side; bytes32 aw; bytes32 as_; address[] J; }

    Order[] public orders; Report[] public reports; Case[] public cases;
    mapping(uint256 => mapping(address => bytes32)) public papers; mapping(uint256 => mapping(address => bytes32)) public told; mapping(bytes32 => bool) blamed;
    event Reported(uint256 id, address who, uint256 sum); event Picked(uint256 id, address who); event Called(uint256 id, address[] who); event Verdict(uint256 id, bytes32 a, uint256 yes, uint256 n); event Guilty(address who, uint256 x, bool out); event Asked(uint256 id, uint32 job, address who, address site);
    constructor(ICoin u, address o, IHub q, IKinds g) People(u, o, q, g) {}
    function soon() internal view returns (uint32) { return uint32(block.number+DELAY); }
    function low(uint a, uint b) internal pure returns (uint) { return a < b ? a : b; }

    function jfee(uint32 job) internal view returns (uint) { return least(job)/JFEE; }
    function shut(Order storage O) internal { O.shut = true; O.closed = uint40(block.timestamp); cash[O.who] += (O.n-low(O.used, O.n))*O.price; }
    function relot(Case storage K) internal { K.st = DRAW; K.at = soon(); K.crowd = crowd[orders[K.o].job]; }
    function fee(uint sum) internal pure returns (uint) { return sum*25/1000; }
    function void(Report storage R) internal { R.st = VOID; small[R.who].open--; }
    /// a guest's part of the pay becomes the deposit
    function good(Report storage R, bool checked) internal { R.st = GOOD; address a = R.who; uint32 job = R.job; Man storage w = men[a]; small[a].open--; skill[job][a].good++; w.miss = 0; uint s = R.sum; uint cut = s*R.late/10; slashed(job, cut); s -= cut; if (s < 100) { slashed(job, s); return; } uint x = s*74/100; spread(job, R.site, s, x, 0); if (checked) { men[R.checker].miss = 0; pay(job, R.checker, fee(s)); }
        if (!guest(a)) cash[a] += x; else if (!w.out) w.dep += uint96(x); else slashed(job, x); }
    function missed(address a) internal { struck(men[a]); }
    /// the first time half of the deposit (memory errors happen), the second time within 90 days the whole deposit and exclusion
    function guilty(uint32 job, address a) internal { Man storage w = men[a]; if (w.out) return; unlist(a); Small storage q = small[a]; bool x = q.strike > 0 && block.timestamp-q.strike < 90 days; uint f = x ? w.dep : w.dep/2; q.strike = uint40(block.timestamp); w.dep -= uint96(f); slashed(job, f); skill[job][a].good = 0; sleep(w); w.out = x; emit Guilty(a, f, x); }
    /// the numbers of the closed lists (People.ban): Work.sol has its own
    function caseBar(uint id) internal pure returns (uint) { return (1 << 203)+id; } function reportBar(uint id) internal pure returns (uint) { return (1 << 204)+id; }
}

/// THE COURT: complaints, judges and the rare commands. It has no money or storage of its own: it works inside Bits, with its storage. A direct call to its own address changes nothing in the network
contract BitCourt is BitBase {
    constructor(ICoin u, address o, IHub q, IKinds g) BitBase(u, o, q, g) {}
    // --- complaints
    /// the worker's signed answer is wrong. a and the salt are what the site handed over with the answer. The customer or the site may complain (two different answers for one piece)
    function blame(uint256 o, uint32 k, address w, bytes32 a, bytes32 salt, uint8 v, bytes32 r, bytes32 s) external {
        Order storage O = orders[o]; need((msg.sender == O.who || msg.sender == O.site) && k < O.n && (!O.shut || block.timestamp <= O.closed+QUIET), "no"); bytes32 key = keccak256(abi.encode(o, k, w)); need(!blamed[key] && men[w].dep > 0, "again"); blamed[key] = true;
        need(ecrecover(keccak256(abi.encode(bytes32("answer"), block.chainid, address(this), o, k, keccak256(abi.encode(w, a, salt)))), v, r, s) == w, "signature"); pull(JURY*jfee(O.job)); small[w].open++;
        Case storage K = cases.push(); K.kind = BLAME; K.o = uint32(o); K.k = k; K.who = w; K.aw = a; K.side = msg.sender; relot(K);
    }
    /// the site does not hand over the answer for piece k. The judges try to download it: 1 - it is there, 2 - it is not
    function nofiles(uint256 o, uint32 k) external { Order storage O = orders[o]; need(msg.sender == O.who && !O.tried && !O.freed && k < O.n && O.used > 0 && (!O.shut || block.timestamp <= O.closed+QUIET), "no"); O.tried = true; O.open++; pull(JURY*jfee(O.job)); Case storage K = cases.push(); K.kind = FILES; K.o = uint32(o); K.k = k; K.who = O.site; relot(K); }
    // --- the court: five judges, up to 21 if they disagree
    function callJudges(uint256 id) external {
        Case storage K = cases[id]; need(K.st == DRAW && block.number > K.at, "early"); bytes32 b = hashAt(K.at); if (b == 0) { relot(K); return; } Order storage O = orders[K.o]; uint old = K.J.length;
        address[] memory r = draw(O.job, least(O.job), keccak256(abi.encode(b, id, "judges")), K.at, K.crowd, (K.level == 0 ? JURY : ALL)-old, [O.who, O.site, K.who, K.side], K.J, caseBar(id), FREELY);
        if (old+r.length < JURY) { if (++K.tries >= 5) unsure(K); else relot(K); return; } if (r.length == 0) { decide(id, K); return; }
        for (uint i; i < r.length; i++) K.J.push(r[i]); K.st = COMMIT; K.dl = uint40(block.timestamp+O.wait); emit Called(id, r);
    }
    function judge(uint256 id, uint256 seat, bytes32 c) external { Case storage K = cases[id]; need(K.st == COMMIT && K.J[seat] == msg.sender && papers[id][msg.sender] == 0 && c != 0 && block.timestamp <= K.dl, "not called"); papers[id][msg.sender] = c; if (++K.roots == K.J.length) { K.st = TELL; K.dl = uint40(block.timestamp+WAIT); } }
    function tell(uint256 id, bytes32 a, bytes32 salt) external { Case storage K = cases[id]; need(K.st == TELL && block.timestamp <= K.dl && a != 0 && told[id][msg.sender] == 0 && papers[id][msg.sender] == keccak256(abi.encode(msg.sender, a, salt)), "not called"); told[id][msg.sender] = a; if (++K.shown == K.J.length) decide(id, K); }
    function overdue(uint256 id) external {
        Case storage K = cases[id]; need((K.st == COMMIT || K.st == TELL) && block.timestamp > K.dl, "early"); bool c = K.st == COMMIT; address[] storage J = K.J;
        for (uint i = J.length; i > 0; i--) { address a = J[i-1]; if ((c ? papers[id][a] : told[id][a]) == 0) { missed(a); ban(caseBar(id), a); if (!c) K.roots--; J[i-1] = J[J.length-1]; J.pop(); } }
        if (J.length < JURY) { if (++K.tries >= 5) unsure(K); else relot(K); } else if (c) { K.st = TELL; K.dl = uint40(block.timestamp+WAIT); } else decide(id, K);
    }
    function decide(uint id, Case storage K) internal {
        uint32 job = orders[K.o].job; uint n = K.J.length; uint best; bytes32 a; for (uint i; i < n; i++) { bytes32 x = told[id][K.J[i]]; uint c; for (uint j; j < n; j++) if (told[id][K.J[j]] == x) c++; if (c > best) { best = c; a = x; } }
        if (K.level == 0 && best*5 < n*4) { K.level = 1; relot(K); return; } if (best*3 < n*2) { unsure(K); return; }
        K.st = END; emit Verdict(id, a, best, n); bool f = K.kind == FILES; for (uint i; i < n; i++) { address j = K.J[i]; if (told[id][j] == a) { men[j].miss = 0; if (K.kind == CHECK) pay(job, j, jfee(job)); } else if (!f) guilty(job, j); }
        uint one = jfee(job); uint bail = JURY*one;
        if (K.kind == CHECK) { Report storage R = reports[K.rep]; bool side = K.as_ == a; if (!side) guilty(job, K.side); if (K.aw == a) good(R, side); else { if (side) pay(job, K.side, fee(R.sum)); guilty(job, K.who); void(R); } return; }
        bool right = f ? a == bytes32(uint(2)) : K.aw != a; Order storage O = orders[K.o];                                                                                // is the complainant right
        if (right) cash[f ? O.who : K.side] += bail; else slashed(job, bail); for (uint i; i < n; i++) if (told[id][K.J[i]] == a) pay(job, K.J[i], one);
        if (!f) { small[K.who].open--; if (right) { guilty(job, K.who); if (K.side == O.who) pay(job, O.who, O.price); } return; }
        O.open--; if (right) { if (!O.shut) shut(O); uint x = low(O.used, O.n)*O.price; Site storage z = sites[O.site]; z.dep -= uint96(x); z.lock -= uint96(uint(O.n)*O.price); cash[O.who] += x; O.bad = O.freed = true; } else O.tried = false;      // everything returns to the customer; the workers are paid from the order, and the site's deposit pays. §123: if this answer is there, another one may be missing: the customer may ask again, every time at their own cost
    }
    /// no verdict: nobody is punished, the disputed report returns to the orders, the complainant gets the deposit back and may complain again (§122)
    function unsure(Case storage K) internal { K.st = END; if (K.kind == CHECK) { void(reports[K.rep]); return; } Order storage O = orders[K.o]; if (K.kind == FILES) { O.open--; O.tried = false; cash[O.who] += JURY*jfee(O.job); } else { small[K.who].open--; cash[K.side] += JURY*jfee(O.job); blamed[keccak256(abi.encode(K.o, K.k, K.who))] = false; } }
}

/// Orders and daily reports. What is not here is passed to the court; its address is set at creation forever. A direct call to its own address changes nothing in the network
contract Bits is BitBase {
    address public immutable court;
    constructor(ICoin u, address o, IHub q, IKinds g) BitBase(u, o, q, g) { court = address(new BitCourt(u, o, q, g)); }
    fallback() external { address c = court; assembly ("memory-safe") { let m := mload(64) calldatacopy(m, 0, calldatasize()) let ok := delegatecall(gas(), c, m, calldatasize(), 0, 0) returndatacopy(m, 0, returndatasize()) switch ok case 0 { revert(m, returndatasize()) } default { return(m, returndatasize()) } } }

    // --- an order: n pieces at price. The money lies here, and the site's deposit is locked for the same amount
    function order(address who, uint32 job, address site, bytes32 file, uint32 n, uint64 price, uint32 term) external returns (uint256) {
        uint x = uint(n)*price; uint R = kinds.rule(job); need(R != 0 && uint32(R) == 0 && uint8(R >> 96) == 32, "kind"); Site storage z = sites[site]; need(n > 0 && price >= 100 && price <= 1e15 && term >= 1 days && term <= 90 days, "bad"); need(z.left == 0 && z.lock+x <= z.dep, "pledge"); young(z.lock += uint96(x)); pull(x);
        Order storage O = orders.push(); O.who = who == address(0) ? msg.sender : who; O.price = price; O.n = n; O.site = site; O.end = uint40(block.timestamp+term); O.file = file; O.job = job; O.wait = uint32(R >> 144); emit Asked(orders.length-1, job, O.who, site); return orders.length-1;
    }
    /// close: the site when all reports are in, anybody two days after the deadline. Money for unfinished work returns at once. §123: not earlier, not even the customer: the workers report once a day, and whoever closed on the last second would have the answers of that day for nothing
    function close(uint256 o) external { Order storage O = orders[o]; need(!O.shut && (msg.sender == O.site || block.timestamp > O.end+NOTICE), "no"); shut(O); }
    /// the three days for complaints have passed: the site's deposit is free. §118: at once if nothing was reported: anybody can name any site in an order, and the site closes it and gets its deposit back
    function free(uint256 o) external { Order storage O = orders[o]; need(O.shut && !O.freed && O.open == 0 && (O.used == 0 || block.timestamp > O.closed+QUIET), "no"); O.freed = true; sites[O.site].lock -= uint96(uint(O.n)*O.price); }

    // --- the daily report, one for each kind of work. lines: order number << 32 | how many pieces. The site's signature means "I gave them all these pieces and received the answers". The site signs a growing statement every few minutes
    function report(address site, bytes32 root, uint32 cnt, uint256[] calldata lines, uint8 v, bytes32 r, bytes32 s) external returns (uint256 id) {
        Man storage w = men[msg.sender]; need(w.since > 0 && !w.out && w.left == 0, "no"); sign(w); need(lines.length > 0 && lines.length <= 100, "lines"); bytes32 L = keccak256(abi.encode(lines));
        need(site != address(0) && ecrecover(keccak256(abi.encode(bytes32("report"), block.chainid, address(this), msg.sender, small[msg.sender].seq++, root, cnt, L)), v, r, s) == pen(site), "signature");
        uint sum; uint ext; uint all; uint32 job = orders[lines[0] >> 32].job;
        for (uint i; i < lines.length; i++) { Order storage O = orders[lines[i] >> 32]; uint c = uint32(lines[i]); uint u = O.used; uint n = O.n; uint P = O.price; need(O.site == site && O.job == job && !O.shut && c > 0 && u+c <= n+n/32, "order"); O.used = uint32(u+c); all += c; sum += c*P; ext += (c-(low(u+c, n)-low(u, n)))*P; }
        bool q = guest(msg.sender); need(all == cnt && sum <= w.dep+(q ? least(job)/TRY : 0) && (!q || (guests[msg.sender].pos > 0 && guests[msg.sender].site == site && guests[msg.sender].job == job)), "sum");
        if (ext > 0) { uint f = low(ext, books[job].fund); books[job].fund -= uint128(f); Site storage z = sites[site]; need(z.dep-z.lock >= ext-f, "copies"); z.dep -= uint96(ext-f); }                     // secret second copies (up to 1/32 of the order) are paid from the money for checks; if it is not enough, the site pays
        id = reports.length; Report storage R = reports.push(); R.who = msg.sender; R.st = LOT; R.cnt = cnt; R.job = job; R.crowd = crowd[job]; R.site = site; R.at = soon(); R.sum = uint96(sum); R.root = root; R.lines = L; small[msg.sender].open++; emit Reported(id, msg.sender, sum);
    }
    function get(uint256 id, uint8 st) internal view returns (Report storage R) { R = reports[id]; need(R.st == st, "state"); }
    /// remember the draw while the hash of its block can still be read. Anybody may push. If it was missed, there is a new draw, but the report loses 10 %: otherwise it would pay to sit out a bad draw
    function hold(uint256 id) public { Report storage R = get(id, LOT); need(block.number > R.at, "early"); bytes32 b = hashAt(R.at); if (b == 0) { if (R.late < 10) R.late++; R.at = soon(); return; } R.seed = keccak256(abi.encode(b, id)); R.st = LEAF; R.dl = uint40(block.timestamp+1 days); }
    /// show the piece that was drawn; a random checker is called right away
    function open(uint256 id, uint256[] calldata lines, uint32 k, bytes32 h, bytes32[] calldata P) external {
        if (reports[id].st == LOT) { hold(id); if (reports[id].st == LOT) return; } Report storage R = get(id, LEAF); need(block.timestamp <= R.dl, "late"); need(keccak256(abi.encode(lines)) == R.lines, "lines");
        uint i = uint(R.seed)%R.cnt; uint q = i; uint j; while (q >= uint32(lines[j])) q -= uint32(lines[j++]); uint o = lines[j] >> 32; need(k < orders[o].n, "piece");
        need(1 << P.length >= R.cnt && (P.length == 0 || 1 << (P.length-1) < R.cnt), "depth"); bytes32 x = keccak256(abi.encode(o, k, h)); for (uint d; d < P.length; d++) { x = i & 1 == 1 ? keccak256(abi.encode(P[d], x)) : keccak256(abi.encode(x, P[d])); i >>= 1; } need(x == R.root, "not in report");
        R.o = uint32(o); R.k = k; R.h = h; pick(id, R, R.seed, block.number);
    }
    function pick(uint id, Report storage R, bytes32 b, uint at) internal { address a = one(R, keccak256(abi.encode(b, "checker")), at, reportBar(id)); if (a == address(0)) { nobody(R); return; } R.checker = a; R.st = CALL; R.dl = uint40(block.timestamp+orders[R.o].wait); emit Picked(id, a); }
    function one(Report storage R, bytes32 h, uint at, uint bar) internal returns (address) { address[4] memory not; not[0] = R.who; not[1] = R.site; not[2] = orders[R.o].who; address[] memory r = draw(R.job, least(R.job), h, at, R.crowd, 1, not, none, bar, FREELY); return r.length == 0 ? address(0) : r[0]; }
    /// §123: a week without a single checker: the report is closed, its pieces and their money return to the orders (giveBack). Otherwise the last worker of a kind would never get the deposit back
    function nobody(Report storage R) internal { if (block.timestamp > R.dl+7 days) void(R); else again(R); }
    function again(Report storage R) internal { R.st = PICK; R.at = soon(); R.crowd = crowd[R.job]; }
    function repick(uint256 id) external { Report storage R = get(id, PICK); need(block.number > R.at, "early"); bytes32 b = hashAt(R.at); if (b == 0) again(R); else pick(id, R, keccak256(abi.encode(b, id)), R.at); }
    /// the checker submits their answer blindly: c = hash(wallet, answer, salt)
    function commit(uint256 id, bytes32 c) external { Report storage R = get(id, CALL); need(R.checker == msg.sender && c != 0 && block.timestamp <= R.dl, "not called"); R.c = c; R.st = SHOW; R.dl = uint40(block.timestamp+WAIT); }
    /// the checker opens first, then the worker: until then the worker shows the answer to nobody. §123: after the checker anybody who knows the answer of the worker may open it: the site has it. Otherwise an honest worker whose lights went out for a day would lose half of the deposit
    function show(uint256 id, bytes32 a, bytes32 salt) external {
        Report storage R = get(id, SHOW); need(block.timestamp <= R.dl && a != 0, "late");
        if (msg.sender == R.checker && R.ac == 0) { need(keccak256(abi.encode(msg.sender, a, salt)) == R.c, "changed"); R.ac = a; R.dl = uint40(block.timestamp+1 days); return; }
        need(R.ac != 0 && keccak256(abi.encode(R.who, a, salt)) == R.h, "not yours"); if (a == R.ac) { good(R, true); return; }
        if (guest(R.who) && men[R.who].dep == 0) { pay(R.job, R.checker, fee(R.sum)); unlist(R.who); void(R); return; }                          // nothing to pay judges with: no court, and the site has to give a new pass
        R.st = COURT; Case storage K = cases.push(); K.kind = CHECK; K.o = R.o; K.k = R.k; K.rep = uint32(id); K.who = R.who; K.aw = a; K.side = R.checker; K.as_ = R.ac; relot(K);
    }
    /// deadlines of a report
    function late(uint256 id) external {
        Report storage R = reports[id]; need(block.timestamp > R.dl, "early"); if (R.st == LEAF) { guilty(R.job, R.who); void(R); return; }                                       // not showing the piece means admitting guilt
        if (R.st == CALL || (R.st == SHOW && R.ac == 0)) { missed(R.checker); ban(reportBar(id), R.checker); R.c = 0; again(R); return; }
        need(R.st == SHOW, "no"); pay(R.job, R.checker, fee(R.sum)); guilty(R.job, R.who); void(R);
    }
    /// the report is rejected: all its pieces return to the orders and somebody else does them; a closed order gets money
    function giveBack(uint256 id, uint256[] calldata lines) external {
        Report storage R = get(id, VOID); need(keccak256(abi.encode(lines)) == R.lines, "lines"); R.st = BACK;
        for (uint i; i < lines.length; i++) { Order storage O = orders[lines[i] >> 32]; uint c = uint32(lines[i]); uint u = O.used; uint n = O.n; uint P = O.price; O.used = uint32(u-c); uint m = low(u, n)-low(u-c, n); books[R.job].fund += uint128((c-m)*P); if (O.bad) sites[O.site].dep += uint96(m*P); else if (O.shut) cash[O.who] += m*P; }
    }

    function count() external view returns (uint256, uint256, uint256, uint256) { return (people, orders.length, reports.length, cases.length); }
    function seats(uint256 id) external view returns (address[] memory) { return cases[id].J; }
}
