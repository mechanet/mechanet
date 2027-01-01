// SPDX-License-Identifier: MIT
pragma solidity ^0.8.30;
// §142: THE SAVER. A separate small addition for the creators: a part of the dollars that the pool's fee brings buys coins, little by little; the rest goes to the creators as dollars.
// The network does not need it: it can be connected (Hub.payTo) and disconnected on any day. It touches only the creators' own dollars. Nobody outside has audited it: NOT fit for real money.
import {IERC20, IUni, Hub} from "./Coin.sol";

contract Saver {
    uint256 public constant MOST = 50e6; uint256 constant LEAST = 1e6; uint256 constant PAUSE = 1 hours;      // $50 at once, at least $1, once an hour
    Hub public immutable hub; IERC20 immutable usd; IERC20 immutable coin; IUni immutable pool;
    uint256 public share; uint256 public left; uint256 public next;      // so many of 100 dollars buy coins; dollars that wait for that; not earlier than
    event Bought(uint256 usd, uint256 coins); event Share(uint256 share); event Paid(uint256 usd); error No(bytes32 why);
    function need(bool q, bytes32 why) internal pure { if (!q) revert No(why); }
    constructor(Hub h, uint256 s) { need(s <= 100 && address(h.pool()) != address(0), "bad"); hub = h; usd = h.usd(); coin = IERC20(address(h.coin())); pool = h.pool(); share = s; emit Share(s); }
    /// everything leaves only to this wallet: the creators' personal one, if it is named in the hub
    function home() public view returns (address) { return hub.home(hub.owner()); }
    function pay(uint256 x) internal { if (x > 0) { need(usd.transfer(home(), x), "money"); emit Paid(x); } }
    /// new dollars are divided by the share. Anybody may call it
    function sort() public { uint x = usd.balanceOf(address(this))-left; uint a = x*share/100; left += a; pay(x-a); }
    /// one purchase. Anybody may call it. No guard of the price is needed: the pool never behaves as if it held less than $100 thousand, so $50 move the price by at most 0.1 %, and whoever buys before us and sells after us pays 0.6 % of fees.
    /// Missed hours are not made up for: otherwise a big purchase would gather
    function step() external {
        sort(); need(block.timestamp >= next, "early"); uint x = left < MOST ? left : MOST; need(x >= LEAST, "empty"); next = block.timestamp+PAUSE; left -= x;
        (int256 a, int256 b) = pool.swap(home(), false, int256(x), 1461446703485210103287273052203988822378723970341, ""); need(b == int256(x), "pool"); emit Bought(x, uint(-a));
    }
    function uniswapV3SwapCallback(int256, int256 u, bytes calldata) external { need(msg.sender == address(pool), "pool only"); need(usd.transfer(msg.sender, uint(u)), "money"); }
    // --- the creators only
    /// dollars that have already come are divided by the old share. 0 stops purchases and returns everything that waits
    function set(uint256 s) external { need(msg.sender == home(), "owner only"); need(s <= 100, "bad"); sort(); share = s; emit Share(s); if (s == 0) clear(); }
    /// all waiting dollars back, and coins if somebody has sent them here by mistake. The share stays
    function out() external { need(msg.sender == home(), "owner only"); clear(); }
    function clear() internal { left = 0; pay(usd.balanceOf(address(this))); uint c = coin.balanceOf(address(this)); if (c > 0) need(coin.transfer(home(), c), "money"); }
}
