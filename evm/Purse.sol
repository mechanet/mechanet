// SPDX-License-Identifier: MIT
pragma solidity ^0.8.30;
// §67-68, §144: THE COMPUTE BALANCE, for the trial. It holds dollars; coins are bought in the pool for each order, exactly as many as it needs, so all limits are in dollars. Only the owner puts in, exchanges and withdraws money.
// The agent can only start work: by itself within the owner's limits, above them after the owner approves that very job. Refunds come back as coins; they are the owner's, the agent cannot spend them.
import {Hub, IUni, Coin, IERC20} from "./Coin.sol";

interface IWork {
    function order(address who, uint32 soon, uint32 job, address site, bytes32 file, uint16 n, uint64 price, uint32 size, uint8 dS, uint8 dP, uint32 time, uint32 term) external returns (uint256);
    function accept(uint256 o) external; function part(uint256 o, uint256[] calldata ks) external; function cancel(uint256 o) external; function ask(uint256 o) external; function gone(uint256 o) external; function nofiles(uint256 o) external; function complain(uint256 o, uint16 k, uint16 place) external; function withdraw() external;
    /// everything about small pieces goes through one door of the same contract
    function pieces(bytes calldata data) external;
}
interface IPieces { function pieces(bytes calldata data) external returns (uint256); }        // the same door, when the answer is needed: the number of an order
interface IBits { function order(address who, uint32 job, address site, bytes32 file, uint32 n, uint64 price, uint32 term) external returns (uint256); function blame(uint256 o, uint32 k, address w, bytes32 a, bytes32 salt, uint8 v, bytes32 r, bytes32 s) external; function nofiles(uint256 o, uint32 k) external; }

