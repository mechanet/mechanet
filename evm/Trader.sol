// SPDX-License-Identifier: MIT
pragma solidity ^0.8.30;
// For tests only: an ordinary person at the pool (what the Uniswap site does), and a stranger who opens somebody's pool beforehand
import {IERC20, IFactory, IUni} from "./Coin.sol";
contract Trader {
    /// down: sell coins; amount > 0 - exactly so much goes in, < 0 - exactly so much comes out
    function trade(IUni p, address a, address b, bool down, int256 amount) external returns (int256 x, int256 y) { return p.swap(msg.sender, down, amount, down ? 4295128740 : 1461446703485210103287273052203988822378723970341, abi.encode(msg.sender, a, b)); }
    function uniswapV3SwapCallback(int256 x, int256 y, bytes calldata d) external { (address who, address a, address b) = abi.decode(d, (address, address, address)); if (x > 0) IERC20(a).transferFrom(who, msg.sender, uint(x)); if (y > 0) IERC20(b).transferFrom(who, msg.sender, uint(y)); }
    function early(IFactory f, address a, address b, uint160 root) external { f.createPool(a, b, 3000).initialize(root); }
}
