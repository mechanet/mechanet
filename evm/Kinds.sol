// SPDX-License-Identifier: MIT
pragma solidity ^0.8.30;
// §95: KINDS OF WORK. What can be computed changes for ever, contracts do not. So a contract knows nothing about videos, tables or programs: it knows the number of a kind and the few rules by which two answers are compared.
// Anybody may add a kind, nobody may change or delete one: a new version of a program is a new kind. A bad kind harms only those who chose it: people, experience and money for checks are separate for every kind.

/// who may work in a kind. Only for kinds that need it (certified devices, one country, one company's own machines): whoever makes such a kind decides about its people, and this is visible to all
interface IGate { function may(address who) external view returns (bool); }

contract Kinds {
    /// An answer is a row of points, a point is three numbers. Two answers are compared at 32 points
    struct Rule {
        uint32 tol;                                                 // how far two numbers may differ, in millionths; 0 - they must be equal
        uint64 floor;                                               // numbers smaller than this are compared as if they were this large: near zero a relative difference means nothing
        bool each;                                                  // false - the difference is measured against the largest of the three numbers (a colour), true - every number against itself (three separate quantities)
        uint8 same; uint8 other;                                    // from how many matching points an answer is accepted; below how many it is called cheating
        uint16 check;                                               // how many packets of 10,000 are checked by a second person (those of a newcomer always are)
        uint16 fine;                                                // the deposit and the fine, in prices of a packet
        uint32 wait;                                                // how many seconds a checker or a judge has for computing
        uint32 dep;                                                 // §139: the smallest deposit in this kind, in hundredths of a coin. Contracts know no dollars: when the coin costs ten times more, somebody adds the same kind with a smaller number
    }
    uint256[] rules; mapping(uint256 => IGate) public gate;               // no gate - anybody may come, that is the usual case
    event Kind(uint256 id, address who, uint256 rule, address gate, bytes32 about, string where);      // about - the fingerprint of the full description, where - its address: what the task looks like, which program computes it, how an answer turns into points
    error No(bytes32 why);
    function need(bool ok, bytes32 why) internal pure { if (!ok) revert No(why); }
    function add(Rule calldata r, IGate g, bytes32 about, string calldata where) external returns (uint256 id) {
        need(r.tol <= 500_000 && r.same > 16 && r.same <= 32 && r.other > 0 && r.other <= r.same, "compare"); need(r.wait >= 10 minutes && r.wait <= 7 days, "wait");
        need(r.check <= 10_000 && r.fine >= 2 && r.fine <= 1000 && uint(r.check)*r.fine >= 20_000, "cheating pays"); need(r.dep > 0, "deposit");                      // on average a cheater must lose at least twice what they win
        id = rules.length; need(id < type(uint32).max, "full"); uint x = uint(r.tol) | uint(r.floor) << 32 | uint(r.same) << 96 | uint(r.other) << 104 | uint(r.check) << 112 | uint(r.fine) << 128 | uint(r.wait) << 144 | (r.each ? 1 << 176 : 0) | uint(r.dep) << 177; rules.push(x); gate[id] = g; emit Kind(id, msg.sender, x, address(g), about, where);
    }
    /// the packed rule; 0 means there is no such kind
    function rule(uint256 id) external view returns (uint256) { return id < rules.length ? rules[id] : 0; }
    function may(uint256 id, address who) external view returns (bool) { return id < rules.length && (address(gate[id]) == address(0) || gate[id].may(who)); }
    function count() external view returns (uint256) { return rules.length; }
}
interface IKinds { function rule(uint256 id) external view returns (uint256); function may(uint256 id, address who) external view returns (bool); }

interface ICoin { function transfer(address b, uint256 x) external returns (bool); function transferFrom(address a, address b, uint256 x) external returns (bool); function burn(uint256 x) external; }
interface IHub { function home(address a) external view returns (address); }

/// THE LISTS OF PEOPLE, one for every kind: the worker, the checker and the judges of an order all come from one list. Shared by all contracts of the network
/// the hash of a block that everybody could not know before. The blockchain itself remembers 256 blocks: 8 minutes when a block took 2 seconds, 50 seconds now. Its book of history (EIP-2935) remembers 8191
function hashAt(uint b) view returns (bytes32 h) { h = blockhash(b); if (h == 0 && b < block.number && block.number-b < 8000) { (bool ok, bytes memory r) = 0x0000F90827F1C53a10cb7A02335B175320002935.staticcall(abi.encode(b)); if (ok && r.length == 32) h = abi.decode(r, (bytes32)); } }

