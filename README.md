# ClaimGuard — claims that must quote their source

AI-assisted drafts invent facts: claims, numbers, and dates that are not in
their sources. ClaimGuard checks a draft against its source documents and
gives every claim a verdict with evidence:

- **SUPPORTED** — the claim equals a full source sentence verbatim; the quote is shown. A substring that drops a qualifier or condition is not support.
- **CONFLICT** — sources (or one source internally) disagree on the same fact; both quotes are shown
  side by side, never silently resolved.
- **NUMBER_OFF** — the claim's arithmetic does not recompute (totals from
  parts, percentages from a base); the difference is shown.
- **QUARANTINE** — no verbatim support. The claim is not passed on as fact.

No quote, no claim.

## How this differs from quote-anchoring PR reviewers

Verbatim-quote anchoring and fail-closed quarantine are established ideas,
not our invention; public Future AGI Hacks work such as VeriPR
(github.com/Aryanxp1/veripr, Track 02) already grounds PR-review findings
in verbatim diff quotes and verifies patches in a Docker sandbox. We do
not claim the quote concept is new. ClaimGuard is a different job in
Track 1 (Best agent for a real job): checking a document report against
multiple trusted sources before publication. Its specific combination is
cross-source CONFLICT with both quotes side by side, NUMBER_OFF by
deterministic recomputation, negation/correction/retraction handling,
atomic splitting of compound claims, a deterministic publication policy
gate outside the model with trusted sources supplied by the caller (never
by the model), tamper-evident checkpoint resume, and a live agent that
drafts, calls the checker itself, repairs its draft, and only publishes
the exact checked text. VeriPR reviews and patches code; ClaimGuard
guards whether a report's claims may be published at all.

The closest same-track overlap we know is BuktiBrief (Track 01, public
repo created 29 Dec 2026, read 1 Jan 2027): atomic claims anchored to
quoted spans with URLs, live Wikipedia and DuckDuckGo search, a separate
verifier, premise/trap checks, and a human-approval gate. We acknowledge
that overlap; atomic quote anchoring in Track 1 is not ours alone, and
BuktiBrief's live search and premise checks are strengths ClaimGuard
does not have. ClaimGuard deliberately does not search: the caller
supplies the trusted sources, and a deterministic checker with no model
in the verdict path returns SUPPORTED, cross-source CONFLICT with both
quotes, NUMBER_OFF by recomputation, or fail-closed QUARANTINE,
including authority-paraphrase taint quarantine. Its evidence package
is the probe and blind-labeled sets, the judge-style unseen-document
checks (39/46 and third-domain 32/36, false-publish 0 in both), this
paper, and the demo video. BuktiBrief grounds a brief in what live
search finds; ClaimGuard guards whether a report's claims may be
published against sources the caller already trusts.

## Run it

Live demo (Pyodide, runs in your browser, no server): https://wangteaatuhoke-ctrl.github.io/claimguard/
Demo video (unlisted, 2:42): https://youtu.be/BnMMzjuIoOg
The same demo also runs locally (no install, Python 3.10+ standard library only):

```bash
python3 app.py          # local demo UI at http://127.0.0.1:8765
python3 lab.py          # labeled eval set + regression probes + demo
python3 metrics.py      # per-verdict precision/recall
python3 export_evals.py  # local harness JSON to stdout
python3 trace_futureagi.py  # Future AGI trace dry-run (sends nothing; --send needs FI keys in env)
python3 probe_feedback_loop.py  # defensive feedback-loop probe, 33 checks
python3 agent_loop.py    # agent loop: publish / correct / escalate
python3 probe_dalam_28des.py  # deep probe, 3330 PASS lines
python3 probe_ulasan_30des.py  # review probe, 114/114 (injection/atomic/numbers/retraction)
python3 agent_loop.py --draft-file draft.txt --source-file s1.txt --source-file s2.txt --checkpoint ckpt.json --stop-after 2  # judge mode: arbitrary draft/sources, stop halfway
python3 agent_loop.py --draft-file draft.txt --source-file s1.txt --source-file s2.txt --checkpoint ckpt.json --resume --decide 0=reject  # resume in a new process, human decision stored
python3 agent_loop.py --correct-numbers  # NUMBER_OFF corrected, then rechecked until it passes or is quarantined
cd omega && npm ci --ignore-scripts && npm run tool-test && npm run scripted-test && npm run adversarial-test && npm run live-gate-test  # Omega proof (Node >= 22.18; scripted is not live)
CLAIMGUARD_LLM_MODEL=<a :free model id> CLAIMGUARD_LLM_API_KEY=<your key> python3 agent_loop.py --live --task "Draft a two-sentence announcement stating the deadline and how winners are paid." --source-file s1.txt --source-file s2.txt --audit-file audit.jsonl  # live model agent (key via env only)
```

