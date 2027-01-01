"""§79: how to cut a frame so that poor work shows in any checked piece. Compared as in the contract: 32 points, 29 matches mean accepted, fewer than 20 mean obvious cheating."""
import json, os, subprocess, sys, tempfile, numpy as np
sys.stdout.reconfigure(encoding="utf-8"); H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, "..", "work_network_run"); T = tempfile.mkdtemp(prefix="wn_m_"); W, Hh = 640, 360; rnd = np.random.default_rng(1)
def shot(scene, n, dev, cheat):
    d = tempfile.mkdtemp(dir=T); q = dict(do="frames", scene=os.path.join(R, scene), frames=[n], aux=True, size=[W, Hh], dir=d, device=dev, cheat=cheat); r = json.loads(subprocess.run([sys.executable, os.path.join(H, "shop.py")], input=json.dumps(q), capture_output=True, text=True, encoding="utf-8").stdout); assert "fail" not in r, r
    return np.fromfile(os.path.join(d, f"{n}.f32"), np.float32).reshape(Hh, W, 9).astype(float)
q = lambda x: np.maximum(0, np.round(x*1e6))
colour = lambda a: q(a[..., :3]); layers = lambda a: q(a[..., 3:6]+a[..., 6:9]+1); both = lambda a: q(a[..., :3]+.02*a[..., 3:6]+.013*(np.roll(a[..., 6:9], -1, 2)+1))
def match(f, a, b): x, y = f(a), f(b); return (np.abs(x-y)*1000 <= np.maximum(1000, x.max(-1))[..., None]).all(-1)
def cut(m, nx, ny): return [m[j*(Hh//ny):(j+1)*(Hh//ny), i*(W//nx):(i+1)*(W//nx)].reshape(-1) for j in range(ny) for i in range(nx)]
def judge(L):                                                             # one point from each 1/32 strip of the piece
    r = []
    for c in L:
        n = len(c); e = np.arange(33)*n//32; r += [sum(c[rnd.integers(e[k], e[k+1])] for k in range(32)) for _ in range(40)]
    r = np.array(r); return (r < 29).mean(), (r < 20).mean()
for scene, n in (("primer_sceny.blend", 4), ("film_seti.blend", 12)):
    a, b, c = shot(scene, n, "CUDA", False), shot(scene, n, "OPTIX", False), shot(scene, n, "CUDA", True); print(f"{scene}, кадр {n}")
    for name, P in (("квадраты: цвет и слои отдельно", [(colour, 8, 8), (layers, 8, 8)]), ("квадраты: всё в одной точке", [(both, 8, 8)]), ("столбцы: всё в одной точке", [(both, 64, 1)]), ("столбцы: только цвет", [(colour, 64, 1)])):
        h, z = ([np.mean(x) for x in zip(*[judge(cut(match(f, a, y), nx, ny)) for f, nx, ny in P])] for y in (b, c)); print(f"   {name:34} честный не принят {h[0]:6.2%}, явный обман {h[1]:.2%} | половина лучей: не принят {z[0]:5.1%}, явный обман {z[1]:5.1%}")
    s = a.copy(); s[..., 3:6] *= .9; print(f"   порча слоёв на 10 %, столбцы: не принят {judge(cut(match(both, a, s), 64, 1))[0]:.0%}")
