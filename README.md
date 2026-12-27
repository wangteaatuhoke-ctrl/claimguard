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

## Run it

Live demo (Pyodide, runs in your browser, no server): https://wangteaatuhoke-ctrl.github.io/claimguard/
The same demo also runs locally (no install, Python 3.10+ standard library only):

```bash
python3 app.py          # local demo UI at http://127.0.0.1:8765
python3 lab.py          # labeled eval set + regression probes + demo
python3 metrics.py      # per-verdict precision/recall
python3 export_evals.py  # local harness JSON to stdout
python3 probe_feedback_loop.py  # defensive feedback-loop probe, 33 checks
python3 agent_loop.py    # agent loop: publish / correct / escalate
```

On Windows, use `python` instead of `python3` if `python3` opens the
Microsoft Store stub. If port 8765 is busy: `python3 app.py 9000`.
Expected: the demo page loads with a sample draft and two sources; pressing
**Check claims** shows a CONFLICT (budget 5000 vs 3000, both quotes),
a NUMBER_OFF (total 120 from 50 and 60, difference 10), a QUARANTINE
(Jakarta, no source), and SUPPORTED claims with their quotes.

## Agent design

ClaimGuard is the verifier tool in an agent loop, and the loop runs in
`agent_loop.py`: a generator drafts claims, ClaimGuard checks each claim
against its sources, SUPPORTED claims are published with their quotes,
NUMBER_OFF is returned to the drafter with the recomputed value, and
CONFLICT or QUARANTINE stops publication and escalates to a human with
the evidence shown (demo run: 3 published, 1 corrected, 2 escalated).
The demo generator is a fixed stub standing in for an LLM drafter; in
production the drafter is the agent's model and ClaimGuard is its tool,
with a generator retry designed to trigger from the returned evidence. The verdict path itself has
no model, so the guardrail has no model to invent support with (known limit: a denial sentence before a quoted sentence is not yet detected).

## How it does not hallucinate

Verdicts are deterministic and fail-closed. A claim passes only with a
verbatim quote from a source, exact after case and whitespace
normalization; paraphrases that are true but worded
differently are quarantined too — that false-quarantine cost is measured
in the eval set, not hidden. Conflicting sources are surfaced, not
adjudicated. Numbers are recomputed, not trusted. There is no model in
the verdict path, so the demo runs offline with no API key and no quota.

Measured on 79 tested claims in total: lab 52 (labeled eval set 30/30 plus regression
probes 22/22, reported separately, not merged), a blind held-out set
15/15 labeled by someone who had not read or run the core, and a
second-domain set 12/12 (drafting-time set, not blind), with per-verdict
precision/recall from `metrics.py`.

## Future AGI

The core demo needs no install and no API key. The Future AGI layer is
NOT yet in this repo: only the OpenTelemetry pins in
`requirements-evals.txt` and the documented OTLP endpoint
(`https://api.futureagi.com/tracer/v1/traces`). No tracing or REST code
ships in this commit; workspace keys (`FI_API_KEY` / `FI_SECRET_KEY`)
would be set as environment variables, never committed.
`python3 export_evals.py` prints the local harness results as JSON to
stdout (redirect to a file if needed); it is a local harness, not
Future AGI cloud traces.

Integration status is stated honestly in the submission; tracing is claimed
only once spans are visible in the dashboard.

## Known limits

- ClaimGuard checks provenance against sources the caller supplies and trusts; it is not an indirect-injection filter, so a poisoned source supplied by the caller can still support an identical claim.
- True paraphrases are quarantined (fail-closed by design).
- Compound claims (two facts, one sentence) are not split atomically yet.
- Conflicts are keyed on the same subject wording; a fact restated with a
  different subject ("funding totals" vs "budget is", "location" vs
  "venue") is not yet matched as the same fact.
- Number formats are not canonicalized (`5,000` vs `5000` quarantines,
  the safe direction).
- Arithmetic recomputation covers total/from, in-total/comprising, and
  percent-of phrasings; other phrasings are not recomputed yet.
- Claim splitting is sentence splitting only; no model splits claims
  in this commit, and verdicts stay deterministic.

## License

MIT — see `LICENSE`.
