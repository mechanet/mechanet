// SPDX-License-Identifier: MIT
pragma solidity ^0.8.30;
// §137, §139: THE COIN. A customer buys coins in an ordinary Uniswap v3 pool and pays for work with them. Nobody outside has audited it: NOT fit for real money.
// These contracts never trade by themselves, never print and never read a price. There are no commands to print, stop or take the coins of the pool.

interface IERC20 { function transfer(address b, uint256 x) external returns (bool); function transferFrom(address a, address b, uint256 x) external returns (bool); function approve(address a, uint256 x) external returns (bool); function balanceOf(address a) external view returns (uint256); }
interface IPermit { function permit(address who, address to, uint256 x, uint256 end, uint8 v, bytes32 r, bytes32 s) external; }
interface IFactory { function createPool(address a, address b, uint24 fee) external returns (IUni); function getPool(address a, address b, uint24 fee) external view returns (address); }
interface IUni {
    function initialize(uint160 root) external; function mint(address to, int24 lo, int24 hi, uint128 amount, bytes calldata data) external returns (uint256, uint256); function burn(int24 lo, int24 hi, uint128 amount) external returns (uint256, uint256);
    function collect(address to, int24 lo, int24 hi, uint128 a, uint128 b) external returns (uint128, uint128); function swap(address to, bool down, int256 amount, uint160 limit, bytes calldata data) external returns (int256, int256);
}

/// an ordinary coin without taxes or bans. All of it exists from the first second, and it can only become less. 6 decimals, like the dollar it is traded for
contract Coin {
    string public constant name = "MechaNet test coin"; string public constant symbol = "tMNET"; uint8 public constant decimals = 6;
    uint256 public totalSupply = 60_000_000e6; mapping(address => uint256) public balanceOf; mapping(address => mapping(address => uint256)) public allowance;
    event Transfer(address indexed a, address indexed b, uint256 x); event Approval(address indexed a, address indexed b, uint256 x);
    constructor() { balanceOf[msg.sender] = totalSupply; emit Transfer(address(0), msg.sender, totalSupply); }
    function burn(uint256 x) external { balanceOf[msg.sender] -= x; totalSupply -= x; emit Transfer(msg.sender, address(0), x); }
    function approve(address a, uint256 x) external returns (bool) { allowance[msg.sender][a] = x; emit Approval(msg.sender, a, x); return true; }
    function transfer(address b, uint256 x) external returns (bool) { move(msg.sender, b, x); return true; }
    function transferFrom(address a, address b, uint256 x) external returns (bool) { uint256 q = allowance[a][msg.sender]; if (q != type(uint256).max) allowance[a][msg.sender] = q-x; move(a, b, x); return true; }
    /// §200: a permission by signature (EIP-2612). A wallet with coins and without a drop of ETH cannot even ask for an exchange; with a signature anybody can do it for them. A coin cannot be changed later, so this is here from the first day
    mapping(address => uint256) public nonces; function DOMAIN_SEPARATOR() public view returns (bytes32) { return keccak256(abi.encode(keccak256("EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)"), keccak256(bytes(name)), keccak256("1"), block.chainid, address(this))); }
    function permit(address a, address b, uint256 x, uint256 end, uint8 v, bytes32 r, bytes32 s) external {
        require(block.timestamp <= end, "late"); address q = ecrecover(keccak256(abi.encodePacked("\x19\x01", DOMAIN_SEPARATOR(), keccak256(abi.encode(keccak256("Permit(address owner,address spender,uint256 value,uint256 nonce,uint256 deadline)"), a, b, x, nonces[a]++, end)))), v, r, s); require(q != address(0) && q == a, "signature"); allowance[a][b] = x; emit Approval(a, b, x);
    }
    function move(address a, address b, uint256 x) internal { require(b != address(0), "zero"); balanceOf[a] -= x; balanceOf[b] += x; emit Transfer(a, b, x); }
}

/// §126: THE PERSONAL WALLET. A program works with a key that lies on a computer, day and night. Its owner names one more wallet, kept elsewhere: from then on deposits of that worker or site go only there, and only that wallet can change this
contract Homes {
    mapping(address => address) public safe; event Safe(address indexed who, address to); error No(bytes32 why);
    function need(bool q, bytes32 why) internal pure { if (!q) revert No(why); }
    function keep(address who, address to) external { need(msg.sender == home(who), "owner only"); safe[who] = to; emit Safe(who, to); }
    function home(address a) public view returns (address) { address s = safe[a]; return s == address(0) ? a : s; }
}

