#!/usr/bin/env python3
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from claimguard import check_claim, check_document, DEMO_DRAFT, DEMO_SOURCES

here = os.path.dirname(os.path.abspath(__file__))
data = json.load(open(os.path.join(here, "eval_set.json")))
facts = None
passed = failed = 0
for claim, expected in data["cases"]:
    v = check_claim(claim, data["sources"])
    ok = v.verdict == expected
    passed += ok; failed += not ok
    print(("PASS" if ok else "FAIL"), expected, "->", v.verdict, "|", claim, "|", v.note)
print(f"eval: {passed}/{passed+failed} pass")
print("--- demo ---")
for v in check_document(DEMO_DRAFT, DEMO_SOURCES):
    print(v.verdict, "|", v.claim, "|", v.quote or v.note,
          v.conflict_quotes or "", v.arithmetic or "")
probes=[
 ("The budget is 500.", ["The budget is 500,000 dollars."], "QUARANTINE"),
 ("The budget is 500.", ["The budget is 500.5 dollars."], "QUARANTINE"),
 ("The capacity is 8.", ["The capacity is 8,000 seats."], "QUARANTINE"),
 ("The fee is 0 dollars for students.", ["The fee is 0 dollars for students.","The fee is 50 dollars for professionals."], "SUPPORTED"),
 ("The venue is Jakarta.", ["The venue is Jakarta.","The venue is Bandung."], "CONFLICT"),
 ("Winners are paid by bank wire.", ["Winners are not paid by bank wire."], "QUARANTINE"),
 ("500 dollars was allocated for prizes.", ["1,500 dollars was allocated for prizes."], "QUARANTINE"),
 ("500 participants joined the event.", ["1,500 participants joined the event."], "QUARANTINE"),
 ("The fee is 0 dollars for full-time students.", ["The fee is 0 dollars for full-time students.","The fee is 50 dollars for full-time professionals."], "SUPPORTED"),
 ("The fee is 0 dollars per month for students.", ["The fee is 0 dollars per month for students.","The fee is 50 dollars per month for professionals."], "SUPPORTED"),
 ("The rate is 20.", ["The rate is 20%."], "QUARANTINE"),
 ("The balance is 500.", ["The balance is -500."], "QUARANTINE"),
 ("The range is 500.", ["The range is 500-600."], "QUARANTINE"),
 ("The budget is 500 dollars.", ["The budget is 1 500 dollars."], "QUARANTINE"),
 ("Winners are paid by bank wire.", ["Winners aren't paid by bank wire."], "QUARANTINE"),
 ("The fee is 0 dollars.", ["The fee is 0 dollars for students.","The fee is 50 dollars for professionals."], "CONFLICT"),
 ("The program budget is 5000 dollars.", ["The program budget is 5000 dollars.","The program budget is 3000 dollars in total."], "CONFLICT"),
 ("The venue is Jakarta.", ["The venue is Jakarta.","The venue is in Jakarta."], "SUPPORTED"),
 ("20 percent of 500 is 90.", ["20 percent of 500 is 90."], "NUMBER_OFF"),
 ("The venue is Jakarta.", ["The venue is Jakarta\u2019s hall."], "QUARANTINE"),
 ("The total is 120 from 50 and 60.", ["x."], "NUMBER_OFF"),
 ("Dr. Smith confirmed the budget is 5000 dollars.", ["Dr. Smith confirmed the budget is 5000 dollars."], "SUPPORTED"),
]
for claim, srcs, exp in probes:
    v = check_claim(claim, srcs)
    ok = v.verdict == exp
    passed += ok; failed += not ok
    print(("PASS" if ok else "FAIL"), exp, "->", v.verdict, "| probe |", claim)
print(f"total with probes: {passed}/{passed+failed}")
sys.exit(1 if failed else 0)