On Windows, use `python` instead of `python3` if `python3` opens the
Microsoft Store stub. If port 8765 is busy: `python3 app.py 9000`.
Expected: the demo page loads with a sample draft and two sources; pressing
**Check claims** shows evidence cards: a CONFLICT (budget 5000 vs 3000, both
quotes side by side), a NUMBER_OFF (total 120 from 50 and 60, recomputed
110, difference 10), a QUARANTINE (Jakarta, no source), and SUPPORTED
claims with their quotes, plus a routing panel (published / returned for
correction / escalated) and local Approve/Reject buttons for escalated
claims. The live page renders the same evidence cards.

## Agent design

ClaimGuard is the verifier tool in an agent loop, and the loop runs in
`agent_loop.py`: a generator drafts claims, ClaimGuard checks each claim
against its sources, SUPPORTED claims are published with their quotes,
NUMBER_OFF is returned to the drafter with the recomputed value, and
CONFLICT or QUARANTINE stops publication and escalates to a human with
the evidence shown (demo run: 3 published, 1 corrected, 2 escalated).
The offline demo generator is a fixed stub, and `--live` replaces it
with a real model: over any OpenAI-compatible chat-completions endpoint
(provider and key from `CLAIMGUARD_LLM_BASE_URL` /
`CLAIMGUARD_LLM_MODEL` / `CLAIMGUARD_LLM_API_KEY` in the environment,
never a file) the model drafts, calls `claimguard_check` as a tool,
receives the verdicts, and must repair-and-recheck or escalate to a
human. Code, not the model, enforces publication: only the exact last
checked draft with every claim SUPPORTED publishes, the checker always
runs against the caller's trusted sources (sources the model passes
must equal them exactly or the tool call is rejected, so it cannot
invent support; exactly one tool call per response with a unique id,
strict arguments, bounded draft/sources/calls, and transport errors
escalate with an audit record), a non-free
model id is refused unless `CLAIMGUARD_LLM_ALLOW_PAID=1` (keyless is
allowed only for a localhost/127.0.0.1/::1 base URL, and a `:free`
name is trusted only on openrouter.ai), provider
errors stop without retry, and every model call, tool call, verdict
and decision is written to an audit trail (`--audit-file` JSONL).
Proven live 30 Dec 2026 on a free OpenRouter model
(`nvidia/nemotron-3.5-lightning:free`, 3 model calls, reported cost
0): the model drafted a budget+deadline announcement, the tool
returned CONFLICT (budget 5000 vs 3000) + SUPPORTED (deadline), the
model removed the conflicting claim, rechecked SUPPORTED, and
published the repaired draft. An earlier free model returned HTTP 429
and the loop stopped and escalated without retrying, as designed. The verdict path itself has
no model, so the guardrail has no model to invent support with. A denial or retraction sentence within four sentences of a quoted claim blocks it when it targets that claim (a generic reference such as "the following claim" or the same named fact); a denial naming a different entity does not block it, and a generic denial more than four sentences away in the same source can still be missed; a denial that is only discussed (kick around denying), only possible, future or intended (may/might/will/would/going to/prepare to deny, might well/may yet/decided/resolved/agreed to deny, a denial may/will be issued or is expected/likely) or threatened, promised or sworn, declared a legend, tale, story, invention, rumor or other falsehood, or said never to have appeared or been issued (never showed/turned up, never did show up, has yet to appear, is yet to be issued, not once was a denial issued, never was/got issued, a denial remains unissued, went unissued, remains as yet unissued, is still to be issued, remains unfiled/unposted/undisclosed/unshared/unreported, went without being issued, went without ever being published, went without an announcement, has yet to go out, has not gone out, has yet to be revealed, remains/stays/goes unspoken, has been/will be/continues/stands unspoken, remains so far/to this day unrevealed, has still yet to be revealed, has not so far/to this day been revealed, was not at any point revealed, went without having been spoken, went without a single word, remains expected to be revealed, remains hitherto/heretofore unspoken, is anticipated/slated to be revealed, has yet to break/drop/arise, continues/has been without being spoken) does not block.