/// THE START, in one transaction: the coin, its pool, and all 60 million in that pool from the first price upwards, without a single dollar. The pool behaves as if $100 thousand were already in it.
/// The share in the pool belongs to this contract, and it has no command to take it back
contract Hub is Homes {
    int24 constant LO = -63960; int24 constant HI = 887220; uint24 constant FEE = 3000; uint160 constant ROOT = 3236497453693973162114422235;      // LO: $0.0016688 a coin; HI: the end of the scale; ROOT: the same first price as Uniswap writes it, sqrt(1.0001^LO)*2^96
    IERC20 public immutable usd; IFactory immutable factory; address public immutable owner; Coin public coin; IUni public pool; uint40 public next; address public purse;
    event Started(address coin, address pool); event Harvest(uint256 usd, uint256 burnt); event Took(uint256 coins); event Purse(address to);
    constructor(IERC20 u, IFactory f, address o) { usd = u; factory = f; owner = o; }
    /// anybody may start, once. The coin gets an address below the dollar's: then the price always means dollars for a coin. A pool that a stranger has opened beforehand is stepped over
    function start() external {
        need(address(coin) == address(0), "started"); bytes32 h = keccak256(type(Coin).creationCode); address a; uint salt;
        for (;; salt++) { a = address(uint160(uint(keccak256(abi.encodePacked(bytes1(0xff), address(this), bytes32(salt), h))))); if (a < address(usd) && factory.getPool(a, address(usd), FEE) == address(0)) break; }
        coin = new Coin{salt: bytes32(salt)}(); IUni p = pool = factory.createPool(a, address(usd), FEE); p.initialize(ROOT); (uint x, uint y) = p.mint(address(this), LO, HI, uint128((60_000_000e6*uint(ROOT)) >> 96), ""); need(address(coin) == a && y == 0 && x > 59_999_999e6, "start");
        coin.burn(coin.balanceOf(address(this))); next = uint40(block.timestamp+30 days); emit Started(a, address(p));      // what rounding has left
    }
    function uniswapV3MintCallback(uint256 x, uint256, bytes calldata) external { need(msg.sender == address(pool), "pool only"); coin.transfer(msg.sender, x); }
    /// the pool's fee of 0.3 %: coins are burned, dollars go to the creators. What people trade with cannot be touched: burn(0) only counts the fee
    function harvest() external { pool.burn(LO, HI, 0); (uint c, uint u) = pool.collect(address(this), LO, HI, type(uint128).max, type(uint128).max); if (c > 0) coin.burn(c); address to = purse; need(usd.transfer(to == address(0) ? home(owner) : to, u), "money"); emit Harvest(u, c); }
    /// §142: the creators may name another receiver of the dollars, for example Saver.sol; 0 - their own wallet again. It changes nothing for anybody else
    function payTo(address to) external { need(msg.sender == home(owner), "owner only"); purse = to; emit Purse(to); }
    /// the creators' 3 of 100 coins gather here. Once in 30 days they may take at most 5 % of what is here; a missed month is lost
    function take() external { address h = home(owner); need(msg.sender == h, "owner only"); need(next > 0 && block.timestamp >= next, "early"); next = uint40(block.timestamp+30 days); uint x = coin.balanceOf(address(this))/20; coin.transfer(h, x); emit Took(x); }
}

/// THE TILL: buy coins and pay for an order in one transaction. It keeps nothing between transactions. Whoever has coins already does not need it
contract Till {
    IERC20 immutable usd; Coin immutable coin; IUni immutable pool; address immutable work; bytes4 immutable w4; bytes4 immutable p4; bytes4 immutable b4; error No(bytes32 why);
    function need(bool q, bytes32 why) internal pure { if (!q) revert No(why); }
    /// w4 - "order" of packets, p4 - the door to small pieces ("pieces"), b4 - "order" behind that door
    constructor(Hub h, address w, bytes4 s, bytes4 p, bytes4 b) { usd = h.usd(); coin = h.coin(); pool = h.pool(); work = w; w4 = s; p4 = p; b4 = b; h.coin().approve(w, type(uint256).max); }
    /// exactly this many coins, for at most max dollars, not later than end. data is a ready call of the network's contract: "order", or "pieces" with the "order" of small pieces inside; the first field of the order, the customer, must be filled in, because refunds go there
    function pay(uint256 coins, uint256 max, uint256 end, bytes calldata data) public returns (uint256 id) {
        need(block.timestamp <= end, "late"); bool p = bytes4(data) == p4; need(p ? uint(bytes32(data[4:36])) == 32 && bytes4(data[68:72]) == b4 : bytes4(data) == w4, "order only"); need(coins > 0 && coins < 1 << 127 && uint(bytes32(p ? data[72:104] : data[4:36])) != 0, "bad");
        (int256 a, ) = pool.swap(address(this), false, -int256(coins), 1461446703485210103287273052203988822378723970341, abi.encode(msg.sender, max)); need(a == -int256(coins), "pool");
        (bool q, bytes memory r) = work.call(data); if (!q) assembly ("memory-safe") { revert(add(r, 32), mload(r)) } id = abi.decode(r, (uint256)); uint b = coin.balanceOf(address(this)); if (b > 0) coin.transfer(msg.sender, b);
    }
    /// the same with a signature instead of a separate transaction "allow". If somebody has already used the signature, the permission is there anyway
    function payBySignature(uint256 coins, uint256 max, uint256 end, bytes calldata data, uint8 v, bytes32 r, bytes32 s) external returns (uint256) { try IPermit(address(usd)).permit(msg.sender, address(this), max, end, v, r, s) {} catch {} return pay(coins, max, end, data); }
    /// the pool asks for the dollars. It calls only whoever has called it, so the customer here is always the caller of pay
    function uniswapV3SwapCallback(int256, int256 u, bytes calldata d) external { need(msg.sender == address(pool), "pool only"); (address who, uint max) = abi.decode(d, (address, uint256)); need(uint(u) <= max, "price"); need(usd.transferFrom(who, msg.sender, uint(u)), "money"); }
}
