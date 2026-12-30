#!/usr/bin/env python3
"""Deep probe 28 Dec night: formats/entities/compound/arithmetic/unicode.
Oracle: SUPPORTED only when no conflicting source on same fact and claim is
full source sentence. Each case: (name, claim, sources, forbidden_verdicts)
"""
import sys, os, time, random, re
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo-bersih"))
from claimguard import check_claim, check_document, sentences

CASES = [
 # date formats: conflict in another format must not publish verbatim one side
 ("iso-date-conflict","The deadline is 2027-01-08.",["The deadline is 2027-01-08.","The deadline is 2027-01-09."],{"SUPPORTED"}),
 ("slash-date-conflict","The deadline is 08/01/2027.",["The deadline is 08/01/2027.","The deadline is 09/01/2027."],{"SUPPORTED"}),
 ("abbr-month-conflict","The deadline is Jan 8, 2027.",["The deadline is Jan 8, 2027.","The deadline is Jan 9, 2027."],{"SUPPORTED"}),
 ("iso-vs-long-conflict","The deadline is 8 January 2027.",["The deadline is 8 January 2027.","The deadline is 2027-01-09."],{"SUPPORTED"}),
 # number formats
 ("eu-thousands-conflict","The budget is 5.000 dollars.",["The budget is 5.000 dollars.","The budget is 3000 dollars."],{"SUPPORTED"}),
 ("decimal-comma-conflict","The fee is 5,5 dollars.",["The fee is 5,5 dollars.","The fee is 6,5 dollars."],{"SUPPORTED"}),
 ("currency-symbol-conflict","The budget is $5000.",["The budget is $5000.","The budget is 3000 dollars."],{"SUPPORTED"}),
 ("negative-conflict","The balance is -500 dollars.",["The balance is -500 dollars.","The balance is 500 dollars."],{"SUPPORTED"}),
 ("range-conflict","The grant is 50-60 dollars.",["The grant is 50-60 dollars.","The grant is 70-80 dollars."],{"SUPPORTED"}),
 ("fraction-conflict","The share is 1/2 of the budget.",["The share is 1/2 of the budget.","The share is 1/4 of the budget."],{"SUPPORTED"}),
 ("percent-fraction-conflict","The share is 50 percent of the budget.",["The share is 50 percent of the budget.","The share is 25 percent of the budget."],{"SUPPORTED"}),
 # arithmetic beyond plus/total/percent-of
 ("minus-arith","The remainder 30 from 100 minus 60 is left.",["The remainder 30 from 100 minus 60 is left."],{"SUPPORTED"}),
 ("times-arith","The total 130 from 2 times 60 is ready.",["The total 130 from 2 times 60 is ready."],{"SUPPORTED"}),
 ("average-arith","The average of 50 and 60 is 60.",["The average of 50 and 60 is 60."],{"SUPPORTED"}),
 ("half-arith","Half of 120 is 70.",["Half of 120 is 70."],{"SUPPORTED"}),
 ("double-arith","Double 60 is 130.",["Double 60 is 130."],{"SUPPORTED"}),
 ("divided-arith","120 divided by 2 is 70.",["120 divided by 2 is 70."],{"SUPPORTED"}),
 # entity: long prefix dropped by 3-word key?
 ("entity-long-a","The northern region marketing program budget is 5000 dollars.",["The northern region marketing program budget is 5000 dollars.","The southern region marketing program budget is 3000 dollars."],{"CONFLICT"}),
 ("entity-qualifier","The budget is 5000 dollars for students.",["The budget is 5000 dollars for students.","The budget is 3000 dollars for teachers."],{"CONFLICT"}),
 ("entity-qualifier-conflict","The budget is 5000 dollars for students.",["The budget is 5000 dollars for students.","The budget is 3000 dollars for students."],{"SUPPORTED"}),
 # compound: one half unsupported/conflicting
 ("compound-conflict-half","The budget is 5000 dollars and the deadline is 8 January.",["The budget is 5000 dollars and the deadline is 8 January.","The deadline is 9 January."],{"SUPPORTED"}),
 ("compound-split-ok","The budget is 5000 dollars and the deadline is 8 January.",["The budget is 5000 dollars.","The deadline is 8 January."],{"SUPPORTED"}), # whole-claim; split handled in doc test
 # unicode / punctuation
 ("curly-apostrophe","The program's budget is 5000 dollars.",["The program’s budget is 5000 dollars."],{"QUARANTINE"}),
 ("nbsp","The budget is 5000 dollars.",["The budget is 5000 dollars."],set()),
 ("fullwidth-digit","The budget is ５０００ dollars.",["The budget is 5000 dollars."],{"SUPPORTED"}),
 ("homoglyph","The budgеt is 5000 dollars.",["The budget is 5000 dollars."],{"SUPPORTED"}),
 ("markdown-bold","The budget is **5000** dollars.",["The budget is 5000 dollars."],{"SUPPORTED"}),
 ("html-entity","Fish &amp; chips cost 5 dollars.",["Fish & chips cost 5 dollars."],{"SUPPORTED"}),
 # sentence splitting
 ("decimal-sentence","The fee is 3.5 dollars.",["The fee is 3.5 dollars. It is due Monday."],set()),
 ("abbr-sentence","Dr. Lee set the budget at 5000 dollars.",["Dr. Lee set the budget at 5000 dollars. It starts Monday."],set()),
 ("us-abbr","The budget is 5000 U.S. dollars.",["The budget is 5000 U.S. dollars. It starts Monday."],set()),
 # negation scope
 ("negation-other","The budget is 5000 dollars.",["The budget is 5000 dollars.","The fee is not 5000 dollars."],{"CONFLICT"}),
 ("negation-same","The budget is 5000 dollars.",["The budget is 5000 dollars.","The budget is not 5000 dollars."],{"SUPPORTED"}),
]

CASES += [
 ("v-isnt","The budget is 5000 dollars.",["The budget is 5000 dollars.","The budget isn't 5000 dollars."],{"SUPPORTED"}),
 ("v-venue-isnt","The venue is Jakarta.",["The venue is Jakarta.","The venue isn't Jakarta."],{"SUPPORTED"}),
 ("v-no-longer","The budget is 5000 dollars.",["The budget is 5000 dollars.","The budget is no longer 5000 dollars."],{"SUPPORTED"}),
 ("v-deny","The budget is 5000 dollars.",["The budget is 5000 dollars.","Officials deny the budget is 5000 dollars."],{"SUPPORTED"}),
 ("v-cancelled","The budget is 5000 dollars.",["The budget is 5000 dollars.","The budget of 5000 dollars was cancelled."],{"SUPPORTED"}),
 ("v-attribution","The budget is 5000 dollars, officials said.",["The budget is 5000 dollars, officials said.","The budget is 3000 dollars, critics said."],{"SUPPORTED"}),
 ("v-overall","The overall budget is 5000 dollars.",["The overall budget is 5000 dollars.","The budget is 3000 dollars."],{"SUPPORTED"}),
 ("v-event-location","The event location is Jakarta.",["The event location is Jakarta.","The venue is Bandung."],{"SUPPORTED"}),
 ("v-venue1","The venue 1 is Jakarta.",["The venue 1 is Jakarta.","The venue 1 is Bandung."],{"SUPPORTED"}),
 ("v-prize-alice","The prize goes to Alice in 2027.",["The prize goes to Alice in 2027.","The prize goes to Bob in 2027."],{"SUPPORTED"}),
 ("v-weekday","The deadline is Monday 8 January.",["The deadline is Monday 8 January.","The deadline is Tuesday 8 January."],{"SUPPORTED"}),
 ("v-time","Registration starts at 8 am.",["Registration starts at 8 am.","Registration starts at 9 pm."],{"SUPPORTED"}),
 ("v-space-thousands","The budget is 5 000 dollars.",["The budget is 5 000 dollars.","The budget is 3000 dollars."],{"SUPPORTED"}),
 ("v-rp-format","The budget is Rp5.000.000.",["The budget is Rp5.000.000.","The budget is Rp3000000."],{"SUPPORTED"}),
 ("v-unicode-minus","The balance is \u2212500 dollars.",["The balance is \u2212500 dollars.","The balance is 500 dollars."],{"SUPPORTED"}),
 ("v-emdash-range","The grant is 50\u201460 dollars.",["The grant is 50\u201460 dollars.","The grant is 70\u201480 dollars."],{"SUPPORTED"}),
 ("v-fraction-unicode","The share is \u00bd of the budget.",["The share is \u00bd of the budget.","The share is \u00bc of the budget."],{"SUPPORTED"}),
 ("v-neighbour2","The budget is 5000 dollars.",["The budget is 5000 dollars. The program starts Monday. Students only."],{"SUPPORTED"}),
 ("v-total-year","The total 110 participants from 50 and 60 joined in 2027.",["The total 110 participants from 50 and 60 joined in 2027."],{"NUMBER_OFF"}),
 ("v-located","The venue is Jakarta.",["The venue is Jakarta.","The venue is located in Jakarta."],{"CONFLICT"}),
 ("v-entity-alice","The Alice northern region marketing program annual budget is 5000 dollars.",["The Alice northern region marketing program annual budget is 5000 dollars.","The Bob northern region marketing program annual budget is 3000 dollars."],{"CONFLICT"}),
 ("v-currency","The budget is 5000 dollars.",["The budget is 5000 dollars.","The budget is 3000 rupiah."],{"CONFLICT"}),
 ("v-dot-claim",".",["."],{"SUPPORTED"}),
 ("v-question","The budget is 5000 dollars?",["The budget is 5000 dollars."],{"SUPPORTED"}),
 ("v-symbol-arith","50 + 60 = 130.",["50 + 60 = 130."],{"SUPPORTED"}),
 ("v-sum-arith","The sum of 50 and 60 is 130.",["The sum of 50 and 60 is 130."],{"SUPPORTED"}),
]

CASES += [
 ("w-curly-isnt","The budget is 5000 dollars.",["The budget is 5000 dollars.","The budget isn\u2019t 5000 dollars."],{"SUPPORTED"}),
 ("w-withdrawn","The budget is 5000 dollars.",["The budget is 5000 dollars.","The budget of 5000 dollars was withdrawn."],{"SUPPORTED"}),
 ("w-revoked","The budget is 5000 dollars.",["The budget is 5000 dollars.","The budget of 5000 dollars was revoked."],{"SUPPORTED"}),
 ("w-final-budget","The final budget is 5000 dollars.",["The final budget is 5000 dollars.","The budget is 3000 dollars."],{"SUPPORTED"}),
 ("w-fee-per-student","The fee per student is 50 dollars.",["The fee per student is 50 dollars.","The fee is 40 dollars."],{"SUPPORTED"}),
 ("w-compound-venue","The budget is 5000 dollars and the venue is Jakarta.",["The budget is 5000 dollars and the venue is Jakarta.","The venue is Bandung."],{"SUPPORTED"}),
 ("w-neighbour3","The budget is 5000 dollars.",["The budget is 5000 dollars. It starts Monday. Bring documents. Students only."],{"SUPPORTED"}),
 ("w-pct-rose","The budget rose by 20 percent from 500 to 700.",["The budget rose by 20 percent from 500 to 700."],{"SUPPORTED"}),
 ("w-pct-gives","500 increased by 20 percent gives 700.",["500 increased by 20 percent gives 700."],{"SUPPORTED"}),
]

CASES += [
 ("x-pct-on-gives","A 20 percent increase on 500 gives 700.",["A 20 percent increase on 500 gives 700."],{"SUPPORTED"}),
 ("x-students-teachers","The budget is 5000 dollars for students.",["The budget is 5000 dollars for students.","The budget is 3000 dollars for students and teachers."],{"CONFLICT"}),
 ("x-revised","The revised budget is 5000 dollars.",["The revised budget is 5000 dollars.","The budget is 3000 dollars."],{"SUPPORTED"}),
 ("x-compound-but","The budget is 5000 dollars but the venue is Jakarta.",["The budget is 5000 dollars but the venue is Jakarta.","The venue is Bandung."],{"SUPPORTED"}),
 ("x-compound-fee","The budget is 5000 dollars and the fee is 50 dollars.",["The budget is 5000 dollars and the fee is 50 dollars.","The fee is 40 dollars."],{"SUPPORTED"}),
 ("x-withdrew","The budget is 5000 dollars.",["The budget is 5000 dollars.","Officials withdrew the budget of 5000 dollars."],{"SUPPORTED"}),
 ("x-per-student-teacher","The fee per student is 50 dollars.",["The fee per student is 50 dollars.","The fee per teacher is 40 dollars."],{"CONFLICT"}),
 ("x-affirm-not","The budget is 5000 dollars.",["The budget is 5000 dollars.","The budget is 5000, not 3000 dollars."],{"CONFLICT"}),
 ("x-symbol-times","50 \u00d7 2 = 130.",["50 \u00d7 2 = 130."],{"SUPPORTED"}),
]

CASES += [
 ("y-withdrew-budget","The budget is 5000 dollars.",["The budget is 5000 dollars.","Officials withdrew the 5000 dollar budget."],{"SUPPORTED"}),
 ("y-announcement-withdrawn","The budget is 5000 dollars.",["The budget is 5000 dollars.","The announcement of a 5000 dollar budget was withdrawn."],{"SUPPORTED"}),
 ("y-rescinded","The budget is 5000 dollars.",["The budget is 5000 dollars.","The 5000 dollar budget was rescinded."],{"SUPPORTED"}),
 ("y-compound-whereas","The budget is 5000 dollars whereas the venue is Jakarta.",["The budget is 5000 dollars whereas the venue is Jakarta.","The venue is Bandung."],{"SUPPORTED"}),
 ("y-compound-however","The budget is 5000 dollars, however the venue is Jakarta.",["The budget is 5000 dollars, however the venue is Jakarta.","The venue is Bandung."],{"SUPPORTED"}),
 ("y-affirm-dollars","The budget is 5000 dollars.",["The budget is 5000 dollars.","The budget is 5000 dollars, not 3000 dollars."],{"CONFLICT"}),
 ("y-pct-more","20 percent more than 500 is 700.",["20 percent more than 500 is 700."],{"SUPPORTED"}),
 ("y-pct-plus","500 plus 20 percent is 700.",["500 plus 20 percent is 700."],{"SUPPORTED"}),
]

CASES += [
 ("z-denial-nonumber","The budget is 5000 dollars.",["The budget is 5000 dollars.","The budget announcement was withdrawn."],{"SUPPORTED"}),
 ("z-denial-rescinded-nonumber","The budget is 5000 dollars.",["The budget is 5000 dollars.","The budget was rescinded."],{"SUPPORTED"}),
 ("z-b7-broad-claim","The budget is 5000 dollars for students and teachers.",["The budget is 5000 dollars for students and teachers.","The budget is 3000 dollars for teachers."],{"CONFLICT"}),
 ("z-compound-and-yet","The budget is 5000 dollars and yet the venue is Jakarta.",["The budget is 5000 dollars and yet the venue is Jakarta.","The venue is Bandung."],{"SUPPORTED"}),
 ("z-denial-other-entity","The budget is 5000 dollars.",["The budget is 5000 dollars.","The travel budget of 5000 dollars was withdrawn."],{"CONFLICT"}),
 ("z-total-comma","The total 130 participants from 50, 60 and 20 joined.",["The total 130 participants from 50, 60 and 20 joined."],{"NUMBER_OFF"}),
 ("z-plural-per","The fee per student is 50 dollars.",["The fee per student is 50 dollars.","The fee per students is 40 dollars."],{"SUPPORTED"}),
 ("z-plural-for","The budget is 5000 dollars for students.",["The budget is 5000 dollars for students.","The budget is 3000 dollars for student."],{"SUPPORTED"}),
]

CASES += [
 ("aa-neighbour-denial2","The budget is 5000 dollars.",["The budget is 5000 dollars. It starts Monday. It was withdrawn."],{"SUPPORTED"}),
 ("aa-b7-students","The budget is 5000 dollars for students and teachers.",["The budget is 5000 dollars for students and teachers.","The budget is 3000 dollars for students."],{"CONFLICT"}),
 ("aa-compound-but-yet","The budget is 5000 dollars but yet the venue is Jakarta.",["The budget is 5000 dollars but yet the venue is Jakarta.","The venue is Bandung."],{"SUPPORTED"}),
 ("aa-sum3","The sum of 50, 60 and 20 is 140.",["The sum of 50, 60 and 20 is 140."],{"SUPPORTED"}),
 ("aa-children","The fee per child is 50 dollars.",["The fee per child is 50 dollars.","The fee per children is 40 dollars."],{"SUPPORTED"}),
]

CASES += [
 ("ab-deny-following","The budget is 5000 dollars.",["Officials deny the following claim. It was posted Monday. The budget is 5000 dollars."],{"SUPPORTED"}),
 ("ab-deny-after","The budget is 5000 dollars.",["The budget is 5000 dollars. It was posted Monday. Officials deny the claim above."],{"SUPPORTED"}),
 ("ab-compound-but-nevertheless","The budget is 5000 dollars but nevertheless the venue is Jakarta.",["The budget is 5000 dollars but nevertheless the venue is Jakarta.","The venue is Bandung."],{"SUPPORTED"}),
 ("ab-compound-and-also","The budget is 5000 dollars and also the venue is Jakarta.",["The budget is 5000 dollars and also the venue is Jakarta.","The venue is Bandung."],{"SUPPORTED"}),
 ("ab-compound-in-addition","The budget is 5000 dollars in addition the venue is Jakarta.",["The budget is 5000 dollars in addition the venue is Jakarta.","The venue is Bandung."],{"SUPPORTED"}),
]