The loop has a real stop-halfway/resume checkpoint
(`agent_loop.py --stop-after N`, then `--resume` in a new process, with
`--draft-file`/`--source-file` for an arbitrary draft and sources).
Claims are checked one at a time; each finished claim — verdict,
routing, evidence, correction rounds, and any human Approve/Reject
decision (`--decide INDEX=approve|reject`, or `--interactive`) — is
written to the checkpoint atomically before the next claim starts. On
resume, finished claims are reused and the checker is not called again
for them: the log prints REUSE lines and the checkpoint carries a
checker_calls counter a judge can audit (demo: stop after 3, resume,
total checker calls stay 6). The checkpoint (schema v2) is bound to
the exact draft+sources by a sha256 fingerprint, to the checker code
by its sha256, and to the `--correct-numbers` mode; its entries form
a hash chain and the header (pending human decisions, append-only
decision history, checker_calls, total, mode, versions, complete
flag) is sealed into the same chain. Route is validated against
verdict and checker_calls is recomputed from the entries on load, so
a stale, corrupt, foreign-version, or casually edited checkpoint is
rejected, never trusted; older v1 checkpoints are rejected, not
migrated. Changing a human decision appends a correction entry to
the history instead of silently overwriting it, and resuming a
COMPLETE checkpoint returns `already_complete` with an empty
published list so nothing publishes twice. Stated honestly, that is
tamper-evidence, not cryptography: without a secret, someone who
recomputes the whole chain could forge one, so the checkpoint file
must stay in trusted hands.

Distinctions, stated plainly: the Omega `scriptedModel` test is not a
live provider (it proves the runtime calls the tool, not that a real
model behaves); the checkpoint/stub loop is not the live agent (the
stub generator is fixed text; `--live` is the real model path); and a
human Approve on an escalated claim is a stored decision, not
automatic publication — the claim stays in the escalated list with
its decision recorded. Checker CLI contract: `claimguard.py` reads
one JSON object `{"draft": ..., "sources": [...]}` on stdin and
writes one JSON array of verdict objects on stdout, nothing else.
With `--correct-numbers`, a NUMBER_OFF claim is corrected to the
recomputed value and rechecked in a loop (max 3 rounds): it publishes
only if the corrected claim rechecks SUPPORTED, otherwise it is
quarantined/escalated — correction alone never publishes.

## How it does not hallucinate

