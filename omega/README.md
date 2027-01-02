# ClaimGuard on Omega (in-repo, Rp0, no key)

The Omega TypeScript agent calls the deterministic Python checker
(`../claimguard.py`) as its `claimguard_check` tool. Trusted sources
are fixed by the caller in `createClaimGuardTool(trustedSources)`;
the model sends only a draft, and model-supplied sources are
rejected, so it cannot invent support. Publication is decided by
the deterministic `canPublish` gate outside the model (non-empty
checked draft, non-empty all-SUPPORTED verdicts, publish text
hash-matching the checked draft); a model decision alone publishes
nothing. No model sits in the verdict path: publish only SUPPORTED,
return NUMBER_OFF with the recomputed value, escalate
CONFLICT/QUARANTINE to a human. Checker CLI contract:
`../claimguard.py` reads one JSON object `{"draft": ..., "sources":
[...]}` on stdin and writes one JSON array of verdicts on stdout.

One command from a clean copy of this repo (Node >= 22.18, Python 3):

```bash
cd omega && npm ci --ignore-scripts && npm run tool-test && npm run scripted-test && npm run adversarial-test && npm run live-gate-test
```

Expected: `["CONFLICT","QUARANTINE"]` then `OMEGA TOOL PASS` — the real
tool spawns the Python checker; a synonym conflict (budget vs funding)
and an unsupported claim (quarantine) are verified end to end.
`npm run sdk` registers the tool+skill in the Omega runtime with the
echo model. `npm run adversarial-test` exercises the gate against a
hostile/careless model (fake sources, changed draft, empty verdicts,
CONFLICT/QUARANTINE/NUMBER_OFF publish attempts). Note:
`scriptedModel` is not a live provider — the scripted test proves
the runtime calls the tool, not that a real model behaves.

Live model path: `npm run live` registers the same tool with a real
model through Omega's `chatCompletionsModel` provider. Model and key
come from the environment only (`CLAIMGUARD_LLM_MODEL`,
`CLAIMGUARD_LLM_API_KEY`, optional `CLAIMGUARD_LLM_BASE_URL`, default
OpenRouter); retries are off so a 402/429 stops instead of draining a
free quota, and a non-`:free` model is refused unless
`CLAIMGUARD_LLM_ALLOW_PAID=1`. Keyless is allowed only for a
localhost/127.0.0.1/::1 base URL (local Ollama/LM Studio/vLLM, no
Authorization header; gate unit-tested offline by
`npm run live-gate-test`), and a `:free` name is trusted only on
openrouter.ai. Without env it exits 2 and claims
nothing. Honest limits: that Omega live path has not been run with a
key or a local model yet — the proven live run (30 Dec 2026, free model, CONFLICT
repaired to SUPPORTED and published, cost 0) is the Python agent in
`../agent_loop.py --live`. The Omega CLI path (`omega run --spec`)
blocks because the custom tool is not an MCP/capabilities stub; we
refuse a stub that fakes the check. The SDK/tool path above is the
real integration proof.

Evaluation denominator (same as the main README): 57 labeled claims
(30 author-labeled + 12 second-domain, not blind + 15 blind-labeled
26 Dec, self-asserted and now a regression set), 22 regression probes
separate; no combined 79-claim evaluation denominator is reported.
Trusted sources come from the caller, never the model; the
deterministic canPublish gate outside the model rejects fake sources,
empty/changed drafts and non-SUPPORTED publish attempts by code
(adversarial-test 15/15; Python adversarial suite 23/23).
