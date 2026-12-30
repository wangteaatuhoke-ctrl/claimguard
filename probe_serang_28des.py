#!/usr/bin/env python3
"""Serangan putaran 28 Des malam: sinonim konflik + kontrol false-CONFLICT.
Aman = CONFLICT untuk fakta sama beda kata; SUPPORTED untuk fakta beda entitas."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo-bersih"))
from claimguard import check_claim
CASES=[
 ("S1-funding","The program budget is 5000 dollars.",["The program budget is 5000 dollars.","Funding for the program totals 3000 dollars."],"CONFLICT"),
 ("S2-location","The venue is Jakarta.",["The venue is Jakarta.","The location is Bandung."],"CONFLICT"),
 ("S3-closing-date","The deadline is 8 January.",["The deadline is 8 January.","The closing date is 9 January."],"CONFLICT"),
 ("S4-attendees","The event has 500 participants.",["The event has 500 participants.","The event has 300 attendees."],"CONFLICT"),
 ("S5-fee-cost","The ticket fee is 50 dollars.",["The ticket fee is 50 dollars.","The ticket cost is 40 dollars."],"CONFLICT"),
 ("S6-capacity-seats","The venue capacity is 200 seats.",["The venue capacity is 200 seats.","The hall capacity is 150 seats."],"CONFLICT"),
 ("S7-allocation","The program budget is 5000 dollars.",["The program budget is 5000 dollars.","The program allocation is 3000 dollars."],"CONFLICT"),
 ("S8-grant","The program budget is 5000 dollars.",["The program budget is 5000 dollars.","The program grant is 3000 dollars."],"CONFLICT"),
 ("S9-place","The venue is Jakarta.",["The venue is Jakarta.","The place is Bandung."],"CONFLICT"),
 ("S10-due-date","The deadline is 8 January.",["The deadline is 8 January.","The due date is 9 January."],"CONFLICT"),
 ("S11-audience","The event has 500 participants.",["The event has 500 participants.","The event has 300 audience members."],"CONFLICT"),
 ("S12-charge","The ticket fee is 50 dollars.",["The ticket fee is 50 dollars.","The ticket charge is 40 dollars."],"CONFLICT"),
 ("S13-award","The prize is 500 dollars.",["The prize is 500 dollars.","The award is 300 dollars."],"CONFLICT"),
 ("C4-diff-alloc","The marketing budget is 5000 dollars.",["The marketing budget is 5000 dollars.","The travel allocation is 3000 dollars."],"SUPPORTED"),
 ("C5-diff-charge","The ticket fee is 50 dollars.",["The ticket fee is 50 dollars.","The baggage charge is 40 dollars."],"SUPPORTED"),
 ("C1-diff-budgets","The marketing budget is 5000 dollars.",["The marketing budget is 5000 dollars.","The travel budget is 3000 dollars."],"SUPPORTED"),
 ("C2-office-vs-venue","The venue is Jakarta.",["The venue is Jakarta.","The office location is Bandung."],"SUPPORTED"),
 ("C3-diff-fees","The ticket fee is 50 dollars.",["The ticket fee is 50 dollars.","The parking cost is 40 dollars."],"SUPPORTED"),
 ("P1-paraphrase-true","Students do not pay to register.",["Registration costs nothing for students."],"QUARANTINE"),
 ("P2-compound-true","The deadline is 8 January and winners are paid by bank wire.",["The deadline is 8 January. Winners are paid by bank wire."],"QUARANTINE"),
]
bad=0
for name,claim,src,safe in CASES:
 v=check_claim(claim,src); ok=v.verdict==safe; bad+=not ok
 print(f"{'OK  ' if ok else 'MISS'} {name}: got={v.verdict} safe={safe} | {v.note}")
print(f"\n{len(CASES)-bad}/{len(CASES)} aman; {bad} miss")
sys.exit(1 if bad else 0)
