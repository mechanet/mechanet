// §94: KINDS OF WORK. For the contract a kind is just a number with a list of people; the worker, the checker and the judges of an order all come from that list. What a number means is agreed here, by the programs.
// Most scenes give the same frame on every system. Glowing objects do not: Blender for Linux and for Windows choose the rays to them differently (§89), so such a scene is rendered and checked within one system.
export const ANY = 0, SYSTEM = { windows: 2, linux: 3 };      // Blender 4.5 frames: anywhere; only there. 1 belongs to computations of agents (§64)
export const here = process.platform == "win32" ? "windows" : "linux", nameOf = k => Object.keys(SYSTEM).find(x => SYSTEM[x] == k) ?? "";
/// a scene bound to a system goes where there are enough people for the work, its check and five judges; of two such lists - to the one with fewer of our own workers. crews: kind -> { on, mine }
export const FEW = 8;
export function choose(bound, crews, own = "") { if (!bound) return ANY; const L = Object.values(SYSTEM).map(k => ({ k, on: 0, mine: 0, ...crews.get(k) })), full = L.filter(x => x.on >= FEW).sort((a, b) => a.mine/a.on-b.mine/b.on || b.on-a.on); if (full.length) return full[0].k; return own ? SYSTEM[own] : L.sort((a, b) => b.on-a.on)[0].k; }
/// §164: ALIVE of People.sol: whoever has left no sign for so many minutes is passed over in the draws; the program leaves one after SIGN minutes. t - the time of the blockchain, seconds
export const ALIVE = 70, SIGN = Number(process.env.WORKNET_SIGN) || 50, working = (w, t) => w.on > 0 && Math.floor(t/60) <= Number(w.off)+ALIVE;
