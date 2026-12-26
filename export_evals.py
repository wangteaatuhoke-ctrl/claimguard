#!/usr/bin/env python3
"""Export local eval results as JSON (honest local harness output,
not Future AGI cloud traces). Stdlib only.
Usage: python3 export_evals.py > eval-results.json"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from claimguard import check_claim
here = os.path.dirname(os.path.abspath(__file__))
out = {"tool": "ClaimGuard local eval harness", "future_agi_cloud": False, "sets": []}
for name in ("eval_set.json", "heldout.json", "heldout-blind.json"):
    data = json.load(open(os.path.join(here, name)))
    rows = []
    for case in data["cases"]:
        v = check_claim(case[0], data["sources"])
        rows.append({"claim": case[0], "expected": case[1], "got": v.verdict,
                     "pass": v.verdict == case[1], "quote": v.quote, "note": v.note})
    out["sets"].append({"file": name, "passed": sum(r["pass"] for r in rows),
                        "total": len(rows), "rows": rows})
print(json.dumps(out, ensure_ascii=False, indent=2))
