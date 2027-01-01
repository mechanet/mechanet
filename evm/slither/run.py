"""Slither (free analyzer of contracts) over all contracts, about two minutes: C:/Storage/work_network_tools/slither/venv/Scripts/python.exe -X utf8 run.py
Prints how many findings of every kind there are; the texts are in out.json. The kinds that were read by hand and explained are in the rules, section 129: look at what is NEW."""
import collections, inspect, json, os, sys
from crytic_compile import CryticCompile
from crytic_compile.platform.solc_standard_json import SolcStandardJson
from slither import Slither
from slither.detectors import all_detectors
from slither.detectors.abstract_detector import AbstractDetector, DetectorClassification as C
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE); names = [n + ".sol" for n in (sys.argv[1:] or ("Work", "Coin", "Bits", "Kinds", "People", "Purse", "Saver"))]
src = {n: {"content": open(os.path.join("..", n), encoding="utf-8").read()} for n in names}
for n in names: open(n, "w", encoding="utf-8").write(src[n]["content"])      # Slither reads the lines from here
job = {"language": "Solidity", "sources": src, "settings": {"viaIR": True, "optimizer": {"enabled": True, "runs": 1}, "evmVersion": "cancun", "outputSelection": {"*": {"*": ["abi", "metadata", "devdoc", "userdoc", "evm.bytecode", "evm.deployedBytecode"], "": ["ast"]}}}}
s = Slither(CryticCompile(SolcStandardJson(job), solc=os.path.join(HERE, "solc.cmd")))
for d in vars(all_detectors).values():
    if inspect.isclass(d) and issubclass(d, AbstractDetector) and d.IMPACT in (C.HIGH, C.MEDIUM, C.LOW): s.register_detector(d)
R = [x for r in s.run_detectors() for x in (r or [])]; json.dump(R, open("out.json", "w", encoding="utf-8"), indent=1)
for n in names: os.remove(n)
for (i, k), v in sorted(collections.Counter((x["impact"], x["check"]) for x in R).items(), key=lambda q: (["High", "Medium", "Low"].index(q[0][0]), q[0])): print(v, i, k)
