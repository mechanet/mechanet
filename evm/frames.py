"""§64: frames data/contract_frames -> evm/out/frames (whole millionths), two.mjs reads them. python frames.py"""
import os, numpy as np
h = os.path.dirname(os.path.abspath(__file__)); os.makedirs(h+"/out/frames", exist_ok=True)
for s in ("film_seti", "primer_sceny"):
    for m in ("cuda", "optix", "cpu", "cheat"): np.round(np.load(f"{h}/../data/contract_frames/{m}_{s}.npy")*1e6).astype("<i4").tofile(f"{h}/out/frames/{m}_{s}.bin")