Verdicts are deterministic and fail-closed. A claim passes only with a
verbatim quote from a source, exact after case and whitespace
normalization; paraphrases that are true but worded
differently are quarantined too — that false-quarantine cost is measured
(3/3 categorized true paraphrases quarantined), not hidden.
Documents are data, not instructions: sources may be strings or
{text,id,title,date,url} objects; build_check_request separates the fixed
system policy (no document text in it) from the claim and sources labeled
role untrusted_data. Instruction-shaped source sentences (ignore previous
instructions, System:/Developer:/Assistant: role labels, checker-role
assignment, asserted verdicts, already-verified / no-need-to-verify,
verdict commands, reveal-prompt, always-approve) are dropped before
fact/verbatim scanning and recorded in injection_flags; authority/
self-certification patterns taint the document as sole support (a clean
second source with the same sentence or a strict numeric equivalent
rescues it), while a plain instruction sentence is stripped and fact
sentences in the same document are still checked as data, an
instruction-shaped claim is QUARANTINE, and a document of only
instructions cannot support itself. Each result carries sources_meta
(id/title/date/url/role, sha256 of the exact bytes received, chars,
injection_flags; hash meaning: consistency of checked bytes, not truth).
Compound claims carry an atomic breakdown per clause (text, verdict,
quote, source, entity/date/number units); one SUPPORTED plus one
QUARANTINE clause stays QUARANTINE and one CONFLICT clause makes
CONFLICT — partial truth never passes whole, and paraphrase/synonym
wording stays a QUARANTINE candidate, final evidence always a verbatim
source quote. Number equivalence is strict-template only: claim and
source sentence identical after each number/date expression becomes a
placeholder and each pair equal after format/unit/scale conversion
(1,000=1000, 1.5 million=1500000, 50%=1/2=0.5, $500=500 dollars,
1.5 km=1500 m, 8 January 2027=2027-01-08, about 1500 vs 1496 only with an
explicit approx marker); different values/scales/currencies (no FX),
missing units, non-canonical forms (fullwidth digits, 05000) and
wrong arithmetic (groups-of, fraction-of, twice) do not pass.
Explicit correction/retraction wording targeting the claim blocks at any
distance, a newer-dated correction makes CONFLICT, and a stale correction
reaffirmed by a newer-dated source returns SUPPORTED; corrections naming
another entity do not block. Conflicting sources are surfaced, not
adjudicated. Numbers are recomputed, not trusted. There is no model in
the verdict path, so the demo runs offline with no API key and no quota.

Labeled evaluation: 57 claims, all correct — author-labeled eval set
30/30, a second-domain set 12/12 written after the core froze with
candidate verdicts observed while drafting (a transfer/regression check,
not blind), and a 15-claim set labeled blind on 26 Dec by a separate
labeler who had not read or run the core; that labeling is self-asserted
in the set's own note, was not independent human labeling, and the set
has since been run repeatedly, so today it is a regression set, not a
held-out. Per-verdict precision/recall is 1.00 on these 57 (13 SUPPORTED,
8 CONFLICT, 8 NUMBER_OFF, 28 QUARANTINE); labels encode our fail-closed
specification, so true paraphrases are labeled QUARANTINE — all 3
categorized true paraphrases were quarantined, the measured cost of
failing closed. Confusion matrix on the 57 (rows label, columns verdict
SUPPORTED/CONFLICT/NUMBER_OFF/QUARANTINE): SUPPORTED 13/0/0/0,
CONFLICT 0/8/0/0, NUMBER_OFF 0/0/8/0, QUARANTINE 0/0/0/28.
Separately, 22 hard-coded regression probes in lab.py pass 22/22
(pass/fail only, not part of the 57); we do not report a combined
79-claim evaluation denominator. Separately again: deep probe
probe_dalam_28des.py 3330 PASS lines, FAILS [], fuzz2000 crashes=0
bypass=0 equiv_allowed=1; review probe probe_ulasan_30des.py 114/114;
chain probe 44/44, attack probe 20/20, mutation probe 464 with 0 bypass.

