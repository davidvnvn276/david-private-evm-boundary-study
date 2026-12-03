"""Semantic mutation controls. These change temporary copies of saved inputs only."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import verify

original = verify.ROOT / "evidence/local"
data = json.loads((original / "rpc.json").read_text(encoding="utf-8"))
cases = [
    ("flipped accepted-deployment receipt", ("baseline", "runtime_24576", "deploy.receipt"), lambda r: r["response"]["result"].update(status="0x0")),
    ("over-limit submission tied to the wrong gas cap", ("baseline", "initcode_49153", "submit"), lambda r: r["request"]["params"][0].update(gas="0x1")),
    ("second ledger wrongly reports A's approval total", ("ledger_b", "isolation", "after_a.total"), lambda r: r["response"].update(result="0x"+(42).to_bytes(32,"big").hex())),
    ("approval event amount disagrees with the call", ("ledger_a", "isolation", "authorised.receipt"), lambda r: r["response"]["result"]["logs"][0].update(data="0x"+bytes(32).hex()+(41).to_bytes(32,"big").hex())),
]
with tempfile.TemporaryDirectory(prefix="david-private-evm-control-") as tmp:
    tmp=Path(tmp)
    for file in ("results.json","approval-book-compiled.json","environment.json"):
        (tmp/file).write_bytes((original/file).read_bytes())
    for label,key,mutate in cases:
        test=deepcopy(data)
        match=[r for r in test if (r["profile"],r["test"],r["step"])==key]
        assert len(match)==1
        mutate(match[0])
        (tmp/"rpc.json").write_text(json.dumps(test),encoding="utf-8")
        try:
            verify.verify_capture(tmp)
        except ValueError as e:
            print(f"PASS: rejected {label} ({e})")
        else:
            raise SystemExit(f"FAIL: accepted {label}")
