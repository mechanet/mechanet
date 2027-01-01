// SPDX-License-Identifier: MIT
pragma solidity ^0.8.30;
// PEOPLE AND MONEY, one for the whole network, whatever is computed: deposits, balances, sites, guests, the lists, the draw of people and the sharing of 100 coins.
// Two ways of taking work stand on it: a packet at a time (Work.sol) and a report about many small pieces (Bits.sol). A new kind of work needs neither: it is a line in Kinds.sol
import {IKinds, ICoin, IHub, Crowd} from "./Kinds.sol";

abstract contract People is Crowd {
    uint constant JURY = 5; uint constant NEWBIE = 5; uint constant FREE = 20; uint constant WAIT = 1 hours; uint constant PAUSE = 1 << 31; uint constant ALIVE = 70; uint constant LAST = 40; uint constant TRIES = 1500; uint constant FREELY = 255;      // TRIES: one transaction may not cost more than 16.7 million of gas, however large the network is. FREELY: a draw that does not look who is busy
    struct Man { uint96 dep; uint32 since; uint40 left; uint24 owe; uint8 busy; uint8 miss; uint8 on; bool out; uint32 off; }                // on: 0 - away, 1 - at work, 2 - in reserve (§124)
    struct Site { uint96 dep; uint96 lock; uint40 left; }
    struct Small { uint40 strike; uint32 seq; uint16 open; }        // small pieces: the last fine, the number of the next report, reports and complaints not finished yet
    mapping(address => uint256) public cash; mapping(address => Man) public men; mapping(address => Site) public sites; mapping(address => Small) public small;
    mapping(bytes32 => bool) barred; uint people; mapping(address => address) public signer; address[] none;      // signer: what the site signs receipts with; empty means the wallet itself
    event Out(address who); event Fined(address who, uint256 x); event Joined(address who);
    constructor(ICoin u, address o, IHub q, IKinds g) { coin = u; own = o; hub = q; kinds = g; }
    function pull(uint x) internal { need(coin.transferFrom(msg.sender, address(this), x), "money"); }
    function pen(address site) internal view returns (address g) { g = signer[site]; if (g == address(0)) g = site; }
    function seal(address site, bytes32 h, bytes32 r, bytes32 vs) internal view { need(ecrecover(h, uint8(uint(vs) >> 255)+27, r, bytes32(uint(vs) << 1 >> 1)) == pen(site), "receipt"); }

    // --- the draw. The length of the list is fixed BEFORE the block of the draw, and whoever joins later does not take part: nobody can adapt after seeing the draw. The cost does not depend on the number of workers
    function draw(uint32 job, uint dep, bytes32 h, uint b, uint cnt, uint want, address[4] memory not, address[] storage J, uint bar, uint lim) internal returns (address[] memory r) {
        r = new address[](want); uint m; uint old = J.length; if (cnt == 0) want = 0;
        uint T = 40*want+60; if (T > TRIES) T = TRIES; for (uint t; t < T && m < want; t++) {
            uint x = uint(keccak256(abi.encode(h, t))); Seat memory e = place[job][(x >> 32)%cnt]; address w = e.who; if (e.at >= b || w == not[0] || w == not[1] || w == not[2] || w == not[3]) continue;
            Man storage W = men[w]; Man memory q = W; if (q.on == 0 || quiet(q) || q.out || q.since >= b || q.dep < dep || (lim == 3 && q.on > 1 && t < 70)) continue; uint g = skill[job][w].good; if (q.busy > (lim == 3 && (t < FREE || g == 0) ? 0 : lim) || (g < NEWBIE && (lim != 3 || t < LAST) && uint32(x)%10 != 0)) continue;      // §120: when 40 tries found nobody for the work, a free newcomer is taken without the 1 in 10: in a network of newcomers most draws were in vain. §88: work goes to those who have nothing to do; only when 20 tries found nobody, to the busy ones. lim: at most 4 jobs at once for working, 12 for checking; busy people must judge too. §119: one job at a time until the first accepted one, so an empty wallet cannot hold four. Otherwise a large order leaves nobody to check
            bool dup; for (uint i; i < m && !dup; i++) dup = r[i] == w; for (uint i; i < old && !dup; i++) dup = J[i] == w; if (dup || (bar > 0 && barred[keccak256(abi.encode(bar, w))])) continue;
            r[m++] = w; if (lim < FREELY) W.busy = q.busy+1;
        }
        assembly ("memory-safe") { mstore(r, m) }
    }
    function ban(uint bar, address w) internal { barred[keccak256(abi.encode(bar, w))] = true; }

    // --- §107: guests, workers without money (Kinds.sol). fresh: the list of every site for every kind
    mapping(uint256 => address[]) fresh;
    function guest(address a) internal view returns (bool) { return guests[a].site != address(0) && men[a].dep < least(guests[a].job); }
    function freshOf(address site, uint32 job) internal view returns (address[] storage) { return fresh[uint(uint160(site)) << 32 | job]; }
    function unlist(address a) internal { Guest storage g = guests[a]; uint i = g.pos; if (i == 0) return; address[] storage L = freshOf(g.site, g.job); address z = L[L.length-1]; L[i-1] = z; guests[z].pos = uint32(i); L.pop(); g.pos = 0; }

    // --- people: missed, fined, excluded
    /// §164: THE SIGN OF LIFE. A program that has vanished without a word (the power, a frozen computer) used to be on the list until a draw fell on it, and every such draw took ten minutes from somebody's order. Now whoever is at work leaves a sign at least once in ALIVE minutes: by taking a batch, by a report, or by ready() when there is no work; the others are passed over. No list is walked and no money is touched.
    /// off: for one who is away - the minute they left, for one at work - the minute of the last sign. Minutes and not blocks: the network of the blockchain changes the length of a block when it likes. Nobody gains by pushing a draw later: a living program leaves a sign every 50 minutes, long before the 70, and since (a block: who came before the draw) shuts out whoever wakes up after seeing it
    function minute() internal view returns (uint32) { return uint32(block.timestamp/1 minutes); }
    function quiet(Man memory w) internal view returns (bool) { return minute() > uint(w.off)+ALIVE; }
    function sign(Man storage w) internal { if (w.on == 0) return; if (quiet(w)) w.since = uint32(block.number); w.off = minute(); }      // whoever was silent too long comes back like after sleep: seeing a draw first and waking up for it is impossible
    function sleep(Man storage w) internal { w.on = 0; w.off = minute(); }
    /// §119: whoever was called and did not come rests: an hour, and twice as long after every next time in a row, up to 64 hours. No money is taken: the lights may have gone out. One piece of good work, and the count starts anew. The upper bit of off: "not by their own will"
    function struck(Man storage w) internal { if (w.miss < 255) w.miss++; sleep(w); w.off |= uint32(PAUSE); }
    function wake(Man storage w) internal { uint f = w.off; uint m = w.miss; need(m == 0 || f < PAUSE || minute() >= (f ^ PAUSE)+(60 << (m > 7 ? 6 : m-1)), "pause"); if (w.on == 0) w.since = uint32(block.number); else sign(w); w.on = 1; w.off = minute(); }
    function gone(uint32 job, address a) internal view override returns (bool) { Man storage w = men[a]; return w.out || w.left > 0 || w.dep < least(job) || minute()-(w.off & (PAUSE-1)) >= 7 days/1 minutes; }
    function credit(address a, uint x) internal override { cash[a] += x; }
    function slashed(uint32 job, uint x) internal { books[job].slash += uint128(x); }
    function out(uint32 job, address a) internal { unlist(a); Man storage w = men[a]; if (w.out) return; w.out = true; w.on = 0; slashed(job, w.dep); w.dep = 0; emit Out(a); }
    /// 100 coins of accepted work: works - what the workers have got of all (74 of 100), 5 to site, 2 for upkeep, 3 to the creators, 10 are burned, the rest for checks. fees - what the checkers have already got of it
    function spread(uint32 job, address site, uint all, uint works, uint fees) internal { uint a = all*5/100; uint b = all*2/100; uint c = all*3/100; uint d = all/10; cash[site] += a; cash[own] += b; cash[address(hub)] += c; books[job].fund += uint128(all-works-a-b-c-d-fees); coin.burn(d); }
}
