#!/usr/bin/env python3
"""Agent loop demo: generator draft -> ClaimGuard -> route by verdict.

SUPPORTED continues into the report. CONFLICT / QUARANTINE stop and
escalate to a human with the evidence. NUMBER_OFF is returned with the
recomputed value. Deterministic, stdlib only, no model in the verdict path.
The generator here is a fixed stub standing in for any LLM drafter; in
production the drafter is the agent's model and ClaimGuard is its tool.
"""
import json, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "repo-bersih"))
from claimguard import check_document, DEMO_DRAFT, DEMO_SOURCES

def generator():
    """Stub drafter: returns the draft an LLM might produce."""
    return DEMO_DRAFT

def run_loop(draft=None, sources=None):
    draft = draft if draft is not None else generator()
    sources = sources if sources is not None else DEMO_SOURCES
    published, escalated, corrected = [], [], []
    for v in check_document(draft, sources):
        if v.verdict == "SUPPORTED":
            published.append({"claim": v.claim, "quote": v.quote, "source": v.source})
        elif v.verdict == "NUMBER_OFF":
            corrected.append({"claim": v.claim, "arithmetic": v.arithmetic,
                              "action": "returned to drafter with recomputed value"})
        else:  # CONFLICT or QUARANTINE: stop, human decides
            escalated.append({"claim": v.claim, "verdict": v.verdict,
                              "conflict_quotes": v.conflict_quotes, "note": v.note,
                              "action": "STOP - escalated to human, not published"})
    return {"published": published, "corrected": corrected, "escalated": escalated}

if __name__ == "__main__":
    result = run_loop()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    assert len(result["published"]) == 3, result
    assert len(result["corrected"]) == 1, result
    assert len(result["escalated"]) == 2, result
    assert {e["verdict"] for e in result["escalated"]} == {"CONFLICT", "QUARANTINE"}
    print("AGENT LOOP OK: 3 published, 1 corrected, 2 escalated to human")
