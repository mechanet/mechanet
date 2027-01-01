"""§62: gas from measure.mjs -> dollars at today's network prices (read only). python price.py"""
import base64, json, sys, urllib.request
sys.stdout.reconfigure(encoding="utf-8")
def get(u, d=None): return json.load(urllib.request.urlopen(urllib.request.Request(u, d and json.dumps(d).encode(), {"content-type": "application/json", "user-agent": "Mozilla/5.0"}), timeout=15))
def rpc(u, m, *p): r = get(u, dict(jsonrpc="2.0", id=1, method=m, params=p)); assert "result" in r, r; return r["result"]
G = {}; [G.update({k: v for k, v in json.load(open(f"out/{m}.json", encoding="utf-8")).items()}) for m in ("open", "quiet", "plain", "jury", "all", "naive")]
usd = {c: float(get(f"https://api.coinbase.com/v2/prices/{c}-USD/spot")["data"]["amount"]) for c in ("ETH", "BNB")}; print("ETH", usd["ETH"], "BNB", usd["BNB"])
N = dict(Base=("https://mainnet.base.org", "ETH"), Arbitrum=("https://arb1.arbitrum.io/rpc", "ETH"), Optimism=("https://mainnet.optimism.io", "ETH"), BNB=("https://bsc-dataseed.binance.org", "BNB"), Ethereum=("https://ethereum-rpc.publicnode.com", "ETH"))
gp = {n: int(rpc(u, "eth_gasPrice"), 16) for n, (u, _) in N.items()}; print("газ, gwei:", {n: round(x/1e9, 5) for n, x in gp.items()})
A = rpc(N["Arbitrum"][0], "eth_call", {"to": "0x000000000000000000000000000000000000006C", "data": "0x41b247a8"}, "latest"); arb = int(A[2+64:2+128], 16)      # wei per byte of data (16 units), an upper estimate without compression
def l1(n, raw):
    """The fee of a second layer for writing data to Ethereum: the network's own price contract computes it."""
    if n == "Arbitrum": return arb*len(raw)
    if n not in ("Base", "Optimism"): return 0
    d = raw+b"\0"*(-len(raw)%32); return int(rpc(N[n][0], "eth_call", {"to": "0x420000000000000000000000000000000000000F", "data": "0x49948e0e"+f"{32:064x}{len(raw):064x}"+d.hex()}, "latest"), 16)
def cost(w, k): x = G[w][k]; raw = base64.b64decode(x["raw"]); return x["gas"], {n: (x["gas"]*gp[n]+l1(n, raw))/1e18*usd[N[n][1]] for n in N}
def add(*L): return sum(c*g for c, (g, _) in L), {n: sum(c*d[n] for c, (_, d) in L) for n in N}
def show(t, x): print(f"{t:<62}{x[0]/1e6:8.2f} млн газа  "+"  ".join(f"{n} {100*v:.3f}" for n, v in x[1].items())); return x
print("\nцены в ЦЕНТАХ за одно действие"); c = {}
for w, k in (("полная", "заказ"), ("полная", "сдать отпечаток"), ("полная", "проверяющий: отпечаток"), ("полная", "проверка: открыть 32 точки"), ("полная", "проверка: открыть и решить"), ("тихая", "тихо согласиться"), ("лоб", "в лоб: открыть 32 точки"), ("полная", "создание Work")): c[k] = show(k, cost(w, k))
z = cost("без", "раздел"); z = (z[0]/40, {n: v/40 for n, v in z[1].items()}); base = [(1, cost("без", "жребий исполнителя")), (1, c["сдать отпечаток"]), (1, z)]
print("\nцеликом, ЦЕНТЫ за один пакет"); U = show("пакет без проверки", add(*base, (1, cost("без", "без проверки")))); ck = [*base, (1, cost("тихая", "жребий проверки")), (1, c["проверяющий: отпечаток"])]
F = show("пакет с проверкой, точки открыты в блокчейне", add(*ck, (1, c["проверка: открыть 32 точки"]), (1, c["проверка: открыть и решить"]))); Q = show("пакет с тихой проверкой", add(*ck, (1, c["тихо согласиться"])))
J = show("суд пятерых (сверх проверки)", add((1, cost("суд", "позвать пятерых судей")), (5, cost("суд", "судья: отпечаток")), (6, cost("суд", "суд пятерых: открыть 32 точки")), (1, cost("суд", "суд пятерых: открыть и решить"))))
B = show("большой суд, 101 судья (сверх суда пятерых)", add((1, cost("весь суд", "позвать всех судей")), (96, cost("весь суд", "судья: отпечаток")), (102, cost("весь суд", "суд всех: открыть 32 точки")), (1, cost("весь суд", "суд всех: открыть и решить"))))
print("\nсредний пакет опытного и какой он должен быть, чтобы сеть брала не больше 1 % его цены, в ДОЛЛАРАХ")
for t, share, spot in (("проверяем 5 %, всё открыто в блокчейне", .05, 1), ("проверяем 20 %, всё открыто", .2, 1), ("проверяем 5 %, тихо, каждая 20-я открыта", .05, .05), ("проверяем 20 %, тихо, каждая 20-я открыта", .2, .05), ("новичок: каждый, открыто", 1, 1), ("новичок: каждый, тихо", 1, .05)):
    m = add((1-share, U), (share*spot, F), (share*(1-spot), Q)); print(f"{t:<46}{m[0]/1e6:6.2f} млн  "+"  ".join(f"{n} ${m[1][n]*100:.2f}" for n in N))
print("\nпроверяющий получает 5 % цены пакета; сколько должен стоить пакет, чтобы плата за сеть съела не больше 1/10 его заработка, $")
for t, k in (("открывает в блокчейне", "проверка: открыть и решить"), ("тихо", "тихо согласиться")): m = add((1, c["проверяющий: отпечаток"]), (1, c[k])); print(f"{t:<46}"+"  ".join(f"{n} ${m[1][n]*200:.2f}" for n in N))