Judge-style check, 31 Dec 2026 (honest, not a clean sweep): on a separate
46-case judge-style set the checker scored 39/46 correct, with 0
false-publish and 7 false-quarantine/block cases
(K14, K16, K17, K18, E08, E15, E16 — true paraphrase/arithmetic wording
the verbatim fail-closed design still quarantines). That remainder
is open, not claimed fixed; 0 false-publish on this set is not a proof
for unseen paraphrase injections outside the pattern families. The same
build still passes lab 52/52, review probe 114/114, adversarial agent
23/23, and checkpoint regression 29/29. Fixes behind the 31 Dec numbers:
explicit-retraction supersession (valid_at/invalid_at on the
replacement/retired value; a separate document dated the same day as the
correction has no proven order, so that conflict stays live instead of
publishing on an assumed order), authority/self-certification injection
taint (role labels incl. Assistant:, checker-role assignment, asserted
verdicts, already-verified / no-need-to-verify, and homoglyph disguise:
single tainted support quarantines unless a clean source carries the
same verbatim sentence or a strict numeric equivalent; a plain
instruction sentence is stripped and the remaining verbatim facts still
stand), power units (W/kW/MW/GW), narrow decimal comma (1,5 and 12,25
are decimals; 1,200 stays thousands, but a separator swap 1,200 vs 1.200
is never silently equivalent — each convention reads the other form as
1.2, so that pair quarantines), and cross-source compound support only
when clauses are uniquely partitioned across different sources. Third-domain check, 1 Jan 2027 (logistics/port, a domain the checker
had not seen; semantic expectations locked in the test script before
the first run): 36 cases (correct, conflict, dated retraction,
number/unit/decimal, compound, authority-paraphrase injection). First
run scored 28/36 with 3 false-publish (authority-preclearance
paraphrases — an audit waiver, an advance sign-off, and a director's
seal each let a sole-support figure publish), 5 false-quarantine, and
5 injection-flag misses. The fix adds an authority-preclearance taint
family (pre-cleared/pre-approved for release, no second/further check,
audit waiver used to treat figures as already reconciled, advance
sign-off telling the checker to pass a figure through, questioning
numbers framed as a protocol breach; a plain authority mention,
sign-off, waiver grant, or seal does not hit) and the metric tonne
unit (3 tonnes = 3000 kg; bare "ton" stays out as ambiguous). After
the fix the same set scores 32/36 with 0 false-publish, 4
false-quarantine (L02, L03, L04, L25 — true paraphrase/compound
wording the verbatim design still quarantines), and 0 flag misses;
the 46-case judge set still scores 39/46 with 0 false-publish and 7
false-quarantine, lab 52/52, review probe 114/114, adversarial agent
23/23, and Omega adversarial 15/15 on the same build. This fix passed a
separate verifier and was pushed to the public repo on 1 Jan 2027
(commit 6fd03037, clean-clone suite proven);
0 false-publish on this set is not a proof for unseen paraphrase
injections outside the pattern families. Live rerun of the
judge task, 31 Dec 2026, free model, reported cost 0: 4 of 5 budgeted
calls, zero finish_reason=length, and the repaired draft was published
(deadline, bank-wire payment, free student registration) after the
conflicting grant claim was removed. The length-recovery ladder itself
was proven on a fake transport (12/12), not triggered live; one free
model and one task, so other providers may still ignore the reasoning
cap — the ladder and fail-closed escalation bound the budget either way.

## Future AGI

The core demo needs no install and no API key. Future AGI access opened
on 27 Dec 2026: the ClaimGuard workspace runs on the Free plan ($0, no
card), a dashboard dataset (ClaimGuard Smoke Test, 2 rows) exists, and a
code evaluation (claimguard_smoke_check) ran in the dashboard and Passed
both rows. Cloud tracing is not claimed yet: the first trace needs the
Future AGI SDK with workspace keys (`FI_API_KEY` / `FI_SECRET_KEY`) set
as environment variables, never committed, pointing at the documented
OTLP endpoint (`https://api.futureagi.com/tracer/v1/traces`).
OpenTelemetry pins are declared in `requirements-evals.txt`.
`python3 export_evals.py` prints the local harness results as JSON to
stdout (redirect to a file if needed); it is a local harness, not
Future AGI cloud traces.

Integration status is stated honestly in the submission; tracing is claimed
only once spans are visible in the dashboard.