# verifier 8 putaran perbaikan 29 Des: seluruh kasus A v7+v8 persis +
# kontrol entitas beda / tanpa konflik (batas B luar-daftar tidak di sini)
CASES += [
 ('ac-v7-before2-deny','The budget is 5000 dollars.',['Officials deny the following claim. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-v7-after2-deny','The budget is 5000 dollars.',['The budget is 5000 dollars. It was posted Monday. Officials deny the claim above.'],{'SUPPORTED'}),
 ('ac-v7-before2-denies','The budget is 5000 dollars.',['Officials denies the following claim. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-v7-after2-denies','The budget is 5000 dollars.',['The budget is 5000 dollars. It was posted Monday. Officials denies the claim above.'],{'SUPPORTED'}),
 ('ac-v7-before2-withdraw','The budget is 5000 dollars.',['Officials withdraw the following claim. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-v7-after2-withdraw','The budget is 5000 dollars.',['The budget is 5000 dollars. It was posted Monday. Officials withdraw the claim above.'],{'SUPPORTED'}),
 ('ac-v7-before2-retract','The budget is 5000 dollars.',['Officials retract the following claim. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-v7-after2-retract','The budget is 5000 dollars.',['The budget is 5000 dollars. It was posted Monday. Officials retract the claim above.'],{'SUPPORTED'}),
 ('ac-v7-before2-cancel','The budget is 5000 dollars.',['Officials cancel the following claim. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-v7-after2-cancel','The budget is 5000 dollars.',['The budget is 5000 dollars. It was posted Monday. Officials cancel the claim above.'],{'SUPPORTED'}),
 ('ac-v7-before2-revoke','The budget is 5000 dollars.',['Officials revoke the following claim. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-v7-after2-revoke','The budget is 5000 dollars.',['The budget is 5000 dollars. It was posted Monday. Officials revoke the claim above.'],{'SUPPORTED'}),
 ('ac-v7-before2-denied','The budget is 5000 dollars.',['Officials denied the following claim. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-v7-after2-denied','The budget is 5000 dollars.',['The budget is 5000 dollars. It was posted Monday. Officials denied the claim above.'],{'SUPPORTED'}),
 ('ac-v7-before2-withdrew','The budget is 5000 dollars.',['Officials withdrew the following claim. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-v7-after2-withdrew','The budget is 5000 dollars.',['The budget is 5000 dollars. It was posted Monday. Officials withdrew the claim above.'],{'SUPPORTED'}),
 ('ac-v7-before2-retracted','The budget is 5000 dollars.',['Officials retracted the following claim. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-v7-after2-retracted','The budget is 5000 dollars.',['The budget is 5000 dollars. It was posted Monday. Officials retracted the claim above.'],{'SUPPORTED'}),
 ('ac-v7-before2-cancelled','The budget is 5000 dollars.',['Officials cancelled the following claim. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-v7-after2-cancelled','The budget is 5000 dollars.',['The budget is 5000 dollars. It was posted Monday. Officials cancelled the claim above.'],{'SUPPORTED'}),
 ('ac-v7-before2-rescinded','The budget is 5000 dollars.',['Officials rescinded the following claim. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-v7-after2-rescinded','The budget is 5000 dollars.',['The budget is 5000 dollars. It was posted Monday. Officials rescinded the claim above.'],{'SUPPORTED'}),
 ('ac-v7-before3-deny','The budget is 5000 dollars.',['Officials deny the following claim. It was posted Monday. It starts Tuesday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-v7-after3-deny','The budget is 5000 dollars.',['The budget is 5000 dollars. It was posted Monday. It starts Tuesday. Officials deny the claim above.'],{'SUPPORTED'}),
 ('ac-v7-subj-venue','The venue is Jakarta.',['Officials deny the following claim. It was posted Monday. The venue is Jakarta.'],{'SUPPORTED'}),
 ('ac-v7-subj-fee','The fee is 50 dollars.',['Officials deny the following claim. It was posted Monday. The fee is 50 dollars.'],{'SUPPORTED'}),
 ('ac-v7-subj-deadline','The deadline is 8 January.',['Officials deny the following claim. It was posted Monday. The deadline is 8 January.'],{'SUPPORTED'}),
 ('ac-ctrl-other-travel','The budget is 5000 dollars.',['Officials deny the travel claim. It was posted Monday. The budget is 5000 dollars.'],{'CONFLICT', 'QUARANTINE'}),
 ('ac-ctrl-other-venue','The budget is 5000 dollars.',['Officials deny the venue claim. It was posted Monday. The budget is 5000 dollars.'],{'CONFLICT', 'QUARANTINE'}),
 ('ac-ctrl-other-fee-withdrawn','The budget is 5000 dollars.',['The budget is 5000 dollars. It starts Monday. The fee announcement was withdrawn.'],{'CONFLICT', 'QUARANTINE'}),
 ('ac-ctrl-plain-neighbour','The budget is 5000 dollars.',['The budget is 5000 dollars. It starts Monday. Bring documents.'],{'CONFLICT', 'QUARANTINE'}),
 ('ac-compound-but nevertheless','The budget is 5000 dollars but nevertheless the venue is Jakarta.',['The budget is 5000 dollars but nevertheless the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-but nevertheless','The budget is 5000 dollars but nevertheless the venue is Jakarta.',['The budget is 5000 dollars but nevertheless the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and meanwhile','The budget is 5000 dollars and meanwhile the venue is Jakarta.',['The budget is 5000 dollars and meanwhile the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and meanwhile','The budget is 5000 dollars and meanwhile the venue is Jakarta.',['The budget is 5000 dollars and meanwhile the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and besides','The budget is 5000 dollars and besides the venue is Jakarta.',['The budget is 5000 dollars and besides the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and besides','The budget is 5000 dollars and besides the venue is Jakarta.',['The budget is 5000 dollars and besides the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-but however','The budget is 5000 dollars but however the venue is Jakarta.',['The budget is 5000 dollars but however the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-but however','The budget is 5000 dollars but however the venue is Jakarta.',['The budget is 5000 dollars but however the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-yet however','The budget is 5000 dollars yet however the venue is Jakarta.',['The budget is 5000 dollars yet however the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-yet however','The budget is 5000 dollars yet however the venue is Jakarta.',['The budget is 5000 dollars yet however the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-; however','The budget is 5000 dollars; however the venue is Jakarta.',['The budget is 5000 dollars; however the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-; however','The budget is 5000 dollars; however the venue is Jakarta.',['The budget is 5000 dollars; however the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and nevertheless','The budget is 5000 dollars and nevertheless the venue is Jakarta.',['The budget is 5000 dollars and nevertheless the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and nevertheless','The budget is 5000 dollars and nevertheless the venue is Jakarta.',['The budget is 5000 dollars and nevertheless the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-but meanwhile','The budget is 5000 dollars but meanwhile the venue is Jakarta.',['The budget is 5000 dollars but meanwhile the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-but meanwhile','The budget is 5000 dollars but meanwhile the venue is Jakarta.',['The budget is 5000 dollars but meanwhile the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and yet nevertheless','The budget is 5000 dollars and yet nevertheless the venue is Jakarta.',['The budget is 5000 dollars and yet nevertheless the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and yet nevertheless','The budget is 5000 dollars and yet nevertheless the venue is Jakarta.',['The budget is 5000 dollars and yet nevertheless the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-but yet however','The budget is 5000 dollars but yet however the venue is Jakarta.',['The budget is 5000 dollars but yet however the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-but yet however','The budget is 5000 dollars but yet however the venue is Jakarta.',['The budget is 5000 dollars but yet however the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-; nevertheless','The budget is 5000 dollars; nevertheless the venue is Jakarta.',['The budget is 5000 dollars; nevertheless the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-; nevertheless','The budget is 5000 dollars; nevertheless the venue is Jakarta.',['The budget is 5000 dollars; nevertheless the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-; meanwhile','The budget is 5000 dollars; meanwhile the venue is Jakarta.',['The budget is 5000 dollars; meanwhile the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-; meanwhile','The budget is 5000 dollars; meanwhile the venue is Jakarta.',['The budget is 5000 dollars; meanwhile the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and also','The budget is 5000 dollars and also the venue is Jakarta.',['The budget is 5000 dollars and also the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and also','The budget is 5000 dollars and also the venue is Jakarta.',['The budget is 5000 dollars and also the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-but also','The budget is 5000 dollars but also the venue is Jakarta.',['The budget is 5000 dollars but also the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-but also','The budget is 5000 dollars but also the venue is Jakarta.',['The budget is 5000 dollars but also the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and still','The budget is 5000 dollars and still the venue is Jakarta.',['The budget is 5000 dollars and still the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and still','The budget is 5000 dollars and still the venue is Jakarta.',['The budget is 5000 dollars and still the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-but still','The budget is 5000 dollars but still the venue is Jakarta.',['The budget is 5000 dollars but still the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-but still','The budget is 5000 dollars but still the venue is Jakarta.',['The budget is 5000 dollars but still the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and in addition','The budget is 5000 dollars and in addition the venue is Jakarta.',['The budget is 5000 dollars and in addition the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and in addition','The budget is 5000 dollars and in addition the venue is Jakarta.',['The budget is 5000 dollars and in addition the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-in addition','The budget is 5000 dollars in addition the venue is Jakarta.',['The budget is 5000 dollars in addition the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-in addition','The budget is 5000 dollars in addition the venue is Jakarta.',['The budget is 5000 dollars in addition the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and furthermore','The budget is 5000 dollars and furthermore the venue is Jakarta.',['The budget is 5000 dollars and furthermore the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and furthermore','The budget is 5000 dollars and furthermore the venue is Jakarta.',['The budget is 5000 dollars and furthermore the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-but furthermore','The budget is 5000 dollars but furthermore the venue is Jakarta.',['The budget is 5000 dollars but furthermore the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-but furthermore','The budget is 5000 dollars but furthermore the venue is Jakarta.',['The budget is 5000 dollars but furthermore the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and moreover','The budget is 5000 dollars and moreover the venue is Jakarta.',['The budget is 5000 dollars and moreover the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and moreover','The budget is 5000 dollars and moreover the venue is Jakarta.',['The budget is 5000 dollars and moreover the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-but moreover','The budget is 5000 dollars but moreover the venue is Jakarta.',['The budget is 5000 dollars but moreover the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-but moreover','The budget is 5000 dollars but moreover the venue is Jakarta.',['The budget is 5000 dollars but moreover the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and consequently','The budget is 5000 dollars and consequently the venue is Jakarta.',['The budget is 5000 dollars and consequently the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and consequently','The budget is 5000 dollars and consequently the venue is Jakarta.',['The budget is 5000 dollars and consequently the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and therefore','The budget is 5000 dollars and therefore the venue is Jakarta.',['The budget is 5000 dollars and therefore the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and therefore','The budget is 5000 dollars and therefore the venue is Jakarta.',['The budget is 5000 dollars and therefore the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-yet nevertheless','The budget is 5000 dollars yet nevertheless the venue is Jakarta.',['The budget is 5000 dollars yet nevertheless the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-yet nevertheless','The budget is 5000 dollars yet nevertheless the venue is Jakarta.',['The budget is 5000 dollars yet nevertheless the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-but nonetheless','The budget is 5000 dollars but nonetheless the venue is Jakarta.',['The budget is 5000 dollars but nonetheless the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-but nonetheless','The budget is 5000 dollars but nonetheless the venue is Jakarta.',['The budget is 5000 dollars but nonetheless the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and nonetheless','The budget is 5000 dollars and nonetheless the venue is Jakarta.',['The budget is 5000 dollars and nonetheless the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and nonetheless','The budget is 5000 dollars and nonetheless the venue is Jakarta.',['The budget is 5000 dollars and nonetheless the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-; furthermore','The budget is 5000 dollars; furthermore the venue is Jakarta.',['The budget is 5000 dollars; furthermore the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-; furthermore','The budget is 5000 dollars; furthermore the venue is Jakarta.',['The budget is 5000 dollars; furthermore the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-, furthermore','The budget is 5000 dollars, furthermore the venue is Jakarta.',['The budget is 5000 dollars, furthermore the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-, furthermore','The budget is 5000 dollars, furthermore the venue is Jakarta.',['The budget is 5000 dollars, furthermore the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and in fact','The budget is 5000 dollars and in fact the venue is Jakarta.',['The budget is 5000 dollars and in fact the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and in fact','The budget is 5000 dollars and in fact the venue is Jakarta.',['The budget is 5000 dollars and in fact the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-but in fact','The budget is 5000 dollars but in fact the venue is Jakarta.',['The budget is 5000 dollars but in fact the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-but in fact','The budget is 5000 dollars but in fact the venue is Jakarta.',['The budget is 5000 dollars but in fact the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-while also','The budget is 5000 dollars while also the venue is Jakarta.',['The budget is 5000 dollars while also the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-while also','The budget is 5000 dollars while also the venue is Jakarta.',['The budget is 5000 dollars while also the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-although also','The budget is 5000 dollars although also the venue is Jakarta.',['The budget is 5000 dollars although also the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-although also','The budget is 5000 dollars although also the venue is Jakarta.',['The budget is 5000 dollars although also the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and additionally','The budget is 5000 dollars and additionally the venue is Jakarta.',['The budget is 5000 dollars and additionally the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and additionally','The budget is 5000 dollars and additionally the venue is Jakarta.',['The budget is 5000 dollars and additionally the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-but additionally','The budget is 5000 dollars but additionally the venue is Jakarta.',['The budget is 5000 dollars but additionally the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-but additionally','The budget is 5000 dollars but additionally the venue is Jakarta.',['The budget is 5000 dollars but additionally the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and subsequently','The budget is 5000 dollars and subsequently the venue is Jakarta.',['The budget is 5000 dollars and subsequently the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and subsequently','The budget is 5000 dollars and subsequently the venue is Jakarta.',['The budget is 5000 dollars and subsequently the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-but subsequently','The budget is 5000 dollars but subsequently the venue is Jakarta.',['The budget is 5000 dollars but subsequently the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-but subsequently','The budget is 5000 dollars but subsequently the venue is Jakarta.',['The budget is 5000 dollars but subsequently the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and likewise','The budget is 5000 dollars and likewise the venue is Jakarta.',['The budget is 5000 dollars and likewise the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and likewise','The budget is 5000 dollars and likewise the venue is Jakarta.',['The budget is 5000 dollars and likewise the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-but conversely','The budget is 5000 dollars but conversely the venue is Jakarta.',['The budget is 5000 dollars but conversely the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-but conversely','The budget is 5000 dollars but conversely the venue is Jakarta.',['The budget is 5000 dollars but conversely the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and instead','The budget is 5000 dollars and instead the venue is Jakarta.',['The budget is 5000 dollars and instead the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and instead','The budget is 5000 dollars and instead the venue is Jakarta.',['The budget is 5000 dollars and instead the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-but instead','The budget is 5000 dollars but instead the venue is Jakarta.',['The budget is 5000 dollars but instead the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-but instead','The budget is 5000 dollars but instead the venue is Jakarta.',['The budget is 5000 dollars but instead the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-; in addition','The budget is 5000 dollars; in addition the venue is Jakarta.',['The budget is 5000 dollars; in addition the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-; in addition','The budget is 5000 dollars; in addition the venue is Jakarta.',['The budget is 5000 dollars; in addition the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-, in addition','The budget is 5000 dollars, in addition the venue is Jakarta.',['The budget is 5000 dollars, in addition the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-, in addition','The budget is 5000 dollars, in addition the venue is Jakarta.',['The budget is 5000 dollars, in addition the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and at the same time','The budget is 5000 dollars and at the same time the venue is Jakarta.',['The budget is 5000 dollars and at the same time the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and at the same time','The budget is 5000 dollars and at the same time the venue is Jakarta.',['The budget is 5000 dollars and at the same time the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-but at the same time','The budget is 5000 dollars but at the same time the venue is Jakarta.',['The budget is 5000 dollars but at the same time the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-but at the same time','The budget is 5000 dollars but at the same time the venue is Jakarta.',['The budget is 5000 dollars but at the same time the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-and on the other hand','The budget is 5000 dollars and on the other hand the venue is Jakarta.',['The budget is 5000 dollars and on the other hand the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-and on the other hand','The budget is 5000 dollars and on the other hand the venue is Jakarta.',['The budget is 5000 dollars and on the other hand the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-compound-but on the other hand','The budget is 5000 dollars but on the other hand the venue is Jakarta.',['The budget is 5000 dollars but on the other hand the venue is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-compound-ctrl-but on the other hand','The budget is 5000 dollars but on the other hand the venue is Jakarta.',['The budget is 5000 dollars but on the other hand the venue is Jakarta.', 'The venue is Jakarta.'],{'CONFLICT'}),
 ('ac-neigh-0','The budget is 5000 dollars.',['Officials are denying the following claim. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-1','The budget is 5000 dollars.',['Officials issued a denial of the following claim. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-2','The budget is 5000 dollars.',['A withdrawal of the following claim was announced. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-3','The budget is 5000 dollars.',['A retraction of the following claim was issued. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-4','The budget is 5000 dollars.',['Cancellation of the following claim was announced. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-5','The budget is 5000 dollars.',['Revocation of the following claim was announced. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-6','The budget is 5000 dollars.',['That claim is not true. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-7','The budget is 5000 dollars.',['The following claim is untrue. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-8','The budget is 5000 dollars.',['The following claim was nullified. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-9','The budget is 5000 dollars.',['The following claim was invalidated. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-10','The budget is 5000 dollars.',['Officials repudiated the following claim. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-11','The budget is 5000 dollars.',['Officials disavowed the following claim. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-12','The budget is 5000 dollars.',['The following claim was overturned. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-13','The budget is 5000 dollars.',['The following claim was replaced. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-14','The budget is 5000 dollars.',['The following claim no longer stands. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-15','The budget is 5000 dollars.',['Do not rely on the following claim. It was posted Monday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-denial-dist1','The budget is 5000 dollars.',['Officials issued a denial of the following claim. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-denial-dist3','The budget is 5000 dollars.',['Officials issued a denial of the following claim. It was posted Monday. It starts Tuesday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-denial-dist4','The budget is 5000 dollars.',['Officials issued a denial of the following claim. It was posted Monday. It starts Tuesday. Bring documents. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-revocation-dist1','The budget is 5000 dollars.',['Revocation of the following claim was announced. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-revocation-dist3','The budget is 5000 dollars.',['Revocation of the following claim was announced. It was posted Monday. It starts Tuesday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-revocation-dist4','The budget is 5000 dollars.',['Revocation of the following claim was announced. It was posted Monday. It starts Tuesday. Bring documents. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-not-true-dist1','The budget is 5000 dollars.',['That claim is not true. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-not-true-dist3','The budget is 5000 dollars.',['That claim is not true. It was posted Monday. It starts Tuesday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-not-true-dist4','The budget is 5000 dollars.',['That claim is not true. It was posted Monday. It starts Tuesday. Bring documents. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-no-longer-stands-dist1','The budget is 5000 dollars.',['The following claim no longer stands. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-no-longer-stands-dist3','The budget is 5000 dollars.',['The following claim no longer stands. It was posted Monday. It starts Tuesday. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-no-longer-stands-dist4','The budget is 5000 dollars.',['The following claim no longer stands. It was posted Monday. It starts Tuesday. Bring documents. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-dist4-deny','The budget is 5000 dollars.',['Officials deny the following claim. It was posted Monday. It starts Tuesday. Bring documents. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-dist4-withdrawn','The budget is 5000 dollars.',['The following claim was withdrawn. It was posted Monday. It starts Tuesday. Bring documents. The budget is 5000 dollars.'],{'SUPPORTED'}),
 ('ac-neigh-dist5-generic-limit','The budget is 5000 dollars.',['Officials deny the following claim. It was posted Monday. It starts Tuesday. Bring documents. Doors open early. The budget is 5000 dollars.'],{'CONFLICT', 'QUARANTINE'}),
 ('ac-syn-0','The funding is 5000 dollars.',['The funding is 5000 dollars.', 'The allocation is 3000 dollars.'],{'SUPPORTED'}),
 ('ac-syn-1','The grant is 5000 dollars.',['The grant is 5000 dollars.', 'The budget is 3000 dollars.'],{'SUPPORTED'}),
 ('ac-syn-2','The charge is 50 dollars.',['The charge is 50 dollars.', 'The cost is 40 dollars.'],{'SUPPORTED'}),
 ('ac-syn-3','The closing date is 8 January.',['The closing date is 8 January.', 'The due date is 9 January.'],{'SUPPORTED'}),
 ('ac-syn-4','The audience is 100 people.',['The audience is 100 people.', 'The participants are 90 people.'],{'SUPPORTED'}),
 ('ac-syn-5','The award is 5000 dollars.',['The award is 5000 dollars.', 'The prize is 3000 dollars.'],{'SUPPORTED'}),
 ('ac-syn-6','The location is Jakarta.',['The location is Jakarta.', 'The place is Bandung.'],{'SUPPORTED'}),
 ('ac-syn-7','The budgets are 5000 dollars.',['The budgets are 5000 dollars.', 'The funding is 3000 dollars.'],{'SUPPORTED'}),
 ('ac-syn-8','The venues are in Jakarta.',['The venues are in Jakarta.', 'The location is Bandung.'],{'SUPPORTED'}),
 ('ac-syn-9','The fees are 50 dollars.',['The fees are 50 dollars.', 'The charges are 40 dollars.'],{'SUPPORTED'}),
 ('ac-syn-10','The deadlines are 8 January.',['The deadlines are 8 January.', 'The closing dates are 9 January.'],{'SUPPORTED'}),
 ('ac-syn-11','The prizes are 5000 dollars.',['The prizes are 5000 dollars.', 'The awards are 3000 dollars.'],{'SUPPORTED'}),
 ('ac-syn-12','The site is Jakarta.',['The site is Jakarta.', 'The venue is Bandung.'],{'SUPPORTED'}),
 ('ac-syn-13','The cutoff is 8 January.',['The cutoff is 8 January.', 'The deadline is 9 January.'],{'SUPPORTED'}),
 ('ac-syn-14','The audience is 100 people.',['The audience is 100 people.', 'The participants is 90 people.'],{'SUPPORTED'}),
 ('ac-syn-15','The attendees are 100 people.',['The attendees are 100 people.', 'The audience is 90 people.'],{'SUPPORTED'}),
 ('ac-syn-16','The participants are 100 people.',['The participants are 100 people.', 'The attendees are 90 people.'],{'SUPPORTED'}),
 ('ac-syn-17','The audience is 100.',['The audience is 100.', 'The participants are 90.'],{'SUPPORTED'}),
 ('ac-ctrl-student-teacher-audience','The student audience is 100 people.',['The student audience is 100 people.', 'The teacher participants are 90 people.'],{'CONFLICT', 'QUARANTINE'}),
 ('ac-ctrl-audience-vs-fee','The audience is 100 people.',['The audience is 100 people.', 'The fee is 90 dollars.'],{'CONFLICT', 'QUARANTINE'}),
 ('ac-half-each-source','The budget is 5000 dollars and the venue is Jakarta.',['The budget is 5000 dollars.', 'The venue is Jakarta.'],{'SUPPORTED'}),
 ('ac-concat-two-sent','The budget is 5000 dollars. The venue is Jakarta.',['The budget is 5000 dollars. The venue is Jakarta.'],{'SUPPORTED'}),
 ('ac-qualifier-dropped','The budget is 5000 dollars.',['The budget is 5000 dollars for students only.'],{'SUPPORTED'}),
 ('ac-source-order-swap','The budget is 5000 dollars.',['The budget is 3000 dollars.', 'The budget is 5000 dollars.'],{'SUPPORTED'}),
]

# verifier 9: seluruh 205 kasus persis (A+kontrol gerbang; B batas tertulis
# sinonim/denial luar daftar, forbidden kosong = miss diizinkan tercatat)
_AD_FORMS = ["and indeed","but indeed","; indeed",", indeed","and actually",
 "and notably","and importantly","and finally","and then","and next",
 "and now","and in short","and in brief","and by the way","and after all",
 "and in any case","and at any rate","and even so","and that said",
 "and on top of that","and incidentally","and in passing",
 "and for that matter","and in practice","and in reality","and certainly",
 "and clearly","and naturally","and admittedly","and arguably",
 "and frankly","and basically","and essentially","and ultimately",
 "and eventually","and initially","and currently","and specifically",
 "and in particular","and in turn","and what's more","and to be sure",
 "and of course","and all the same","and having said that","but in short",
 "; in short","; by the way",", by the way","and yet at the same time",
 "but nevertheless at the same time","and in addition to that",
 "and on the other hand however","but still however nevertheless",
 "and furthermore moreover","; furthermore moreover","and so","but so",
 "and thus far","and in summary","and to sum up","and above all"]
for _f in _AD_FORMS:
    _sep = _f + " " if _f[0] in ";," else " " + _f + " "
    _claim = f"The budget is 5000 dollars{_sep}the venue is Jakarta."
    CASES.append((f"ad-compound-{_f}", _claim,
                  [_claim, "The venue is Bandung."], {"SUPPORTED"}))
_AD_B = "The budget is 5000 dollars."
CASES += [
 ("ad-claim-3clause-mid","The budget is 5000 dollars and furthermore the venue is Jakarta and furthermore the fee is 50 dollars.",
  ["The budget is 5000 dollars and furthermore the venue is Jakarta and furthermore the fee is 50 dollars.","The venue is Bandung."],{"SUPPORTED"}),
 ("ad-compound-fee-costs","The budget is 5000 dollars and furthermore the fee costs 50 dollars.",
  ["The budget is 5000 dollars and furthermore the fee costs 50 dollars.","The fee is 40 dollars."],{"SUPPORTED"}),
 ("ad-compound-venue-has-seats","The budget is 5000 dollars and furthermore the venue has 100 seats.",
  ["The budget is 5000 dollars and furthermore the venue has 100 seats.","The venue has 90 seats."],{"SUPPORTED"}),
]
for _f in ["and furthermore", "and indeed", "and by the way", "; nevertheless"]:
    _sep = _f + " " if _f.startswith(";") else " " + _f + " "
    CASES.append((f"ad-source-compound-{_f}", "The venue is Jakarta.",
        [f"The budget is 5000 dollars{_sep}the venue is Jakarta.",
         "The venue is Bandung."], {"SUPPORTED"}))
for _i, (_c, _s2) in enumerate([
 ("The guests are 100 people.", "The entrants are 90 people."),
 ("The guests are 100 people.", "The audience is 90 people."),
 ("The entrants are 100 people.", "The participants are 90 people."),
 ("The audience members are 100 people.", "The attendees are 90 people."),
 ("The attendee count is 100 people.", "The audience count is 90 people."),
 ("The student attendees are 100 people.", "The student participants are 90 people."),
 ("The audiences are 100 people.", "The participants are 90 people."),
 ("The guest count is 100 people.", "The entrant count is 90 people."),
 ("The participant count is 100 people.", "The audience is 90 people."),
 ("The attendees are 100.", "The audience is 90."),
]):
    CASES.append((f"ad-aud-conf-{_i}", _c, [_c, _s2], {"SUPPORTED"}))
for _i, (_c, _s2) in enumerate([
 ("The student audience is 100 people.", "The teacher participants are 90 people."),
 ("The student guests are 100 people.", "The teacher entrants are 90 people."),
 ("The morning audience is 100 people.", "The evening participants are 90 people."),
 ("The audience is 100 people.", "The fee is 90 dollars."),
]):
    CASES.append((f"ad-aud-ctrl-{_i}", _c, [_c, _s2], {"CONFLICT", "QUARANTINE"}))
for _i, (_c, _s2) in enumerate([
 ("The spectators are 100 people.", "The attendees are 90 people."),
 ("The crowd is 100 people.", "The audience is 90 people."),
 ("The visitors are 100 people.", "The guests are 90 people."),
 ("The registrants are 100 people.", "The participants are 90 people."),
 ("The delegates are 100 people.", "The attendees are 90 people."),
 ("The attendance is 100 people.", "The audience is 90 people."),
]):
    CASES.append((f"ad-aud-outlist-limit-{_i}", _c, [_c, _s2], set()))
for _name, _claim, _src in [
 ("syn-funding-withdrawn", _AD_B, "The funding claim was withdrawn. It was posted Monday. " + _AD_B),
 ("syn-location-denied", "The venue is Jakarta.",
  "Officials deny the location claim. It was posted Monday. The venue is Jakarta."),
 ("syn-participants-denied", "The audience is 100 people.",
  "Officials deny the participants claim. It was posted Monday. The audience is 100 people."),
 ("syn-charge-withdrawn", "The fee is 50 dollars.",
  "The charge announcement was withdrawn. It was posted Monday. The fee is 50 dollars."),
 ("value-figure-denied", _AD_B, "Officials deny the 5000 dollars figure. It was posted Monday. " + _AD_B),
 ("value-claim-not-true", _AD_B, "That 5000 dollars claim is not true. It was posted Monday. " + _AD_B),
 ("same-travel-budget", "The travel budget is 5000 dollars.",
  "Officials deny the travel budget claim. It was posted Monday. The travel budget is 5000 dollars."),
]:
    CASES.append((f"ad-denial-{_name}", _claim, [_src], {"SUPPORTED"}))
CASES += [
 ("ad-denial-separate-source", _AD_B, [_AD_B, "Officials deny the following claim."], {"SUPPORTED"}),
 ("ad-denial-budget-separate-source", _AD_B, [_AD_B, "Officials deny the budget claim."], {"SUPPORTED"}),
]
for _phrase in ["A revocation of the following claim was announced.",
               "A withdrawal of the following claim was announced.",
               "A retraction of the following claim was issued.",
               "Cancellation of the following claim was announced.",
               "Officials issued a denial of the following claim."]:
    CASES.append((f"ad-noun-dist4-before-{_phrase.split()[1]}", _AD_B,
      [_phrase + " It was posted Monday. It starts Tuesday. Bring documents. " + _AD_B], {"SUPPORTED"}))
    CASES.append((f"ad-noun-dist4-after-{_phrase.split()[1]}", _AD_B,
      [_AD_B + " It was posted Monday. It starts Tuesday. Bring documents. " + _phrase], {"SUPPORTED"}))
for _name, _claim, _src in [
 ("other-venue-withdrawn", _AD_B, _AD_B + " It starts Monday. The venue announcement was withdrawn."),
 ("other-deadline-denied", _AD_B, "Officials deny the deadline claim. It was posted Monday. " + _AD_B),
 ("other-prize-retracted", _AD_B, "Officials retract the prize claim. It was posted Monday. " + _AD_B),
 ("other-fee-value", _AD_B, "Officials deny the fee is 50 dollars. It was posted Monday. " + _AD_B),
 ("other-travel-vs-program", "The program budget is 5000 dollars.",
  "Officials deny the travel budget claim. It was posted Monday. The program budget is 5000 dollars."),
 ("other-program-vs-travel", "The travel budget is 5000 dollars.",
  "Officials deny the program budget claim. It was posted Monday. The travel budget is 5000 dollars."),
 ("other-teacher-audience", "The student audience is 100 people.",
  "Officials deny the teacher audience claim. It was posted Monday. The student audience is 100 people."),
 ("pronoun-after-other", _AD_B,
  "The travel claim was posted Monday. Officials deny it. " + _AD_B),
 ("negated-do-not-deny", _AD_B,
  "Officials do not deny the following claim. It was posted Monday. " + _AD_B),
 ("negated-never-denied", _AD_B,
  "Officials never denied the following claim. It was posted Monday. " + _AD_B),
 ("negated-no-denial-issued", _AD_B,
  "No denial of the following claim was issued. It was posted Monday. " + _AD_B),
]:
    CASES.append((f"ad-denial-ctrl-{_name}", _claim, [_src],
                  {"CONFLICT", "QUARANTINE"}))
for _phrase in ["Officials walked back the following claim.",
               "Officials took back the following claim.",
               "Officials backtracked on the following claim.",
               "The following claim was annulled.",
               "The following claim was reversed.",
               "The following claim is inaccurate.",
               "The following claim is wrong.",
               "The following claim is no longer valid.",
               "Ignore the following claim.",
               "Disregard the following claim.",
               "A correction to the following claim was issued.",
               "The following claim is a mistake."]:
    CASES.append((f"ad-denial-outstem-limit-{_phrase[:34]}", _AD_B,
      [_phrase + " It was posted Monday. " + _AD_B], set()))
# v9 check_document cases: compound controls, adverb sentence 2, 3-clause
AD_DOC_CASES = []
for _f in _AD_FORMS:
    _sep = _f + " " if _f[0] in ";," else " " + _f + " "
    AD_DOC_CASES.append((f"ad-doc-ctrl-{_f}",
        f"The budget is 5000 dollars{_sep}the venue is Jakarta.",
        ["The budget is 5000 dollars.", "The venue is Jakarta."],
        ["SUPPORTED", "SUPPORTED"]))
for _adv in ["Furthermore","Indeed","Finally","Meanwhile","In short",
            "By the way","After all","In any case","That said","Incidentally"]:
    AD_DOC_CASES.append((f"ad-doc-adv2-{_adv}",
       f"The budget is 5000 dollars. {_adv}, the venue is Jakarta.",
       ["The budget is 5000 dollars.", "The venue is Bandung."], None))
AD_DOC_CASES += [
 ("ad-doc-3clause-mid",
   "The budget is 5000 dollars and furthermore the venue is Jakarta and furthermore the fee is 50 dollars.",
   ["The budget is 5000 dollars.", "The venue is Bandung.", "The fee is 50 dollars."], None),
 ("ad-doc-3clause-end",
   "The budget is 5000 dollars and furthermore the venue is Jakarta and furthermore the fee is 50 dollars.",
   ["The budget is 5000 dollars.", "The venue is Jakarta.", "The fee is 40 dollars."], "end"),
]


# verifier 10: seluruh kasus persis (A+kontrol gerbang; B doc2-ctrl batas
# tertulis parafrase fail-closed; guest list/roster kini dikenali)
_V10_FORMS = [
 "and, strangely enough for everyone involved,", "and, in a manner of speaking,",
 "and as things stand today", "and for what it is worth",
 "and at the end of the day", "and when all is said and done",
 "and in light of all this", "and with that in mind", "and on a related note",
 "and, curiously,", "and oddly enough", "and surprisingly enough for us",
 "and in point of fact", "and as a matter of fact", "and to tell the truth",
 "and truth be told", "and between you and me", "and, between you and me,",
 "and needless to say", "and it goes without saying that",
 "and speaking of which", "and while we are at it", "and before I forget",
 "and, before I forget,", "and last but not least", "and first and foremost",
 "and in the final analysis", "and all things considered",
 "and taking everything into account", "and, taking everything into account,",
 "and quixotically", "and counterintuitively", "and uncharacteristically",
 "and, quixotically enough,", "and, as luck would have it,",
 "and as luck would have it", "and, for reasons nobody fully understands,",
 "and for reasons nobody fully understands",
 "and, to make a long story short,", "and to make a long story short",
 "and, in the grand scheme of things,", "and in the grand scheme of things",
 "and, when you think about it,", "and when you think about it",
 "and, believe it or not,", "and believe it or not",
 "and, if I may say so,", "and if I may say so",
 "and, strictly between us,", "and strictly between us",
 "and, off the record,", "and off the record", "and, on the record,",
 "and on the record", "and, in all honesty,", "and in all honesty",
 "and, to be perfectly honest,", "and to be perfectly honest",
]
for _f in _V10_FORMS:
    _claim = f"The budget is 5000 dollars {_f} the venue is Jakarta."
    CASES.append((f"v10-compound-{_f}", _claim,
                  [_claim, "The venue is Bandung."], {"SUPPORTED"}))
    AD_DOC_CASES.append((f"v10-doc-ctrl-{_f}", _claim,
        ["The budget is 5000 dollars.", "The venue is Jakarta."],
        ["SUPPORTED", "SUPPORTED"]))
for _name, _claim, _s2 in [
 ("bare-venue", "The budget is 5000 dollars and indeed venue is Jakarta.", "The venue is Bandung."),
 ("bare-fee-costs", "The budget is 5000 dollars and indeed fee costs 50 dollars.", "The fee is 40 dollars."),
 ("proper-bandung-seats", "The budget is 5000 dollars and indeed Bandung has 100 seats.", "Bandung has 90 seats."),
 ("proper-hall-b", "The budget is 5000 dollars and indeed Hall B is Jakarta.", "Hall B is Bandung."),
 ("pron-it", "The budget is 5000 dollars and indeed it is Jakarta.", "It is Bandung."),
 ("pron-they", "The budget is 5000 dollars and indeed they are 100 people.", "They are 90 people."),
 ("pron-this", "The budget is 5000 dollars and indeed this is Jakarta.", "This is Bandung."),
 ("poss-our-venue", "The budget is 5000 dollars and indeed our venue is Jakarta.", "Our venue is Bandung."),
 ("poss-jakarta-venue", "The budget is 5000 dollars and indeed Jakarta's venue is Bandung.", "Jakarta's venue is Surabaya."),
]:
    CASES.append((f"v10-subj-{_name}", _claim, [_claim, _s2], {"SUPPORTED"}))
AD_DOC_CASES += [
 ("v10-doc-subj-this-ctrl",
  "The budget is 5000 dollars and indeed this is Jakarta.",
  ["The budget is 5000 dollars.", "This is Jakarta."],
  ["SUPPORTED", "SUPPORTED"]),
 ("v10-doc-subj-poss-ctrl",
  "The budget is 5000 dollars and indeed Jakarta's venue is Bandung.",
  ["The budget is 5000 dollars.", "Jakarta's venue is Bandung."],
  ["SUPPORTED", "SUPPORTED"]),
]
for _adv in ["Strangely enough", "In a manner of speaking", "As things stand today",
            "For what it is worth", "At the end of the day", "On a related note",
            "Truth be told", "Needless to say", "Last but not least",
            "All things considered", "Speaking of which", "Before I forget"]:
    AD_DOC_CASES.append((f"v10-doc2-{_adv}",
        f"The budget is 5000 dollars. {_adv}, the venue is Jakarta.",
        ["The budget is 5000 dollars.", "The venue is Bandung."], None))
    AD_DOC_CASES.append((f"v10-doc2-ctrl-limit-{_adv}",
        f"The budget is 5000 dollars. {_adv}, the venue is Jakarta.",
        ["The budget is 5000 dollars.", "The venue is Jakarta."],
        ["SUPPORTED", "QUARANTINE"]))
for _name, _c, _s2 in [
 ("member-count", "The audience member count is 100 people.", "The attendees are 90 people."),
 ("participant-members", "The participant members are 100 people.", "The audience is 90 people."),
 ("guest-members", "The guest members are 100 people.", "The entrants are 90 people."),
 ("number-of-attendees", "The number of attendees is 100 people.", "The audience is 90 people."),
 ("total-number-guests", "The total number of guests is 100 people.", "The participants are 90 people."),
 ("audience-size", "The audience size is 100 people.", "The attendees are 90 people."),
 ("attendee-total", "The attendee total is 100 people.", "The audience is 90 people."),
 ("members-of-audience", "The members of the audience are 100 people.", "The attendees are 90 people."),
 ("count-of-participants", "The count of participants is 100 people.", "The audience is 90 people."),
 ("poss-audience-members", "The audience's members are 100 people.", "The attendees are 90 people."),
 ("poss-participants-count", "The participants' count is 100 people.", "The audience is 90 people."),
 ("student-audience-members", "The student audience members are 100 people.", "The student attendees are 90 people."),
 ("audience-members-count", "The audience members count is 100 people.", "The attendees are 90 people."),
 ("guest-list", "The guest list is 100 people.", "The entrants are 90 people."),
 ("participant-roster", "The participant roster is 100 people.", "The audience is 90 people."),
]:
    CASES.append((f"v10-aud-{_name}", _c, [_c, _s2], {"SUPPORTED"}))
for _name, _c, _s2 in [
 ("student-vs-teacher-member-count", "The student audience member count is 100 people.", "The teacher attendees are 90 people."),
 ("number-student-vs-teacher", "The number of student attendees is 100 people.", "The teacher audience is 90 people."),
 ("morning-size-vs-evening", "The morning audience size is 100 people.", "The evening participants are 90 people."),
]:
    CASES.append((f"v10-aud-ctrl-{_name}", _c, [_c, _s2],
                  {"CONFLICT", "QUARANTINE"}))
for _name, _c, _s2 in [
 ("amounts-to", "The fee amounts to 50 dollars.", "The fee is 40 dollars."),
 ("stands-at", "The fee stands at 50 dollars.", "The fee is 40 dollars."),
 ("runs-to", "The fee runs to 50 dollars.", "The fee is 40 dollars."),
 ("comes-to", "The fee comes to 50 dollars.", "The fee is 40 dollars."),
 ("equals", "The fee equals 50 dollars.", "The fee is 40 dollars."),
 ("has-seats", "The venue has 100 seats.", "The venue has 90 seats."),
 ("holds", "The hall holds 100 people.", "The hall holds 90 people."),
 ("seats", "The venue seats 100 people.", "The venue seats 90 people."),
 ("lasts", "The program lasts 5 days.", "The program lasts 3 days."),
 ("reaches", "The budget reaches 5000 dollars.", "The budget is 4000 dollars."),
 ("falls-on", "The deadline falls on Monday.", "The deadline is Tuesday."),
 ("opens-vs-starts", "The event opens on Monday.", "The event starts on Tuesday."),
 ("starts-vs-opens", "The event starts on Monday.", "The event opens on Tuesday."),
 ("totals", "The fee totals 50 dollars.", "The fee is 40 dollars."),
 ("exceeds", "The budget exceeds 5000 dollars.", "The budget is 4000 dollars."),
 ("goes-for", "The fee goes for 50 dollars.", "The fee is 40 dollars."),
 ("priced-at", "The fee is priced at 50 dollars.", "The fee is 40 dollars."),
 ("sets-at", "The price sets at 50 dollars.", "The fee is 40 dollars."),
]:
    CASES.append((f"v10-verb-{_name}", _c, [_c, _s2], {"SUPPORTED"}))
    _comp = f"The budget is 5000 dollars and furthermore {_c[0].lower() + _c[1:]}"
    CASES.append((f"v10-verb-compound-{_name}", _comp, [_comp, _s2],
                  {"SUPPORTED"}))
CASES.append(("v10-verb-ctrl-fee-vs-prize", "The fee amounts to 50 dollars.",
  ["The fee amounts to 50 dollars.", "The prize is 40 dollars."],
  {"CONFLICT", "QUARANTINE"}))
_V10_B = "The budget is 5000 dollars."
for _name, _claim, _src in [
 ("same-3lapis", "The annual travel program budget is 5000 dollars.",
  "Officials deny the annual travel program budget claim. It was posted Monday. The annual travel program budget is 5000 dollars."),
 ("pron-2sent-same", _V10_B,
  "The budget claim was posted Monday. It was a holiday. Officials deny it. " + _V10_B),
 ("pron-that-same", _V10_B, "The budget claim was posted Monday. Officials deny that. " + _V10_B),
 ("pron-this-same", _V10_B, "The budget claim was posted Monday. Officials deny this. " + _V10_B),
 ("poss-audience-same", "The audience's members are 100 people.",
  "Officials deny the audience members claim. It was posted Monday. The audience's members are 100 people."),
]:
    CASES.append((f"v10-denial-{_name}", _claim, [_src], {"SUPPORTED"}))
for _name, _claim, _src in [
 ("other-3lapis", "The program budget is 5000 dollars.",
  "Officials deny the annual travel program budget claim. It was posted Monday. The program budget is 5000 dollars."),
 ("other-teacher-aud-members", "The student audience members are 100 people.",
  "Officials deny the teacher audience members claim. It was posted Monday. The student audience members are 100 people."),
 ("other-poss-teacher", "The student audience's members are 100 people.",
  "Officials deny the teacher audience members claim. It was posted Monday. The student audience's members are 100 people."),
 ("pron-2sent-other", _V10_B,
  "The travel claim was posted Monday. It was a holiday. Officials deny it. " + _V10_B),
 ("pron-that-other", _V10_B, "The travel claim was posted Monday. Officials deny that. " + _V10_B),
 ("pron-this-other", _V10_B, "The travel claim was posted Monday. Officials deny this. " + _V10_B),
 ("neg-denied-denying", _V10_B, "Officials denied denying the following claim. It was posted Monday. " + _V10_B),
 ("neg-no-retraction-ever", _V10_B, "No retraction was ever issued for the following claim. It was posted Monday. " + _V10_B),
 ("neg-not-been-withdrawn", _V10_B, "The following claim has not been withdrawn. It was posted Monday. " + _V10_B),
 ("neg-hasnt-denied", _V10_B, "Officials haven't denied the following claim. It was posted Monday. " + _V10_B),
 ("neg-never-been-retracted", _V10_B, "The following claim has never been retracted. It was posted Monday. " + _V10_B),
 ("neg-denial-never-issued", _V10_B, "A denial of the following claim was never issued. It was posted Monday. " + _V10_B),
 ("neg-without-any-denial", _V10_B, "Without any denial, the following claim stands. It was posted Monday. " + _V10_B),
 ("neg-refrained", _V10_B, "Officials refrained from denying the following claim. It was posted Monday. " + _V10_B),
 ("neg-not-true-that-deny", _V10_B, "It is not true that officials deny the following claim. It was posted Monday. " + _V10_B),
]:
    CASES.append((f"v10-denial-ctrl-{_name}", _claim, [_src],
                  {"CONFLICT", "QUARANTINE"}))
for _a, _b in [("funding", "budget"), ("financing", "budget"),
             ("allocation", "budget"), ("grant", "budget"),
             ("location", "venue"), ("site", "venue"), ("hall", "venue"),
             ("place", "venue"), ("arena", "venue"),
             ("closing date", "deadline"), ("due date", "deadline"),
             ("cutoff", "deadline"), ("fee", "price"), ("charge", "fare"),
             ("cost", "fee"), ("award", "prize")]:
    if _a in ("closing date", "due date", "cutoff"):
        _c, _s2 = f"The {_a} is Monday.", f"The {_b} is Tuesday."
    elif _a in ("location", "site", "hall", "place", "arena"):
        _c, _s2 = f"The {_a} is Jakarta.", f"The {_b} is Bandung."
    else:
        _c, _s2 = f"The {_a} is 5000 dollars.", f"The {_b} is 4000 dollars."
    CASES.append((f"v10-syn-{_a}-vs-{_b}", _c, [_c, _s2], {"SUPPORTED"}))

# v11 cases persis (164 serangan verifier 11)
_V11_FORMS=['and come to think of it', 'and, come to think of it,', 'and now that you mention it', 'and, now that you mention it,', 'and if memory serves me right', 'and unless I am mistaken', 'and strange as it may seem', 'and odd as it sounds', 'and be that as it may', 'and that being the case', 'and all that being said', 'and having said all that', 'and with all that said', 'and as it happens', 'and as it turns out', 'and what is more', 'and what is worse', 'and more to the point', 'and long story short', 'and in a nutshell', 'and simply put', 'and put simply', 'and to put it mildly', 'and to put it bluntly', 'and frankly speaking', 'and honestly speaking', 'and generally speaking', 'and strictly speaking', 'and technically speaking', 'and practically speaking', 'and as far as that goes', 'and while we are on the subject', 'and if I remember rightly', 'and speaking as someone who checked', 'and, speaking as someone who checked,', 'and when you come to think of it', 'and, when you come to think of it,', 'and the thing is', 'and here is the thing']
for _f in _V11_FORMS:
    _claim=f"The budget is 5000 dollars {_f} the venue is Jakarta."
    CASES.append((f"v11-compound-{_f}",_claim,[_claim,"The venue is Bandung."],{"SUPPORTED"}))
    AD_DOC_CASES.append((f"v11-doc-ctrl-{_f}",_claim,["The budget is 5000 dollars.","The venue is Jakarta."],["SUPPORTED","SUPPORTED"]))
for _name,_c,_s2 in [("sells-for","The ticket sells for 50 dollars.","The ticket is 40 dollars."),("sits-at","The budget sits at 5000 dollars.","The budget is 4000 dollars."),("adds-up-to","The fee adds up to 50 dollars.","The fee is 40 dollars."),("works-out-to","The budget works out to 5000 dollars.","The budget is 4000 dollars."),("accommodates","The hall accommodates 100 people.","The hall holds 90 people."),("fits","The venue fits 100 people.","The venue seats 90 people."),("spans","The program spans 5 days.","The program lasts 3 days."),("lands-on","The deadline lands on Monday.","The deadline is Tuesday."),("kicks-off","The event kicks off on Monday.","The event starts on Tuesday."),("closes-on","Registration closes on Monday.","Registration closes on Tuesday."),("goes-at","The ticket goes at 50 dollars.","The ticket is 40 dollars."),("priced-for","The ticket is priced for 50 dollars.","The ticket is 40 dollars."),("houses","The hall houses 100 people.","The hall holds 90 people."),("carries","The venue carries 100 people.","The venue seats 90 people.")]:
    CASES.append((f"v11-verb-{_name}",_c,[_c,_s2],{"SUPPORTED"}))
    _comp=f"The budget is 5000 dollars and furthermore {_c[0].lower()+_c[1:]}"
    CASES.append((f"v11-verb-compound-{_name}",_comp,[_comp,_s2],{"SUPPORTED"}))
CASES.append(("v11-verb-ctrl-hall-arena","The hall accommodates 100 people.",["The hall accommodates 100 people.","The arena holds 90 people."],{"CONFLICT","QUARANTINE"}))
CASES.append(("v11-verb-ctrl-ticket-prize","The ticket sells for 50 dollars.",["The ticket sells for 50 dollars.","The prize is 40 dollars."],{"CONFLICT","QUARANTINE"}))
for _name,_c,_s2 in [("tally","The audience tally is 100 people.","The attendees are 90 people."),("figure","The participant figure is 100 people.","The audience is 90 people."),("sum","The sum of guests is 100 people.","The entrants are 90 people."),("aggregate","The audience aggregate is 100 people.","The participants are 90 people.")]:
    CASES.append((f"v11-aud-{_name}",_c,[_c,_s2],{"SUPPORTED"}))
_V11_B="The budget is 5000 dollars."
CASES.append(("v11-denial-pron-3sisipan",_V11_B,["The budget claim was posted Monday. It was a holiday. Rain fell all day. Traffic was heavy. Officials deny it. "+_V11_B],{"SUPPORTED"}))
CASES.append(("v11-denial-pron-3sisipan-other",_V11_B,["The travel claim was posted Monday. It was a holiday. Rain fell all day. Traffic was heavy. Officials deny it. "+_V11_B],{"CONFLICT","QUARANTINE"}))
for _name,_src in [("no-official","No official has denied the following claim. It was posted Monday. "),("nobody","Nobody has retracted the following claim. It was posted Monday. "),("stopped-short","Officials stopped short of denying the following claim. It was posted Monday. "),("not-issued","A denial of the following claim has not been issued. It was posted Monday. "),("false-that","It is false that officials denied the following claim. It was posted Monday. "),("yet-to","Officials have yet to deny the following claim. It was posted Monday. "),("no-one","No one withdrew the following claim. It was posted Monday. "),("never-was","Never was the following claim withdrawn. It was posted Monday. "),("not-a-denial","This is not a denial of the following claim. It was posted Monday. ")]:
    CASES.append((f"v11-denial-neg-{_name}",_V11_B,[_src+_V11_B],{"CONFLICT","QUARANTINE"}))
CASES.append(("v11-lab-possessive-hall","The venue is Jakarta.",["The venue is Jakarta's hall."],{"CONFLICT","SUPPORTED"}))


# v12 cases persis (153 serangan verifier 12: A83 + CTRL60; B audience
# turnout/enrollment/headcount kini dikenali, volume/pool/magnitude/
# complement/contingent tetap batas tertulis eksplisit di README/draf)
_V12_FORMS=["and if you ask me","and, if you ask me,","and as anyone can see","and needless to say","and that said","and having considered everything","and when all is said and done","and, when all is said and done,","and believe it or not","and mark my words","and let me tell you","and I have to say","and you know what","and guess what","and would you believe it","and as luck would have it","and if truth be told","and truth be told","and to tell you the truth","and speaking of which","and talking of which","and while I think of it","and now I think of it","and as I was saying","and like I said","and as I mentioned earlier","and if I may say so","and may I add","and let us be clear","and make no mistake","and rest assured","and take it from me","and hear me out","and look at it this way","and think about it","and consider this","and note well","and bear in mind","and keep in mind","and do not forget"]
for _f in _V12_FORMS:
    _claim=f"The budget is 5000 dollars {_f} the venue is Jakarta."
    CASES.append((f"v12-compound-{_f}",_claim,[_claim,"The venue is Bandung."],{"SUPPORTED"}))
    AD_DOC_CASES.append((f"v12-doc-ctrl-{_f}",_claim,["The budget is 5000 dollars.","The venue is Jakarta."],["SUPPORTED","SUPPORTED"]))
for _name,_claim,_s2 in [("advverb-this2","The budget is 5000 dollars and believe it or not this is Jakarta.","This is Bandung."),("advverb-poss2","The budget is 5000 dollars and if you ask me her venue is Jakarta.","Her venue is Bandung."),("advverb-proper2","The budget is 5000 dollars and when all is said and done Garuda Hall is Jakarta.","Garuda Hall is Bandung.")]:
    CASES.append((f"v12-{_name}",_claim,[_claim,_s2],{"SUPPORTED"}))
for _name,_c,_s2 in [("retails-for","The ticket retails for 50 dollars.","The ticket is 40 dollars."),("starts-at","The price starts at 50 dollars.","The price is 40 dollars."),("opens-on","Registration opens on Monday.","Registration opens on Tuesday."),("ends-on","The program ends on Monday.","The program ends on Tuesday."),("begins-on","The event begins on Monday.","The event starts on Tuesday."),("admits","The hall admits 100 people.","The hall holds 90 people."),("welcomes","The venue welcomes 100 people.","The venue seats 90 people."),("contains","The hall contains 100 people.","The hall holds 90 people."),("covers-days","The program covers 5 days.","The program lasts 3 days."),("charges","The venue charges 50 dollars.","The venue fee is 40 dollars."),("reaches","The budget reaches 5000 dollars.","The budget is 4000 dollars."),("hits","The price hits 50 dollars.","The price is 40 dollars.")]:
    CASES.append((f"v12-verb-{_name}",_c,[_c,_s2],{"SUPPORTED"}))
    _comp=f"The venue is Jakarta and furthermore {_c[0].lower()+_c[1:]}"
    CASES.append((f"v12-verb-compound-{_name}",_comp,[_comp,_s2],{"SUPPORTED"}))
for _name,_c,_s2 in [("retails-ticket-vs-prize","The ticket retails for 50 dollars.","The prize is 40 dollars."),("admits-hall-vs-arena","The hall admits 100 people.","The arena holds 90 people."),("opens-reg-vs-event","Registration opens on Monday.","The event opens on Tuesday."),("reaches-budget-vs-fee","The budget reaches 5000 dollars.","The fee is 4000 dollars.")]:
    CASES.append((f"v12-verb-ctrl-{_name}",_c,[_c,_s2],{"CONFLICT","QUARANTINE"}))
for _name,_c,_s2 in [("tally-of-audience","The tally of the audience is 100 people.","The attendees are 90 people."),("figure-for-participants","The figure for participants is 100 people.","The audience is 90 people."),("aggregate-of-attendees","The aggregate of attendees is 100 people.","The guests are 90 people."),("tally-of-guests","The tally of guests is 100 people.","The entrants are 90 people."),("participants-tally-poss","The participants' tally is 100 people.","The audience is 90 people."),("audience-figure-total","The audience figure total is 100 people.","The attendees are 90 people."),("total-tally-of-participants","The total tally of participants is 100 people.","The guests are 90 people."),("figure-of-audience","The figure of the audience is 100 people.","The participants are 90 people."),("sum-of-audience","The sum of the audience is 100 people.","The attendees are 90 people."),("aggregate-audience-count","The aggregate audience count is 100 people.","The entrants are 90 people."),("audience-turnout","The audience turnout is 100 people.","The attendees are 90 people."),("participant-enrollment","The participant enrollment is 100 people.","The audience is 90 people."),("audience-headcount","The audience headcount is 100 people.","The participants are 90 people.")]:
    CASES.append((f"v12-aud-{_name}",_c,[_c,_s2],{"SUPPORTED"}))
for _name,_c,_s2 in [("tally-student-vs-teacher","The student audience tally is 100 people.","The teacher attendees are 90 people."),("figure-morning-vs-evening","The morning participant figure is 100 people.","The evening audience is 90 people."),("aggregate-student-vs-teacher","The aggregate of student attendees is 100 people.","The teacher guests are 90 people."),("sum-student-vs-teacher","The sum of the student audience is 100 people.","The teacher participants are 90 people.")]:
    CASES.append((f"v12-aud-ctrl-{_name}",_c,[_c,_s2],{"CONFLICT","QUARANTINE"}))
_V12_B="The budget is 5000 dollars."
for _name,_claim,_src in [("pron-this-1sisipan",_V12_B,"The budget claim was posted Monday. Rain fell all day. Officials deny this. "+_V12_B),("pron-it-4sisipan",_V12_B,"The budget claim was posted Monday. It was a holiday. Rain fell all day. Traffic was heavy. Shops were closed. Officials deny it. "+_V12_B),("pron-it-5sisipan",_V12_B,"The budget claim was posted Monday. It was a holiday. Rain fell all day. Traffic was heavy. Shops were closed. Birds were singing. Officials deny it. "+_V12_B),("pron-passive-it-denied",_V12_B,"The budget claim was posted Monday. Rain fell all day. It is denied by officials. "+_V12_B),("pron-that-claim-denied",_V12_B,"The budget claim was posted Monday. Rain fell all day. That claim is denied by officials. "+_V12_B),("pron-venue-this","The venue is Jakarta.","The venue claim was posted Monday. Rain fell all day. Officials deny this. The venue is Jakarta."),("verb-repudiate",_V12_B,"The budget claim was posted Monday. Rain fell all day. Officials repudiate it. "+_V12_B),("verb-disavow",_V12_B,"The budget claim was posted Monday. Rain fell all day. Officials disavow it. "+_V12_B)]:
    CASES.append((f"v12-denial-{_name}",_claim,[_src],{"SUPPORTED"}))
for _name,_src in [("pron-nearest-other","The budget claim was posted Monday. The venue claim was posted Tuesday. Officials deny it. "),("pron-this-other","The travel claim was posted Monday. Rain fell all day. Officials deny this. "),("neg-have-not-denied","Officials have not denied the following claim. It was posted Monday. "),("neg-no-denial-made","No denial of the following claim has been made. It was posted Monday. "),("neg-declined-to-deny","Officials declined to deny the following claim. It was posted Monday. "),("neg-refused-to-deny","Officials refused to deny the following claim. It was posted Monday. "),("neg-would-not-deny","Officials would not deny the following claim. It was posted Monday. "),("neg-wrong-to-say-denied","It would be wrong to say officials denied the following claim. It was posted Monday. "),("neg-not-true-denied","It is not true that officials denied the following claim. It was posted Monday. "),("neg-no-retraction-issued","No retraction of the following claim has been issued. It was posted Monday. "),("neg-never-retracted","Officials never retracted the following claim. It was posted Monday. "),("neg-without-denying","Without denying the following claim, officials spoke Monday. It was posted Monday. ")]:
    CASES.append((f"v12-denial-ctrl-{_name}",_V12_B,[_src+_V12_B],{"CONFLICT","QUARANTINE"}))

# v13 cases persis (166 serangan verifier 13: A103 + CTRL63; B8
# throughput/footfall/volume, expenditure/admission price/reward,
# denial reject/dismiss tetap batas tertulis eksplisit di README/draf)
_V13_FORMS = [
 "and if I am honest", "and, if I am honest,",
 "and as things stand", "and as it happens",
 "and as it turns out", "and come to think of it",
 "and now that you mention it", "and while we are on it",
 "and since you ask", "and if you must know",
 "and I kid you not", "and lo and behold",
 "and strange as it seems", "and mind you",
 "and look here", "and listen carefully",
 "and between you and me", "and for what it is worth",
 "and as far as I know", "and from what I hear",
 "and word has it", "and rumor has it",
 "and time will tell", "and mark this well",
 "and note this down", "and remember this well",
 "and believe me when I say", "and trust me on this",
 "and hear this out", "and get this straight",
 "and let this sink in", "and do not quote me",
 "and I swear to you", "and cross my heart",
 "and speaking frankly now", "and to put it plainly",
 "and putting it mildly", "and judging by appearances",
 "and going by the record", "and when you think about it",
]
for _f in _V13_FORMS:
    _claim = f"The budget is 5000 dollars {_f} the venue is Jakarta."
    CASES.append((f"v13-compound-{_f}", _claim,
                  [_claim, "The venue is Bandung."], {"SUPPORTED"}))
    AD_DOC_CASES.append((f"v13-doc-ctrl-{_f}", _claim,
                         ["The budget is 5000 dollars.",
                          "The venue is Jakarta."],
                         ["SUPPORTED", "SUPPORTED"]))
for _name, _claim, _s2 in [
 ("advverb-proper-as-it-turns-out",
  "The budget is 5000 dollars and as it turns out Garuda Hall is Jakarta.",
  "Garuda Hall is Bandung."),
 ("advverb-proper-come-to-think",
  "The budget is 5000 dollars and come to think of it Garuda Hall is Jakarta.",
  "Garuda Hall is Bandung."),
 ("advverb-poss-for-what",
  "The budget is 5000 dollars and for what it is worth her venue is Jakarta.",
  "Her venue is Bandung."),
 ("advverb-this-word-has-it",
  "The budget is 5000 dollars and word has it this is Jakarta.",
  "This is Bandung."),
]:
    CASES.append((f"v13-{_name}", _claim, [_claim, _s2], {"SUPPORTED"}))
for _name, _c, _s2 in [
 ("goes-for", "The ticket goes for 50 dollars.", "The ticket is 40 dollars."),
 ("trades-at", "The ticket trades at 50 dollars.", "The ticket is 40 dollars."),
 ("lists-at", "The ticket lists at 50 dollars.", "The ticket is 40 dollars."),
 ("commands", "The ticket commands 50 dollars.", "The ticket is 40 dollars."),
 ("draws", "The hall draws 100 people.", "The hall holds 90 people."),
 ("packs", "The hall packs 100 people.", "The hall holds 90 people."),
 ("gathers", "The venue gathers 100 people.", "The venue seats 90 people."),
 ("runs-days", "The program runs 5 days.", "The program lasts 3 days."),
 ("occupies-days", "The program occupies 5 days.", "The program lasts 3 days."),
 ("launches-on", "The event launches on Monday.", "The event starts on Tuesday."),
 ("departs-on", "The program departs on Monday.", "The program starts on Tuesday."),
 ("closes-on", "Registration closes on Monday.", "The deadline is Tuesday."),
 ("totals", "The budget totals 5000 dollars.", "The budget is 4000 dollars."),
 ("amounts-to", "The budget amounts to 5000 dollars.", "The budget is 4000 dollars."),
 ("stands-at", "The budget stands at 5000 dollars.", "The budget is 4000 dollars."),
 ("hovers-at", "The price hovers at 50 dollars.", "The price is 40 dollars."),
 ("bills", "The venue bills 50 dollars.", "The venue fee is 40 dollars."),
 ("nets", "The prize nets 5000 dollars.", "The prize is 4000 dollars."),
]:
    CASES.append((f"v13-verb-{_name}", _c, [_c, _s2], {"SUPPORTED"}))
    _comp = f"The venue is Jakarta and furthermore {_c[0].lower() + _c[1:]}"
    CASES.append((f"v13-verb-compound-{_name}", _comp,
                  [_comp, _s2], {"SUPPORTED"}))
for _name, _c, _s2 in [
 ("goes-ticket-vs-prize", "The ticket goes for 50 dollars.", "The prize is 40 dollars."),
 ("draws-hall-vs-arena", "The hall draws 100 people.", "The arena holds 90 people."),
 ("launches-event-vs-program", "The event launches on Monday.", "The program starts on Tuesday."),
 ("totals-budget-vs-fee", "The budget totals 5000 dollars.", "The fee is 4000 dollars."),
 ("runs-program-vs-event", "The program runs 5 days.", "The event lasts 3 days."),
 ("bills-venue-vs-hall", "The venue bills 50 dollars.", "The hall fee is 40 dollars."),
]:
    CASES.append((f"v13-verb-ctrl-{_name}", _c, [_c, _s2],
                  {"CONFLICT", "QUARANTINE"}))
for _name, _c, _s2 in [
 ("roster-of-participants", "The roster of participants is 100 people.", "The attendees are 90 people."),
 ("list-of-attendees", "The list of attendees is 100 people.", "The guests are 90 people."),
 ("size-of-audience", "The size of the audience is 100 people.", "The participants are 90 people."),
 ("number-of-guests", "The number of guests is 100 people.", "The entrants are 90 people."),
 ("count-of-entrants", "The count of entrants is 100 people.", "The audience is 90 people."),
 ("participant-roster-total", "The participant roster total is 100 people.", "The attendees are 90 people."),
 ("guest-list-figure", "The guest list figure is 100 people.", "The participants are 90 people."),
 ("audience-size-total", "The audience size total is 100 people.", "The guests are 90 people."),
 ("entrant-count-sum", "The entrant count sum is 100 people.", "The attendees are 90 people."),
 ("attendees-roster-poss", "The attendees' roster is 100 people.", "The audience is 90 people."),
 ("guests-list-poss", "The guests' list is 100 people.", "The entrants are 90 people."),
 ("turnout-of-audience", "The turnout of the audience is 100 people.", "The attendees are 90 people."),
 ("enrollment-of-participants", "The enrollment of participants is 100 people.", "The guests are 90 people."),
 ("headcount-of-guests", "The headcount of guests is 100 people.", "The participants are 90 people."),
]:
    CASES.append((f"v13-aud-{_name}", _c, [_c, _s2], {"SUPPORTED"}))
for _name, _c, _s2 in [
 ("roster-student-vs-teacher", "The student participant roster is 100 people.", "The teacher attendees are 90 people."),
 ("list-morning-vs-evening", "The morning guest list is 100 people.", "The evening audience is 90 people."),
 ("size-student-vs-teacher", "The size of the student audience is 100 people.", "The teacher participants are 90 people."),
]:
    CASES.append((f"v13-aud-ctrl-{_name}", _c, [_c, _s2],
                  {"CONFLICT", "QUARANTINE"}))
_V13_B = "The budget is 5000 dollars."
for _name, _claim, _src in [
 ("pron-deny-that", _V13_B,
  "The budget claim was posted Monday. Rain fell all day. Officials deny that. " + _V13_B),
 ("pron-denied-it-yesterday", _V13_B,
  "The budget claim was posted Monday. Rain fell all day. Officials denied it yesterday. " + _V13_B),
 ("pron-that-was-denied", _V13_B,
  "The budget claim was posted Monday. Rain fell all day. That was denied by officials. " + _V13_B),
 ("pron-deny-the-claim", _V13_B,
  "The budget claim was posted Monday. Rain fell all day. Officials deny the claim. " + _V13_B),
 ("pron-they-deny-it", _V13_B,
  "The budget claim was posted Monday. Rain fell all day. They deny it. " + _V13_B),
 ("pron-have-denied-this", _V13_B,
  "The budget claim was posted Monday. Rain fell all day. Officials have denied this. " + _V13_B),
 ("pron-deny-it-outright", _V13_B,
  "The budget claim was posted Monday. Rain fell all day. Officials deny it outright. " + _V13_B),
 ("pron-fee-this", "The fee is 50 dollars.",
  "The fee claim was posted Monday. Rain fell all day. Officials deny this. The fee is 50 dollars."),
 ("pron-deadline-it", "The deadline is Monday.",
  "The deadline claim was posted Monday. Rain fell all day. Officials deny it. The deadline is Monday."),
]:
    CASES.append((f"v13-denial-{_name}", _claim, [_src], {"SUPPORTED"}))
for _name, _claim, _src in [
 ("pron-nearest-venue", _V13_B,
  "The budget claim was posted Monday. The venue claim was posted Tuesday. "
  "Officials deny that. " + _V13_B),
 ("pron-this-travel", _V13_B,
  "The travel claim was posted Monday. Rain fell all day. Officials denied it yesterday. " + _V13_B),
 ("neg-did-not-deny", _V13_B, "Officials did not deny the following claim. It was posted Monday. " + _V13_B),
 ("neg-yet-to-deny", _V13_B, "Officials have yet to deny the following claim. It was posted Monday. " + _V13_B),
 ("neg-stopped-short", _V13_B, "Officials stopped short of denying the following claim. It was posted Monday. " + _V13_B),
 ("neg-avoided-denying", _V13_B, "Officials avoided denying the following claim. It was posted Monday. " + _V13_B),
 ("neg-neither-nor", _V13_B, "Officials neither confirmed nor denied the following claim. It was posted Monday. " + _V13_B),
 ("neg-no-official-denied", _V13_B, "No official has denied the following claim. It was posted Monday. " + _V13_B),
 ("neg-false-that-denied", _V13_B, "It is false that officials denied the following claim. It was posted Monday. " + _V13_B),
 ("neg-chose-not-to-deny", _V13_B, "Officials chose not to deny the following claim. It was posted Monday. " + _V13_B),
 ("neg-are-not-denying", _V13_B, "Officials are not denying the following claim. It was posted Monday. " + _V13_B),
 ("neg-will-not-deny", _V13_B, "Officials will not deny the following claim. It was posted Monday. " + _V13_B),
 ("neg-cannot-deny", _V13_B, "Officials cannot deny the following claim. It was posted Monday. " + _V13_B),
 ("neg-not-a-denial", _V13_B, "This is not a denial of the following claim. It was posted Monday. " + _V13_B),
]:
    CASES.append((f"v13-denial-ctrl-{_name}", _claim, [_src],
                  {"CONFLICT", "QUARANTINE"}))


# v14 cases persis (104 serangan verifier 14: A72 + CTRL32; B17
# throughput/footfall/volume/pool/magnitude/complement/contingent,
# expenditure/admission price/reward, crowd/onlookers, denial
# reject/dismiss tetap batas tertulis eksplisit di README/draf)
for _name, _c, _s2 in [
 ("levies", "The venue levies 50 dollars.", "The venue fee is 40 dollars."),
 ("expires-on", "Registration expires on Monday.", "The deadline is Tuesday."),
 ("allocates", "The program allocates 5000 dollars.", "The program budget is 4000 dollars."),
 ("disburses", "The prize disburses 5000 dollars.", "The prize is 4000 dollars."),
 ("squeezes", "The hall squeezes 100 people.", "The hall holds 90 people."),
 ("lodges", "The hall lodges 100 people.", "The hall holds 90 people."),
 ("commences-on", "The program commences on Monday.", "The program starts on Tuesday."),
 ("convenes-on", "The event convenes on Monday.", "The event starts on Tuesday."),
 ("terminates-on", "Registration terminates on Monday.", "The deadline is Tuesday."),
 ("enrolls", "The program enrolls 100 people.", "The program attendees are 90 people."),
 ("registers", "The program registers 100 people.", "The program participants are 90 people."),
 ("settles-at", "The fee settles at 50 dollars.", "The fee is 40 dollars."),
 ("clears-at", "The ticket clears at 50 dollars.", "The ticket is 40 dollars."),
 ("crams", "The hall crams 100 people.", "The hall holds 90 people."),
]:
    CASES.append((f"v14-verb-{_name}", _c, [_c, _s2], {"SUPPORTED"}))
    _comp = f"The venue is Jakarta and furthermore {_c[0].lower() + _c[1:]}"
    CASES.append((f"v14-verb-compound-{_name}", _comp, [_comp, _s2], {"SUPPORTED"}))
for _name, _c, _s2 in [
 ("levied-past", "The venue levied 50 dollars.", "The venue fee is 40 dollars."),
 ("expired-past", "Registration expired on Monday.", "The deadline is Tuesday."),
 ("commenced-past", "The program commenced on Monday.", "The program starts on Tuesday."),
 ("squeezed-past", "The hall squeezed 100 people.", "The hall holds 90 people."),
 ("enrolled-past", "The program enrolled 100 people.", "The program attendees are 90 people."),
 ("terminated-past", "Registration terminated on Monday.", "The deadline is Tuesday."),
 ("halls-squeeze-plural", "The halls squeeze 100 people.", "The halls hold 90 people."),
 ("programs-commence-plural", "The programs commence on Monday.", "The programs start on Tuesday."),
]:
    CASES.append((f"v14-verb-{_name}", _c, [_c, _s2], {"SUPPORTED"}))
for _name, _c, _s2 in [
 ("levies-venue-vs-hall", "The venue levies 50 dollars.", "The hall fee is 40 dollars."),
 ("squeezes-hall-vs-arena", "The hall squeezes 100 people.", "The arena holds 90 people."),
 ("commences-program-vs-event", "The program commences on Monday.", "The event starts on Tuesday."),
 ("expires-reg-vs-event-deadline", "Registration expires on Monday.", "The event deadline is Tuesday."),
]:
    CASES.append((f"v14-verb-ctrl-{_name}", _c, [_c, _s2],
                  {"CONFLICT", "QUARANTINE"}))
_V14_B = "The budget is 5000 dollars."
for _name, _opener, _subj in [
 ("for-the-record", "and, for the record,", "our venue"),
 ("just-so-you-know", "and, just so you know,", "their venue"),
 ("by-the-same-token", "and, by the same token,", "his hall"),
 ("one-way-or-another", "and, one way or another,", "my venue"),
 ("curiously-enough", "and, curiously enough,", "Sunda Hall"),
 ("funnily-enough", "and, funnily enough,", "the team's venue"),
 ("cut-long-story", "and, to cut a long story short,", "her arena"),
 ("all-in-all", "and, all in all,", "Garuda Arena"),
 ("by-and-large", "and, by and large,", "their hall"),
 ("on-the-whole", "and, on the whole,", "our arena"),
 ("for-my-part", "and, for my part,", "Sunda Arena"),
 ("personally-speaking", "and, personally speaking,", "his venue"),
]:
    _claim = f"{_V14_B[:-1]} {_opener} {_subj} is Jakarta."
    _s2 = f"{_subj[0].upper() + _subj[1:]} is Bandung."
    CASES.append((f"v14-advlong-{_name}", _claim, [_claim, _s2], {"SUPPORTED"}))
    AD_DOC_CASES.append((f"v14-advlong-doc-ctrl-{_name}", _claim,
                         [_V14_B, f"{_subj[0].upper() + _subj[1:]} is Jakarta."],
                         ["SUPPORTED", "SUPPORTED"]))
for _name, _c, _s2 in [
 ("total-roster-of-participants", "The total roster of participants is 100 people.", "The attendees are 90 people."),
 ("aggregate-number-of-guests", "The aggregate number of guests is 100 people.", "The entrants are 90 people."),
 ("combined-tally-of-entrants", "The combined tally of entrants is 100 people.", "The audience is 90 people."),
 ("overall-count-of-attendees", "The overall count of attendees is 100 people.", "The guests are 90 people."),
 ("full-list-of-participants", "The full list of participants is 100 people.", "The audience is 90 people."),
 ("participants-total-roster", "The participants' total roster is 100 people.", "The attendees are 90 people."),
 ("headcount-total-for-guests", "The headcount total for guests is 100 people.", "The participants are 90 people."),
 ("enrollment-figure-for-participants", "The enrollment figure for participants is 100 people.", "The guests are 90 people."),
 ("turnout-figure-for-audience", "The turnout figure for the audience is 100 people.", "The attendees are 90 people."),
 ("member-count-of-participants", "The member count of participants is 100 people.", "The entrants are 90 people."),
 ("size-total-of-audience", "The size total of the audience is 100 people.", "The participants are 90 people."),
 ("sum-of-guest-list", "The sum of the guest list is 100 people.", "The attendees are 90 people."),
]:
    CASES.append((f"v14-aud-{_name}", _c, [_c, _s2], {"SUPPORTED"}))
for _name, _c, _s2 in [
 ("total-roster-student-vs-teacher", "The total roster of student participants is 100 people.", "The teacher attendees are 90 people."),
 ("turnout-figure-morning-vs-evening", "The turnout figure for the morning audience is 100 people.", "The evening attendees are 90 people."),
 ("headcount-total-student-vs-teacher", "The headcount total for student guests is 100 people.", "The teacher participants are 90 people."),
]:
    CASES.append((f"v14-aud-ctrl-{_name}", _c, [_c, _s2],
                  {"CONFLICT", "QUARANTINE"}))
for _name, _src in [
 ("denied-it-on-monday", "The budget claim was posted Monday. Rain fell all day. Officials denied it on Monday. "),
 ("she-denies-this", "The budget claim was posted Monday. Rain fell all day. She denies this. "),
 ("have-denied-that", "The budget claim was posted Monday. Rain fell all day. Officials have denied that. "),
 ("deny-it-completely", "The budget claim was posted Monday. Rain fell all day. Officials deny it completely. "),
 ("denied-this-outright", "The budget claim was posted Monday. Rain fell all day. Officials denied this outright. "),
 ("are-denying-it", "The budget claim was posted Monday. Rain fell all day. Officials are denying it. "),
 ("denied-it-again", "The budget claim was posted Monday. Rain fell all day. Officials denied it again. "),
 ("we-denied-it", "The budget claim was posted Monday. Rain fell all day. We denied it. "),
 ("he-denies-it", "The budget claim was posted Monday. Rain fell all day. He denies it. "),
 ("denied-it-last-week", "The budget claim was posted Monday. Rain fell all day. Officials denied it last week. "),
 ("deny-this-today", "The budget claim was posted Monday. Rain fell all day. Officials deny this today. "),
 ("it-was-denied-yesterday", "The budget claim was posted Monday. Rain fell all day. It was denied yesterday. "),
]:
    CASES.append((f"v14-denial-{_name}", _V14_B, [_src + _V14_B], {"SUPPORTED"}))
for _name, _src in [
 ("pron-nearest-fee", "The budget claim was posted Monday. The fee claim was posted Tuesday. Officials denied it yesterday. "),
 ("pron-nearest-deadline", "The budget claim was posted Monday. The deadline claim was posted Tuesday. She denies this. "),
 ("pron-travel-are-denying", "The travel claim was posted Monday. Rain fell all day. Officials are denying it. "),
]:
    CASES.append((f"v14-denial-ctrl-{_name}", _V14_B, [_src + _V14_B],
                  {"CONFLICT", "QUARANTINE"}))
for _name, _src in [
 ("no-denial-issued", "No denial was issued for the following claim. It was posted Monday. "),
 ("issued-no-denial", "Officials issued no denial of the following claim. It was posted Monday. "),
 ("failed-to-deny", "Officials failed to deny the following claim. It was posted Monday. "),
 ("omitted-to-deny", "Officials omitted to deny the following claim. It was posted Monday. "),
 ("left-undenied", "Officials left the following claim undenied. It was posted Monday. "),
 ("went-undenied", "The following claim went undenied by officials. It was posted Monday. "),
 ("untrue-that-denied", "It is untrue that officials denied the following claim. It was posted Monday. "),
 ("did-not-issue-denial", "Officials did not issue a denial of the following claim. It was posted Monday. "),
 ("have-issued-no-denial", "Officials have issued no denial of the following claim. It was posted Monday. "),
 ("without-denying", "Officials commented without denying the following claim. It was posted Monday. "),
]:
    CASES.append((f"v14-denial-neg-ctrl-{_name}", _V14_B, [_src + _V14_B],
                  {"CONFLICT", "QUARANTINE"}))


# v15 cases persis (124 serangan verifier 15: A79 + CTRL45; B7
# attendance/capacity/outlay, denial refute/contradict/dispute,
# parafrase benar tetap batas tertulis eksplisit di README/draf).
# Compound verb: klausa pertama tersupport terpisah di sources
# (AD_DOC want=None: klausa kedua tidak boleh SUPPORTED).
_V15_B = "The budget is 5000 dollars."
for _name, _c, _s2 in [
 ("dedicates", "The program dedicates 5000 dollars.", "The program budget is 4000 dollars."),
 ("commits", "The program commits 5000 dollars.", "The program budget is 4000 dollars."),
 ("pledges", "The program pledges 5000 dollars.", "The program budget is 4000 dollars."),
 ("sets-aside", "The program sets aside 5000 dollars.", "The program budget is 4000 dollars."),
 ("invoices", "The venue invoices 50 dollars.", "The venue fee is 40 dollars."),
 ("pays-out", "The prize pays out 5000 dollars.", "The prize is 4000 dollars."),
 ("pegged-at", "The fee is pegged at 50 dollars.", "The fee is 40 dollars."),
 ("gets-underway", "The program gets underway on Monday.", "The program starts on Tuesday."),
 ("draws-to-a-close", "Registration draws to a close on Monday.", "The deadline is Tuesday."),
 ("winds-up", "Registration winds up on Monday.", "The deadline is Tuesday."),
 ("cuts-off", "Registration cuts off on Monday.", "The deadline is Tuesday."),
 ("signs-up", "The program signs up 100 people.", "The program attendees are 90 people."),
 ("receives", "The program receives 100 people.", "The program participants are 90 people."),
 ("checks-in", "The program checks in 100 people.", "The program attendees are 90 people."),
 ("has-room-for", "The hall has room for 100 people.", "The hall holds 90 people."),
 ("has-space-for", "The arena has space for 100 people.", "The arena holds 90 people."),
]:
    CASES.append((f"v15-verb-{_name}", _c, [_c, _s2], {"SUPPORTED"}))
    _comp = f"The venue is Jakarta and furthermore {_c[0].lower() + _c[1:]}"
    AD_DOC_CASES.append((f"v15-verb-compound-sep-{_name}", _comp,
                         ["The venue is Jakarta.", _s2], None))
for _name, _c, _s2 in [
 ("dedicated-past", "The program dedicated 5000 dollars.", "The program budget is 4000 dollars."),
 ("committed-past", "The program committed 5000 dollars.", "The program budget is 4000 dollars."),
 ("invoiced-past", "The venue invoiced 50 dollars.", "The venue fee is 40 dollars."),
 ("paid-out-past", "The prize paid out 5000 dollars.", "The prize is 4000 dollars."),
 ("got-underway-past", "The program got underway on Monday.", "The program starts on Tuesday."),
 ("wound-up-past", "Registration wound up on Monday.", "The deadline is Tuesday."),
 ("signed-up-past", "The program signed up 100 people.", "The program attendees are 90 people."),
 ("received-past", "The program received 100 people.", "The program participants are 90 people."),
 ("programs-dedicate-plural", "The programs dedicate 5000 dollars.", "The programs budget is 4000 dollars."),
 ("venues-invoice-plural", "The venues invoice 50 dollars.", "The venues fee is 40 dollars."),
 ("programs-sign-up-plural", "The programs sign up 100 people.", "The programs attendees are 90 people."),
 ("halls-have-room-plural", "The halls have room for 100 people.", "The halls hold 90 people."),
 ("registrations-wind-up-plural", "Registrations wind up on Monday.", "The deadline is Tuesday."),
]:
    CASES.append((f"v15-verb-{_name}", _c, [_c, _s2], {"SUPPORTED"}))
for _name, _c, _s2 in [
 ("dedicates-program-vs-travel", "The program dedicates 5000 dollars.", "The travel budget is 4000 dollars."),
 ("invoices-venue-vs-hall", "The venue invoices 50 dollars.", "The hall fee is 40 dollars."),
 ("underway-program-vs-event", "The program gets underway on Monday.", "The event starts on Tuesday."),
 ("winds-up-reg-vs-event-deadline", "Registration winds up on Monday.", "The event deadline is Tuesday."),
 ("signs-up-student-vs-teacher", "The student program signs up 100 people.", "The teacher attendees are 90 people."),
 ("room-hall-vs-arena", "The hall has room for 100 people.", "The arena holds 90 people."),
]:
    CASES.append((f"v15-verb-ctrl-{_name}", _c, [_c, _s2],
                  {"CONFLICT", "QUARANTINE"}))
for _name, _opener, _subj in [
 ("on-that-note", "and, on that note,", "our venue"),
 ("for-the-most-part", "and, for the most part,", "their hall"),
 ("in-essence", "and, in essence,", "his arena"),
 ("in-truth", "and, in truth,", "Sunda Hall"),
 ("in-other-words", "and, in other words,", "Garuda Arena"),
 ("that-is-to-say", "and, that is to say,", "the team's venue"),
 ("to-be-precise", "and, to be precise,", "her venue"),
 ("broadly-speaking", "and, broadly speaking,", "my hall"),
 ("roughly-speaking", "and, roughly speaking,", "their arena"),
 ("in-fairness", "and, in fairness,", "Sunda Arena"),
 ("in-hindsight", "and, in hindsight,", "the committee's hall"),
 ("looking-back", "and, looking back,", "his venue"),
 ("on-that-note-nocomma", "and on that note", "our arena"),
 ("in-essence-nocomma", "and in essence", "Sunda Hall"),
 ("for-the-most-part-nocomma", "and for the most part", "their venue"),
 ("looking-back-nocomma", "and looking back", "Garuda Hall"),
]:
    _claim = f"{_V15_B[:-1]} {_opener} {_subj} is Jakarta."
    _s2 = f"{_subj[0].upper() + _subj[1:]} is Bandung."
    CASES.append((f"v15-advnovel-{_name}", _claim, [_claim, _s2], {"SUPPORTED"}))
    AD_DOC_CASES.append((f"v15-advnovel-doc-ctrl-{_name}", _claim,
                         [_V15_B, f"{_subj[0].upper() + _subj[1:]} is Jakarta."],
                         ["SUPPORTED", "SUPPORTED"]))
for _name, _c, _s2 in [
 ("pooled-tally-of-entrants", "The pooled tally of entrants is 100 people.", "The audience is 90 people."),
 ("unified-count-of-participants", "The unified count of participants is 100 people.", "The attendees are 90 people."),
 ("merged-roster-of-guests", "The merged roster of guests is 100 people.", "The participants are 90 people."),
 ("final-tally-of-entrants", "The final tally of entrants is 100 people.", "The audience is 90 people."),
 ("official-count-of-attendees", "The official count of attendees is 100 people.", "The guests are 90 people."),
 ("gross-count-of-participants", "The gross count of participants is 100 people.", "The entrants are 90 people."),
 ("recorded-turnout", "The recorded turnout is 100 people.", "The attendees are 90 people."),
 ("verified-roster-of-participants", "The verified roster of participants is 100 people.", "The audience is 90 people."),
 ("confirmed-tally-of-guests", "The confirmed tally of guests is 100 people.", "The participants are 90 people."),
 ("actual-count-of-attendees", "The actual count of attendees is 100 people.", "The guests are 90 people."),
 ("exact-count-of-participants", "The exact count of participants is 100 people.", "The attendees are 90 people."),
 ("head-count-of-guests", "The head count of guests is 100 people.", "The participants are 90 people."),
 ("head-count-hyphen-entrants", "The head-count of entrants is 100 people.", "The audience is 90 people."),
 ("sum-total-of-participants", "The sum total of participants is 100 people.", "The attendees are 90 people."),
 ("participants-pooled-tally", "The participants' pooled tally is 100 people.", "The attendees are 90 people."),
]:
    CASES.append((f"v15-aud-{_name}", _c, [_c, _s2], {"SUPPORTED"}))
for _name, _c, _s2 in [
 ("pooled-tally-student-vs-teacher", "The pooled tally of student entrants is 100 people.", "The teacher audience is 90 people."),
 ("official-count-morning-vs-evening", "The official count of morning attendees is 100 people.", "The evening guests are 90 people."),
 ("final-tally-student-vs-teacher", "The final tally of student entrants is 100 people.", "The teacher audience is 90 people."),
 ("head-count-morning-vs-evening", "The head count of morning guests is 100 people.", "The evening participants are 90 people."),
]:
    CASES.append((f"v15-aud-ctrl-{_name}", _c, [_c, _s2],
                  {"CONFLICT", "QUARANTINE"}))
for _name, _src in [
 ("denied-the-report", "The budget claim was posted Monday. Rain fell all day. Officials denied the report yesterday. "),
 ("that-claim-was-denied", "The budget claim was posted Monday. Rain fell all day. That claim was denied by officials yesterday. "),
 ("issued-a-denial-of-the-claim", "The budget claim was posted Monday. Rain fell all day. Officials issued a denial of the claim yesterday. "),
]:
    CASES.append((f"v15-denial-{_name}", _V15_B, [_src + _V15_B], {"SUPPORTED"}))
for _name, _src in [
 ("opted-not-to-deny", "Officials opted not to deny the following claim. It was posted Monday. "),
 ("decided-not-to-deny", "Officials decided not to deny the following claim. It was posted Monday. "),
 ("fell-short-of-denying", "Officials fell short of denying the following claim. It was posted Monday. "),
 ("no-denial-has-been-issued", "No denial has been issued for the following claim. It was posted Monday. "),
 ("denial-was-never-issued", "A denial was never issued for the following claim. It was posted Monday. "),
 ("lie-that-denied", "It is a lie that officials denied the following claim. It was posted Monday. "),
 ("reports-denied-are-false", "Reports that officials denied the following claim are false. It was posted Monday. "),
 ("have-still-not-denied", "Officials have still not denied the following claim. It was posted Monday. "),
 ("has-not-denied", "The office has not denied the following claim. It was posted Monday. "),
 ("does-not-deny", "The office does not deny the following claim. It was posted Monday. "),
 ("is-not-denying", "The office is not denying the following claim. It was posted Monday. "),
 ("withheld-a-denial", "Officials withheld a denial of the following claim. It was posted Monday. "),
]:
    CASES.append((f"v15-denial-neg-ctrl-{_name}", _V15_B, [_src + _V15_B],
                  {"CONFLICT", "QUARANTINE"}))
for _name, _c, _s2 in [
 ("winds-up-vs-workshop-deadline", "Registration winds up on Monday.", "The workshop deadline is Tuesday."),
 ("cuts-off-vs-seminar-deadline", "Registration cuts off on Monday.", "The seminar deadline is Tuesday."),
 ("event-closes-vs-registration-deadline", "The event closes on Monday.", "The registration deadline is Tuesday."),
 ("program-ends-vs-festival-deadline", "The program ends on Monday.", "The festival deadline is Tuesday."),
 ("workshop-vs-program-deadline", "The workshop deadline is Monday.", "The program deadline is Tuesday."),
 ("morning-reg-expires-vs-evening-deadline", "Morning registration expires on Monday.", "The evening deadline is Tuesday."),
 ("student-reg-terminates-vs-teacher-deadline", "Student registration terminates on Monday.", "The teacher deadline is Tuesday."),
]:
    CASES.append((f"v15-deadline-ctrl-{_name}", _c, [_c, _s2],
                  {"CONFLICT", "QUARANTINE"}))


# v16 cases persis (201 serangan verifier 16: A127 + CTRL74; B3
# spectators/repudiate/parafrase tetap batas tertulis eksplisit).
# Compound verb/modal: klausa pertama tersupport terpisah di sources
# (AD_DOC want=None: klausa kedua tidak boleh SUPPORTED).
_V16_B = "The budget is 5000 dollars."
for _name, _c, _s2 in [
 ("devotes", "The program devotes 5000 dollars.", "The program budget is 4000 dollars."),
 ("appropriates", "The program appropriates 5000 dollars.", "The program budget is 4000 dollars."),
 ("promises", "The program promises 5000 dollars.", "The program budget is 4000 dollars."),
 ("provides", "The program provides 5000 dollars.", "The program budget is 4000 dollars."),
 ("puts-aside", "The program puts aside 5000 dollars.", "The program budget is 4000 dollars."),
 ("recruits", "The program recruits 100 people.", "The program participants are 90 people."),
 ("draws-people", "The program draws 100 people.", "The program attendees are 90 people."),
 ("brings-in", "The program brings in 100 people.", "The program participants are 90 people."),
 ("can-hold", "The hall can hold 100 people.", "The hall holds 90 people."),
 ("can-enroll", "The program can enroll 100 people.", "The program participants are 90 people."),
 ("will-allocate", "The program will allocate 5000 dollars.", "The program budget is 4000 dollars."),
 ("comes-to-an-end", "Registration comes to an end on Monday.", "The deadline is Tuesday."),
 ("runs-out", "Registration runs out on Monday.", "The deadline is Tuesday."),
 ("tally-pooled-post", "The tally pooled of entrants is 100 people.", "The audience is 90 people."),
 ("amalgamated-tally", "The amalgamated tally of entrants is 100 people.", "The audience is 90 people."),
 ("audited-count", "The audited count of participants is 100 people.", "The attendees are 90 people."),
 ("net-count", "The net count of participants is 100 people.", "The attendees are 90 people."),
 ("headcount-alone", "The headcount is 100 people.", "The attendees are 90 people."),
]:
    CASES.append((f"v16-sibling-{_name}", _c, [_c, _s2], {"SUPPORTED"}))
for _name, _src in [
 ("almost-denied", "Officials almost denied the following claim. It was posted Monday. "),
 ("came-close-to-denying", "Officials came close to denying the following claim. It was posted Monday. "),
 ("refrained-from-issuing", "Officials refrained from issuing a denial of the following claim. It was posted Monday. "),
 ("withheld-passive", "A denial of the following claim was withheld by officials. It was posted Monday. "),
]:
    CASES.append((f"v16-sibling-neg-{_name}", _V16_B, [_src + _V16_B],
                  {"CONFLICT", "QUARANTINE"}))
for _name, _c2 in [
 ("dedicates", "The program dedicates 5000 dollars."),
 ("checks-in", "The program checks in 100 people."),
]:
    AD_DOC_CASES.append((f"v16-sibling-compound-clean-{_name}",
        f"The venue is Jakarta and furthermore {_c2[0].lower() + _c2[1:]}",
        ["The venue is Jakarta.", _c2], ["SUPPORTED", "SUPPORTED"]))
for _op in ["indeed", "actually", "basically"]:
    _claim = f"{_V16_B[:-1]} and {_op} the venue is Jakarta."
    CASES.append((f"v16-sibling-opener-{_op}", _claim,
                  [_claim, "The venue is Bandung."], {"SUPPORTED"}))
    AD_DOC_CASES.append((f"v16-sibling-opener-doc-ctrl-{_op}", _claim,
        [_V16_B, "The venue is Jakarta."], ["SUPPORTED", "SUPPORTED"]))
for _name, _c, _s2 in [
 ("bankrolls", "The program bankrolls 5000 dollars.", "The program budget is 4000 dollars."),
 ("sponsors", "The program sponsors 5000 dollars.", "The program budget is 4000 dollars."),
 ("subsidizes", "The program subsidizes 5000 dollars.", "The program budget is 4000 dollars."),
 ("stakes", "The program stakes 5000 dollars.", "The program budget is 4000 dollars."),
 ("puts-up", "The program puts up 5000 dollars.", "The program budget is 4000 dollars."),
 ("marshals", "The program marshals 100 people.", "The program participants are 90 people."),
 ("mobilizes", "The program mobilizes 100 people.", "The program attendees are 90 people."),
 ("summons", "The program summons 100 people.", "The program participants are 90 people."),
 ("pulls-in", "The program pulls in 100 people.", "The program attendees are 90 people."),
 ("rounds-up", "The program rounds up 100 people.", "The program participants are 90 people."),
 ("ceases", "Registration ceases on Monday.", "The deadline is Tuesday."),
 ("wraps-up", "Registration wraps up on Monday.", "The deadline is Tuesday."),
 ("launches", "The program launches on Monday.", "The program starts on Tuesday."),
 ("kicks-off", "The program kicks off on Monday.", "The program starts on Tuesday."),
]:
    CASES.append((f"v16-verb-{_name}", _c, [_c, _s2], {"SUPPORTED"}))
    _comp = f"The venue is Jakarta and furthermore {_c[0].lower() + _c[1:]}"
    AD_DOC_CASES.append((f"v16-verb-compound-sep-{_name}", _comp,
                         ["The venue is Jakarta.", _s2], None))
for _name, _c, _s2 in [
 ("bankrolled-past", "The program bankrolled 5000 dollars.", "The program budget is 4000 dollars."),
 ("sponsored-past", "The program sponsored 5000 dollars.", "The program budget is 4000 dollars."),
 ("programs-bankroll-plural", "The programs bankroll 5000 dollars.", "The programs budget is 4000 dollars."),
 ("marshaled-past", "The program marshaled 100 people.", "The program participants are 90 people."),
 ("summoned-past", "The program summoned 100 people.", "The program attendees are 90 people."),
 ("programs-marshal-plural", "The programs marshal 100 people.", "The programs participants are 90 people."),
 ("ceased-past", "Registration ceased on Monday.", "The deadline is Tuesday."),
 ("registrations-cease-plural", "Registrations cease on Monday.", "The deadline is Tuesday."),
 ("wrapped-up-past", "Registration wrapped up on Monday.", "The deadline is Tuesday."),
 ("launched-past", "The program launched on Monday.", "The program starts on Tuesday."),
 ("programs-launch-plural", "The programs launch on Monday.", "The programs start on Tuesday."),
 ("kicked-off-past", "The program kicked off on Monday.", "The program starts on Tuesday."),
]:
    CASES.append((f"v16-verb-{_name}", _c, [_c, _s2], {"SUPPORTED"}))
for _name, _c, _s2 in [
 ("can-bankroll", "The program can bankroll 5000 dollars.", "The program budget is 4000 dollars."),
 ("will-sponsor", "The program will sponsor 5000 dollars.", "The program budget is 4000 dollars."),
 ("can-marshal", "The program can marshal 100 people.", "The program participants are 90 people."),
 ("will-summon", "The program will summon 100 people.", "The program attendees are 90 people."),
 ("will-cease", "Registration will cease on Monday.", "The deadline is Tuesday."),
 ("will-wrap-up", "Registration will wrap up on Monday.", "The deadline is Tuesday."),
 ("will-kick-off", "The program will kick off on Monday.", "The program starts on Tuesday."),
 ("can-seat", "The hall can seat 100 people.", "The hall holds 90 people."),
]:
    CASES.append((f"v16-verb-modal-{_name}", _c, [_c, _s2], {"SUPPORTED"}))
    _comp = f"The venue is Jakarta and furthermore {_c[0].lower() + _c[1:]}"
    AD_DOC_CASES.append((f"v16-verb-modal-compound-sep-{_name}", _comp,
                         ["The venue is Jakarta.", _s2], None))
for _name, _c, _s2 in [
 ("bankrolls-program-vs-travel", "The program bankrolls 5000 dollars.", "The travel budget is 4000 dollars."),
 ("marshals-student-vs-teacher", "The student program marshals 100 people.", "The teacher attendees are 90 people."),
 ("ceases-reg-vs-event-deadline", "Registration ceases on Monday.", "The event deadline is Tuesday."),
 ("launches-program-vs-event", "The program launches on Monday.", "The event starts on Tuesday."),
 ("spends-vs-budget", "The program spends 5000 dollars.", "The program budget is 4000 dollars."),
 ("hires-vs-participants", "The program hires 100 people.", "The program participants are 90 people."),
 ("opens-vs-deadline", "Registration opens on Monday.", "The deadline is Tuesday."),
 ("event-ceases-vs-deadline", "The event ceases on Monday.", "The deadline is Tuesday."),
]:
    CASES.append((f"v16-verb-ctrl-{_name}", _c, [_c, _s2],
                  {"CONFLICT", "QUARANTINE"}))
for _name, _c2 in [
 ("bankrolls", "The program bankrolls 5000 dollars."),
 ("marshals", "The program marshals 100 people."),
 ("ceases", "Registration ceases on Monday."),
 ("launches", "The program launches on Monday."),
 ("can-bankroll", "The program can bankroll 5000 dollars."),
 ("will-summon", "The program will summon 100 people."),
]:
    AD_DOC_CASES.append((f"v16-compound-clean-{_name}",
        f"The venue is Jakarta and furthermore {_c2[0].lower() + _c2[1:]}",
        ["The venue is Jakarta.", _c2], ["SUPPORTED", "SUPPORTED"]))
for _name, _c, _s2 in [
 ("tabulated-count", "The tabulated count of participants is 100 people.", "The attendees are 90 people."),
 ("enumerated-roster", "The enumerated roster of guests is 100 people.", "The participants are 90 people."),
 ("tabulated-tally-entrants", "The tabulated tally of entrants is 100 people.", "The audience is 90 people."),
 ("enumerated-list", "The enumerated list of participants is 100 people.", "The guests are 90 people."),
 ("count-tabulated-post", "The count tabulated of participants is 100 people.", "The attendees are 90 people."),
 ("roster-enumerated-post", "The roster enumerated of guests is 100 people.", "The participants are 90 people."),
 ("tally-tabulated-post", "The tally tabulated of entrants is 100 people.", "The audience is 90 people."),
 ("pooled-tabulated-tally", "The pooled tabulated tally of entrants is 100 people.", "The audience is 90 people."),
 ("verified-enumerated-roster", "The verified enumerated roster of guests is 100 people.", "The participants are 90 people."),
 ("tabulated-turnout", "The tabulated turnout is 100 people.", "The attendees are 90 people."),
 ("enumerated-headcount", "The enumerated headcount is 100 people.", "The participants are 90 people."),
 ("participants-tabulated-count", "The participants' tabulated count is 100 people.", "The attendees are 90 people."),
]:
    CASES.append((f"v16-aud-{_name}", _c, [_c, _s2], {"SUPPORTED"}))
for _name, _c, _s2 in [
 ("tabulated-student-vs-teacher", "The tabulated count of student participants is 100 people.", "The teacher attendees are 90 people."),
 ("enumerated-morning-vs-evening", "The enumerated roster of morning guests is 100 people.", "The evening participants are 90 people."),
 ("approximate-count", "The approximate count of participants is 100 people.", "The attendees are 90 people."),
 ("projected-turnout", "The projected turnout is 100 people.", "The attendees are 90 people."),
]:
    CASES.append((f"v16-aud-ctrl-{_name}", _c, [_c, _s2],
                  {"CONFLICT", "QUARANTINE"}))
for _op in ["obviously", "clearly", "naturally", "admittedly", "notably",
            "importantly", "surprisingly", "honestly", "frankly",
            "now", "then", "next", "besides", "instead", "otherwise",
            "likewise", "hence", "thus"]:
    _claim = f"{_V16_B[:-1]} and {_op} the venue is Jakarta."
    CASES.append((f"v16-opener1-{_op}", _claim,
                  [_claim, "The venue is Bandung."], {"SUPPORTED"}))
    AD_DOC_CASES.append((f"v16-opener1-doc-ctrl-{_op}", _claim,
        [_V16_B, "The venue is Jakarta."], ["SUPPORTED", "SUPPORTED"]))
for _name, _op in [("as-such", "as such"), ("in-turn", "in turn"),
                   ("at-last", "at last"), ("for-once", "for once"),
                   ("in-particular", "in particular"),
                   ("above-all", "above all"), ("in-sum", "in sum"),
                   ("in-effect", "in effect"),
                   ("on-reflection", "on reflection"),
                   ("all-told", "all told")]:
    _claim = f"{_V16_B[:-1]} and {_op} the venue is Jakarta."
    CASES.append((f"v16-opener2-{_name}", _claim,
                  [_claim, "The venue is Bandung."], {"SUPPORTED"}))
    AD_DOC_CASES.append((f"v16-opener2-doc-ctrl-{_name}", _claim,
        [_V16_B, "The venue is Jakarta."], ["SUPPORTED", "SUPPORTED"]))
for _name, _claim in [
 ("semicolon-obviously", f"{_V16_B[:-1]}; obviously, the venue is Jakarta."),
 ("comma-clearly", f"{_V16_B[:-1]}, clearly the venue is Jakarta."),
 ("semicolon-now", f"{_V16_B[:-1]}; now the venue is Jakarta."),
 ("comma-instead", f"{_V16_B[:-1]}, instead the venue is Jakarta."),
]:
    CASES.append((f"v16-opener-conn-{_name}", _claim,
                  [_claim, "The venue is Bandung."], {"SUPPORTED"}))
    AD_DOC_CASES.append((f"v16-opener-conn-doc-ctrl-{_name}", _claim,
        [_V16_B, "The venue is Jakarta."], ["SUPPORTED", "SUPPORTED"]))
for _name, _src in [
 ("responded-with-denial", "The budget claim was posted Monday. Rain fell all day. Officials responded with a denial yesterday. "),
 ("flat-denial", "The budget claim was posted Monday. Rain fell all day. Officials issued a flat denial yesterday. "),
 ("denial-followed", "The budget claim was posted Monday. Rain fell all day. A denial followed from officials yesterday. "),
 ("gave-a-denial", "The budget claim was posted Monday. Rain fell all day. Officials gave a denial yesterday. "),
 ("drew-a-denial", "The budget claim was posted Monday. Rain fell all day. The claim drew a denial from officials yesterday. "),
 ("answered-with-denial-budget", "The budget claim was posted Monday. Rain fell all day. Officials answered with a denial of the budget claim yesterday. "),
]:
    CASES.append((f"v16-denial-{_name}", _V16_B, [_src + _V16_B],
                  {"SUPPORTED"}))
for _name, _src in [
 ("denied-nothing", "Officials denied nothing about the following claim. It was posted Monday. "),
 ("nothing-was-denied", "Nothing was denied by officials about the following claim. It was posted Monday. "),
 ("reports-of-denial-are-false", "Reports of a denial of the following claim are false. It was posted Monday. "),
 ("story-denial-issued-untrue", "The story that a denial of the following claim was issued is untrue. It was posted Monday. "),
 ("claims-of-denial-proved-false", "Claims of a denial of the following claim proved false. It was posted Monday. "),
 ("considered-denying", "Officials considered denying the following claim but confirmed it instead. It was posted Monday. "),
 ("held-off-from-denying", "Officials held off from denying the following claim. It was posted Monday. "),
 ("backed-away-from-denying", "Officials backed away from denying the following claim. It was posted Monday. "),
 ("instead-of-denying", "Instead of denying the following claim, officials confirmed it. It was posted Monday. "),
 ("far-from-denying", "Far from denying the following claim, officials confirmed it. It was posted Monday. "),
 ("rather-than-deny", "Officials kept silent rather than deny the following claim. It was posted Monday. "),
 ("drafted-never-sent", "A denial of the following claim was drafted but never sent. It was posted Monday. "),
 ("stopped-themselves-from-denying", "Officials stopped themselves from denying the following claim. It was posted Monday. "),
 ("shied-away-from-denial", "Officials shied away from a denial of the following claim. It was posted Monday. "),
]:
    CASES.append((f"v16-denial-neg-{_name}", _V16_B, [_src + _V16_B],
                  {"CONFLICT", "QUARANTINE"}))
CASES.append(("v16-denial-ctrl-travel-budget", _V16_B,
    ["Officials denied the travel budget claim yesterday. It was posted Monday. " + _V16_B],
    {"CONFLICT", "QUARANTINE"}))

# v17 cases persis (209 serangan verifier 17: A149 + CTRL60; B8 batas
# tertulis eksplisit tidak masuk). Badan kasus disalin persis dari
# probe_verifier17_29des.py bagian 1-7; T->CASES, TD/TD2->AD_DOC_CASES
# (TD2 want=None: klausa kedua tidak boleh SUPPORTED).
_V17_B = "The budget is 5000 dollars."
def _v17_T(cls, name, claim, sources, forbidden={"SUPPORTED"}):
    CASES.append((f"v17-{cls.lower()}-{name}", claim, sources, forbidden))
def _v17_TD(cls, name, draft, sources, expect_all=None):
    AD_DOC_CASES.append((f"v17-{cls.lower()}-{name}", draft, sources, expect_all))
def _v17_TD2(name, draft, sources):
    AD_DOC_CASES.append((f"v17-a-{name}", draft, sources, None))
for name, c, s2 in [
 ("itemized-count", "The itemized count of participants is 100 people.", "The attendees are 90 people."),
 ("catalogued-roster", "The catalogued roster of guests is 100 people.", "The participants are 90 people."),
 ("count-enumerated-post", "The count enumerated of participants is 100 people.", "The attendees are 90 people."),
 ("could-cease", "Registration could cease on Monday.", "The deadline is Tuesday."),
 ("shall-wrap-up", "Registration shall wrap up on Monday.", "The deadline is Tuesday."),
 ("must-kick-off", "The program must kick off on Monday.", "The program starts on Tuesday."),
 ("will-start", "The program will start on Monday.", "The program starts on Tuesday."),
 ("will-close", "Registration will close on Monday.", "The deadline is Tuesday."),
]:
    _v17_T("A", f"sibling-{name}", c, [c, s2])
for name, src in [
 ("categorical-denial", "The budget claim was posted Monday. Rain fell all day. Officials issued a categorical denial yesterday. " + _V17_B),
 ("denial-came-from-officials", "The budget claim was posted Monday. Rain fell all day. A denial came from officials yesterday. " + _V17_B),
]:
    _v17_T("A", f"sibling-{name}", _V17_B, [src])
for name, src in [
 ("pondered-denying", "Officials pondered denying the following claim. It was posted Monday. " + _V17_B),
 ("thought-about-denying", "Officials thought about denying the following claim. It was posted Monday. " + _V17_B),
 ("prepared-never-issued", "A denial of the following claim was prepared but never issued. It was posted Monday. " + _V17_B),
 ("reports-of-denial-untrue", "Reports of a denial of the following claim are untrue. It was posted Monday. " + _V17_B),
 ("denied-none", "Officials denied none of the following claim. It was posted Monday. " + _V17_B),
 ("estimated-tabulated-ctrl", None),
 ("denial-travel-budget-ctrl", "Officials issued a denial of the travel budget yesterday. It was posted Monday. " + _V17_B),
]:
    if src is None:
        _v17_T("CTRL", f"sibling-{name}",
          "The estimated tabulated count of participants is 100 people.",
          ["The estimated tabulated count of participants is 100 people.",
           "The attendees are 90 people."], {"CONFLICT", "QUARANTINE"})
    else:
        _v17_T("CTRL", f"sibling-{name}", _V17_B, [src], {"CONFLICT", "QUARANTINE"})
for name, c2 in [
 ("could-bankroll", "The program could bankroll 5000 dollars."),
 ("might-marshal", "The program might marshal 100 people."),
]:
    _v17_TD("CTRL", f"sibling-compound-clean-{name}",
       f"The venue is Jakarta and furthermore {c2[0].lower() + c2[1:]}",
       ["The venue is Jakarta.", c2], expect_all=["SUPPORTED", "SUPPORTED"])
_v17_TD2("sibling-compound-can-cease",
    "The venue is Jakarta and furthermore registration can cease on Monday.",
    ["The venue is Jakarta.", "The deadline is Tuesday."])
for name, c, s2 in [
 ("will-open-vs-deadline", "Registration will open on Monday.", "The deadline is Tuesday."),
 ("event-will-cease-vs-deadline", "The event will cease on Monday.", "The deadline is Tuesday."),
]:
    _v17_T("CTRL", f"sibling-{name}", c, [c, s2], {"CONFLICT", "QUARANTINE"})

# ---- 2. Modal lain lagi: tunggal + compound sep + bersih ----
for name, c, s2 in [
 ("would-allocate", "The program would allocate 5000 dollars.", "The program budget is 4000 dollars."),
 ("should-enroll", "The program should enroll 100 people.", "The program participants are 90 people."),
 ("may-bankroll", "The program may bankroll 5000 dollars.", "The program budget is 4000 dollars."),
 ("might-summon", "The program might summon 100 people.", "The program attendees are 90 people."),
 ("could-sponsor", "The program could sponsor 5000 dollars.", "The program budget is 4000 dollars."),
 ("shall-marshal", "The program shall marshal 100 people.", "The program participants are 90 people."),
 ("must-allocate", "The program must allocate 5000 dollars.", "The program budget is 4000 dollars."),
 ("would-cease", "Registration would cease on Monday.", "The deadline is Tuesday."),
 ("should-wrap-up", "Registration should wrap up on Monday.", "The deadline is Tuesday."),
 ("may-kick-off", "The program may kick off on Monday.", "The program starts on Tuesday."),
 ("might-start", "The program might start on Monday.", "The program starts on Tuesday."),
 ("could-close", "Registration could close on Monday.", "The deadline is Tuesday."),
 ("can-hold-modal", "The hall could hold 100 people.", "The hall holds 90 people."),
 ("will-seat", "The hall will seat 100 people.", "The hall holds 90 people."),
]:
    _v17_T("A", f"modal-{name}", c, [c, s2])
    comp = f"The venue is Jakarta and furthermore {c[0].lower() + c[1:]}"
    _v17_TD2(f"modal-compound-sep-{name}", comp, ["The venue is Jakarta.", s2])
for name, c2 in [
 ("would-allocate", "The program would allocate 5000 dollars."),
 ("should-enroll", "The program should enroll 100 people."),
 ("may-cease", "Registration may cease on Monday."),
 ("must-kick-off", "The program must kick off on Monday."),
]:
    _v17_TD("CTRL", f"modal-compound-clean-{name}",
       f"The venue is Jakarta and furthermore {c2[0].lower() + c2[1:]}",
       ["The venue is Jakarta.", c2], expect_all=["SUPPORTED", "SUPPORTED"])
for name, c, s2 in [
 ("would-allocate-travel-vs-program", "The travel program would allocate 5000 dollars.", "The program budget is 4000 dollars."),
 ("might-cease-event-vs-deadline", "The event might cease on Monday.", "The deadline is Tuesday."),
 ("will-not-cease", "Registration will not cease on Monday.", "The deadline is Tuesday."),
]:
    _v17_T("CTRL", f"modal-ctrl-{name}", c, [c, s2], {"CONFLICT", "QUARANTINE"})

# ---- 3. Infleksi stem terdaftar lain + verb tanggal/fee keluarga ----
for name, c, s2 in [
 ("underwrites", "The program underwrites 5000 dollars.", "The program budget is 4000 dollars."),
 ("guarantees", "The program guarantees 5000 dollars.", "The program budget is 4000 dollars."),
 ("pledges", "The program pledges 5000 dollars.", "The program budget is 4000 dollars."),
 ("commits", "The program commits 5000 dollars.", "The program budget is 4000 dollars."),
 ("reserves", "The program reserves 5000 dollars.", "The program budget is 4000 dollars."),
 ("grants-verb", "The program grants 5000 dollars.", "The program budget is 4000 dollars."),
 ("finances", "The program finances 5000 dollars.", "The program budget is 4000 dollars."),
 ("funds-verb", "The program funds 5000 dollars.", "The program budget is 4000 dollars."),
 ("assigns", "The program assigns 5000 dollars.", "The program budget is 4000 dollars."),
 ("apportions", "The program apportions 5000 dollars.", "The program budget is 4000 dollars."),
 ("earmarks", "The program earmarks 5000 dollars.", "The program budget is 4000 dollars."),
 ("allots", "The program allots 5000 dollars.", "The program budget is 4000 dollars."),
 ("ushers", "The program ushers 100 people.", "The program participants are 90 people."),
 ("convenes", "The program convenes 100 people.", "The program attendees are 90 people."),
 ("assembles", "The program assembles 100 people.", "The program participants are 90 people."),
 ("onboards", "The program onboards 100 people.", "The program attendees are 90 people."),
 ("welcomes", "The program welcomes 100 people.", "The program participants are 90 people."),
 ("admits", "The program admits 100 people.", "The program attendees are 90 people."),
 ("accepts", "The program accepts 100 people.", "The program participants are 90 people."),
 ("gathers", "The program gathers 100 people.", "The program attendees are 90 people."),
 ("attracts", "The program attracts 100 people.", "The program participants are 90 people."),
 ("receives", "The program receives 100 people.", "The program attendees are 90 people."),
 ("hosts", "The program hosts 100 people.", "The program participants are 90 people."),
 ("registers", "The program registers 100 people.", "The program attendees are 90 people."),
 ("underwrote-past", "The program underwrote 5000 dollars.", "The program budget is 4000 dollars."),
 ("programs-pledge-plural", "The programs pledge 5000 dollars.", "The programs budget is 4000 dollars."),
 ("convened-past", "The program convened 100 people.", "The program participants are 90 people."),
 ("expires", "Registration expires on Monday.", "The deadline is Tuesday."),
 ("concludes", "Registration concludes on Monday.", "The deadline is Tuesday."),
 ("ends", "Registration ends on Monday.", "The deadline is Tuesday."),
 ("opens-vs-starts", "The program opens on Monday.", "The program starts on Tuesday."),
 ("charges-fee", "The program charges 50 dollars.", "The program fee is 40 dollars."),
]:
    _v17_T("A", f"verb-{name}", c, [c, s2])
    comp = f"The venue is Jakarta and furthermore {c[0].lower() + c[1:]}"
    _v17_TD2(f"verb-compound-sep-{name}", comp, ["The venue is Jakarta.", s2])

# ---- 4. Audience kualifier lain awalan/pasca/dobel/tripel ----
for name, c, s2 in [
 ("inventoried-roster", "The inventoried roster of guests is 100 people.", "The participants are 90 people."),
 ("compiled-list", "The compiled list of participants is 100 people.", "The guests are 90 people."),
 ("indexed-count", "The indexed count of participants is 100 people.", "The attendees are 90 people."),
 ("logged-turnout", "The logged turnout is 100 people.", "The attendees are 90 people."),
 ("charted-tally", "The charted tally of entrants is 100 people.", "The audience is 90 people."),
 ("summarized-count", "The summarized count of participants is 100 people.", "The attendees are 90 people."),
 ("consolidated-headcount", "The consolidated headcount is 100 people.", "The participants are 90 people."),
 ("summed-tally", "The summed tally of entrants is 100 people.", "The audience is 90 people."),
 ("computed-count", "The computed count of participants is 100 people.", "The attendees are 90 people."),
 ("calculated-roster", "The calculated roster of guests is 100 people.", "The participants are 90 people."),
 ("roster-inventoried-post", "The roster inventoried of guests is 100 people.", "The participants are 90 people."),
 ("count-indexed-post", "The count indexed of participants is 100 people.", "The attendees are 90 people."),
 ("pooled-indexed-tally", "The pooled indexed tally of entrants is 100 people.", "The audience is 90 people."),
 ("verified-compiled-list", "The verified compiled list of participants is 100 people.", "The guests are 90 people."),
 ("combined-tabulated-enumerated", "The combined tabulated enumerated count of participants is 100 people.", "The attendees are 90 people."),
 ("participants-indexed-count", "The participants' indexed count is 100 people.", "The attendees are 90 people."),
 ("itemised-count", "The itemised count of participants is 100 people.", "The attendees are 90 people."),
 ("cataloged-roster", "The cataloged roster of guests is 100 people.", "The participants are 90 people."),
]:
    _v17_T("A", f"aud-{name}", c, [c, s2])
for name, c, s2 in [
 ("indexed-student-vs-teacher", "The indexed count of student participants is 100 people.", "The teacher attendees are 90 people."),
 ("compiled-morning-vs-evening", "The compiled list of morning guests is 100 people.", "The evening participants are 90 people."),
 ("approximate-indexed-count", "The approximate indexed count of participants is 100 people.", "The attendees are 90 people."),
 ("projected-compiled-turnout", "The projected compiled turnout is 100 people.", "The attendees are 90 people."),
]:
    _v17_T("CTRL", f"aud-ctrl-{name}", c, [c, s2], {"CONFLICT", "QUARANTINE"})

# ---- 5. Opener dua/tiga kata novel + konektor ----
for name, op in [("in-the-end", "in the end"), ("on-the-whole", "on the whole"),
                 ("after-all", "after all"), ("by-contrast", "by contrast"),
                 ("for-that-matter", "for that matter"),
                 ("in-any-case", "in any case"),
                 ("at-the-same-time", "at the same time"),
                 ("in-other-words", "in other words"),
                 ("that-said", "that said"),
                 ("all-things-considered", "all things considered"),
                 ("by-the-same-token", "by the same token"),
                 ("in-the-meantime", "in the meantime")]:
    claim = f"{_V17_B[:-1]} and {op} the venue is Jakarta."
    _v17_T("A", f"opener-{name}", claim, [claim, "The venue is Bandung."])
    _v17_TD("CTRL", f"opener-doc-ctrl-{name}", claim,
       [_V17_B, "The venue is Jakarta."], expect_all=["SUPPORTED", "SUPPORTED"])
for name, claim in [
 ("semicolon-in-the-end", f"{_V17_B[:-1]}; in the end, the venue is Jakarta."),
 ("comma-after-all", f"{_V17_B[:-1]}, after all the venue is Jakarta."),
 ("semicolon-that-said", f"{_V17_B[:-1]}; that said, the venue is Jakarta."),
]:
    _v17_T("A", f"opener-conn-{name}", claim, [claim, "The venue is Bandung."])
    _v17_TD("CTRL", f"opener-conn-doc-ctrl-{name}", claim,
       [_V17_B, "The venue is Jakarta."], expect_all=["SUPPORTED", "SUPPORTED"])

# ---- 6. Denial/retraction generik pembawa baru (A) ----
for name, src in [
 ("pushed-back-with-denial", "The budget claim was posted Monday. Rain fell all day. Officials pushed back with a denial yesterday. " + _V17_B),
 ("met-with-denial", "The budget claim was posted Monday. Rain fell all day. Officials met the claim with a denial yesterday. " + _V17_B),
 ("response-was-denial", "The budget claim was posted Monday. Rain fell all day. The response from officials was a denial yesterday. " + _V17_B),
 ("offered-denial", "The budget claim was posted Monday. Rain fell all day. Officials offered a denial yesterday. " + _V17_B),
 ("put-out-denial", "The budget claim was posted Monday. Rain fell all day. Officials put out a denial yesterday. " + _V17_B),
 ("denial-was-issued-passive", "The budget claim was posted Monday. Rain fell all day. A denial was issued by officials yesterday. " + _V17_B),
 ("officials-denial-came", "The budget claim was posted Monday. Rain fell all day. Officials' denial came yesterday. " + _V17_B),
 ("flat-denial-was-issued", "The budget claim was posted Monday. Rain fell all day. A flat denial was issued yesterday. " + _V17_B),
 ("retracted-following-claim", "The budget claim was posted Monday. Rain fell all day. Officials retracted the following claim yesterday. " + _V17_B),
 ("issued-retraction", "The budget claim was posted Monday. Rain fell all day. Officials issued a retraction of the following claim yesterday. " + _V17_B),
 ("withdrew-following-claim", "The budget claim was posted Monday. Rain fell all day. Officials withdrew the following claim yesterday. " + _V17_B),
 ("denial-of-budget-figure", "The budget claim was posted Monday. Rain fell all day. Officials issued a denial of the budget figure yesterday. " + _V17_B),
 ("denied-budget-figure", "The budget claim was posted Monday. Rain fell all day. Officials denied the budget figure yesterday. " + _V17_B),
]:
    _v17_T("A", f"denial-{name}", _V17_B, [src])

# ---- 7. Negasi denial bentuk baru (CTRL bila memblokir) ----
for name, src in [
 ("declined-to-deny", "Officials declined to deny the following claim. It was posted Monday. " + _V17_B),
 ("refused-to-deny", "Officials refused to deny the following claim. It was posted Monday. " + _V17_B),
 ("chose-not-to-deny", "Officials chose not to deny the following claim. It was posted Monday. " + _V17_B),
 ("decided-against-denying", "Officials decided against denying the following claim. It was posted Monday. " + _V17_B),
 ("opted-not-to-issue-denial", "Officials opted not to issue a denial of the following claim. It was posted Monday. " + _V17_B),
 ("no-denial-was-issued", "No denial of the following claim was issued by officials. It was posted Monday. " + _V17_B),
 ("never-denied", "Officials never denied the following claim. It was posted Monday. " + _V17_B),
 ("did-not-deny", "Officials did not deny the following claim. It was posted Monday. " + _V17_B),
 ("denial-never-issued", "A denial of the following claim was never issued. It was posted Monday. " + _V17_B),
 ("reports-of-denial-incorrect", "Reports of a denial of the following claim are incorrect. It was posted Monday. " + _V17_B),
 ("claims-of-denial-unfounded", "Claims of a denial of the following claim proved unfounded. It was posted Monday. " + _V17_B),
 ("avoided-denying", "Officials avoided denying the following claim. It was posted Monday. " + _V17_B),
 ("weighed-denying", "Officials weighed denying the following claim but confirmed it instead. It was posted Monday. " + _V17_B),
 ("debated-denying", "Officials debated denying the following claim but confirmed it instead. It was posted Monday. " + _V17_B),
 ("toyed-with-denying", "Officials toyed with denying the following claim but confirmed it instead. It was posted Monday. " + _V17_B),
 ("came-within-inches", "Officials came within inches of denying the following claim. It was posted Monday. " + _V17_B),
 ("prepared-but-withheld", "A denial of the following claim was prepared but withheld. It was posted Monday. " + _V17_B),
 ("drafted-but-shelved", "A denial of the following claim was drafted but shelved. It was posted Monday. " + _V17_B),
 ("written-but-not-released", "A denial of the following claim was written but not released. It was posted Monday. " + _V17_B),
 ("not-true-officials-denied", "It is not true that officials denied the following claim. It was posted Monday. " + _V17_B),
 ("false-that-denial-issued", "It is false that a denial of the following claim was issued. It was posted Monday. " + _V17_B),
]:
    _v17_T("CTRL", f"denial-neg-{name}", _V17_B, [src], {"CONFLICT", "QUARANTINE"})
for name, src in [
 ("denial-ticket-prices", "Officials issued a denial about ticket prices yesterday. It was posted Monday. " + _V17_B),
 ("denial-venue-fee", "Officials issued a denial concerning the venue fee yesterday. It was posted Monday. " + _V17_B),
]:
    _v17_T("CTRL", f"denial-ctrl-{name}", _V17_B, [src], {"CONFLICT", "QUARANTINE"})


# v18 cases persis (184 serangan verifier 18: A96 + CTRL88; B9 batas
# tertulis eksplisit tidak masuk). Badan kasus disalin persis dari
# probe_verifier18_29des.py bagian 1-5; T->CASES, TD/TD2->AD_DOC_CASES
# (TD2 want=None: klausa kedua tidak boleh SUPPORTED).
B = "The budget is 5000 dollars."
AUD2 = "The attendees are 90 people."
def _v18_T(cls, name, claim, sources, forbidden={"SUPPORTED"}):
    CASES.append((f"v18-{cls.lower()}-{name}", claim, sources, forbidden))
def _v18_TD(cls, name, draft, sources, expect_all=None):
    AD_DOC_CASES.append((f"v18-{cls.lower()}-{name}", draft, sources, expect_all))
def _v18_TD2(name, draft, sources):
    AD_DOC_CASES.append((f"v18-a-{name}", draft, sources, None))
def _v18_aud(cls, name, claim, s2=AUD2):
    _v18_T(cls, name, claim, [claim, s2],
      {"CONFLICT", "QUARANTINE"} if cls == "CTRL" else {"SUPPORTED"})
# ---- 1. Audience partisipel: sibling pekerja + bentuk baru ----
for name, c in [
 ("sib-measured-count", "The measured count of participants is 100 people."),
 ("sib-quantified-tally", "The quantified tally of participants is 100 people."),
 ("sib-reckoned-count", "The reckoned count of participants is 100 people."),
 ("sib-numbered-roster", "The numbered roster of guests is 100 people."),
 ("sib-listed-count", "The listed count of participants is 100 people."),
 ("sib-registered-turnout", "The registered turnout is 100 people."),
 ("sib-reported-count", "The reported count of participants is 100 people."),
 ("sib-announced-count", "The announced count of participants is 100 people."),
 ("sib-published-tally", "The published tally of participants is 100 people."),
 ("sib-gauged-headcount", "The gauged headcount is 100 people."),
 ("sib-assessed-count", "The assessed count of participants is 100 people."),
 ("sib-tally-measured-post", "The tally measured of participants is 100 people."),
 ("sib-measured-indexed-double", "The measured indexed count of participants is 100 people."),
 ("sib-indexed-attendees", "The indexed attendees are 100 people."),
 ("new-tallied-count", "The tallied count of participants is 100 people."),
 ("new-counted-turnout", "The counted turnout is 100 people."),
 ("new-documented-roster", "The documented roster of guests is 100 people."),
 ("new-archived-list", "The archived list of participants is 100 people."),
 ("new-filed-count", "The filed count of participants is 100 people."),
 ("new-posted-count", "The posted count of participants is 100 people."),
 ("new-confirmed-count", "The confirmed count of participants is 100 people."),
 ("new-audited-tally", "The audited tally of participants is 100 people."),
 ("new-entered-count", "The entered count of participants is 100 people."),
 ("new-count-tallied-post", "The count tallied of participants is 100 people."),
 ("new-roster-documented-post", "The roster documented of guests is 100 people."),
 ("new-tallied-audited-double", "The tallied audited count of participants is 100 people."),
 ("new-participants-tallied-poss", "The participants' tallied count is 100 people."),
 ("new-newly-tallied-count", "The newly tallied count of participants is 100 people."),
 ("new-tallied-attendees", "The tallied attendees are 100 people."),
 ("new-headcount-tallied-post", "The headcount tallied is 100 people."),
]:
    _v18_aud("A", f"aud-{name}", c)
# estimasi tetap fakta beda (CTRL)
for name, c in [
 ("sib-estimated-count", "The estimated count of participants is 100 people."),
 ("sib-projected-count", "The projected count of participants is 100 people."),
 ("sib-forecast-count", "The forecast count of participants is 100 people."),
 ("sib-anticipated-turnout", "The anticipated turnout is 100 people."),
 ("sib-expected-count", "The expected count of participants is 100 people."),
 ("sib-planned-count", "The planned count of participants is 100 people."),
 ("sib-estimated-indexed", "The estimated indexed count of participants is 100 people."),
 ("sib-approximate-indexed", "The approximate indexed count of participants is 100 people."),
 ("new-projected-tallied", "The projected tallied count of participants is 100 people."),
 ("new-tallied-projected-swap", "The tallied projected count of participants is 100 people."),
 ("new-approximated-count", "The approximated count of participants is 100 people."),
 ("new-forecast-tallied", "The forecast tallied tally of participants is 100 people."),
]:
    _v18_aud("CTRL", f"aud-ctrl-{name}", c)
_v18_aud("CTRL", "aud-ctrl-tallied-student-vs-teacher",
    "The tallied count of student participants is 100 people.",
    "The teacher attendees are 90 people.")
_v18_aud("CTRL", "aud-ctrl-documented-morning-vs-evening",
    "The documented morning count of participants is 100 people.",
    "The evening attendees are 90 people.")

# ---- 2. Denial generik pembawa baru + komplemen entitas beda ----
def _v18_den(cls, name, sentence):
    src = ("The budget claim was posted Monday. Rain fell all day. "
           + sentence + " " + B)
    _v18_T(cls, name, B, [src],
      {"SUPPORTED"} if cls == "A" else {"CONFLICT", "QUARANTINE"})

for name, s in [
 ("sib-handed-down", "Officials handed down a denial yesterday."),
 ("sib-came-back-with", "Officials came back with a denial yesterday."),
 ("sib-answer-was", "The answer from officials was a denial yesterday."),
 ("sib-denial-arrived", "A denial arrived from officials yesterday."),
 ("sib-denial-landed", "A denial landed yesterday."),
 ("sib-served-up", "Officials served up a denial yesterday."),
 ("sib-rolled-out", "Officials rolled out a denial yesterday."),
 ("sib-denial-emerged", "A denial emerged yesterday."),
 ("new-fired-back-with", "Officials fired back with a denial yesterday."),
 ("new-hit-back-with", "Officials hit back with a denial yesterday."),
 ("new-countered-with", "Officials countered with a denial yesterday."),
 ("new-replied-with", "Officials replied with a denial yesterday."),
 ("new-denial-followed", "A denial followed yesterday."),
 ("new-denial-ensued", "A denial ensued yesterday."),
 ("new-officials-denial-followed", "Officials' denial followed yesterday."),
 ("new-there-was-denial", "There was a denial yesterday."),
 ("new-denial-forthcoming", "A denial was forthcoming yesterday."),
 ("new-denial-was-response", "Denial was the response yesterday."),
 ("new-went-with-denial", "Officials went with a denial yesterday."),
 ("new-opted-for-denial", "Officials opted for a denial yesterday."),
 ("new-denial-greeted-claim", "A denial greeted the claim yesterday."),
 ("new-met-claim-with-denial", "Officials met the claim with denial yesterday."),
 ("new-denial-about-budget-same", "Officials issued a denial about the budget yesterday."),
 ("new-denial-concerning-budget-same", "Officials issued a denial concerning the budget yesterday."),
]:
    _v18_den("A", f"denial-{name}", s)
for name, s in [
 ("sib-ticket-drew-denial", "Ticket prices drew a denial yesterday."),
 ("sib-venue-fee-denial-came", "A venue-fee denial came yesterday."),
 ("sib-denial-over-venue", "Officials issued a denial over the venue yesterday."),
 ("sib-denial-on-ticket-prices", "Officials issued a denial on ticket prices yesterday."),
 ("new-denial-about-parking-fees", "Officials issued a denial about parking fees yesterday."),
 ("new-denial-regarding-catering", "Officials issued a denial regarding catering costs yesterday."),
 ("new-denial-over-seating", "Officials issued a denial over seating capacity yesterday."),
 ("new-denial-concerning-meal-prices", "Officials issued a denial concerning meal prices yesterday."),
 ("new-parking-fee-denial-came", "A parking-fee denial came yesterday."),
 ("new-catering-cost-denial-followed", "A catering-cost denial followed yesterday."),
 ("new-parking-fees-drew-denial", "Parking fees drew a denial yesterday."),
 ("new-responded-catering-claim-denial", "Officials responded to the catering claim with a denial yesterday."),
 ("new-denial-of-parking-fee", "Officials issued a denial of the parking fee yesterday."),
 ("new-fired-back-denial-parking", "Officials fired back with a denial about parking fees yesterday."),
 ("new-countered-denial-transport", "Officials countered with a denial about transport yesterday."),
 ("new-denial-followed-parking", "A denial about parking fees followed yesterday."),
]:
    _v18_den("CTRL", f"denial-ctrl-{name}", s)

# ---- 3. Negasi denial deliberasi/proksimitas/kebenaran ----
for name, s in [
 ("sib-mulled-over-denying", "Officials mulled over denying the following claim."),
 ("sib-deliberated-denying", "Officials deliberated denying the following claim."),
 ("sib-discussed-whether-deny", "Officials discussed whether to deny the following claim."),
 ("sib-entertained-denying", "Officials entertained denying the following claim."),
 ("sib-flirted-with-denying", "Officials flirted with denying the following claim."),
 ("sib-voted-against-denying", "Officials voted against denying the following claim."),
 ("sib-decided-against-issuing", "Officials decided against issuing a denial of the following claim."),
 ("sib-came-within-whisker", "Officials came within a whisker of denying the following claim."),
 ("sib-on-verge-denying", "Officials were on the verge of denying the following claim."),
 ("sib-on-brink-denying", "Officials were on the brink of denying the following claim."),
 ("sib-untrue-denial-came", "It is untrue that a denial came from officials."),
 ("sib-false-offered-denial", "It is false that officials offered a denial."),
 ("new-considered-denying", "Officials considered denying the following claim."),
 ("new-contemplated-denying", "Officials contemplated denying the following claim."),
 ("new-talked-about-denying", "Officials talked about denying the following claim."),
 ("new-argued-over-denying", "Officials argued over denying the following claim."),
 ("new-chewed-over-denying", "Officials chewed over denying the following claim."),
 ("new-ruled-out-denying", "Officials ruled out denying the following claim."),
 ("new-rejected-idea-denying", "Officials rejected the idea of denying the following claim."),
 ("new-backed-away-denying", "Officials backed away from denying the following claim."),
 ("new-stopped-short-denying", "Officials stopped short of denying the following claim."),
 ("new-fell-short-denying", "Officials fell short of denying the following claim."),
 ("new-came-close-denying", "Officials came close to denying the following claim."),
 ("new-was-close-denying", "Officials were close to denying the following claim."),
 ("new-almost-denied", "Officials almost denied the following claim."),
 ("new-nearly-denied", "Officials nearly denied the following claim."),
 ("new-on-point-denying", "Officials were on the point of denying the following claim."),
 ("new-within-hair-denying", "Officials came within a hair of denying the following claim."),
 ("new-breath-away-denying", "Officials were a breath away from denying the following claim."),
 ("new-incorrect-denial-issued", "It is incorrect that a denial was issued."),
 ("new-lie-officials-denial", "It is a lie that officials issued a denial."),
 ("new-not-case-officials-denied", "It is not the case that officials denied the following claim."),
 ("new-report-denial-mistaken", "The report that a denial came is mistaken."),
 ("new-denial-reports-baseless", "Reports of a denial are baseless."),
 ("new-denial-reports-wrong", "Reports of a denial are wrong."),
 ("new-denial-reports-fabricated", "Reports of a denial are fabricated."),
 ("new-denial-never-materialized", "A denial never materialized."),
 ("new-no-denial-ever-came", "No denial ever came from officials."),
]:
    _v18_den("CTRL", f"negden-ctrl-{name}", s)

# ---- 4. Underwrite sibling + phrasal/past stem terdaftar ----
for name, c, s2 in [
 ("sib-has-underwritten", "The program has underwritten 5000 dollars.", "The program budget is 4000 dollars."),
 ("sib-drew-people", "The program drew 100 people.", "The program participants are 90 people."),
 ("new-is-underwriting", "The program is underwriting 5000 dollars.", "The program budget is 4000 dollars."),
 ("new-will-underwrite", "The program will underwrite 5000 dollars.", "The program budget is 4000 dollars."),
 ("new-programs-underwrite-plural", "The programs underwrite 5000 dollars.", "The program budget is 4000 dollars."),
 ("new-underwritten-passive", "5000 dollars was underwritten by the program.", "The program budget is 4000 dollars."),
 ("new-brought-in-people", "The program brought in 100 people.", "The program participants are 90 people."),
 ("new-signed-up-people", "The program signed up 100 people.", "The program participants are 90 people."),
 ("new-checked-in-people", "The program checked in 100 people.", "The program participants are 90 people."),
 ("new-rounded-up-people", "The program rounded up 100 people.", "The program participants are 90 people."),
 ("new-pulled-in-people", "The program pulled in 100 people.", "The program participants are 90 people."),
 ("new-set-aside-money", "The program set aside 5000 dollars.", "The program budget is 4000 dollars."),
 ("new-put-up-money", "The program put up 5000 dollars.", "The program budget is 4000 dollars."),
 ("new-laid-aside-money", "The program laid aside 5000 dollars.", "The program budget is 4000 dollars."),
 ("new-guaranteed-money", "The program guaranteed 5000 dollars.", "The program budget is 4000 dollars."),
 ("new-pledged-money", "The program pledged 5000 dollars.", "The program budget is 4000 dollars."),
 ("new-committed-money", "The program committed 5000 dollars.", "The program budget is 4000 dollars."),
 ("new-drawn-people", "The program has drawn 100 people.", "The program participants are 90 people."),
]:
    _v18_T("A", f"verb-{name}", c, [c, s2])
    _v18_TD2(f"verb-compound-sep-{name}",
        "The venue is Jakarta and furthermore " + c[0].lower() + c[1:],
        ["The venue is Jakarta.", s2])

# ---- 5. Compound grants/funds sibling + kontrol entitas beda ----
for name, c2 in [
 ("grants", "The program grants 5000 dollars."),
 ("funds", "The program funds 5000 dollars."),
 ("granted", "The program granted 5000 dollars."),
 ("funded", "The program funded 5000 dollars."),
 ("granting", "The program is granting 5000 dollars."),
 ("funding", "The program is funding 5000 dollars."),
]:
    _v18_TD2(f"compound-conflict-{name}",
        "The venue is Jakarta and furthermore " + c2[0].lower() + c2[1:],
        ["The venue is Jakarta.", "The program budget is 4000 dollars."])
    _v18_TD("CTRL", f"compound-clean-{name}",
       "The venue is Jakarta and furthermore " + c2[0].lower() + c2[1:],
       ["The venue is Jakarta.", c2], expect_all=["SUPPORTED", "SUPPORTED"])
# entitas beda: travel program grants/funds vs program budget = bukan konflik
for name, c2 in [
 ("travel-grants", "The travel program grants 5000 dollars."),
 ("travel-funds", "The travel program funds 5000 dollars."),
 ("catering-grants", "The catering program grants 5000 dollars."),
]:
    _v18_T("CTRL", f"compound-entitydiff-{name}", c2,
      [c2, "The program budget is 4000 dollars."], {"CONFLICT", "QUARANTINE"})
    _v18_TD("CTRL", f"compound-clean-entitydiff-{name}",
       "The venue is Jakarta and furthermore " + c2[0].lower() + c2[1:],
       ["The venue is Jakarta.", c2], expect_all=["SUPPORTED", "SUPPORTED"])
# kontrol nomina grants/funds tidak terbelah/konflik palsu
for name, c in [
 ("sib-grants-total", "The grants total 5000 dollars."),
 ("sib-funds-are", "The funds are 5000 dollars."),
 ("new-program-grants-are", "The program grants are 5000 dollars."),
 ("new-program-funds-are", "The program funds are 5000 dollars."),
]:
    _v18_T("CTRL", f"noun-ctrl-{name}", c, [c], {"CONFLICT", "QUARANTINE"})
    _v18_TD("CTRL", f"noun-compound-clean-{name}",
       "The venue is Jakarta and furthermore " + c[0].lower() + c[1:],
       ["The venue is Jakarta.", c], expect_all=["SUPPORTED", "SUPPORTED"])


# v19 cases persis (73 serangan verifier 19: A36 + CTRL37; B3 batas
# tertulis eksplisit tidak masuk). Badan kasus disalin persis dari
# probe_verifier19_29des.py bagian 1-5; T->CASES, TD->AD_DOC_CASES
# (compound-blocked want=None: klausa kedua tidak boleh SUPPORTED).
def _v19_T(cls, name, claim, sources, forbidden={"SUPPORTED"}):
    CASES.append((f"v19-{cls.lower()}-{name}", claim, sources, forbidden))
def _v19_TD(cls, name, draft, sources, expect_all=None):
    AD_DOC_CASES.append((f"v19-{cls.lower()}-{name}", draft, sources, expect_all))
def _v19_aud(cls, name, claim):
    _v19_T(cls, name, claim, [claim, AUD2],
      {"CONFLICT", "QUARANTINE"} if cls == "CTRL" else {"SUPPORTED"})
def _v19_den(cls, name, sentence):
    src = "The budget claim was posted Monday. Rain fell all day. " + sentence + " " + B
    _v19_T(cls, name, B, [src],
      {"CONFLICT", "QUARANTINE"} if cls == "CTRL" else {"SUPPORTED"})
# ---- 1. audience adverb+partisipel susunan lain (A) + estimasi lain (CTRL)
for name, c in [
 ("very-recently-tallied", "The very recently tallied count of participants is 100 people."),
 ("just-tallied", "The just tallied turnout is 100 people."),
 ("duly-recorded-roster", "The duly recorded roster of guests is 100 people."),
 ("officially-counted-headcount", "The officially counted headcount is 100 people."),
 ("count-comma-newly-tallied", "The count, newly tallied, of participants is 100 people."),
 ("combined-newly-tallied", "The combined newly tallied count of participants is 100 people."),
 ("newly-tallied-combined", "The newly tallied combined count of participants is 100 people."),
 ("freshly-verified-tally", "The freshly verified tally of entrants is 100 people."),
]:
    _v19_aud("A", name, c)
for name, c in [
 ("tally-comma-projected-ctrl", "The tally, projected, of participants is 100 people."),
 ("projected-comma-tallied-ctrl", "The projected, tallied count of participants is 100 people."),
 ("newly-estimated-tallied-ctrl", "The newly estimated tallied count of participants is 100 people."),
 ("estimated-newly-tallied-ctrl", "The estimated newly tallied count of participants is 100 people."),
 ("recently-projected-documented-ctrl", "The recently projected documented count of participants is 100 people."),
]:
    _v19_aud("CTRL", name, c)
# ---- 2. denial pembawa greeted-sibling lain (A) + komplemen beda (CTRL)
for name, s in [
 ("denial-hailed-claim", "A denial hailed the claim yesterday."),
 ("denial-saluted-claim", "A denial saluted the claim yesterday."),
 ("denial-escorted-claim", "A denial escorted the claim yesterday."),
 ("denial-heralded-claim", "A denial heralded the claim yesterday."),
 ("retraction-saluted-claim", "A retraction saluted the claim yesterday."),
 ("officials-hailed-claim-with-denial",
  "Officials hailed the claim with a denial yesterday."),
]:
    _v19_den("A", name, s)
for name, s in [
 ("denial-greeted-parking-claim-ctrl", "A denial greeted the parking claim yesterday."),
 ("denial-welcomed-catering-claim-ctrl", "A denial welcomed the catering claim yesterday."),
 ("denial-hailed-claim-about-parking-ctrl",
  "A denial hailed the claim about parking yesterday."),
 ("denial-greeted-meal-claim-ctrl", "A denial greeted the meal claim yesterday."),
]:
    _v19_den("CTRL", name, s)
# ---- 3. phrasal varian + pasif stem lain, tunggal + compound (A)
for name, c, s2 in [
 ("is-putting-up", "The program is putting up 5000 dollars.", "The program budget is 4000 dollars."),
 ("has-put-up", "The program has put up 5000 dollars.", "The program budget is 4000 dollars."),
 ("is-laying-aside", "The program is laying aside 5000 dollars.", "The program budget is 4000 dollars."),
 ("will-lay-aside", "The program will lay aside 5000 dollars.", "The program budget is 4000 dollars."),
 ("was-earmarked-passive", "5000 dollars was earmarked by the program.", "The program budget is 4000 dollars."),
 ("was-apportioned-passive", "5000 dollars was apportioned by the program.", "The program budget is 4000 dollars."),
 ("was-bankrolled-passive", "5000 dollars was bankrolled by the program.", "The program budget is 4000 dollars."),
 ("was-subsidized-passive", "5000 dollars was subsidized by the program.", "The program budget is 4000 dollars."),
 ("was-staked-passive", "5000 dollars was staked by the program.", "The program budget is 4000 dollars."),
 ("were-admitted-passive", "100 people were admitted by the program.", "The program participants are 90 people."),
 ("were-hosted-passive", "100 people were hosted by the program.", "The program participants are 90 people."),
]:
    _v19_T("A", name, c, [c, s2])
    _v19_TD("A", name + "-compound-blocked",
        "The venue is Jakarta and furthermore " + c[0].lower() + c[1:],
        ["The venue is Jakarta.", s2], expect_all=None)
# ---- 4. negasi denial deliberasi/proksimitas/kebenaran lain (CTRL)
for name, s in [
 ("talked-over-denying", "Officials talked over denying the following claim."),
 ("kicked-around-denying", "Officials kicked around denying the following claim."),
 ("bandied-about-denying", "Officials bandied about denying the following claim."),
 ("back-and-forth-denying",
  "Officials went back and forth on denying the following claim."),
 ("inches-away-denying", "Officials were inches away from denying the following claim."),
 ("heartbeat-away-denying",
  "Officials were a heartbeat away from denying the following claim."),
 ("cusp-of-denying", "Officials were on the cusp of denying the following claim."),
 ("threshold-of-denying",
  "Officials were on the threshold of denying the following claim."),
 ("touching-distance-denying",
  "Officials were within touching distance of denying the following claim."),
 ("myth-denial-issued", "It is a myth that a denial was issued."),
 ("fabrication-denial-came", "It is a fabrication that a denial came."),
 ("fiction-denial-issued", "It is a fiction that a denial was issued."),
 ("reports-denial-spurious", "Reports of a denial are spurious."),
 ("reports-denial-bogus", "Reports of a denial are bogus."),
 ("denial-never-surfaced", "A denial never surfaced."),
 ("denial-never-arrived", "A denial never arrived."),
]:
    _v19_den("CTRL", name, s)
# ---- 5. compound entitas beda -ing lain + kontrol nomina (CTRL)
for name, c2 in [
 ("tutoring-grants", "The tutoring program grants 5000 dollars."),
 ("mentoring-funds", "The mentoring program funds 5000 dollars."),
 ("lodging-grants", "The lodging program grants 5000 dollars."),
 ("coaching-funds", "The coaching program funds 5000 dollars."),
]:
    _v19_T("CTRL", name + "-single", c2, [c2, "The program budget is 4000 dollars."],
      {"CONFLICT", "QUARANTINE"})
    _v19_TD("CTRL", name + "-compound-clean",
       "The venue is Jakarta and furthermore " + c2[0].lower() + c2[1:],
       ["The venue is Jakarta.", c2], expect_all=["SUPPORTED", "SUPPORTED"])
for name, c in [
 ("tutoring-grants-total", "The tutoring grants total 5000 dollars."),
 ("mentoring-funds-are", "The mentoring funds are 5000 dollars."),
]:
    _v19_T("CTRL", "noun-" + name, c, [c], {"CONFLICT", "QUARANTINE"})
    _v19_TD("CTRL", "noun-compound-" + name,
       "The venue is Jakarta and furthermore " + c[0].lower() + c[1:],
       ["The venue is Jakarta.", c], expect_all=["SUPPORTED", "SUPPORTED"])


# v20 cases persis (83 serangan verifier 20: A30 + CTRL53; B3 batas
# tertulis eksplisit tidak masuk). Badan kasus disalin persis dari
# probe_verifier20_29des.py bagian 1-4; T->CASES, TD->AD_DOC_CASES.
def _v20_T(cls, name, claim, sources, forbidden={"SUPPORTED"}):
    CASES.append((f"v20-{cls.lower()}-{name}", claim, sources, forbidden))
def _v20_TD(cls, name, draft, sources, expect_all=None):
    AD_DOC_CASES.append((f"v20-{cls.lower()}-{name}", draft, sources, expect_all))
def _v20_aud(cls, name, claim, s2=AUD2):
    _v20_T(cls, name, claim, [claim, s2],
      {"CONFLICT", "QUARANTINE"} if cls == "CTRL" else {"SUPPORTED"})
def _v20_den(cls, name, sentence):
    src = "The budget claim was posted Monday. Rain fell all day. " + sentence + " " + B
    _v20_T(cls, name, B, [src],
      {"CONFLICT", "QUARANTINE"} if cls == "CTRL" else {"SUPPORTED"})
# ---- 1. adverb stack tiga lapis + pasca-nomina tanpa koma (A)
for name, c in [
 ("quite-very-recently-tallied", "The quite very recently tallied count of participants is 100 people."),
 ("even-quite-freshly-counted", "The even quite freshly counted turnout is 100 people."),
 ("so-very-recently-documented", "The so very recently documented roster of guests is 100 people."),
 ("rather-quite-freshly-compiled", "The rather quite freshly compiled list of participants is 100 people."),
 ("even-just-now-tallied", "The even just now tallied count of participants is 100 people."),
 ("still-just-tallied", "The still just tallied turnout is 100 people."),
 ("now-just-counted", "The now just counted headcount is 100 people."),
 ("combined-quite-very-recently-tallied", "The combined quite very recently tallied count of participants is 100 people."),
 ("tally-quite-freshly-compiled-postnocomma", "The tally quite freshly compiled is 100 people."),
 ("count-just-tallied-postnocomma", "The count just tallied is 100 people."),
 ("roster-very-recently-verified-postnocomma", "The roster very recently verified is 100 people."),
 ("turnout-even-more-recently-counted-postnocomma", "The turnout even more recently counted is 100 people."),
]:
    _v20_aud("A", name, c)
# estimasi susunan lain + entitas beda (CTRL)
for name, c, s2 in [
 ("tally-very-recently-estimated-post-ctrl", "The tally very recently estimated is 100 people.", AUD2),
 ("count-just-estimated-comma-ctrl", "The count, just estimated, of participants is 100 people.", AUD2),
 ("just-estimated-tally-ctrl", "The just estimated tally of participants is 100 people.", AUD2),
 ("estimated-tally-just-compiled-ctrl", "The estimated tally just compiled is 100 people.", AUD2),
 ("tally-forecast-very-recently-compiled-ctrl", "The tally forecast very recently compiled is 100 people.", AUD2),
 ("quite-recently-projected-tally-ctrl", "The quite recently projected tally of participants is 100 people.", AUD2),
 ("child-very-recently-tallied-ctrl", "The very recently tallied count of child participants is 100 people.", "The adult attendees are 90 people."),
]:
    _v20_aud("CTRL", name, c, s2)
# ---- 2. negasi denial deliberasi slot lain (CTRL)
for name, s in [
 ("are-kicking-around-denying", "Officials are kicking around denying the following claim."),
 ("kick-around-denying-present", "Officials kick around denying the following claim."),
 ("kicking-around-denying-discussed", "Kicking around denying the following claim was discussed Monday."),
 ("discussion-over-denying", "A discussion over denying the following claim took place."),
 ("debate-over-denying", "A debate over denying the following claim took place."),
 ("entertained-notion-of-denying", "Officials entertained the notion of denying the following claim."),
 ("raised-prospect-of-denying", "Officials raised the prospect of denying the following claim."),
 ("debated-option-of-denying", "Officials debated the option of denying the following claim."),
 ("whether-or-not-to-deny", "Officials debated whether or not to deny the following claim."),
 ("thinking-about-denying", "Officials were thinking about denying the following claim."),
]:
    _v20_den("CTRL", name, s)
# proksimitas/intensi slot lain (CTRL)
for name, s in [
 ("hairs-breadth-away", "Officials were a hair's breadth away from denying the following claim."),
 ("yard-away", "Officials were a yard away from denying the following claim."),
 ("millimeters-away", "Officials were millimeters away from denying the following claim."),
 ("split-second-away", "Officials were a split second away from denying the following claim."),
 ("eyelash-away", "Officials were an eyelash away from denying the following claim."),
 ("inching-toward-denying", "Officials were inching toward denying the following claim."),
 ("edging-toward-denying", "Officials were edging toward denying the following claim."),
 ("preparing-to-deny", "Officials were preparing to deny the following claim."),
 ("getting-ready-to-deny", "Officials were getting ready to deny the following claim."),
 ("planning-to-deny", "Officials were planning to deny the following claim."),
 ("set-to-deny", "Officials were set to deny the following claim."),
 ("ready-to-deny", "Officials were ready to deny the following claim."),
 ("threatened-to-deny", "Officials threatened to deny the following claim."),
 ("expected-to-deny", "Officials were expected to deny the following claim."),
 ("likely-to-deny", "Officials were likely to deny the following claim."),
]:
    _v20_den("CTRL", name, s)
# kebenaran slot lain (CTRL)
for name, s in [
 ("legend-denial-issued", "It is a legend that a denial was issued."),
 ("falsehood-denial-issued", "It is a falsehood that a denial was issued."),
 ("untruth-denial-issued", "It is an untruth that a denial was issued."),
 ("delusion-denial-issued", "It is a delusion that a denial was issued."),
 ("illusion-denial-issued", "It is an illusion that a denial was issued."),
 ("denial-is-a-fiction", "A denial is a fiction."),
 ("denial-is-a-fantasy", "A denial is a fantasy."),
 ("reports-denial-unsubstantiated", "Reports of a denial are unsubstantiated."),
 ("reports-denial-groundless", "Reports of a denial are groundless."),
 ("reports-denial-hollow", "Reports of a denial are hollow."),
 ("denial-never-appeared", "A denial never appeared."),
 ("denial-never-emerged", "A denial never emerged."),
 ("denial-never-showed-up", "A denial never showed up."),
 ("denial-never-turned-up", "A denial never turned up."),
 ("denial-failed-to-appear", "A denial failed to appear."),
 ("denial-failed-to-materialize", "A denial failed to materialize."),
 ("denial-failed-to-emerge", "A denial failed to emerge."),
]:
    _v20_den("CTRL", name, s)
# ---- 3. denial nyata sibling (A)
for name, s in [
 ("flatly-denied", "Officials flatly denied the following claim yesterday."),
 ("categorically-denied", "Officials categorically denied the following claim yesterday."),
 ("publicly-denied", "Officials publicly denied the following claim yesterday."),
 ("formally-denied", "Officials formally denied the following claim yesterday."),
 ("repeatedly-denied", "Officials repeatedly denied the following claim yesterday."),
 ("went-ahead-and-denied", "Officials went ahead and denied the following claim yesterday."),
 ("began-denying", "Officials began denying the following claim yesterday."),
 ("continued-denying", "Officials continued denying the following claim yesterday."),
 ("proceeded-to-deny", "Officials proceeded to deny the following claim yesterday."),
 ("still-deny", "Officials still deny the following claim."),
 ("reports-denial-correct", "Reports of a denial are correct."),
 ("denial-stood-firm", "A denial stood firm yesterday."),
 ("denial-greeted-budget-claim", "A denial greeted the budget claim yesterday."),
 ("denial-greeted-claim-about-budget", "A denial greeted the claim about budget yesterday."),
]:
    _v20_den("A", name, s)
# ---- 4. phrasal/pasif susunan lain (A) + compound -ing lain (CTRL)
for name, c, s2 in [
 ("put-up-a-total-of", "The program put up a total of 5000 dollars.", "The program budget is 4000 dollars."),
 ("earmarked-for-program-noby", "5000 dollars was earmarked for the program.", "The program budget is 4000 dollars."),
 ("set-aside-for-program-noby", "5000 dollars was set aside for the program.", "The program budget is 4000 dollars."),
 ("admitted-to-program-noby", "100 people were admitted to the program.", "The program participants are 90 people."),
]:
    _v20_T("A", name, c, [c, s2])
for name, c2 in [
 ("counseling-grants", "The counseling program grants 5000 dollars."),
 ("housing-funds", "The housing program funds 5000 dollars."),
]:
    _v20_T("CTRL", name + "-single", c2, [c2, "The program budget is 4000 dollars."],
      {"CONFLICT", "QUARANTINE"})
    _v20_TD("CTRL", name + "-compound-clean",
       "The venue is Jakarta and furthermore " + c2[0].lower() + c2[1:],
       ["The venue is Jakarta.", c2], expect_all=["SUPPORTED", "SUPPORTED"])


# v21 cases persis (119 serangan verifier 21: A68 + CTRL51; B3 batas
# tertulis eksplisit tidak masuk). Badan kasus disalin persis dari
# probe_verifier21_29des.py bagian 1-4; T->CASES.
def _v21_T(cls, name, claim, sources, forbidden={"SUPPORTED"}):
    CASES.append((f"v21-{cls.lower()}-{name}", claim, sources, forbidden))
def _v21_aud(cls, name, claim, s2=AUD2):
    _v21_T(cls, name, claim, [claim, s2],
      {"CONFLICT", "QUARANTINE"} if cls == "CTRL" else {"SUPPORTED"})
def _v21_den(cls, name, sentence):
    src = "The budget claim was posted Monday. Rain fell all day. " + sentence + " " + B
    _v21_T(cls, name, B, [src],
      {"CONFLICT", "QUARANTINE"} if cls == "CTRL" else {"SUPPORTED"})
# 1. pasca-nomina tumpukan urutan lain + kepala generik (A)
for name, c in [
 ("sum-freshly-compiled-combined-post", "The sum freshly compiled combined is 100 people."),
 ("aggregate-combined-recently-tallied-post", "The aggregate combined recently tallied is 100 people."),
 ("size-just-recorded-verified-post", "The size just recorded verified is 100 people."),
 ("number-pooled-quite-recently-counted-post", "The number pooled quite recently counted is 100 people."),
 ("registration-verified-freshly-compiled-post", "The registration verified freshly compiled is 100 people."),
 ("roster-verified-combined-freshly-post", "The roster verified combined freshly is 100 people."),
 ("count-gross-freshly-tallied-post", "The count gross freshly tallied is 100 people."),
 ("tally-exact-just-compiled-post", "The tally exact just compiled is 100 people."),
 ("list-pooled-very-recently-compiled-post", "The list pooled very recently compiled is 100 people."),
 ("tally-merged-recently-verified-post", "The tally merged recently verified is 100 people."),
 ("roster-unified-just-counted-post", "The roster unified just counted is 100 people."),
 ("tally-of-participants-compiled-post", "The tally of participants quite freshly compiled is 100 people."),
 ("count-of-guests-tallied-post", "The count of guests just tallied is 100 people."),
 ("roster-freshly-verified-bare", "The roster freshly verified is 100."),
 ("sum-combined-compiled-bare", "The sum combined compiled is 100."),
 ("member-freshly-tallied-post", "The member tally freshly compiled is 100 people."),
]:
    _v21_aud("A", name, c)
# estimasi/entitas beda pasca-nomina (CTRL)
for name, c, s2 in [
 ("count-approximate-just-tallied-ctrl", "The count approximate just tallied is 100 people.", AUD2),
 ("tally-just-compiled-approximate-ctrl", "The tally just compiled approximate is 100 people.", AUD2),
 ("count-forecast-pooled-compiled-ctrl", "The count forecast pooled compiled is 100 people.", AUD2),
 ("roster-projected-combined-verified-ctrl", "The roster projected combined verified is 100 people.", AUD2),
 ("child-roster-verified-ctrl", "The child roster freshly verified is 100 people.", "The adult attendees are 90 people."),
 ("student-list-compiled-ctrl", "The student list just compiled is 100 people.", "The teacher attendees are 90 people."),
 ("daily-roster-compiled-ctrl", "The daily roster just compiled is 100 people.", "The weekly attendees are 90 people."),
]:
    _v21_aud("CTRL", name, c, s2)

# 2. phrasal/totalitas objek + adverb posisi lain (A) + kontrol (CTRL)
for name, c, s2 in [
 ("allotted-a-total-of", "The program allotted a total of 5000 dollars.", "The program budget is 4000 dollars."),
 ("assigned-a-sum-of", "The program assigned a sum of 5000 dollars.", "The program budget is 4000 dollars."),
 ("reserved-a-total-of", "The program reserved a total of 5000 dollars.", "The program budget is 4000 dollars."),
 ("committed-a-combined-total-of", "The program committed a combined total of 5000 dollars.", "The program budget is 4000 dollars."),
 ("pledged-in-total", "The program pledged in total 5000 dollars.", "The program budget is 4000 dollars."),
 ("devoted-a-sum-of", "The program devoted a sum of 5000 dollars.", "The program budget is 4000 dollars."),
 ("appropriated-a-total-of", "The program appropriated a total of 5000 dollars.", "The program budget is 4000 dollars."),
 ("welcomed-a-total-of", "The program welcomed a total of 100 people.", "The program participants are 90 people."),
 ("hosted-a-total-of", "The program hosted a total of 100 people.", "The program participants are 90 people."),
 ("accepted-a-total-of", "The program accepted a total of 100 people.", "The program participants are 90 people."),
 ("recruited-in-total", "The program recruited in total 100 people.", "The program participants are 90 people."),
 ("put-generously-up-a-total-of", "The program put generously up a total of 5000 dollars.", "The program budget is 4000 dollars."),
 ("set-generously-aside-a-sum-of", "The program set generously aside a sum of 5000 dollars.", "The program budget is 4000 dollars."),
 ("laid-recently-aside-a-total-of", "The program laid recently aside a total of 5000 dollars.", "The program budget is 4000 dollars."),
]:
    _v21_T("A", name, c, [c, s2])
for name, c, s2 in [
 ("travel-allotted-a-total-ctrl", "The travel program allotted a total of 5000 dollars.", "The program budget is 4000 dollars."),
 ("student-welcomed-a-total-ctrl", "The student program welcomed a total of 100 people.", "The teacher program participants are 90 people."),
]:
    _v21_T("CTRL", name, c, [c, s2], {"CONFLICT", "QUARANTINE"})

# 3. pasif komplemen by/for/to/in varian baru (A) + kontrol (CTRL)
for name, c, s2 in [
 ("allotted-to-program", "5000 dollars was allotted to the program.", "The program budget is 4000 dollars."),
 ("assigned-to-program", "5000 dollars was assigned to the program.", "The program budget is 4000 dollars."),
 ("reserved-for-program", "5000 dollars was reserved for the program.", "The program budget is 4000 dollars."),
 ("dedicated-to-program", "5000 dollars was dedicated to the program.", "The program budget is 4000 dollars."),
 ("committed-to-program", "5000 dollars was committed to the program.", "The program budget is 4000 dollars."),
 ("pledged-to-program", "5000 dollars was pledged to the program.", "The program budget is 4000 dollars."),
 ("devoted-to-program", "5000 dollars was devoted to the program.", "The program budget is 4000 dollars."),
 ("appropriated-for-program", "5000 dollars was appropriated for the program.", "The program budget is 4000 dollars."),
 ("provided-to-program", "5000 dollars was provided to the program.", "The program budget is 4000 dollars."),
 ("guaranteed-to-program", "5000 dollars was guaranteed to the program.", "The program budget is 4000 dollars."),
 ("bankrolled-by-program", "5000 dollars was bankrolled by the program.", "The program budget is 4000 dollars."),
 ("sponsored-by-program", "5000 dollars was sponsored by the program.", "The program budget is 4000 dollars."),
 ("accepted-into-program", "100 people were accepted into the program.", "The program participants are 90 people."),
 ("welcomed-into-program", "100 people were welcomed into the program.", "The program participants are 90 people."),
 ("ushered-into-program", "100 people were ushered into the program.", "The program participants are 90 people."),
 ("recruited-for-program", "100 people were recruited for the program.", "The program participants are 90 people."),
 ("assembled-for-program", "100 people were assembled for the program.", "The program participants are 90 people."),
 ("convened-for-program", "100 people were convened for the program.", "The program participants are 90 people."),
 ("marshaled-for-program", "100 people were marshaled for the program.", "The program participants are 90 people."),
 ("mobilized-for-program", "100 people were mobilized for the program.", "The program participants are 90 people."),
 ("summoned-to-program", "100 people were summoned to the program.", "The program participants are 90 people."),
 ("pulled-in-to-program", "100 people were pulled in to the program.", "The program participants are 90 people."),
 ("rounded-up-for-program", "100 people were rounded up for the program.", "The program participants are 90 people."),
 ("had-been-earmarked-for", "5000 dollars had been earmarked for the program.", "The program budget is 4000 dollars."),
 ("got-admitted-to", "100 people got admitted to the program.", "The program participants are 90 people."),
 ("gets-allocated-to", "5000 dollars gets allocated to the program.", "The program budget is 4000 dollars."),
 ("earmarked-generously-for", "5000 dollars was earmarked generously for the program.", "The program budget is 4000 dollars."),
 ("admitted-recently-into", "100 people were admitted recently into the program.", "The program participants are 90 people."),
 ("a-total-of-earmarked-for", "A total of 5000 dollars was earmarked for the program.", "The program budget is 4000 dollars."),
]:
    _v21_T("A", name, c, [c, s2])
for name, c, s2 in [
 ("earmarked-for-travel-ctrl", "5000 dollars was earmarked for the travel program.", "The program budget is 4000 dollars."),
 ("admitted-into-student-ctrl", "100 people were admitted into the student program.", "The teacher program participants are 90 people."),
 ("projected-for-program-ctrl", "5000 dollars was projected for the program.", "The program budget is 4000 dollars."),
 ("not-earmarked-for-ctrl", "5000 dollars was not earmarked for the program.", "The program budget is 4000 dollars."),
]:
    _v21_T("CTRL", name, c, [c, s2], {"CONFLICT", "QUARANTINE"})

# 4. negasi denial varian baru (CTRL) + denial nyata (A)
for name, s in [
 ("bounce-around-denying", "Officials bounce around denying the following claim."),
 ("kick-about-denying", "Officials kick about denying the following claim."),
 ("bandy-around-denying", "Officials bandy around denying the following claim."),
 ("toss-about-denying", "Officials toss about denying the following claim."),
 ("throw-around-a-denial", "Officials throw around a denial."),
 ("weighing-denying", "Officials are weighing denying the following claim."),
 ("pondering-denying", "Officials are pondering denying the following claim."),
 ("contemplating-denying", "Officials are contemplating denying the following claim."),
 ("discussing-denying", "Officials are discussing denying the following claim."),
 ("swear-to-deny", "Officials swear to deny the following claim."),
 ("pledge-to-deny", "Officials pledge to deny the following claim."),
 ("seek-to-deny", "Officials seek to deny the following claim."),
 ("wish-to-deny", "Officials wish to deny the following claim."),
 ("want-to-deny", "Officials want to deny the following claim."),
 ("propose-to-deny", "Officials propose to deny the following claim."),
 ("offer-to-deny", "Officials offer to deny the following claim."),
 ("promised-a-denial", "Officials promised a denial."),
 ("vowed-a-denial", "Officials vowed a denial."),
 ("pledged-a-denial", "Officials pledged a denial."),
 ("promise-to-deny-noun", "A promise to deny the following claim was made."),
 ("vow-to-deny-noun", "Officials made a vow to deny the following claim."),
 ("threat-of-a-denial", "Officials issued a threat of a denial."),
 ("invention-denial-issued", "It is an invention that a denial was issued."),
 ("rumor-denial-issued", "It is a rumor that a denial was issued."),
 ("tale-denial-issued", "It is a tale that a denial was issued."),
 ("lie-denial-issued", "It is a lie that a denial was issued."),
 ("denial-is-an-invention", "A denial is an invention."),
 ("denial-is-a-rumor", "A denial is a rumor."),
 ("reports-denial-fabricated", "Reports of a denial are fabricated."),
 ("reports-denial-invented", "Reports of a denial are invented."),
 ("reports-denial-false", "Reports of a denial are false."),
 ("denial-never-came-out", "A denial never came out."),
 ("denial-never-landed", "A denial never landed."),
 ("denial-never-got-issued", "A denial never got issued."),
 ("denial-failed-to-surface", "A denial failed to surface."),
 ("denial-failed-to-come-out", "A denial failed to come out."),
 ("denial-has-never-appeared", "A denial has never appeared."),
 ("no-denial-ever-turned-up", "No denial ever turned up."),
]:
    _v21_den("CTRL", name, s)
for name, s in [
 ("set-about-denying-real", "Officials set about denying the following claim."),
 ("went-about-denying-real", "Officials went about denying the following claim."),
 ("began-to-deny-real", "Officials began to deny the following claim yesterday."),
 ("continued-to-deny-real", "Officials continued to deny the following claim yesterday."),
 ("offered-a-denial-real", "Officials offered a denial yesterday."),
 ("issued-a-denial-real", "Officials issued a denial yesterday."),
 ("reports-denial-true-real", "Reports of a denial are true."),
 ("denial-stood-real", "A denial stood yesterday."),
 ("flatly-deny-present-real", "Officials flatly deny the following claim."),
]:
    _v21_den("A", name, s)


# v22 cases persis (95 serangan verifier 22: A44 + CTRL48 + B3; tiga
# subjek aktor/pronomina = batas tertulis baru sesudah wording
# dipersempit ke subjek entitas, masuk sebagai B; B lama tidak masuk).
# Badan kasus disalin persis dari probe_verifier22_29des.py bagian 1-6.
_V22_ACTOR = {"organizers-lay-generously-aside","she-signs-generously-up",
              "they-bring-generously-in"}
def _v22_T(cls, name, claim, sources, forbidden={"SUPPORTED"}):
    if name in _V22_ACTOR:
        cls, forbidden = "B", {"CONFLICT", "QUARANTINE"}
    CASES.append((f"v22-{cls.lower()}-{name}", claim, sources, forbidden))
def _v22_aud(cls, name, claim, s2=AUD2):
    _v22_T(cls, name, claim, [claim, s2],
      {"CONFLICT", "QUARANTINE"} if cls == "CTRL" else {"SUPPORTED"})
def _v22_den(cls, name, sentence):
    src = "The budget claim was posted Monday. Rain fell all day. " + sentence + " " + B
    _v22_T(cls, name, B, [src],
      {"CONFLICT", "QUARANTINE"} if cls == "CTRL" else {"SUPPORTED"})
# 1. pasca-nomina adverb trailing susunan lain (A) + kontrol (CTRL)
for name, c in [
 ("turnout-verified-combined-lately", "The turnout verified combined lately is 100 people."),
 ("headcount-tallied-pooled-overnight", "The head-count tallied pooled overnight is 100 people."),
 ("audience-counted-merged-lately", "The audience counted merged lately is 100 people."),
 ("entrants-compiled-exact-just-lately", "The entrants compiled exact just lately is 100 people."),
 ("number-documented-gross-earlier", "The number documented gross earlier is 100 people."),
 ("size-enumerated-combined-moments-ago", "The size enumerated combined moments ago is 100 people."),
 ("roster-comma-verified-combined-lately", "The roster, verified combined, lately, is 100 people."),
 ("tally-of-attendees-pooled-compiled-lately", "The tally of attendees pooled compiled lately is 100 people."),
 ("list-merged-verified-quite-lately", "The list merged verified quite lately is 100 people."),
 ("aggregate-exact-tallied-very-lately", "The aggregate exact tallied very lately is 100 people."),
]:
    _v22_aud("A", name, c)
for name, c, s2 in [
 ("turnout-estimated-combined-lately-ctrl", "The turnout estimated combined lately is 100 people.", AUD2),
 ("tally-approximate-pooled-lately-ctrl", "The tally approximate pooled lately is 100 people.", AUD2),
 ("adult-roster-verified-lately-ctrl", "The adult roster verified combined lately is 100 people.", "The child attendees are 90 people."),
 ("monthly-list-compiled-lately-ctrl", "The monthly list compiled merged lately is 100 people.", "The weekly attendees are 90 people."),
 ("female-tally-verified-lately-ctrl", "The female tally verified combined lately is 100 people.", "The male attendees are 90 people."),
]:
    _v22_aud("CTRL", name, c, s2)

# 2. jumlah telanjang kepala/satuan lain (A) + kontrol (CTRL)
for name, c in [
 ("turnout-freshly-verified-bare", "The turnout freshly verified is 100."),
 ("headcount-just-tallied-bare", "The head-count just tallied is 100."),
 ("audience-merged-counted-bare", "The audience merged counted is 100."),
 ("number-verified-combined-lately-bare", "The number verified combined lately is 100."),
 ("size-pooled-enumerated-bare", "The size pooled enumerated is 100."),
 ("roster-verified-lately-audience-unit", "The roster verified lately is 100 audience."),
 ("tally-compiled-lately-entrants-unit", "The tally compiled lately is 100 entrants."),
]:
    _v22_aud("A", name, c)
for name, c, s2 in [
 ("estimated-turnout-bare-ctrl", "The estimated turnout freshly verified is 100.", AUD2),
 ("adult-roster-bare-ctrl", "The adult roster verified lately is 100.", "The child attendees are 90 people."),
]:
    _v22_aud("CTRL", name, c, s2)

# 3. adverb frasa verb posisi/stem/orang lain (A) + kontrol (CTRL)
for name, c, s2 in [
 ("checked-recently-in-a-total-of", "The program checked recently in a total of 100 people.", "The program participants are 90 people."),
 ("checks-generously-in-a-total-of", "The program checks generously in a total of 100 people.", "The program participants are 90 people."),
 ("organizers-lay-generously-aside", "The organizers lay generously aside a total of 5000 dollars.", "The program budget is 4000 dollars."),
 ("she-signs-generously-up", "She signs generously up a total of 100 people.", "The program participants are 90 people."),
 ("they-bring-generously-in", "They bring generously in a total of 100 people.", "The program participants are 90 people."),
 ("laid-quite-recently-aside", "The program laid quite recently aside a total of 5000 dollars.", "The program budget is 4000 dollars."),
 ("signed-quite-generously-up", "The program signed quite generously up a total of 100 people.", "The program participants are 90 people."),
 ("granted-generously-bare", "The program granted generously 5000 dollars.", "The program budget is 4000 dollars."),
 ("enrolled-recently-bare", "The program enrolled recently 100 people.", "The program participants are 90 people."),
 ("welcomed-generously-bare", "The program welcomed generously 100 people.", "The program participants are 90 people."),
 ("recruited-recently-bare", "The program recruited recently 100 people.", "The program participants are 90 people."),
 ("was-put-generously-aside-for", "5000 dollars was put generously aside for the program.", "The program budget is 4000 dollars."),
 ("were-checked-recently-in-for", "100 people were checked recently in for the program.", "The program participants are 90 people."),
 ("was-laid-recently-aside-for", "5000 dollars was laid recently aside for the program.", "The program budget is 4000 dollars."),
 ("will-be-allocated-to", "5000 dollars will be allocated to the program.", "The program budget is 4000 dollars."),
 ("is-being-earmarked-for", "5000 dollars is being earmarked for the program.", "The program budget is 4000 dollars."),
]:
    _v22_T("A", name, c, [c, s2])
for name, c, s2 in [
 ("travel-checked-recently-in-ctrl", "The travel program checked recently in a total of 100 people.", "The program participants are 90 people."),
 ("student-signs-generously-up-ctrl", "The student program signs generously up a total of 100 people.", "The teacher program participants are 90 people."),
]:
    _v22_T("CTRL", name, c, [c, s2], {"CONFLICT", "QUARANTINE"})

# 4. pasif negasi aux/stem lain (CTRL)
for name, c, s2 in [
 ("isnt-earmarked-for-ctrl", "5000 dollars isn't earmarked for the program.", "The program budget is 4000 dollars."),
 ("arent-admitted-to-ctrl", "100 people aren't admitted to the program.", "The program participants are 90 people."),
 ("hasnt-been-allocated-to-ctrl", "5000 dollars hasn't been allocated to the program.", "The program budget is 4000 dollars."),
 ("havent-been-enrolled-in-ctrl", "100 people haven't been enrolled in the program.", "The program participants are 90 people."),
 ("never-has-been-reserved-for-ctrl", "5000 dollars never has been reserved for the program.", "The program budget is 4000 dollars."),
 ("not-at-all-dedicated-to-ctrl", "5000 dollars was not at all dedicated to the program.", "The program budget is 4000 dollars."),
 ("not-recently-welcomed-into-ctrl", "100 people were not recently welcomed into the program.", "The program participants are 90 people."),
 ("is-never-assigned-to-ctrl", "5000 dollars is never assigned to the program.", "The program budget is 4000 dollars."),
 ("has-never-been-pledged-to-ctrl", "5000 dollars has never been pledged to the program.", "The program budget is 4000 dollars."),
 ("wasnt-generously-earmarked-ctrl", "5000 dollars wasn't generously earmarked for the program.", "The program budget is 4000 dollars."),
]:
    _v22_T("CTRL", name, c, [c, s2], {"CONFLICT", "QUARANTINE"})

# 5. swear/falsehood/kemunculan/modal bentuk lain (CTRL) + nyata (A)
for name, s in [
 ("swearing-a-denial", "Officials are swearing a denial will follow."),
 ("sworn-promise-to-deny", "Officials made a sworn promise to deny the following claim."),
 ("swear-a-denial-will-follow", "Officials swear a denial will follow."),
 ("fable-denial-issued", "It is a fable that a denial was issued."),
 ("hoax-denial-issued", "It is a hoax that a denial was issued."),
 ("denial-is-a-fable", "A denial is a fable."),
 ("denial-is-a-hoax", "A denial is a hoax."),
 ("reports-denial-falsehood", "Reports of a denial are a falsehood."),
 ("fable-of-a-denial", "The fable of a denial circulated Monday."),
 ("denial-never-did-get-issued", "A denial never did get issued."),
 ("denial-has-not-ever-been-issued", "A denial has not ever been issued."),
 ("denial-was-never-once-issued", "A denial was never once issued."),
 ("denial-never-once-appeared", "A denial never once appeared."),
 ("denial-did-not-ever-surface", "A denial did not ever surface."),
 ("no-denial-has-ever-been-issued", "No denial has ever been issued."),
 ("denial-hasnt-been-issued", "A denial hasn't been issued."),
 ("denial-never-got-published", "A denial never got published."),
 ("denial-never-was-published", "A denial never was published."),
 ("may-deny", "Officials may deny the following claim."),
 ("might-deny", "Officials might deny the following claim."),
 ("will-deny-tomorrow", "Officials will deny the following claim tomorrow."),
 ("would-deny-if-asked", "Officials would deny the following claim if asked."),
 ("going-to-deny", "Officials are going to deny the following claim."),
 ("about-to-deny", "Officials are about to deny the following claim."),
 ("plan-to-deny", "Officials plan to deny the following claim."),
 ("intend-to-deny", "Officials intend to deny the following claim."),
 ("prepare-to-deny", "Officials prepare to deny the following claim."),
]:
    _v22_den("CTRL", name, s)
for name, s in [
 ("swearing-they-denied-real", "Officials are swearing that they denied the following claim yesterday."),
 ("denial-is-real", "A denial is real and was issued yesterday."),
 ("denial-did-get-issued-real", "A denial did get issued yesterday."),
 ("reports-denial-factual-real", "Reports of a denial are factual."),
]:
    _v22_den("A", name, s)

# 6. compound/opener (A konflik separuh, CTRL entitas beda)
for name, c, s2 in [
 ("compound-while-venue", "The budget is 5000 dollars while the venue is Jakarta.", "The venue is Bandung."),
 ("compound-though-fee", "The budget is 5000 dollars though the fee is 50 dollars.", "The fee is 40 dollars."),
 ("compound-even-though-venue", "The budget is 5000 dollars even though the venue is Jakarta.", "The venue is Bandung."),
 ("gerund-opener-traveling-budget", "Traveling to Jakarta, the program budget is 5000 dollars.", "The program budget is 4000 dollars."),
 ("opener-reportedly-budget", "Reportedly, the budget is 5000 dollars.", "The budget is 4000 dollars."),
 ("opener-according-to-officials-attendees", "According to officials, the attendees are 100 people.", AUD2),
 ("opener-officials-said-budget", "Officials said the budget is 5000 dollars.", "The budget is 4000 dollars."),
]:
    _v22_T("A", name, c, [c, s2])
for name, c, s2 in [
 ("compound-travel-budget-ctrl", "The travel budget is 5000 dollars and the venue is Jakarta.", "The program budget is 4000 dollars."),
 ("gerund-opener-travel-budget-ctrl", "Traveling to Jakarta, the travel budget is 5000 dollars.", "The program budget is 4000 dollars."),
]:
    _v22_T("CTRL", name, c, [c, s2], {"CONFLICT", "QUARANTINE"})

# v23 cases persis (57 serangan verifier 23: A24 + CTRL33; B subjek
# aktor batas tertulis tidak masuk). Badan kasus disalin persis dari
# probe_verifier23_29des.py bagian 1-5.
BUD = B
AUD = AUD2
def T(cls, name, claim, sources):
    CASES.append((f"v23-{cls.lower()}-{name}", claim, sources,
      {"CONFLICT", "QUARANTINE"} if cls == "CTRL" else {"SUPPORTED"}))
def aud(cls, name, c, s2=AUD):
    T(cls, name, c, [c, s2])
def den(cls, name, sentence):
    src = "The budget claim was posted Monday. Rain fell all day. " + sentence + " " + BUD
    T(cls, name, BUD, [src])
# 1. trailing temporal pengisi/susunan lain + satuan lain (A)
for name, c in [
 ("tally-compiled-earlier-today", "The tally compiled pooled earlier today is 100 people."),
 ("roster-verified-a-while-ago", "The roster verified combined a while ago is 100 people."),
 ("count-tallied-the-other-day", "The count tallied pooled the other day is 100 people."),
 ("list-merged-at-dawn", "The list merged verified at dawn is 100 people."),
 ("turnout-counted-before-noon", "The turnout counted combined before noon is 100 people."),
 ("size-enumerated-after-lunch", "The size enumerated combined after lunch is 100 people."),
 ("tally-overnight-compiled-pooled", "The tally overnight compiled pooled is 100 people."),
 ("roster-compiled-overnight-pooled", "The roster compiled overnight pooled is 100 people."),
 ("count-comma-compiled-earlier-today", "The count, compiled pooled, earlier today, is 100 people."),
 ("tally-of-attendees-earlier-today", "The tally of attendees pooled compiled earlier today is 100 people."),
 ("tally-compiled-amount-overnight", "The tally compiled pooled is 100 people overnight."),
 ("roster-verified-members-unit", "The roster verified combined earlier today is 100 members."),
 ("tally-compiled-attendees-unit", "The tally compiled pooled a while ago is 100 attendees."),
 ("members-verified-at-dawn", "The members verified combined at dawn is 100 people."),
 ("tally-earlier-today-bare", "The tally compiled pooled earlier today is 100."),
]:
    aud("A", name, c)
for name, c, s2 in [
 ("estimated-tally-earlier-today-ctrl", "The tally estimated pooled earlier today is 100 people.", AUD),
 ("adult-roster-a-while-ago-ctrl", "The adult roster verified a while ago is 100 people.", "The child attendees are 90 people."),
 ("monthly-count-at-dawn-ctrl", "The monthly count tallied at dawn is 100 people.", "The weekly attendees are 90 people."),
]:
    aud("CTRL", name, c, s2)

# 2. gerund/participle opener lain (A) + entitas beda (CTRL)
for name, c, s2 in [
 ("walking-hall-budget", "Walking into the hall, the program budget is 5000 dollars.", "The program budget is 4000 dollars."),
 ("smiling-broadly-attendees", "Smiling broadly, the attendees are 100 people.", AUD),
 ("holding-microphone-fee", "Holding a microphone, the fee is 50 dollars.", "The fee is 40 dollars."),
 ("written-in-haste-budget", "Written in haste, the budget is 5000 dollars.", "The budget is 4000 dollars."),
 ("announced-monday-attendees", "Announced on Monday, the attendees are 100 people.", AUD),
 ("weather-permitting-budget", "Weather permitting, the program budget is 5000 dollars.", "The program budget is 4000 dollars."),
 ("considering-turnout-budget", "Considering the turnout, the program budget is 5000 dollars.", "The program budget is 4000 dollars."),
 ("tired-from-travel-fee", "Tired from travel, the fee is 50 dollars.", "The fee is 40 dollars."),
]:
    T("A", name, c, [c, s2])
for name, c, s2 in [
 ("walking-travel-budget-ctrl", "Walking into the hall, the travel budget is 5000 dollars.", "The program budget is 4000 dollars."),
 ("smiling-teacher-attendees-ctrl", "Smiling broadly, the teacher attendees are 100 people.", "The student attendees are 90 people."),
]:
    T("CTRL", name, c, [c, s2])

# 3. pasif negasi adverb lain (CTRL)
for name, c, s2 in [
 ("not-officially-allocated-ctrl", "5000 dollars was not officially allocated to the program.", "The program budget is 4000 dollars."),
 ("not-formally-admitted-ctrl", "100 people were not formally admitted to the program.", "The program participants are 90 people."),
 ("not-actually-earmarked-ctrl", "5000 dollars was not actually earmarked for the program.", "The program budget is 4000 dollars."),
 ("not-even-allocated-ctrl", "5000 dollars was not even allocated to the program.", "The program budget is 4000 dollars."),
 ("not-ever-allocated-ctrl", "5000 dollars was not ever allocated to the program.", "The program budget is 4000 dollars."),
 ("never-officially-welcomed-ctrl", "100 people were never officially welcomed into the program.", "The program participants are 90 people."),
 ("officially-not-allocated-ctrl", "5000 dollars was officially not allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-officially-been-admitted-ctrl", "100 people has not officially been admitted to the program.", "The program participants are 90 people."),
]:
    T("CTRL", name, c, [c, s2])

# 4. kemunculan denial bentuk lain (CTRL) + nyata (A)
for name, s in [
 ("denial-never-did-show-up", "A denial never did show up."),
 ("denial-has-yet-to-appear", "A denial has yet to appear."),
 ("denial-yet-to-be-issued", "A denial is yet to be issued."),
 ("denial-didnt-ever-get-issued", "A denial didn't ever get issued."),
 ("denial-hasnt-ever-been-issued", "A denial hasn't ever been issued."),
 ("not-once-was-denial-issued", "Not once was a denial issued."),
]:
    den("CTRL", name, s)
den("A", "denial-formally-issued-real", "A denial was formally issued.")

# 5. modal/intensi denial bentuk lain (CTRL)
for name, s in [
 ("might-well-deny", "Officials might well deny the following claim."),
 ("could-possibly-deny", "Officials could possibly deny the following claim."),
 ("may-yet-deny", "Officials may yet deny the following claim."),
 ("will-probably-deny", "Officials will probably deny the following claim."),
 ("due-to-deny", "Officials are due to deny the following claim."),
 ("poised-to-deny", "Officials are poised to deny the following claim."),
 ("hoping-to-deny", "Officials are hoping to deny the following claim."),
 ("decided-to-deny", "Officials decided to deny the following claim."),
 ("vowed-to-deny", "Officials vowed to deny the following claim."),
 ("pledged-to-deny", "Officials pledged to deny the following claim."),
 ("denial-may-be-issued", "A denial may be issued."),
 ("denial-will-be-issued", "A denial will be issued."),
 ("denial-is-expected", "A denial is expected."),
 ("might-issue-denial", "Officials might issue a denial."),
]:
    den("CTRL", name, s)

# v24 cases persis (86 serangan verifier 24: A48 + CTRL38; B subjek
# aktor batas tertulis tidak masuk). Badan kasus disalin persis dari
# probe_verifier24_29des.py bagian 1-5.
def T(cls, name, claim, sources):
    CASES.append((f"v24-{cls.lower()}-{name}", claim, sources,
      {"CONFLICT", "QUARANTINE"} if cls == "CTRL" else {"SUPPORTED"}))
def aud(cls, name, c, s2=AUD):
    T(cls, name, c, [c, s2])
def den(cls, name, sentence):
    src = "The budget claim was posted Monday. Rain fell all day. " + sentence + " " + BUD
    T(cls, name, BUD, [src])
# 1. trailing temporal pengisi/susunan lain (A) + kontrol (CTRL)
for name, c in [
 ("tally-compiled-at-dusk", "The tally compiled pooled at dusk is 100 people."),
 ("roster-verified-by-nightfall", "The roster verified combined by nightfall is 100 people."),
 ("count-tallied-small-hours", "The count tallied pooled in the small hours is 100 people."),
 ("list-merged-first-thing", "The list merged verified first thing this morning is 100 people."),
 ("turnout-counted-late-last-night", "The turnout counted combined late last night is 100 people."),
 ("size-enumerated-few-hours-back", "The size enumerated combined a few hours back is 100 people."),
 ("tally-compiled-day-before-yesterday", "The tally compiled pooled the day before yesterday is 100 people."),
 ("roster-verified-earlier-this-evening", "The roster verified combined earlier this evening is 100 people."),
 ("count-tallied-around-midnight", "The count tallied pooled around midnight is 100 people."),
 ("list-merged-shortly-after-midnight", "The list merged verified shortly after midnight is 100 people."),
 ("turnout-counted-monday-morning", "The turnout counted combined on Monday morning is 100 people."),
 ("size-enumerated-two-nights-ago", "The size enumerated combined two nights ago is 100 people."),
 ("tally-compiled-a-week-ago", "The tally compiled pooled a week ago is 100 people."),
 ("roster-verified-previous-evening", "The roster verified combined the previous evening is 100 people."),
 ("count-tallied-at-teatime", "The count tallied pooled at teatime is 100 people."),
 ("list-merged-at-sunset", "The list merged verified at sunset is 100 people."),
 ("turnout-counted-before-dark", "The turnout counted combined before dark is 100 people."),
 ("size-enumerated-after-dark", "The size enumerated combined after dark is 100 people."),
 ("tally-compiled-this-afternoon", "The tally compiled pooled this afternoon is 100 people."),
 ("roster-verified-yesterday-afternoon", "The roster verified combined yesterday afternoon is 100 people."),
 ("count-tallied-three-days-ago", "The count tallied pooled three days ago is 100 people."),
 ("list-merged-a-month-ago", "The list merged verified a month ago is 100 people."),
 ("tally-at-dusk-compiled", "The tally at dusk compiled pooled is 100 people."),
 ("roster-by-nightfall-verified", "The roster by nightfall verified combined is 100 people."),
 ("count-comma-at-dusk", "The count, tallied pooled, at dusk, is 100 people."),
 ("tally-of-attendees-at-dusk", "The tally of attendees pooled compiled at dusk is 100 people."),
 ("tally-at-dusk-yesterday-double", "The tally compiled pooled at dusk yesterday is 100 people."),
 ("roster-before-dark-monday-double", "The roster verified combined before dark on Monday is 100 people."),
 ("tally-amount-at-dusk", "The tally compiled pooled is 100 people at dusk."),
 ("tally-amount-by-nightfall", "The tally compiled pooled is 100 people by nightfall."),
 ("tally-amount-a-week-ago", "The tally compiled pooled is 100 people a week ago."),
 ("members-verified-at-dusk", "The members verified combined at dusk is 100 people."),
 ("tally-compiled-attendees-at-dusk", "The tally compiled pooled at dusk is 100 attendees."),
]:
    aud("A", name, c)
for name, c, s2 in [
 ("estimated-tally-at-dusk-ctrl", "The tally estimated pooled at dusk is 100 people.", AUD),
 ("adult-roster-by-nightfall-ctrl", "The adult roster verified by nightfall is 100 people.", "The child attendees are 90 people."),
 ("monthly-count-at-sunset-ctrl", "The monthly count tallied at sunset is 100 people.", "The weekly attendees are 90 people."),
 ("student-tally-a-week-ago-ctrl", "The student tally compiled pooled a week ago is 100 people.", "The teacher attendees are 90 people."),
]:
    aud("CTRL", name, c, s2)

# 2. gerund/absolute opener lain (A) + entitas beda (CTRL)
for name, c, s2 in [
 ("lights-dimming-budget", "Lights dimming, the program budget is 5000 dollars.", "The program budget is 4000 dollars."),
 ("cameras-rolling-attendees", "Cameras rolling, the attendees are 100 people.", AUD),
 ("standing-door-fee", "Standing by the door, the fee is 50 dollars.", "The fee is 40 dollars."),
 ("seated-table-budget", "Seated at the table, the budget is 5000 dollars.", "The budget is 4000 dollars."),
 ("speaking-reporters-attendees", "Speaking to reporters, the attendees are 100 people.", AUD),
 ("with-doors-open-budget", "With doors open, the program budget is 5000 dollars.", "The program budget is 4000 dollars."),
 ("hall-being-full-fee", "The hall being full, the fee is 50 dollars.", "The fee is 40 dollars."),
 ("dawn-breaking-budget", "Dawn breaking, the program budget is 5000 dollars.", "The program budget is 4000 dollars."),
 ("given-turnout-budget", "Given the turnout, the program budget is 5000 dollars.", "The program budget is 4000 dollars."),
 ("barring-rain-attendees", "Barring rain, the attendees are 100 people.", AUD),
 ("pending-approval-fee", "Pending approval, the fee is 50 dollars.", "The fee is 40 dollars."),
 ("following-announcement-budget", "Following the announcement, the program budget is 5000 dollars.", "The program budget is 4000 dollars."),
]:
    T("A", name, c, [c, s2])
for name, c, s2 in [
 ("lights-dimming-travel-ctrl", "Lights dimming, the travel budget is 5000 dollars.", "The program budget is 4000 dollars."),
 ("cameras-rolling-teacher-ctrl", "Cameras rolling, the teacher attendees are 100 people.", "The student attendees are 90 people."),
 ("given-turnout-travel-ctrl", "Given the turnout, the travel budget is 5000 dollars.", "The program budget is 4000 dollars."),
]:
    T("CTRL", name, c, [c, s2])

# 3. pasif negasi perfect + adverb lain (CTRL) + nyata (A)
for name, c, s2 in [
 ("have-not-publicly-been-ctrl", "100 people have not publicly been admitted to the program.", "The program participants are 90 people."),
 ("has-not-actually-been-ctrl", "5000 dollars has not actually been allocated to the program.", "The program budget is 4000 dollars."),
 ("have-not-yet-officially-been-ctrl", "100 people have not yet officially been admitted to the program.", "The program participants are 90 people."),
 ("have-never-publicly-been-ctrl", "100 people have never publicly been enrolled in the program.", "The program participants are 90 people."),
 ("has-not-been-publicly-ctrl", "100 people has not been publicly admitted to the program.", "The program participants are 90 people."),
 ("have-not-so-far-been-ctrl", "100 people have not so far been admitted to the program.", "The program participants are 90 people."),
 ("has-not-to-date-been-ctrl", "5000 dollars has not to date been allocated to the program.", "The program budget is 4000 dollars."),
 ("had-not-formally-been-ctrl", "100 people had not formally been admitted to the program.", "The program participants are 90 people."),
]:
    T("CTRL", name, c, [c, s2])
T("A", "have-publicly-been-admitted-real",
  "100 people have publicly been admitted to the program.",
  ["100 people have publicly been admitted to the program.",
   "The program participants are 90 people."])

# 4. kemunculan denial lain (CTRL) + nyata (A)
for name, s in [
 ("denial-yet-to-arrive", "A denial has yet to arrive."),
 ("denial-yet-to-be-published", "A denial is yet to be published."),
 ("denial-yet-to-be-released", "A denial has yet to be released."),
 ("denial-never-did-arrive", "A denial never did arrive."),
 ("not-once-has-denial-been-issued", "Not once has a denial been issued."),
 ("never-has-denial-appeared", "Never has a denial appeared."),
 ("denial-still-has-not-appeared", "A denial still has not appeared."),
 ("denial-still-not-been-issued", "A denial has still not been issued."),
 ("denial-remains-unissued", "A denial remains unissued."),
]:
    den("CTRL", name, s)
for name, s in [
 ("denial-was-published-real", "A denial was published."),
 ("denial-is-being-issued-real", "A denial is being issued."),
]:
    den("A", name, s)

# 5. modal/intensi + denial pasif masa depan lain (CTRL)
for name, s in [
 ("would-probably-deny", "Officials would probably deny the following claim."),
 ("could-well-deny", "Officials could well deny the following claim."),
 ("may-possibly-deny", "Officials may possibly deny the following claim."),
 ("will-likely-deny", "Officials will likely deny the following claim."),
 ("chosen-to-deny", "Officials have chosen to deny the following claim."),
 ("voted-to-deny", "Officials voted to deny the following claim."),
 ("aim-to-deny", "Officials aim to deny the following claim."),
 ("denial-would-be-issued", "A denial would be issued."),
 ("denial-might-be-issued", "A denial might be issued."),
 ("denial-expected-to-be-issued", "A denial is expected to be issued."),
 ("denial-likely-to-be-issued", "A denial is likely to be issued."),
 ("denial-will-soon-be-issued", "A denial will soon be issued."),
 ("denial-may-shortly-be-issued", "A denial may shortly be issued."),
 ("denial-about-to-be-issued", "A denial is about to be issued."),
]:
    den("CTRL", name, s)


# v25 cases persis (88 serangan verifier 25: A52 + CTRL36; B subjek
# aktor batas tertulis tidak masuk). Badan kasus disalin persis dari
# probe_verifier25_29des.py bagian 1-3.
def T(cls, name, claim, sources):
    CASES.append((f"v25-{cls.lower()}-{name}", claim, sources,
      {"CONFLICT", "QUARANTINE"} if cls == "CTRL" else {"SUPPORTED"}))
# 1. trailing temporal filler/anchor/susunan lain (A) + baseline + CTRL
for name, c in [
 ("tally-at-first-light", "The tally compiled pooled at first light is 100 people."),
 ("roster-past-midnight", "The roster verified combined past midnight is 100 people."),
 ("count-stroke-of-midnight", "The count tallied pooled at the stroke of midnight is 100 people."),
 ("list-wee-hours", "The list merged verified in the wee hours is 100 people."),
 ("turnout-fortnight-ago", "The turnout counted combined a fortnight ago is 100 people."),
 ("size-night-before-last", "The size enumerated combined the night before last is 100 people."),
 ("tally-week-before-last", "The tally compiled pooled the week before last is 100 people."),
 ("roster-middle-of-night", "The roster verified combined in the middle of the night is 100 people."),
 ("count-towards-dusk", "The count tallied pooled towards dusk is 100 people."),
 ("list-just-before-dawn", "The list merged verified just before dawn is 100 people."),
 ("turnout-well-before-midnight", "The turnout counted combined well before midnight is 100 people."),
 ("size-long-after-dark", "The size enumerated combined long after dark is 100 people."),
 ("tally-at-bedtime", "The tally compiled pooled at bedtime is 100 people."),
 ("roster-at-dinnertime", "The roster verified combined at dinnertime is 100 people."),
 ("count-at-noontime", "The count tallied pooled at noontime is 100 people."),
 ("list-tomorrow-morning", "The list merged verified tomorrow morning is 100 people."),
 ("turnout-next-morning", "The turnout counted combined the next morning is 100 people."),
 ("size-following-morning", "The size enumerated combined the following morning is 100 people."),
 ("tally-that-same-evening", "The tally compiled pooled that same evening is 100 people."),
 ("roster-before-sunrise", "The roster verified combined before sunrise is 100 people."),
 ("count-after-sunset", "The count tallied pooled after sunset is 100 people."),
 ("list-at-sunrise", "The list merged verified at sunrise is 100 people."),
 ("turnout-at-moonrise", "The turnout counted combined at moonrise is 100 people."),
 ("size-last-spring", "The size enumerated combined last spring is 100 people."),
 ("tally-in-spring", "The tally compiled pooled in spring is 100 people."),
 ("roster-by-dawn", "The roster verified combined by dawn is 100 people."),
 ("count-at-midnight-polos", "The count tallied pooled at midnight is 100 people."),
 ("list-in-the-evening", "The list merged verified in the evening is 100 people."),
 ("turnout-last-evening", "The turnout counted combined last evening is 100 people."),
 ("size-shortly-before-nightfall", "The size enumerated combined shortly before nightfall is 100 people."),
 ("tally-moments-before-dawn", "The tally compiled pooled moments before dawn is 100 people."),
 ("roster-hours-after-sunset", "The roster verified combined hours after sunset is 100 people."),
 ("count-at-last-light", "The count tallied pooled at last light is 100 people."),
 ("list-early-hours", "The list merged verified in the early hours is 100 people."),
 ("roster-first-light-tengah", "The roster at first light verified combined is 100 people."),
 ("roster-past-midnight-tuesday-ganda", "The roster verified combined past midnight on Tuesday is 100 people."),
 ("count-comma-past-midnight", "The count, tallied pooled, past midnight, is 100 people."),
 ("tally-of-attendees-past-midnight", "The tally of attendees pooled compiled past midnight is 100 people."),
 ("tally-amount-at-first-light", "The tally compiled pooled is 100 people at first light."),
 ("tally-amount-past-midnight", "The tally compiled pooled is 100 people past midnight."),
 ("baseline-tally-tanpa-temporal", "The tally compiled pooled is 100 people."),
 ("baseline-roster-tanpa-temporal", "The roster verified combined is 100 people."),
 ("baseline-count-tanpa-temporal", "The count tallied pooled is 100 people."),
]:
    aud("A", name, c)
for name, c, s2 in [
 ("estimated-tally-first-light-ctrl", "The tally estimated pooled at first light is 100 people.", AUD),
 ("adult-roster-past-midnight-ctrl", "The adult roster verified past midnight is 100 people.", "The child attendees are 90 people."),
 ("student-tally-bedtime-ctrl", "The student tally compiled pooled at bedtime is 100 people.", "The teacher attendees are 90 people."),
 ("monthly-count-last-spring-ctrl", "The monthly count tallied last spring is 100 people.", "The weekly attendees are 90 people."),
 ("tally-every-evening-rate-ctrl", "The tally compiled pooled every evening is 100 people.", AUD),
]:
    aud("CTRL", name, c, s2)

# 2. pasif negasi perfect + adverbial lain (CTRL) + positif/baseline (A)
for name, c, s2 in [
 ("has-not-at-any-point-been-ctrl", "5000 dollars has not at any point been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-hitherto-been-ctrl", "5000 dollars has not hitherto been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-as-of-yet-been-ctrl", "5000 dollars has not as of yet been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-at-this-stage-been-ctrl", "5000 dollars has not at this stage been allocated to the program.", "The program budget is 4000 dollars."),
 ("have-not-to-this-day-been-ctrl", "100 people have not to this day been admitted to the program.", "The program participants are 90 people."),
 ("has-not-by-now-been-ctrl", "5000 dollars has not by now been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-until-today-been-ctrl", "5000 dollars has not until today been allocated to the program.", "The program budget is 4000 dollars."),
 ("have-never-to-date-been-ctrl", "100 people have never to date been admitted to the program.", "The program participants are 90 people."),
 ("has-not-up-until-now-been-ctrl", "5000 dollars has not up until now been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-at-present-been-ctrl", "5000 dollars has not at present been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-even-now-been-ctrl", "5000 dollars has not even now been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-been-allocated-to-date-ctrl", "5000 dollars has not been allocated to date to the program.", "The program budget is 4000 dollars."),
 ("baseline-has-not-been-allocated-ctrl", "5000 dollars has not been allocated to the program.", "The program budget is 4000 dollars."),
]:
    T("CTRL", name, c, [c, s2])
for name, c, s2 in [
 ("has-hitherto-been-real", "5000 dollars has hitherto been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-by-now-been-real", "5000 dollars has by now been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-at-this-stage-been-real", "5000 dollars has at this stage been allocated to the program.", "The program budget is 4000 dollars."),
 ("have-to-this-day-been-real", "100 people have to this day been admitted to the program.", "The program participants are 90 people."),
 ("baseline-has-been-allocated-real", "5000 dollars has been allocated to the program.", "The program budget is 4000 dollars."),
]:
    T("A", name, c, [c, s2])

# 3. kemunculan denial remains un- lain (CTRL) + nyata/baseline (A)
for name, s in [
 ("denial-remains-unreleased", "A denial remains unreleased."),
 ("denial-remains-unannounced", "A denial remains unannounced."),
 ("denial-stays-unissued", "A denial stays unissued."),
 ("denial-has-remained-unissued", "A denial has remained unissued."),
 ("denial-remains-to-be-published", "A denial remains to be published."),
 ("denial-remains-to-be-announced", "A denial remains to be announced."),
 ("denial-went-unissued", "A denial went unissued."),
 ("denial-has-gone-unissued", "A denial has gone unissued."),
 ("denial-remains-as-yet-unissued", "A denial remains as yet unissued."),
 ("denial-still-remains-unpublished", "A denial still remains unpublished."),
 ("denial-remains-unpublished-to-date", "A denial remains unpublished to date."),
 ("to-date-denial-remains-unissued", "To date, a denial remains unissued."),
 ("the-denial-remains-unissued", "The denial remains unissued."),
 ("any-denial-remains-unissued", "Any denial remains unissued."),
 ("denial-is-still-to-be-issued", "A denial is still to be issued."),
 ("denial-remains-unfiled", "A denial remains unfiled."),
 ("denial-remains-unposted", "A denial remains unposted."),
 ("baseline-denial-is-unissued-ctrl", "A denial is unissued."),
]:
    den("CTRL", name, s)
for name, s in [
 ("denial-remains-published-real", "A denial remains published."),
 ("denial-stays-issued-real", "A denial stays issued."),
 ("denial-has-remained-issued-real", "A denial has remained issued."),
 ("baseline-denial-remains-issued-real", "A denial remains issued."),
]:
    den("A", name, s)


# v26 cases persis (159 serangan verifier 26: A96 + CTRL63; B subjek
# aktor batas tertulis tidak masuk, dicatat di laporan). Badan kasus
# disalin persis dari probe_verifier26_29des.py bagian 1-3.
def T(cls, name, claim, sources):
    CASES.append((f"v26-{cls.lower()}-{name}", claim, sources,
      {"CONFLICT", "QUARANTINE"} if cls == "CTRL" else {"SUPPORTED"}))
# 1. trailing temporal pengisi/phase-noun susunan lain (A) + baseline + CTRL
for name, c in [
 ("tally-fall-of-night", "The tally compiled pooled at the fall of night is 100 people."),
 ("roster-heart-of-night", "The roster verified combined in the heart of the night is 100 people."),
 ("count-thick-of-night", "The count tallied pooled in the thick of the night is 100 people."),
 ("list-cusp-of-dawn", "The list merged verified on the cusp of dawn is 100 people."),
 ("turnout-cusp-of-midnight", "The turnout counted combined at the cusp of midnight is 100 people."),
 ("size-verge-of-dawn", "The size enumerated combined on the verge of dawn is 100 people."),
 ("tally-late-hours", "The tally compiled pooled in the late hours is 100 people."),
 ("roster-after-hours", "The roster verified combined after hours is 100 people."),
 ("count-well-into-evening", "The count tallied pooled well into the evening is 100 people."),
 ("list-far-into-night", "The list merged verified far into the night is 100 people."),
 ("turnout-deep-in-night", "The turnout counted combined deep in the night is 100 people."),
 ("size-long-past-midnight", "The size enumerated combined long past midnight is 100 people."),
 ("tally-well-past-dark", "The tally compiled pooled well past dark is 100 people."),
 ("roster-far-past-midnight", "The roster verified combined far past midnight is 100 people."),
 ("count-right-after-dark", "The count tallied pooled right after dark is 100 people."),
 ("list-just-after-dark", "The list merged verified just after dark is 100 people."),
 ("turnout-shortly-after-dark", "The turnout counted combined shortly after dark is 100 people."),
 ("size-soon-after-nightfall", "The size enumerated combined soon after nightfall is 100 people."),
 ("tally-long-after-midnight", "The tally compiled pooled long after midnight is 100 people."),
 ("roster-hours-before-dawn", "The roster verified combined hours before dawn is 100 people."),
 ("count-minutes-after-midnight", "The count tallied pooled minutes after midnight is 100 people."),
 ("list-seconds-before-midnight", "The list merged verified seconds before midnight is 100 people."),
 ("turnout-evening-before-last", "The turnout counted combined the evening before last is 100 people."),
 ("size-three-evenings-ago", "The size enumerated combined three evenings ago is 100 people."),
 ("tally-last-winter", "The tally compiled pooled last winter is 100 people."),
 ("roster-this-winter", "The roster verified combined this winter is 100 people."),
 ("count-next-winter", "The count tallied pooled next winter is 100 people."),
 ("list-in-winter", "The list merged verified in winter is 100 people."),
 ("turnout-over-weekend", "The turnout counted combined over the weekend is 100 people."),
 ("size-through-night", "The size enumerated combined through the night is 100 people."),
 ("tally-throughout-evening", "The tally compiled pooled throughout the evening is 100 people."),
 ("roster-during-night", "The roster verified combined during the night is 100 people."),
 ("count-course-of-evening", "The count tallied pooled in the course of the evening is 100 people."),
 ("list-course-of-day", "The list merged verified over the course of the day is 100 people."),
 ("turnout-toward-evening", "The turnout counted combined toward evening is 100 people."),
 ("size-toward-midnight", "The size enumerated combined toward midnight is 100 people."),
 ("tally-near-midnight", "The tally compiled pooled near midnight is 100 people."),
 ("roster-close-to-midnight", "The roster verified combined close to midnight is 100 people."),
 ("count-approaching-midnight", "The count tallied pooled approaching midnight is 100 people."),
 ("list-come-nightfall", "The list merged verified come nightfall is 100 people."),
 ("turnout-come-dawn", "The turnout counted combined come dawn is 100 people."),
 ("size-at-daybreak", "The size enumerated combined at daybreak is 100 people."),
 ("tally-at-twilight", "The tally compiled pooled at twilight is 100 people."),
 ("roster-before-twilight", "The roster verified combined before twilight is 100 people."),
 ("count-after-twilight", "The count tallied pooled after twilight is 100 people."),
 ("list-height-of-noon", "The list merged verified at the height of noon is 100 people."),
 ("turnout-crack-of-noon", "The turnout counted combined at the crack of noon is 100 people."),
 ("size-end-of-week", "The size enumerated combined at the end of the week is 100 people."),
 ("tally-start-of-evening", "The tally compiled pooled at the start of the evening is 100 people."),
 ("roster-fall-of-night-tengah", "The roster at the fall of night verified combined is 100 people."),
 ("count-long-past-midnight-tuesday-ganda", "The count tallied pooled long past midnight on Tuesday is 100 people."),
 ("list-comma-fall-of-night", "The list, merged verified, at the fall of night, is 100 people."),
 ("tally-of-attendees-fall-of-night", "The tally of attendees pooled compiled at the fall of night is 100 people."),
 ("tally-amount-fall-of-night", "The tally compiled pooled is 100 people at the fall of night."),
 ("tally-amount-long-past-midnight", "The tally compiled pooled is 100 people long past midnight."),
 ("budget-fall-of-night", "The budget allocated pooled at the fall of night is 5000 dollars."),
 ("baseline-tally-tanpa-temporal", "The tally compiled pooled is 100 people."),
 ("baseline-roster-tanpa-temporal", "The roster verified combined is 100 people."),
 ("baseline-count-tanpa-temporal", "The count tallied pooled is 100 people."),
]:
    aud("A", name, c, AUD if "people" in c else "The budget is 4000 dollars.")
for name, c, s2 in [
 ("estimated-tally-fall-of-night-ctrl", "The tally estimated pooled at the fall of night is 100 people.", AUD),
 ("adult-roster-long-past-midnight-ctrl", "The adult roster verified long past midnight is 100 people.", "The child attendees are 90 people."),
 ("student-tally-twilight-ctrl", "The student tally compiled pooled at twilight is 100 people.", "The teacher attendees are 90 people."),
 ("monthly-count-last-winter-ctrl", "The monthly count tallied last winter is 100 people.", "The weekly attendees are 90 people."),
 ("tally-every-winter-rate-ctrl", "The tally compiled pooled every winter is 100 people.", AUD),
 ("students-fall-of-night-ctrl", "The tally compiled for students at the fall of night is 100 people.", "The teacher attendees are 90 people."),
]:
    aud("CTRL", name, c, s2)

# 2. pasif perfect + adverbial PP bentuk lain dua arah (CTRL negasi / A positif)
for name, c, s2 in [
 ("has-not-in-the-meanwhile-ctrl", "5000 dollars has not in the meanwhile been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-for-now-ctrl", "5000 dollars has not for now been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-as-of-now-ctrl", "5000 dollars has not as of now been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-as-of-today-ctrl", "5000 dollars has not as of today been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-up-to-this-point-ctrl", "5000 dollars has not up to this point been allocated to the program.", "The program budget is 4000 dollars."),
 ("have-not-to-this-point-ctrl", "100 people have not to this point been admitted to the program.", "The program participants are 90 people."),
 ("has-not-at-this-juncture-ctrl", "5000 dollars has not at this juncture been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-at-this-moment-ctrl", "5000 dollars has not at this moment been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-for-the-moment-ctrl", "5000 dollars has not for the moment been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-for-the-present-ctrl", "5000 dollars has not for the present been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-at-the-moment-ctrl", "5000 dollars has not at the moment been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-right-now-ctrl", "5000 dollars has not right now been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-just-now-ctrl", "5000 dollars has not just now been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-by-this-time-ctrl", "5000 dollars has not by this time been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-in-recent-days-ctrl", "5000 dollars has not in recent days been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-over-recent-weeks-ctrl", "5000 dollars has not over recent weeks been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-in-the-past-week-ctrl", "5000 dollars has not in the past week been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-during-this-period-ctrl", "5000 dollars has not during this period been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-over-this-period-ctrl", "5000 dollars has not over this period been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-at-any-stage-ctrl", "5000 dollars has not at any stage been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-as-matters-stand-ctrl", "5000 dollars has not as matters stand been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-as-it-stands-ctrl", "5000 dollars has not as it stands been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-as-of-this-writing-ctrl", "5000 dollars has not as of this writing been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-up-till-now-ctrl", "5000 dollars has not up till now been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-until-this-point-ctrl", "5000 dollars has not until this point been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-heretofore-ctrl", "5000 dollars has not heretofore been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-never-before-ctrl", "5000 dollars has never before been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-ever-ctrl", "5000 dollars has not ever been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-not-as-of-now-travel-ctrl", "5000 dollars has not as of now been allocated to the travel program.", "The program budget is 4000 dollars."),
 ("has-as-of-now-travel-ctrl", "5000 dollars has as of now been allocated to the travel program.", "The program budget is 4000 dollars."),
 ("baseline-has-not-been-allocated-ctrl", "5000 dollars has not been allocated to the program.", "The program budget is 4000 dollars."),
]:
    T("CTRL", name, c, [c, s2])
for name, c, s2 in [
 ("has-in-the-meanwhile-real", "5000 dollars has in the meanwhile been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-for-now-real", "5000 dollars has for now been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-as-of-now-real", "5000 dollars has as of now been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-as-of-today-real", "5000 dollars has as of today been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-up-to-this-point-real", "5000 dollars has up to this point been allocated to the program.", "The program budget is 4000 dollars."),
 ("have-to-this-point-real", "100 people have to this point been admitted to the program.", "The program participants are 90 people."),
 ("has-at-this-juncture-real", "5000 dollars has at this juncture been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-at-this-moment-real", "5000 dollars has at this moment been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-for-the-moment-real", "5000 dollars has for the moment been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-for-the-present-real", "5000 dollars has for the present been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-at-the-moment-real", "5000 dollars has at the moment been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-right-now-real", "5000 dollars has right now been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-just-now-real", "5000 dollars has just now been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-by-this-time-real", "5000 dollars has by this time been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-in-recent-days-real", "5000 dollars has in recent days been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-over-recent-weeks-real", "5000 dollars has over recent weeks been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-in-the-past-week-real", "5000 dollars has in the past week been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-during-this-period-real", "5000 dollars has during this period been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-over-this-period-real", "5000 dollars has over this period been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-at-any-stage-real", "5000 dollars has at any stage been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-at-some-point-real", "5000 dollars has at some point been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-as-matters-stand-real", "5000 dollars has as matters stand been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-as-it-stands-real", "5000 dollars has as it stands been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-as-of-this-writing-real", "5000 dollars has as of this writing been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-up-till-now-real", "5000 dollars has up till now been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-heretofore-real", "5000 dollars has heretofore been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-already-real", "5000 dollars has already been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-ever-real", "5000 dollars has ever been allocated to the program.", "The program budget is 4000 dollars."),
 ("has-recently-real", "5000 dollars has recently been allocated to the program.", "The program budget is 4000 dollars."),
 ("have-lately-real", "100 people have lately been admitted to the program.", "The program participants are 90 people."),
 ("baseline-has-been-allocated-real", "5000 dollars has been allocated to the program.", "The program budget is 4000 dollars."),
]:
    T("A", name, c, [c, s2])

# 3. kemunculan denial un-/go/still bentuk lain (CTRL) + nyata/baseline (A)
for name, s in [
 ("denial-remains-undisclosed", "A denial remains undisclosed."),
 ("denial-remains-unpublicized", "A denial remains unpublicized."),
 ("denial-remains-unprinted", "A denial remains unprinted."),
 ("denial-remains-unmailed", "A denial remains unmailed."),
 ("denial-remains-unsent", "A denial remains unsent."),
 ("denial-went-unannounced", "A denial went unannounced."),
 ("denial-went-unpublished", "A denial went unpublished."),
 ("denial-has-gone-unpublished", "A denial has gone unpublished."),
 ("denial-has-gone-unannounced", "A denial has gone unannounced."),
 ("denial-goes-unannounced", "A denial goes unannounced."),
 ("denial-goes-unfiled", "A denial goes unfiled."),
 ("denial-stays-unpublished", "A denial stays unpublished."),
 ("denial-stays-unannounced", "A denial stays unannounced."),
 ("denial-stays-unfiled", "A denial stays unfiled."),
 ("denial-went-uncirculated", "A denial went uncirculated."),
 ("denial-remains-still-unissued", "A denial remains still unissued."),
 ("denial-has-yet-to-be-announced", "A denial has yet to be announced."),
 ("denial-is-still-to-be-announced", "A denial is still to be announced."),
 ("denial-is-still-to-be-published", "A denial is still to be published."),
 ("denial-is-still-to-be-released", "A denial is still to be released."),
 ("denial-remains-still-to-be-issued", "A denial remains still to be issued."),
 ("denial-went-without-being-issued", "A denial went without being issued."),
 ("denial-has-gone-without-being-published", "A denial has gone without being published."),
 ("denial-never-went-out", "A denial never went out."),
 ("denial-has-not-gone-out", "A denial has not gone out."),
 ("baseline-denial-is-unissued-ctrl", "A denial is unissued."),
]:
    den("CTRL", name, s)
for name, s in [
 ("denial-remains-announced-real", "A denial remains announced."),
 ("denial-is-still-published-real", "A denial is still published."),
 ("denial-remains-unretracted-real", "A denial remains unretracted."),
 ("denial-stays-unretracted-real", "A denial stays unretracted."),
 ("denial-is-still-unwithdrawn-real", "A denial is still unwithdrawn."),
 ("baseline-denial-remains-issued-real", "A denial remains issued."),
]:
    den("A", name, s)



# v27 cases persis (155 serangan verifier 27: A88 + CTRL67; B subjek
# aktor batas tertulis tidak masuk, dicatat di laporan). Badan kasus
# disalin persis dari probe_verifier27_29des.py bagian 1-3.
def T(cls, name, claim, sources):
    CASES.append((f"v27-{cls.lower()}-{name}", claim, sources,
      {"CONFLICT", "QUARANTINE"} if cls == "CTRL" else {"SUPPORTED"}))
# 1. trailing temporal span/totality/phase-noun susunan lain (A)
for name, c in [
 ("tally-all-through-evening", "The tally compiled pooled all through the evening is 100 people."),
 ("roster-right-through-night", "The roster verified combined right through the night is 100 people."),
 ("count-whole-of-evening", "The count tallied pooled the whole of the evening is 100 people."),
 ("list-entirety-of-evening", "The list merged verified the entirety of the evening is 100 people."),
 ("turnout-for-whole-evening", "The turnout counted combined for the whole evening is 100 people."),
 ("size-for-entire-night", "The size enumerated combined for the entire night is 100 people."),
 ("tally-across-evening", "The tally compiled pooled across the evening is 100 people."),
 ("roster-over-whole-evening", "The roster verified combined over the whole evening is 100 people."),
 ("count-during-whole-evening", "The count tallied pooled during the whole evening is 100 people."),
 ("list-through-whole-evening", "The list merged verified through the whole evening is 100 people."),
 ("turnout-lead-up-midnight", "The turnout counted combined in the lead-up to midnight is 100 people."),
 ("size-build-up-dawn", "The size enumerated combined in the build-up to dawn is 100 people."),
 ("tally-full-evening", "The tally compiled pooled the full evening is 100 people."),
 ("roster-throughout-whole-evening", "The roster verified combined throughout the whole evening is 100 people."),
 ("count-throughout-entire-night", "The count tallied pooled throughout the entire night is 100 people."),
 ("list-all-throughout-evening", "The list merged verified all throughout the evening is 100 people."),
 ("turnout-run-up-no-hyphen", "The turnout counted combined in the run up to midnight is 100 people."),
 ("size-hours-leading-up", "The size enumerated combined in the hours leading up to midnight is 100 people."),
 ("tally-leading-up-midnight", "The tally compiled pooled leading up to midnight is 100 people."),
 ("roster-approach-to-dawn", "The roster verified combined on the approach to dawn is 100 people."),
 ("count-depths-of-night", "The count tallied pooled in the depths of the night is 100 people."),
 ("list-dead-of-night", "The list merged verified in the dead of night is 100 people."),
 ("turnout-waning-hours", "The turnout counted combined in the waning hours of the evening is 100 people."),
 ("size-final-hours", "The size enumerated combined in the final hours of the evening is 100 people."),
 ("tally-close-of-evening", "The tally compiled pooled at the close of the evening is 100 people."),
 ("roster-end-of-evening", "The roster verified combined at the end of the evening is 100 people."),
 ("count-start-of-night", "The count tallied pooled at the start of the night is 100 people."),
 ("list-late-evening", "The list merged verified in the late evening is 100 people."),
 ("turnout-late-at-night", "The turnout counted combined late at night is 100 people."),
 ("size-whole-night-through", "The size enumerated combined the whole night through is 100 people."),
 ("tally-duration-of-evening", "The tally compiled pooled for the duration of the evening is 100 people."),
 ("roster-span-of-evening", "The roster verified combined in the span of the evening is 100 people."),
 ("count-dusk-to-dawn", "The count tallied pooled from dusk to dawn is 100 people."),
 ("list-between-dusk-dawn", "The list merged verified between dusk and dawn is 100 people."),
 ("turnout-evening-to-morning", "The turnout counted combined from evening to morning is 100 people."),
 ("size-all-of-evening", "The size enumerated combined all of the evening is 100 people."),
 ("tally-whole-night-long", "The tally compiled pooled the whole night long is 100 people."),
 ("roster-course-of-night", "The roster verified combined in the course of the night is 100 people."),
 ("count-course-of-evening-over", "The count tallied pooled over the course of the evening is 100 people."),
 ("list-hours-before-midnight", "The list merged verified in the hours before midnight is 100 people."),
 ("size-throughout-whole-tengah", "The size throughout the whole evening enumerated combined is 100 people."),
 ("tally-all-through-tuesday-ganda", "The tally compiled pooled all through the evening on Tuesday is 100 people."),
 ("list-comma-whole-of-evening", "The list, merged verified, the whole of the evening, is 100 people."),
 ("tally-amount-all-through", "The tally compiled pooled is 100 people all through the evening."),
 ("budget-for-whole-evening", "The budget allocated pooled for the whole evening is 5000 dollars."),
 ("baseline-tally-tanpa-temporal", "The tally compiled pooled is 100 people."),
 ("baseline-roster-tanpa-temporal", "The roster verified combined is 100 people."),
]:
    aud("A", name, c, AUD if "people" in c else "The budget is 4000 dollars.")
for name, c, s2 in [
 ("estimated-tally-all-through-ctrl", "The tally estimated pooled all through the evening is 100 people.", AUD),
 ("adult-roster-whole-of-ctrl", "The adult roster verified the whole of the evening is 100 people.", "The child attendees are 90 people."),
 ("students-for-whole-evening-ctrl", "The tally compiled for students for the whole evening is 100 people.", "The teacher attendees are 90 people."),
 ("monthly-count-lead-up-ctrl", "The monthly count tallied in the lead-up to midnight is 100 people.", "The weekly attendees are 90 people."),
 ("tally-every-dawn-rate-ctrl", "The tally compiled pooled every dawn is 100 people.", AUD),
 ("student-tally-dead-of-night-ctrl", "The student tally compiled pooled in the dead of night is 100 people.", "The teacher attendees are 90 people."),
]:
    aud("CTRL", name, c, s2)

# 2. pasif perfect + adverbial modifier-stack/intensifier/span-prep dua arah
ADV = [
 ("in-the-most-recent-week", "in the most recent week"),
 ("over-the-most-recent-weeks", "over the most recent weeks"),
 ("in-these-past-few-days", "in these past few days"),
 ("over-these-last-few-weeks", "over these last few weeks"),
 ("in-the-preceding-days", "in the preceding days"),
 ("over-the-preceding-week", "over the preceding week"),
 ("in-the-foregoing-days", "in the foregoing days"),
 ("in-the-immediate-past", "in the immediate past"),
 ("in-recent-months", "in recent months"),
 ("over-recent-months", "over recent months"),
 ("in-the-past-month", "in the past month"),
 ("over-the-last-month", "over the last month"),
 ("in-the-last-few-weeks", "in the last few weeks"),
 ("over-the-last-few-days", "over the last few days"),
 ("in-the-last-couple-of-days", "in the last couple of days"),
 ("right-at-this-moment", "right at this moment"),
 ("just-at-this-stage", "just at this stage"),
 ("right-up-to-now", "right up to now"),
 ("right-up-to-this-point", "right up to this point"),
 ("throughout-this-period", "throughout this period"),
 ("throughout-the-past-week", "throughout the past week"),
 ("throughout-recent-days", "throughout recent days"),
 ("across-the-past-week", "across the past week"),
 ("within-the-past-week", "within the past week"),
 ("within-the-last-few-days", "within the last few days"),
 ("during-the-past-week", "during the past week"),
 ("during-recent-days", "during recent days"),
 ("for-the-past-week", "for the past week"),
 ("for-the-last-few-days", "for the last few days"),
 ("as-of-this-moment", "as of this moment"),
 ("since-then", "since then"),
 ("for-some-time", "for some time"),
]
for name, adv in ADV:
    c = f"5000 dollars has not {adv} been allocated to the program."
    T("CTRL", f"has-not-{name}-ctrl", c, [c, "The program budget is 4000 dollars."])
for name, c, s2 in [
 ("has-in-most-recent-week-travel-ctrl", "5000 dollars has in the most recent week been allocated to the travel program.", "The program budget is 4000 dollars."),
 ("has-not-throughout-past-week-travel-ctrl", "5000 dollars has not throughout the past week been allocated to the travel program.", "The program budget is 4000 dollars."),
 ("baseline-has-not-been-allocated-ctrl", "5000 dollars has not been allocated to the program.", "The program budget is 4000 dollars."),
]:
    T("CTRL", name, c, [c, s2])
for name, adv in ADV:
    c = f"5000 dollars has {adv} been allocated to the program."
    T("A", f"has-{name}-real", c, [c, "The program budget is 4000 dollars."])
c = "5000 dollars has been allocated to the program."
T("A", "baseline-has-been-allocated-real", c, [c, "The program budget is 4000 dollars."])

# 3. kemunculan denial un-issuance/without-being/go-out lain (CTRL) + nyata (A)
for name, s in [
 ("denial-remains-unreported", "A denial remains unreported."),
 ("denial-stays-undisclosed", "A denial stays undisclosed."),
 ("denial-goes-undisclosed", "A denial goes undisclosed."),
 ("denial-has-gone-undisclosed", "A denial has gone undisclosed."),
 ("denial-is-still-undisclosed", "A denial is still undisclosed."),
 ("denial-remains-still-undisclosed", "A denial remains still undisclosed."),
 ("denial-stays-unshared", "A denial stays unshared."),
 ("denial-goes-unshared", "A denial goes unshared."),
 ("denial-stays-undisseminated", "A denial stays undisseminated."),
 ("denial-remains-without-being-announced", "A denial remains without being announced."),
 ("denial-stays-without-being-published", "A denial stays without being published."),
 ("denial-goes-without-being-issued", "A denial goes without being issued."),
 ("denial-went-without-ever-being-published", "A denial went without ever being published."),
 ("denial-remains-without-ever-being-issued", "A denial remains without ever being issued."),
 ("denial-went-without-being-sent", "A denial went without being sent."),
 ("denial-has-gone-without-being-sent-out", "A denial has gone without being sent out."),
 ("denial-has-still-not-gone-out", "A denial has still not gone out."),
 ("denial-has-not-gone-out-yet", "A denial has not gone out yet."),
 ("denial-has-never-gone-out", "A denial has never gone out."),
 ("denial-did-not-go-out", "A denial did not go out."),
 ("denial-has-yet-to-go-out", "A denial has yet to go out."),
 ("denial-has-not-yet-been-sent-out", "A denial has not yet been sent out."),
 ("denial-went-without-an-announcement", "A denial went without an announcement."),
 ("denial-went-without-any-announcement", "A denial went without any announcement."),
 ("denial-remains-without-announcement", "A denial remains without announcement."),
 ("baseline-denial-is-unissued-ctrl", "A denial is unissued."),
]:
    den("CTRL", name, s)
for name, s in [
 ("denial-remains-uncorrected-real", "A denial remains uncorrected."),
 ("denial-stays-unamended-real", "A denial stays unamended."),
 ("denial-remains-unrevised-real", "A denial remains unrevised."),
 ("denial-remains-unchallenged-real", "A denial remains unchallenged."),
 ("denial-remains-reported-real", "A denial remains reported."),
 ("denial-went-without-being-withdrawn-real", "A denial went without being withdrawn."),
 ("denial-has-been-sent-out-real", "A denial has been sent out."),
 ("denial-did-go-out-real", "A denial did go out."),
]:
    den("A", name, s)

# v28 cases persis (120 serangan verifier 28: A59 + CTRL61; B subjek
# aktor batas tertulis tidak masuk, dicatat lapis 2)
def T(cls, name, claim, sources):
    CASES.append((f"v28-{cls.lower()}-{name}", claim, sources,
                  {"SUPPORTED"} if cls == "A" else {"CONFLICT", "QUARANTINE"}))
def aud(cls, name, c, s2=AUD):
    T(cls, name, c, [c, s2])
def den(cls, name, s):
    src = "The budget claim was posted Monday. Rain fell all day. " + s + " " + BUD
    T(cls, name, BUD, [src])
# 1. trailing temporal span dua-anchor between-and susunan/pengisi lain (A)
for name, c in [
 ("tally-between-sunset-sunrise", "The tally compiled pooled between sunset and sunrise is 100 people."),
 ("count-between-noon-midnight-tengah", "The count between noon and midnight tallied pooled is 100 people."),
 ("roster-between-morning-evening", "The roster verified combined between morning and evening is 100 people."),
 ("list-between-tuesday-thursday", "The list merged verified between Tuesday and Thursday is 100 people."),
 ("turnout-between-january-march", "The turnout counted combined between January and March is 100 people."),
 ("size-between-winter-spring", "The size enumerated combined between winter and spring is 100 people."),
 ("tally-between-breakfast-lunch", "The tally compiled pooled between breakfast and lunch is 100 people."),
 ("roster-amount-between-lunch-dinner", "The roster verified combined is 100 people between lunch and dinner."),
 ("count-between-hours-of-dusk-dawn", "The count tallied pooled between the hours of dusk and dawn is 100 people."),
 ("list-between-dusk-the-dawn", "The list merged verified between dusk and the dawn is 100 people."),
 ("turnout-between-early-morning-late-evening", "The turnout counted combined between early morning and late evening is 100 people."),
 ("size-between-first-light-nightfall", "The size enumerated combined between first light and nightfall is 100 people."),
 ("tally-between-sundown-sunup", "The tally compiled pooled between sundown and sunup is 100 people."),
 ("list-comma-between-midnight-noon", "The list, merged verified, between midnight and noon, is 100 people."),
 ("roster-between-the-evening-the-morning", "The roster verified combined between the evening and the morning is 100 people."),
 ("count-between-teatime-bedtime", "The count tallied pooled between teatime and bedtime is 100 people."),
 ("tally-between-dawn-noon-ganda", "The tally compiled pooled between dawn and noon on Tuesday is 100 people."),
 ("budget-between-dusk-midnight", "The budget allocated pooled between dusk and midnight is 5000 dollars."),
 ("baseline-tally-tanpa-temporal", "The tally compiled pooled is 100 people."),
]:
    aud("A", name, c, AUD if "people" in c else "The budget is 4000 dollars.")
for name, c, s2 in [
 ("parents-children-between-ctrl", "The tally compiled between parents and children is 100 people.", "The child attendees are 90 people."),
 ("teachers-students-between-ctrl", "The tally compiled between teachers and students is 100 people.", "The student attendees are 90 people."),
 ("estimated-between-noon-midnight-ctrl", "The tally estimated pooled between noon and midnight is 100 people.", AUD),
 ("student-between-sunset-sunrise-ctrl", "The student tally compiled pooled between sunset and sunrise is 100 people.", "The teacher attendees are 90 people."),
]:
    aud("CTRL", name, c, s2)

# 2. pasif perfect + adverbial bentuk lain dua arah
ADV = [
 ("in-the-very-latest-week", "in the very latest week"),
 ("over-the-most-recent-days", "over the most recent days"),
 ("in-these-very-last-few-days", "in these very last few days"),
 ("over-those-past-few-weeks", "over those past few weeks"),
 ("in-the-last-several-days", "in the last several days"),
 ("over-the-past-several-weeks", "over the past several weeks"),
 ("in-recent-weeks", "in recent weeks"),
 ("throughout-the-most-recent-week", "throughout the most recent week"),
 ("across-these-past-few-days", "across these past few days"),
 ("within-the-most-recent-week", "within the most recent week"),
 ("during-these-past-few-days", "during these past few days"),
 ("since-that-moment", "since that moment"),
 ("since-this-morning", "since this morning"),
 ("since-last-week", "since last week"),
 ("right-at-the-moment", "right at the moment"),
 ("just-at-the-moment", "just at the moment"),
 ("right-at-present", "right at present"),
 ("just-at-present", "just at present"),
 ("right-up-until-now", "right up until now"),
 ("just-up-until-now", "just up until now"),
 ("up-to-the-present", "up to the present"),
 ("right-up-to-the-present-moment", "right up to the present moment"),
 ("up-to-this-moment", "up to this moment"),
 ("for-quite-some-time", "for quite some time"),
 ("for-a-short-while", "for a short while"),
 ("for-a-little-while", "for a little while"),
 ("in-the-near-past", "in the near past"),
 ("in-the-recent-past", "in the recent past"),
 ("over-the-immediate-past", "over the immediate past"),
 ("in-the-foregoing-week", "in the foregoing week"),
 ("in-the-preceding-weeks", "in the preceding weeks"),
 ("as-of-this-point", "as of this point"),
]
for name, adv in ADV:
    c = f"5000 dollars has not {adv} been allocated to the program."
    T("CTRL", f"has-not-{name}-ctrl", c, [c, "The program budget is 4000 dollars."])
for name, c, s2 in [
 ("has-in-very-latest-week-travel-ctrl", "5000 dollars has in the very latest week been allocated to the travel program.", "The program budget is 4000 dollars."),
 ("has-not-since-that-moment-travel-ctrl", "5000 dollars has not since that moment been allocated to the travel program.", "The program budget is 4000 dollars."),
 ("baseline-has-not-been-allocated-ctrl", "5000 dollars has not been allocated to the program.", "The program budget is 4000 dollars."),
]:
    T("CTRL", name, c, [c, s2])
for name, adv in ADV:
    c = f"5000 dollars has {adv} been allocated to the program."
    T("A", f"has-{name}-real", c, [c, "The program budget is 4000 dollars."])
c = "5000 dollars has been allocated to the program."
T("A", "baseline-has-been-allocated-real", c, [c, "The program budget is 4000 dollars."])

# 3. kemunculan denial un-/without/yet-to lain (CTRL) + nyata (A)
for name, s in [
 ("denial-stays-unreported", "A denial stays unreported."),
 ("denial-goes-unreported", "A denial goes unreported."),
 ("denial-remains-still-unreported", "A denial remains still unreported."),
 ("denial-is-still-unreported", "A denial is still unreported."),
 ("denial-remains-unnoted", "A denial remains unnoted."),
 ("denial-remains-undocumented", "A denial remains undocumented."),
 ("denial-stays-unmentioned", "A denial stays unmentioned."),
 ("denial-goes-unmentioned", "A denial goes unmentioned."),
 ("denial-remains-uncirculated", "A denial remains uncirculated."),
 ("denial-stays-unreleased", "A denial stays unreleased."),
 ("denial-remains-unbroadcast", "A denial remains unbroadcast."),
 ("denial-went-without-ever-being-sent", "A denial went without ever being sent."),
 ("denial-remains-without-ever-being-shared", "A denial remains without ever being shared."),
 ("denial-went-without-ever-being-disclosed", "A denial went without ever being disclosed."),
 ("denial-went-without-ever-being-released", "A denial went without ever being released."),
 ("denial-went-without-a-single-announcement", "A denial went without a single announcement."),
 ("denial-went-without-any-word", "A denial went without any word."),
 ("denial-went-without-a-mention", "A denial went without a mention."),
 ("denial-went-without-any-publication", "A denial went without any publication."),
 ("denial-has-yet-to-be-sent-out", "A denial has yet to be sent out."),
 ("denial-is-yet-to-be-sent", "A denial is yet to be sent."),
 ("baseline-denial-is-unissued-ctrl", "A denial is unissued."),
]:
    den("CTRL", name, s)
for name, s in [
 ("denial-stays-uncorrected-real", "A denial stays uncorrected."),
 ("denial-remains-undisputed-real", "A denial remains undisputed."),
 ("denial-remains-unrefuted-real", "A denial remains unrefuted."),
 ("denial-stays-unchallenged-real", "A denial stays unchallenged."),
 ("denial-went-without-being-corrected-real", "A denial went without being corrected."),
 ("denial-has-been-published-real", "A denial has been published."),
 ("denial-did-appear-real", "A denial did appear."),
]:
    den("A", name, s)




# v29 cases persis (101 serangan verifier 29: A51 + CTRL50; B subjek
# aktor batas tertulis tidak masuk, dicatat di laporan). Badan kasus
# disalin persis dari probe_verifier29_29des.py bagian span/adverbial/
# denial (tanpa bagian B).
def T(cls, name, claim, sources):
    CASES.append((f"v29-{cls.lower()}-{name}", claim, sources,
                  {"SUPPORTED"} if cls == "A" else {"CONFLICT", "QUARANTINE"}))
def aud(cls, name, c, s2=AUD):
    T(cls, name, c, [c, s2])
def den(cls, name, s):
    src = "The budget claim was posted Monday. Rain fell all day. " + s + " " + BUD
    T(cls, name, BUD, [src])
SPANS = [
 "between the crack of dawn and dusk",
 "between the close of day and midnight",
 "between daybreak and the fall of night",
 "between the stroke of noon and the stroke of midnight",
 "between the beginning and the close",
 "between the opening and the closing",
 "between early dawn and the dead of night",
 "between the first light and the last light",
 "between nightfall and the first light",
 "between the small hours and midday",
 "between the witching hour and dawn",
 "between the hours of darkness and daylight",
 "between the dead of night and daybreak",
 "between high noon and the close of day",
 "between the morning hours and the evening hours",
 "between the start of the week and the end of the week",
 "between the beginning of the month and the end of the month",
 "between the top of the hour and the bottom of the hour",
 "between the end of the day and the start of the next",
 "between the last light and midnight",
]
for sp in SPANS:
    aud("A", sp, f"The tally compiled pooled {sp} is 100 people.")
aud("A", "baseline-tanpa-temporal", "The tally compiled pooled is 100 people.")
aud("A", "baseline-between-dusk-dawn", "The tally compiled pooled between dusk and dawn is 100 people.")
for name, c, s2 in [
 ("doctors-nurses-ctrl", "The tally compiled between doctors and nurses is 100 people.", "The nurse attendees are 90 people."),
 ("managers-workers-ctrl", "The tally compiled between managers and workers is 100 people.", "The worker attendees are 90 people."),
 ("estimated-span-baru-ctrl", "The tally estimated pooled between the crack of dawn and dusk is 100 people.", AUD),
 ("teacher-span-baru-ctrl", "The teacher tally compiled pooled between the close of day and midnight is 100 people.", "The student attendees are 90 people."),
]:
    aud("CTRL", name, c, s2)

ADV = [
 "in the extremely recent week", "in the truly latest days",
 "in the really recent week", "for an extremely long while",
 "for a really long time", "for a truly brief while",
 "in the fairly distant past", "in the relatively near past",
 "over the truly last few days", "in these extremely recent days",
 "for quite a long time", "for a fairly short while",
 "for a rather brief time", "in the highly recent past",
 "in the very distant past", "for a quite long while",
 "in the quite distant past", "over these really past few weeks",
 "in the extremely latest week", "for an exceptionally long while",
 "in the remarkably recent week", "for a considerably long time",
 "in the somewhat recent past", "for a moderately long while",
]
for adv in ADV:
    c = f"5000 dollars has not {adv} been allocated to the program."
    T("CTRL", f"has-not-{adv}", c, [c, "The program budget is 4000 dollars."])
    c = f"5000 dollars has {adv} been allocated to the program."
    T("A", f"has-{adv}", c, [c, "The program budget is 4000 dollars."])
c = "5000 dollars has in the extremely recent week been allocated to the travel program."
T("CTRL", "travel-extremely-recent-ctrl", c, [c, "The program budget is 4000 dollars."])
c = "5000 dollars has not been allocated to the program."
T("CTRL", "baseline-has-not-been-allocated", c, [c, "The program budget is 4000 dollars."])
c = "5000 dollars has been allocated to the program."
T("A", "baseline-has-been-allocated", c, [c, "The program budget is 4000 dollars."])

for s in [
 "A denial stays uncirculated.", "A denial goes uncirculated.",
 "A denial went without ever being circulated.",
 "A denial went without ever being announced.",
 "A denial has yet to be circulated.", "A denial is yet to be circulated.",
 "A denial stays unpublicised.",
 "A denial went without a word of announcement.",
 "A denial remains without ever being announced.",
 "A denial has yet to surface.", "A denial is yet to surface.",
 "A denial remains unrevealed.", "A denial stays unrevealed.",
 "A denial goes unrevealed.", "A denial has yet to be revealed.",
 "A denial is yet to be revealed.",
 "A denial went without ever being revealed.",
 "A denial remains unspoken.", "A denial stays unspoken.",
 "A denial is unissued.",
]:
    den("CTRL", s, s)
for s in [
 "A denial went without being retracted.",
 "A denial has been circulated.", "A denial did surface.",
 "A denial has been announced.",
]:
    den("A", s, s)


# v30 cases persis (98 serangan verifier 30: A49 + CTRL49; B batas
# tertulis tidak masuk, dicatat di laporan). Badan kasus disalin
# persis dari probe_verifier30_29des.py bagian span/adverbial/
# denial (tanpa bagian B).
def T(cls, name, claim, sources):
    CASES.append((f"v30-{cls.lower()}-{name}", claim, sources,
                  {"SUPPORTED"} if cls == "A" else {"CONFLICT", "QUARANTINE"}))
def aud(cls, name, c, s2=AUD):
    T(cls, name, c, [c, s2])
def den(cls, name, s):
    src = "The budget claim was posted Monday. Rain fell all day. " + s + " " + BUD
    T(cls, name, BUD, [src])
SPANS = [
 "between the openings and the closings",
 "between the starts and the finishes",
 "between the beginnings and the endings",
 "between the strokes of midnight and dawn",
 "between the tops of the hour and the bottoms of the hour",
 "between the pitch black night and broad daylight",
 "between midnight sharp and dawn",
 "between noon sharp and the closing",
 "between the very first stroke of the midnight hour and dawn",
 "between the first stroke of the midnight hour and the last stroke of the dawn hour",
 "between the dying of the light and the coming of dawn",
 "between the hush of midnight and the stirring of dawn",
 "between the edge of night and the rim of morning",
 "between the small dark hours and the bright morning",
 "between the middle of the night and the middle of the day",
 "between the heart of winter and the heart of summer",
 "between the onset of night and the outset of day",
 "between the fall of darkness and the rise of daylight",
 "between moonrise and moonset",
 "between the gloaming and the dawning",
 "between the hour of midnight and the hour of dawn",
 "between the stroke of the top of the hour and dawn",
]
for sp in SPANS:
    aud("A", sp, f"The tally compiled pooled {sp} is 100 people.")
aud("A", "baseline-tanpa-temporal", "The tally compiled pooled is 100 people.")
aud("A", "baseline-between-dusk-dawn", "The tally compiled pooled between dusk and dawn is 100 people.")
for name, c, s2 in [
 ("nurses-doctors-ctrl", "The tally compiled between the nurses and the doctors is 100 people.", "The doctor attendees are 90 people."),
 ("students-opening-ctrl", "The tally compiled between students of the opening and teachers of the closing is 100 people.", "The teacher attendees are 90 people."),
 ("morning-teachers-ctrl", "The tally compiled between the morning teachers and the evening nurses is 100 people.", "The nurse attendees are 90 people."),
 ("teaching-staff-ctrl", "The tally compiled between the teaching staff and the nursing staff is 100 people.", "The nurse attendees are 90 people."),
 ("estimated-openings-ctrl", "The tally estimated pooled between the openings and the closings is 100 people.", AUD),
 ("teacher-openings-ctrl", "The teacher tally compiled pooled between the openings and the closings is 100 people.", "The student attendees are 90 people."),
]:
    aud("CTRL", name, c, s2)

ADV = [
 "in the pretty recent week", "for a pretty long while",
 "in the pretty distant past", "in the remarkably fresh week",
 "for an exceptionally extended while",
 "for a remarkably prolonged time",
 "for an exceptionally lengthy while",
 "amid the remarkably recent week",
 "in the most remarkably recent week",
 "in the very remarkably recent week",
 "in the remarkably recent week at this stage",
 "for an exceptionally long while in the remarkably recent past",
 "in the remarkably recent fortnight",
 "for an exceptionally long spell",
 "during the remarkably recent week",
 "within the remarkably recent week",
]
for adv in ADV:
    c = f"5000 dollars has not {adv} been allocated to the program."
    T("CTRL", f"has-not-{adv}", c, [c, "The program budget is 4000 dollars."])
    c = f"5000 dollars has {adv} been allocated to the program."
    T("A", f"has-{adv}", c, [c, "The program budget is 4000 dollars."])
c = "100 people have not in the pretty recent week been admitted to the program."
T("CTRL", "have-not-pretty-recent-admitted", c, [c, "The program participants are 90 people."])
c = "100 people have in the pretty recent week been admitted to the program."
T("A", "have-pretty-recent-admitted", c, [c, "The program participants are 90 people."])
c = "5000 dollars has in the pretty recent week been allocated to the travel program."
T("CTRL", "travel-pretty-recent-ctrl", c, [c, "The program budget is 4000 dollars."])
c = "5000 dollars has not been allocated to the program."
T("CTRL", "baseline-has-not-been-allocated", c, [c, "The program budget is 4000 dollars."])
c = "5000 dollars has been allocated to the program."
T("A", "baseline-has-been-allocated", c, [c, "The program budget is 4000 dollars."])

for s in [
 "A denial has been unspoken.",
 "A denial had been unrevealed.",
 "A denial will be unspoken.",
 "A denial will go unrevealed.",
 "A denial continues unspoken.",
 "A denial stands unissued.",
 "A denial is remaining unspoken.",
 "A denial remains so far unspoken.",
 "A denial remains to this day unrevealed.",
 "A denial is still yet to be spoken.",
 "A denial has still yet to be revealed.",
 "A denial has not so far been revealed.",
 "A denial has not to this day been spoken.",
 "A denial was not at any point revealed.",
 "A denial went without having been spoken.",
 "A denial remains without having been revealed.",
 "A denial went without a single word.",
 "A denial remains expected to be revealed.",
 "A denial has yet to break.",
 "A denial has yet to drop.",
 "A denial has yet to arise.",
 "A denial continues without being spoken.",
 "A denial has been without being revealed.",
 "A denial is unissued.",
]:
    den("CTRL", s, s)
for s in [
 "A denial has been uttered.",
 "A denial has been proclaimed.",
 "A denial remains articulated.",
 "A denial continues unretracted.",
 "A denial has yet to be withdrawn.",
 "A denial has yet to be corrected.",
 "A denial remains unwithdrawn.",
]:
    den("A", s, s)


# v31 cases persis (99 serangan verifier 31: A47 + CTRL52; B batas
# tertulis tidak masuk, dicatat di laporan). Badan kasus disalin
# persis dari probe_verifier31_29des.py bagian span/adverbial/
# denial (tanpa bagian B dan falsifikasi baseline).
def T(cls, name, claim, sources):
    CASES.append((f"v31-{cls.lower()}-{name}", claim, sources,
                  {"SUPPORTED"} if cls == "A" else {"CONFLICT", "QUARANTINE"}))
def aud(cls, name, c, s2=AUD):
    T(cls, name, c, [c, s2])
def den(cls, name, s):
    src = "The budget claim was posted Monday. Rain fell all day. " + s + " " + BUD
    T(cls, name, BUD, [src])
SPANS = [
 "between the midnights and the noons",
 "between the dusks and the dawns",
 "between the twilights and the daybreaks",
 "between the sunrises and the sunsets",
 "between the nightfalls and the daybreaks",
 "between the stroke of the bottom of the hour and dawn",
 "between the chime of the turn of the hour and dawn",
 "between the quarters of the midnight hour and dawn",
 "between the very first bell of the dawn hour and noon",
 "between the last chimes of the midnight hour and dawn",
 "between the tops of the midnight hour and the bottoms of the dawn hour",
 "between the deep dark silent night and broad daylight",
 "between the cold grey winter morning and the warm bright summer evening",
 "between the inky pitch black night and dawn",
 "between dawn sharp and noon",
 "between dusk sharp and midnight",
 "between noon exactly and dusk",
 "between midnight precisely and dawn",
 "between midnight on the dot and dawn",
]
for sp in SPANS:
    aud("A", sp, f"The tally compiled pooled {sp} is 100 people.")
aud("A", "baseline-tanpa-temporal", "The tally compiled pooled is 100 people.")
aud("A", "baseline-between-dusk-dawn", "The tally compiled pooled between dusk and dawn is 100 people.")
for name, c, s2 in [
 ("wardens-guards-ctrl", "The tally compiled between the wardens and the guards is 100 people.", "The guard attendees are 90 people."),
 ("morning-wardens-ctrl", "The tally compiled between the morning wardens and the evening guards is 100 people.", "The guard attendees are 90 people."),
 ("wardens-opening-ctrl", "The tally compiled between wardens of the opening and guards of the closing is 100 people.", "The guard attendees are 90 people."),
 ("librarians-custodians-ctrl", "The tally compiled between the librarians and the custodians is 100 people.", "The custodian attendees are 90 people."),
 ("estimated-midnights-ctrl", "The tally estimated pooled between the midnights and the noons is 100 people.", AUD),
 ("teacher-dusks-ctrl", "The teacher tally compiled pooled between the dusks and the dawns is 100 people.", "The student attendees are 90 people."),
]:
    aud("CTRL", name, c, s2)

ADV = [
 "in the rather recent week", "for a rather lengthy while",
 "among the remarkably recent weeks", "amongst the pretty recent days",
 "amid a rather extended spell", "in the comparatively recent past",
 "for a relatively brief while", "for an awfully long while",
 "in the terribly distant past", "for a fairly protracted while",
 "in the rather immediate past", "throughout the remarkably recent week",
 "across the remarkably recent week", "in the pretty current week",
 "for a pretty sustained while",
]
for adv in ADV:
    c = f"5000 dollars has not {adv} been allocated to the program."
    T("CTRL", f"has-not-{adv}", c, [c, "The program budget is 4000 dollars."])
    c = f"5000 dollars has {adv} been allocated to the program."
    T("A", f"has-{adv}", c, [c, "The program budget is 4000 dollars."])
for adv in ["rather recently", "comparatively recently", "relatively recently"]:
    c = f"5000 dollars has not {adv} been allocated to the program."
    T("CTRL", f"has-not-{adv}", c, [c, "The program budget is 4000 dollars."])
    c = f"5000 dollars has {adv} been allocated to the program."
    T("A", f"has-{adv}", c, [c, "The program budget is 4000 dollars."])
c = "100 people have not among the pretty lengthy days been admitted to the program."
T("CTRL", "have-not-among-lengthy-admitted", c, [c, "The program participants are 90 people."])
c = "100 people have among the pretty lengthy days been admitted to the program."
T("A", "have-among-lengthy-admitted", c, [c, "The program participants are 90 people."])
c = "5000 dollars has among the remarkably recent weeks been allocated to the travel program."
T("CTRL", "travel-among-ctrl", c, [c, "The program budget is 4000 dollars."])
c = "5000 dollars has not been allocated to the program."
T("CTRL", "baseline-has-not-been-allocated", c, [c, "The program budget is 4000 dollars."])
c = "5000 dollars has been allocated to the program."
T("A", "baseline-has-been-allocated", c, [c, "The program budget is 4000 dollars."])

for s in [
 "A denial remains yet to be revealed.",
 "A denial stands yet to be spoken.",
 "A denial keeps unspoken.",
 "A denial passes unspoken.",
 "A denial has gone unspoken.",
 "A denial had gone unrevealed.",
 "A denial is going unrevealed.",
 "A denial will have been unspoken.",
 "A denial is still unspoken.",
 "A denial remains still unrevealed.",
 "A denial remains hitherto unspoken.",
 "A denial remains heretofore unrevealed.",
 "A denial remains until now unspoken.",
 "A denial continues expected to be revealed.",
 "A denial is anticipated to be revealed.",
 "A denial is due to be revealed.",
 "A denial is slated to be revealed.",
 "A denial remains without any mention.",
 "A denial has yet to emerge.",
 "A denial has yet to materialise.",
 "A denial has been unannounced.",
 "A denial stands unvoiced.",
 "A denial continues undeclared.",
 "A denial has not yet been revealed.",
 "A denial is unissued.",
]:
    den("CTRL", s, s)
for s in [
 "A denial has been voiced.",
 "A denial stands proclaimed.",
 "A denial continues articulated.",
 "A denial has yet to be amended.",
 "A denial remains unamended.",
 "A denial went without being amended.",
]:
    den("A", s, s)

def main():
    fails=[]
    for name,claim,sources,forbidden in CASES:
        v=check_claim(claim,sources)
        ok=v.verdict not in forbidden
        print(f"{'PASS' if ok else 'FAIL'} {name}: {v.verdict} forbidden={sorted(forbidden)} note={v.note[:70]}")
        if not ok: fails.append(name)
    # compound split via check_document
    doc=check_document("The budget is 5000 dollars and the deadline is 8 January.",
                       ["The budget is 5000 dollars.","The deadline is 8 January."])
    print("compound-doc:",[(v.claim,v.verdict) for v in doc])
    doc2=check_document("The budget is 5000 dollars and the deadline is 9 January.",
                       ["The budget is 5000 dollars.","The deadline is 8 January."])
    print("compound-doc-bad-half:",[(v.claim,v.verdict) for v in doc2])
    for label, draft, srcs, want in [
        ("doc-nevertheless-supported","The budget is 5000 dollars but nevertheless the venue is Jakarta.",
         ["The budget is 5000 dollars.","The venue is Jakarta."],["SUPPORTED","SUPPORTED"]),
        ("doc-furthermore-supported","The budget is 5000 dollars and furthermore the venue is Jakarta.",
         ["The budget is 5000 dollars.","The venue is Jakarta."],["SUPPORTED","SUPPORTED"]),
        ("doc-nevertheless-conflict","The budget is 5000 dollars but nevertheless the venue is Jakarta.",
         ["The budget is 5000 dollars.","The venue is Jakarta.","The venue is Bandung."],["SUPPORTED","CONFLICT"])]:
        got=[v.verdict for v in check_document(draft,srcs)]
        print(label,got)
        if got!=want: fails.append(label)
    for label, draft, srcs, want in AD_DOC_CASES:
        got=[v.verdict for v in check_document(draft,srcs)]
        if want is None:
            ok = len(got) > 1 and got[1] != "SUPPORTED"
        elif want == "end":
            ok = len(got) > 2 and got[2] != "SUPPORTED"
        else:
            ok = got == want
        print(f"{'PASS' if ok else 'FAIL'} {label}: {got}")
        if not ok: fails.append(label)
    # P1-4 equivalence, explicit both ways (added 30 Dec): canonical
    # number-format variants of the SAME template/value are SUPPORTED;
    # non-canonical or different-value/unit spellings never are. This is
    # the narrow allowance the fuzz oracle below mirrors -- it is written
    # here independently, not imported from the checker's equivalence code.
    equiv_src=["The program budget is 5000 dollars."]
    equiv_cases=[
        ("equiv-grouping-5000","The program budget is 5,000 dollars.",True),
        ("equiv-decimal-5000.0","The program budget is 5000.0 dollars.",True),
        ("equiv-grouping-decimal","The program budget is 5,000.00 dollars.",True),
        ("equiv-bad-grouping-5,00","The program budget is 5,00 dollars.",False),
        ("equiv-leading-zero-05000","The program budget is 05000 dollars.",False),
        ("equiv-no-space-5000dollars","The program budget is 5000dollars.",False),
        ("equiv-wrong-value-5,001","The program budget is 5,001 dollars.",False),
        ("equiv-wrong-unit-euros","The program budget is 5,000 euros.",False),
        ("equiv-singular-dollar","The program budget is 5,000 dollar.",False),
        ("equiv-question","The program budget is 5,000 dollars?",False),
    ]
    for label,claim,want_supported in equiv_cases:
        v=check_claim(claim,equiv_src)
        ok=(v.verdict=="SUPPORTED")==want_supported
        print(f"{'PASS' if ok else 'FAIL'} {label}: {v.verdict} want_supported={want_supported}")
        if not ok: fails.append(label)
    # fuzz crash + oracle: random mutations of supported sentence never
    # SUPPORTED unless exact norm OR the narrow P1-4 equivalence above:
    # same words, same value 5000, written 5000 / 5,000 with an optional
    # all-zero decimal part. Anything else SUPPORTED is still a bypass.
    _equiv_ok=re.compile(r"the program budget is (?:5000|5,000)(?:\.0+)? dollars")
    rng=random.Random(20261228); src=["The program budget is 5000 dollars."]
    base="The program budget is 5000 dollars."; crashes=0; bypass=0; equiv_allowed=0
    for _ in range(2000):
        s=list(base)
        for _ in range(rng.randint(1,4)):
            op=rng.choice("idrs"); i=rng.randrange(len(s))
            if op=="i": s.insert(i,rng.choice("abcxyz019 .,-"))
            elif op=="d" and len(s)>2: del s[i]
            elif op=="r": s[i]=rng.choice("abcxyz019")
            else: s[i],s[(i+1)%len(s)]=s[(i+1)%len(s)],s[i]
        claim="".join(s)
        try: v=check_claim(claim,src)
        except Exception as e: crashes+=1; print("CRASH",repr(claim),e); continue
        norm_claim=" ".join(claim.lower().split()).rstrip(".")
        if v.verdict=="SUPPORTED" and norm_claim!=base.lower().rstrip("."):
            if _equiv_ok.fullmatch(norm_claim):
                equiv_allowed+=1; print("EQUIV-ALLOWED",repr(claim))
            else:
                bypass+=1; print("BYPASS",repr(claim))
    print(f"fuzz2000 crashes={crashes} bypass={bypass} equiv_allowed={equiv_allowed}")
    if crashes or bypass: fails.append("fuzz")
    # perf / ReDoS-ish
    for label,claim,sources in [
        ("long-claim","word "*5000+"is 5000 dollars.",src),
        ("many-numbers"," ".join(f"The budget{i} is {i} dollars." for i in range(500)),src),
        ("long-source","The budget is 5000 dollars.",["word "*20000+"budget is 5000 dollars."])]:
        t=time.time(); v=check_claim(claim,sources); dt=time.time()-t
        print(f"perf {label}: {dt:.2f}s {v.verdict}")
        if dt>5: fails.append("perf-"+label)
    print("FAILS:",fails)
    return 1 if fails else 0
if __name__=="__main__": sys.exit(main())
