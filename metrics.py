#!/usr/bin/env python3
"""Per-verdict metrics on eval_set.json + heldout.json. Stdlib only."""
import json, os, sys
from collections import Counter, defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from claimguard import check_claim
here = os.path.dirname(os.path.abspath(__file__))
for name in ("eval_set.json", "heldout.json", "heldout-blind.json"):
    data = json.load(open(os.path.join(here, name)))
    tp, fp, fn = Counter(), Counter(), Counter()
    false_q = paraphrase = correct = 0
    for case in data["cases"]:
        claim, expected = case[0], case[1]
        category = case[2] if len(case) > 2 else ""
        got = check_claim(claim, data["sources"]).verdict
        correct += got == expected
        if got == expected: tp[got] += 1
        else: fp[got] += 1; fn[expected] += 1
        if category == "paraphrase_true":
            paraphrase += 1; false_q += got == "QUARANTINE"
    print(f"{name}: {correct}/{len(data['cases'])} correct")
    for v in ("SUPPORTED", "CONFLICT", "NUMBER_OFF", "QUARANTINE"):
        prec = tp[v] / (tp[v] + fp[v]) if tp[v] + fp[v] else 0
        rec = tp[v] / (tp[v] + fn[v]) if tp[v] + fn[v] else 0
        print(f"  {v}: precision {prec:.2f} recall {rec:.2f} (tp={tp[v]} fp={fp[v]} fn={fn[v]})")
    if paraphrase:
        print(f"  false quarantine on true paraphrases: {false_q}/{paraphrase}")