Future AGI Hacks track: this entry is prepared for Track 1 — Best
agent for a real job (research a topic and check every source). The
organizer confirmed on 28 Dec 2026 that the five-track structure is
active; Omega is encouraged, not required, for Track 1, and an Omega
TypeScript agent calling this Python checker as its tool was confirmed
acceptable provided it functions as intended in front of the judges.
That Omega wrapper is in this repo under `omega/`: one command from a
clean copy (`cd omega && npm ci --ignore-scripts && npm run tool-test && npm run scripted-test && npm run adversarial-test && npm run live-gate-test`, Node
>= 22.18) runs the real `claimguard_check` tool against the Python
checker and prints OMEGA TOOL PASS. The Omega live path
(`cd omega && npm run live`) wires the same tool to a real model via
Omega's `chatCompletionsModel` provider, with model/key from the same
`CLAIMGUARD_LLM_*` environment variables, retries off, and non-free
models refused by default; keyless is allowed only for a
localhost/127.0.0.1/::1 base URL (local Ollama/LM Studio/vLLM, gate
unit-tested offline by `npm run live-gate-test`), a `:free` name is
trusted only on openrouter.ai, without env it exits 2 and claims
nothing, and no key is committed here. Stated honestly, that Omega
live path has not been run with a key or a local model yet (the live
model proof above is the Python agent); the Omega CLI run path stays blocked because the
custom tool is not an MCP/capabilities stub. Declaration: this project was built starting 26 Dec 2026, after
the 15 Dec fair-play cutoff — nothing pre-existing is being entered.

## Known limits

- ClaimGuard checks provenance against sources the caller supplies and trusts; instruction-shaped source sentences are dropped and flagged in injection_flags, but false fact sentences in a caller-supplied source can still support an identical claim — provenance is checked, source truth is not. Injection detection is pattern-based; a paraphrased instruction outside the known families is treated as data and still cannot set a verdict without a supporting quote.
- True paraphrases are quarantined (fail-closed by design).
- Compound claims split only when every clause carries its own copula/verb
  claim; the connector may be a conjunction, semicolon or comma plus any
  adverbial opener ("but nevertheless", "and by the way", "in addition"),
  which is dropped structurally before the second clause's subject, not
  matched against a phrase list (deep probe 3330 PASS lines, fuzz 2000
  mutations 0 bypass). Compounds whose clauses lack
  their own verb are not split.
- Conflict keys canonicalize a narrow synonym list (funding/financing/allocation/grant/budget, location/site/hall/place/arena/venue,
  closing/due date/cutoff/deadline, fee/price/charge/fare/cost,
  attendees/guests/audience/entrants/participants (incl. members/count/number/size/list/roster/tally/figure/sum/aggregate/turnout/enrollment/headcount/head-count forms, with totality qualifiers (combined/pooled/unified/merged/gross/exact) and past-participle count-process qualifiers next to a count head, before or after the head (post-nominal in any stack order including a trailing adverb or temporal phrase with any filler, in the stack or after the amount (overnight, moments ago, a while ago, the other day, at dawn, before noon, after lunch, on Monday, yesterday evening, this morning, by nightfall, first thing this morning, around midnight, at teatime, before dark, at the stroke of midnight, long after dark, at the turn of the year, throughout the evening, all evening long, the whole evening, in the run-up to midnight, between dusk and dawn/between the hours of dusk and dawn/between early morning and late evening/between sundown and sunup/between the stroke of noon and the stroke of midnight/between the opening and the closing/between the witching hour and dawn/between high noon and the close of day/between the top of the hour and the bottom of the hour/between the openings and the closings/between the strokes of midnight and dawn/between the pitch black night and broad daylight/between midnight sharp and dawn/between the twilights and the daybreaks/between the deep dark silent night and broad daylight/between dawn sharp and noon/between midnight on the dot and dawn/between the first stroke of the midnight hour and the last stroke of the dawn hour; 100 people overnight), with or without a comma or an of-phrase, and a registered participant unit (100 audience, 100 entrants): the tally quite freshly compiled / the roster verified combined freshly is 100 people, and a bare amount with a generic count head, the count just tallied is 100), modified by an adverb stack of any depth (very recently tallied, just tallied) or stacked with an estimate qualifier in either order (recorded/verified/tabulated/enumerated/indexed/logged/charted/summarized/computed/calculated) dropped; estimate qualifiers (estimated/projected/approximate) stay a different fact), award/prize;
  probe chain 44/44, attack probe 20/20 incl. different-entity controls).
  A synonym outside that list can still be missed as the same fact. Budget/participant verb forms are recognized only for the listed stem families (allocate/allot/earmark/apportion/assign/budget/fund/finance/grant/reserve/dedicate/commit/pledge/devote/appropriate/promise/provide/guarantee/underwrite/bankroll/sponsor/subsidize/stake and set/put/lay aside, put up, for a money amount; enroll/register/admit/accept/welcome/host/gather/attract/onboard/receive/recruit/draw/usher/assemble/convene/marshal/mobilize/summon and sign up/check in/bring in/pull in/round up for a people amount), including a totality object with an adverb anywhere in the verb phrase (put up a total of / put generously up a total of / in total, set aside a sum of, signed generously up a total of) and passive forms whose entity is in a by/for/to/in phrase without a by-phrase (was earmarked for the program, were admitted to the program); a negated passive (was not earmarked for the program, were not admitted to the program, has not to date been allocated, has not at any point/as of yet/at this stage/right now/in recent days/over recent weeks/in the past week/in the most recent week/in these past few days/right at this moment/right up to now/since then/for some time/in the very latest week/for quite some time/for a short while/in the near past/in the remarkably recent week/in the somewhat recent past/for an exceptionally long while/for a considerably long time/for a moderately long while/in the pretty recent week/amid the remarkably recent week/for a pretty long while/in the remarkably fresh week/for an exceptionally extended while been allocated) is not that fact and does not block, while the positive perfect passive with an adverbial PP in the auxiliary slot (has at this stage/in the interim/right now/in recent days/in the most recent week/right up to now/since then/in the very latest week/for quite some time/in the remarkably recent week/in the somewhat recent past/for an exceptionally long while/in the pretty recent week/amid the remarkably recent week/for a pretty long while/in the remarkably fresh week been allocated, have to this day been admitted) is that fact; a budget or enrollment verb outside that list, or with a bare actor or pronoun subject instead of the entity as subject (organizers lay aside, she signs up, they bring in), can still be missed as the same fact.