contract Purse {
    address public immutable owner; IWork immutable work; IUni immutable pool; IERC20 immutable usd; Coin immutable coin;
    address public agent; uint public one; uint public daily; uint public today; uint public spent; uint public nonce; mapping(address => bool) public sites; mapping(bytes32 => bool) public allowed;      // one - how many dollars per order are allowed without asking (0 - always ask), daily - per day
    struct Job { uint32 job; address site; bytes32 file; uint16 n; uint64 price; uint32 size; uint8 dS; uint8 dP; uint32 time; uint32 term; uint64 max; }      // price is in coins, max - at most so many dollars for the whole order
    struct Bit { uint32 job; address site; bytes32 file; uint32 n; uint64 price; uint32 term; uint64 max; }                                                              // small pieces: n pieces at price
    error No(bytes32 why); event Ordered(uint256 id, uint256 usd, bool asked);
    function ok(bool q, bytes32 why) internal pure { if (!q) revert No(why); }
    modifier boss() { ok(msg.sender == owner, "owner only"); _; } modifier bot() { ok(msg.sender == agent || msg.sender == address(this), "agent only"); _; }
    constructor(address o, IWork w, Hub h) { owner = o; work = w; pool = h.pool(); usd = h.usd(); coin = h.coin(); h.coin().approve(address(w), type(uint256).max); }

    // --- the owner
    function rules(address a, uint256 perOrder, uint256 perDay) external boss { agent = a; one = perOrder; daily = perDay; nonce++; }           // a new key also cancels all old signatures; agent = 0 switches it off
    function site(address s, bool x) external boss { sites[s] = x; }
    function take(uint256 dollars, uint256 coins) external boss { ok(usd.transfer(owner, dollars), "money"); coin.transfer(owner, coins); }

    /// approve one job: h is the fingerprint of all its terms together with the price. Valid once
    function allow(bytes32 h, bool x) external boss { allowed[h] = x; }
    /// coins of refunds and earnings -> dollars of the balance, for min or more
    function convert(uint256 coins, uint256 min) external boss { sell(coins, min); }
    /// coins for somebody, bought with the dollars of the balance: the deposit of the owner's own worker
    function get(uint256 coins, uint256 max, address to) external boss { buy(coins, max); coin.transfer(to, coins); }
    function sell(uint256 coins, uint256 min) internal { ok(coins > 0 && coins < 1 << 127, "bad"); (, int256 u) = pool.swap(address(this), true, int256(coins), 4295128740, ""); ok(uint(-u) >= min, "price"); }
    /// exactly so many coins for at most max dollars; returns what they have cost
    function buy(uint256 coins, uint256 max) internal returns (uint256) { ok(coins > 0 && coins < 1 << 127, "bad"); (int256 c, int256 u) = pool.swap(address(this), false, -int256(coins), 1461446703485210103287273052203988822378723970341, ""); ok(c == -int256(coins), "pool"); ok(uint(u) <= max, "price"); return uint(u); }
    /// the pool asks for its side of the exchange. It calls only whoever has called it: buy and sell
    function uniswapV3SwapCallback(int256 c, int256 u, bytes calldata) external { ok(msg.sender == address(pool), "pool only"); if (u > 0) ok(usd.transfer(msg.sender, uint(u)), "money"); else coin.transfer(msg.sender, uint(c)); }

    // --- the agent. From here it can only start work, accept it and complain; coins and dollars are out of its reach
    function idOf(Job calldata j) public pure returns (bytes32) { return keccak256(abi.encode(j)); }
    function order(Job calldata j) external bot returns (uint256 id) {
        uint x = buy(uint(j.n)*j.price, j.max); bool asked = spend(idOf(j), x, j.site);
        id = work.order(address(0), 0, j.job, j.site, j.file, j.n, j.price, j.size, j.dS, j.dP, j.time, j.term); emit Ordered(id, x, asked);
    }
    function bitOf(Bit calldata j) public pure returns (bytes32) { return keccak256(abi.encode(bytes32("bit"), j)); }
    function small(Bit calldata j) external bot returns (uint256 id) { uint x = buy(uint(j.n)*j.price, j.max); bool asked = spend(bitOf(j), x, j.site); id = IPieces(address(work)).pieces(abi.encodeCall(IBits.order, (address(0), j.job, j.site, j.file, j.n, j.price, j.term))); emit Ordered(id, x, asked); }
    /// a complaint takes a small deposit in coins (bail). They are bought too, so complaints count towards the same limits
    function blame(address site, uint256 bail, uint256 max, uint256 o, uint32 k, address w, bytes32 a, bytes32 salt, uint8 v, bytes32 r, bytes32 s) external bot { spend(keccak256(abi.encode(bytes32("blame"), o, k, w)), buy(bail, max), site); work.pieces(abi.encodeCall(IBits.blame, (o, k, w, a, salt, v, r, s))); }
    function noanswers(address site, uint256 bail, uint256 max, uint256 o, uint32 k) external bot { spend(keccak256(abi.encode(bytes32("noanswers"), o)), buy(bail, max), site); work.pieces(abi.encodeCall(IBits.nofiles, (o, k))); }
    /// the owner's limit: either they approved exactly this, or the amount is small
    function spend(bytes32 h, uint x, address s) internal returns (bool asked) { ok(sites[s], "site"); asked = allowed[h]; if (asked) allowed[h] = false; else { ok(x <= one, "ask owner"); uint d = block.timestamp/1 days; if (d != today) { today = d; spent = 0; } spent += x; ok(spent <= daily, "day"); } }
    function accept(uint256 o) external bot { work.accept(o); } function part(uint256 o, uint256[] calldata ks) external bot { work.part(o, ks); } function cancel(uint256 o) external bot { work.cancel(o); }
    /// §123: the site is silent: ask it in the blockchain, and three hours later take the money back
    function ask(uint256 o) external bot { work.ask(o); } function gone(uint256 o) external bot { work.gone(o); }
    /// the same deposit for a big order: a quarter of the packet price or less, once per packet
    function complain(address site, uint256 bail, uint256 max, uint256 o, uint16 k, uint16 place) external bot { spend(keccak256(abi.encode(bytes32("complain"), o, k)), buy(bail, max), site); work.complain(o, k, place); } function nofiles(address site, uint256 bail, uint256 max, uint256 o) external bot { spend(keccak256(abi.encode(bytes32("nofiles"), o)), buy(bail, max), site); work.nofiles(o); }
    function refund() external { work.withdraw(); }                  // refunds come here too, anybody may push
    /// the agent needs no gas: it signs a command, and the site or anybody else sends it. A signature is valid once, only here and until its deadline
    function act(bytes calldata data, uint256 end, uint8 v, bytes32 r, bytes32 s) external returns (bytes memory b) {
        ok(block.timestamp <= end, "late"); address a = ecrecover(keccak256(abi.encodePacked("\x19\x01", block.chainid, address(this), nonce++, end, keccak256(data))), v, r, s); ok(a != address(0) && a == agent, "signature");
        bool q; (q, b) = address(this).call(data); if (!q) assembly ("memory-safe") { revert(add(b, 32), mload(b)) }
    }
}
