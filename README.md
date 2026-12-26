# ClaimGuard — claims that must quote their source

AI-assisted drafts invent facts: claims, numbers, and dates that are not in
their sources. ClaimGuard checks a draft against its source documents and
gives every claim a verdict with evidence:

- **SUPPORTED** — a verbatim quote was found in a source; the quote is shown.
- **CONFLICT** — two sources disagree on the same fact; both spans are shown
  side by side, never silently resolved.
- **NUMBER_OFF** — the claim's arithmetic does not recompute (totals from
  parts, percentages from a base); the difference is shown.
- **QUARANTINE** — no verbatim support. The claim is not passed on as fact.

No quote, no claim.

## Run it (no install, Python 3.10+ standard library only)

```bash
python3 app.py          # demo UI at http://127.0.0.1:8765
python3 lab.py          # labelled eval set + regression probes + demo
python3 metrics.py      # per-verdict precision/recall
```

On Windows, use `python` instead of `python3` if `python3` opens the
Microsoft Store stub. If port 8765 is busy: `python3 app.py 9000`.
Expected: the demo page loads with a sample draft and two sources; pressing
**Check claims** shows a CONFLICT (budget 5000 vs 3000, both quotes),
a NUMBER_OFF (total 120 from 50 and 60, difference 10), a QUARANTINE
(Jakarta, no source), and SUPPORTED claims with their quotes.

## How it does not hallucinate

Verdicts are deterministic and fail-closed. A claim passes only with a
verbatim quote from a source; paraphrases that are true but worded
differently are quarantined too — that false-quarantine cost is measured
in the eval set, not hidden. Conflicting sources are surfaced, not
adjudicated. Numbers are recomputed, not trusted. There is no model in
the verdict path, so the demo runs offline with no API key and no quota.

Measured on the labelled sets in this repo: eval set 30/30, regression
probes 22/22 (reported separately, not merged), second-domain set
12/12, and a blind held-out set 15/15 labelled by someone who had not
read or run the core, with per-verdict precision/recall from
`metrics.py`.

## Future AGI

The core demo needs no install and no API key. Two optional layers connect
to Future AGI once workspace keys exist (`FI_API_KEY` / `FI_SECRET_KEY`,
set as environment variables, never committed):

- **Tracing:** `requirements-evals.txt` pins only the OpenTelemetry SDK and
  its OTLP/HTTP exporter. Future AGI accepts standard OTLP spans at
  `https://api.futureagi.com/tracer/v1/traces` with both keys as headers and
  `project_name` on the resource; no Future AGI SDK is required.
- **Evals/datasets:** hosted evaluations and dataset upload use the REST API
  (`/sdk/api/v1/new-eval/`, dataset file upload) from the standard library.
  `python3 export_evals.py` writes the local harness results as JSON; flatten
  them to JSONL/CSV rows before uploading as a dataset.

Integration status is stated honestly in the submission; tracing is claimed
only once spans are visible in the dashboard.

## Known limits

- True paraphrases are quarantined (fail-closed by design).
- Compound claims (two facts, one sentence) are not split atomically yet.
- Conflicts inside a single source are not detected.
- Number formats are not canonicalised (`5,000` vs `5000` quarantines,
  the safe direction).
- Claim splitting is sentence splitting; an optional model layer may
  split claims, but verdicts stay deterministic.

## License

MIT — see `LICENSE`.