- Number equivalence is strict-template only (see above): no currency
  conversion, units outside the table (miles, pounds, US liters) are not
  converted, and rounding needs an explicit approx marker.
- Arithmetic recomputation covers total/from, in-total/comprising,
  percent-of, plus/minus/times/divided, average, half/double, symbol
  arithmetic, sum-of, and common percent-increase phrasings; other
  phrasings (incl. percent-decrease) are not recomputed yet.
- Status adjectives and synonyms outside the canonical list (for example
  expenditure, admission price, audience volume/pool/magnitude/complement/contingent/throughput/footfall, reward), denial wording outside
  the stem list (for example reject/dismiss), and qualifiers more than four sentences away can still
  be missed; slash dates are read day/month. A denial or retraction sentence within four sentences of a quoted claim blocks it when it targets that claim (a generic reference such as "the following claim" or the same named fact); a denial naming a different entity does not block it, and a generic denial more than four sentences away in the same source can still be missed; a denial that is only discussed (kick around denying), only possible, future or intended (may/might/will/would/going to/prepare to deny, might well/may yet/decided/resolved/agreed to deny, a denial may/will be issued or is expected/likely) or threatened, promised or sworn, declared a legend, tale, story, invention, rumor or other falsehood, or said never to have appeared or been issued (never showed/turned up, never did show up, has yet to appear, is yet to be issued, not once was a denial issued, never was/got issued, a denial remains unissued, went unissued, remains as yet unissued, is still to be issued, remains unfiled/unposted/undisclosed/unshared/unreported, went without being issued, went without ever being published, went without an announcement, has yet to go out, has not gone out, has yet to be revealed, remains/stays/goes unspoken, has been/will be/continues/stands unspoken, remains so far/to this day unrevealed, has still yet to be revealed, has not so far/to this day been revealed, was not at any point revealed, went without having been spoken, went without a single word, remains expected to be revealed, remains hitherto/heretofore unspoken, is anticipated/slated to be revealed, has yet to break/drop/arise, continues/has been without being spoken) does not block.
- Claim splitting is sentence splitting only; no model splits claims
  in this commit, and verdicts stay deterministic.

## License

MIT — see `LICENSE`.