abstract contract Crowd {
    struct Seat { address who; uint40 at; }                         // at - the block in which the person took this place
    struct Skill { uint32 pos; uint24 good; }                       // the place in the list + 1; how many packets of this kind were accepted
    struct Books { uint128 fund; uint128 slash; uint40 at; }                   // money for checks and money of the fined. Separate, so that a gang with a kind of its own cannot reach what others have earned
    IKinds immutable kinds; ICoin immutable coin; IHub immutable hub; address immutable own; mapping(uint32 => mapping(uint256 => Seat)) place; mapping(uint32 => uint32) public crowd; mapping(uint32 => mapping(address => Skill)) public skill; mapping(uint32 => Books) public books;
    event Able(address who, uint32 job, bool yes);
    /// §122: checks need less than they are given, so once a day a thirtieth of everything above eight deposits is burned: for the good of all who hold the coin, not of those who judge or accuse. Anybody may call it.
    /// §123: when nobody is left in the list of a kind, there is nobody to check, and everything is burned little by little: an abandoned kind keeps nothing for ever
    /// So the stock is about a month of the surplus and grows and shrinks together with the network by itself
    function spillIt(uint32 job) internal { Books storage b = books[job]; uint x = uint(b.fund)+b.slash; uint keep = crowd[job] > 0 ? 8*least(job) : 0; need(x > keep+30 && block.timestamp >= b.at+1 days, "early"); b.at = uint40(block.timestamp); x = (x-keep)/30; uint f = x < b.fund ? x : b.fund; b.fund -= uint128(f); b.slash -= uint128(x-f); coin.burn(x); }
    /// the smallest deposit of a kind, in the smallest parts of a coin
    function least(uint32 job) internal view returns (uint) { return leastOf(kinds.rule(job)); }
    function leastOf(uint R) internal pure returns (uint) { return uint(uint32(R >> 177))*1e4; }
    /// §122: while the network is young a mistake in it must not cost much. The deposit that a site has under unfinished orders is at most 2 million coins in the first month and twice as much in every next one; after half a year there is no limit.
    /// It is separate for every site: a common limit could be filled by anybody with their own returnable money, and the network would stop
    uint public immutable born = block.timestamp;
    function young(uint lock) internal view { uint m = (block.timestamp-born)/30 days; need(m > 5 || lock <= 2_000_000e6 << m, "young"); }
    error No(bytes32 why);
    function need(bool ok, bytes32 why) internal pure { if (!ok) revert No(why); }
    function enter(uint32 job, address a) internal { Skill storage s = skill[job][a]; need(s.pos == 0 && kinds.may(job, a), "in"); uint32 n = crowd[job]; place[job][n] = Seat(a, uint40(block.number)); crowd[job] = s.pos = n+1; emit Able(a, job, true); }
    function gone(uint32 job, address a) internal view virtual returns (bool);
    /// §107: A GUEST is a worker without money. A site lets them in with a signed pass and answers for them: they get work only from the orders of this site, one thing at a time, and everything is checked.
    /// They are not in the lists above, so they never check or judge others: empty wallets cost nothing, and a crowd of them must not decide anything. What they earn becomes their deposit, and with a whole deposit they enter the lists like everybody else
    struct Guest { address site; uint32 job; uint32 pos; uint32 n; }      // the place in the list of the site + 1; n - how many passes were used, so that an old one does not open the door again
    mapping(address => Guest) public guests; event Invited(address who, address site, uint32 job);
    function passOf(address a, uint32 job) internal view returns (bytes32) { return keccak256(abi.encode(address(this), block.chainid, bytes32("guest"), a, job, guests[a].n)); }
    /// Empty places make a draw look in vain, so anybody may take out of the list someone who has left, was excluded, has been away for a week or has lost the pass of this kind.
    /// It cannot bend a draw that is already running: the last one moves to the empty place, where this draw skips them as a newcomer, and their old place, beyond the end of the list, still holds them until someone new comes, whom it skips too
    function evictIt(uint32 job, address a) internal { Skill storage s = skill[job][a]; need(s.pos > 0 && (gone(job, a) || a == msg.sender || !kinds.may(job, a)), "no"); uint32 n = crowd[job]-1; uint32 i = s.pos-1; if (i != n) { address last = place[job][n].who; place[job][i] = Seat(last, uint40(block.number)); skill[job][last].pos = i+1; } crowd[job] = n; s.pos = 0; emit Able(a, job, false); }
    function pay(uint32 job, address a, uint fee) internal returns (bool) { Books storage b = books[job]; if (b.slash >= fee) b.slash -= uint128(fee); else if (b.fund >= fee) b.fund -= uint128(fee); else return false; credit(a, fee); return true; }
    function credit(address a, uint x) internal virtual;
}
