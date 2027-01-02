#!/usr/bin/env python3
"""Agent loop: drafter -> ClaimGuard -> route by verdict, with a real
stop-halfway/resume checkpoint and an optional NUMBER_OFF correction loop.

Routing: SUPPORTED is published with its verbatim quote. NUMBER_OFF is
returned to the drafter with the recomputed value (or, with
--correct-numbers, corrected and rechecked until it passes or is
quarantined/escalated -- correction never publishes by itself, the
recheck decides). CONFLICT / QUARANTINE stop publication and escalate
to a human with the evidence; the human decision (approve/reject) is
stored in the checkpoint and survives a restart.

Checkpoint, stated honestly: claims are checked one at a time and each
finished claim (verdict, routing, evidence, human decision, correction
rounds) is written to the checkpoint atomically before the next claim
starts. On resume in a new process, finished claims are reused from
the checkpoint and the checker is NOT called again for them -- the
checkpoint carries a checker_calls counter and the log prints REUSE
lines, so a judge can verify no recomputation happened. The checkpoint
(schema v2) is bound to the exact draft+sources by a sha256
fingerprint, to the checker code by its sha256, and to the
--correct-numbers mode; entries form a hash chain and the header
(pending human decisions, decision history, checker_calls, total,
mode, versions, complete flag) is sealed into the same chain, so a
stale, corrupt, foreign-version, or casually edited checkpoint is
rejected, never trusted. Route is validated against verdict, and
checker_calls is recomputed from the entries on load. Human decisions
are append-only history: changing one records a correction entry, it
never silently overwrites. Resuming a COMPLETE checkpoint returns
already_complete with an empty published list, so a caller cannot
publish twice from a resume. That is tamper-evidence, not
cryptography: without a secret, an attacker who recomputes the whole
chain could forge one, so the checkpoint file itself must stay in
trusted hands. A human approve is a stored decision on an escalated
claim, not automatic publication: the claim stays in the escalated
list with its decision recorded.

The demo generator is a fixed stub. The live agent (--live) replaces
it with a real model over any OpenAI-compatible chat-completions
endpoint: the model drafts, calls the claimguard_check tool, receives
the verdicts, and must repair-and-recheck or escalate; code (not the
model) enforces that only an all-SUPPORTED checked draft publishes,
against the caller's trusted sources only. Provider/key come from the
environment, never from a file:
  CLAIMGUARD_LLM_MODEL=<model id, e.g. a :free model> \
  CLAIMGUARD_LLM_API_KEY=<key> \
  python3 agent_loop.py --live --task "..." --source-file s1.txt \
      --audit-file audit.jsonl
Optional: CLAIMGUARD_LLM_BASE_URL (default https://openrouter.ai/api/v1).
Rp0 gate: keyless is allowed only for a localhost/127.0.0.1/::1 base
URL (local Ollama/LM Studio/vLLM, no Authorization header); remote
endpoints require a key, a :free name is trusted only on
openrouter.ai, and anything else is refused unless
CLAIMGUARD_LLM_ALLOW_PAID=1 is set consciously.
Judges can also feed an arbitrary draft/sources to the stub loop:
  python3 agent_loop.py --draft-file draft.txt --source-file s1.txt \
      --source-file s2.txt --checkpoint ckpt.json --stop-after 2
  python3 agent_loop.py --draft-file draft.txt --source-file s1.txt \
      --source-file s2.txt --checkpoint ckpt.json --resume \
      --decide 0=reject --decide 4=reject
Deterministic, stdlib only, no model in the verdict path.
"""
import hashlib, json, os, re, sys, tempfile, urllib.error, urllib.parse, urllib.request
_here = os.path.dirname(os.path.abspath(__file__))
for _p in (_here, os.path.join(_here, "repo-bersih")):
    if os.path.exists(os.path.join(_p, "claimguard.py")) and _p not in sys.path:
        sys.path.insert(0, _p)
from claimguard import (check_claim, check_document, clauses, numeric_facts, sentences,
                        DEMO_DRAFT, DEMO_SOURCES)

CKPT = os.path.join(_here, "checkpoint-agent-loop.json")
VERDICTS = {"SUPPORTED", "CONFLICT", "NUMBER_OFF", "QUARANTINE"}
ROUTE = {"SUPPORTED": "published", "NUMBER_OFF": "corrected",
         "CONFLICT": "escalated", "QUARANTINE": "escalated"}
# Checkpoint schema v2 (30 Dec audit): v1 checkpoints (no schema/code
# version, unchained pending_decisions/checker_calls) are rejected on
# load, not migrated -- discard them and rerun; verdicts from older
# checker code are never reused silently.
SCHEMA_VERSION = 2
# Live-agent bounds (deterministic, outside the model).
MAX_MODEL_CALLS = 10
MAX_TOOL_CALLS = 10
MAX_DRAFT_CHARS = 20000
MAX_SOURCE_CHARS = 100000
MAX_SOURCES_CHARS = 400000
MAX_TASK_CHARS = 20000
MAX_RESPONSE_CHARS = 200000
MAX_CONTENT_CHARS = 50000


def _checker_version():
    """sha256 of the claimguard.py actually imported, so a checkpoint
    written by different checker code is rejected on resume."""
    import claimguard as _cg
    with open(_cg.__file__, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def generator():
    """Stub drafter: returns the draft an LLM might produce."""
    return DEMO_DRAFT


def split_claims(draft):
    return [c for sent in sentences(draft) for c in clauses(sent)]


def _fmt_num(x):
    return str(int(x)) if float(x).is_integer() else ("%g" % x)


def _correct_claim(claim, arithmetic):
    """Replace the stated (wrong) number with the recomputed one.

    Only the first occurrence of the stated value is replaced; the
    recheck afterwards decides the outcome, so a bad replacement can
    only fail closed (quarantine/escalate), never publish.
    """
    stated, recomputed = arithmetic.get("stated_total"), arithmetic.get("recomputed")
    if stated is None or recomputed is None:
        return None
    pat = re.compile(r"(?<![\d.])" + re.escape(_fmt_num(stated)) + r"(?![\d.])")
    fixed, n = pat.subn(_fmt_num(recomputed), claim, count=1)
    return fixed if n else None


def _process_claim(index, claim, sources, facts, correct_numbers, counter):
    """Check one claim (counting checker calls), optionally correcting
    NUMBER_OFF and rechecking. Returns the checkpoint entry."""
    rounds = []
    current = claim
    while True:
        counter[0] += 1
        v = check_claim(current, sources, facts)
        print(f"CHECK claim {index}: {v.verdict} (checker call #{counter[0]})")
        if v.verdict == "NUMBER_OFF" and correct_numbers and len(rounds) < 3:
            fixed = _correct_claim(current, v.arithmetic)
            if fixed and fixed != current:
                rounds.append({"from": current, "to": fixed,
                               "arithmetic": v.arithmetic})
                print(f"CORRECT claim {index}: {current!r} -> {fixed!r} "
                      f"(recomputed {_fmt_num(v.arithmetic['recomputed'])})")
                current = fixed
                continue
        break
    entry = {"index": index, "claim": claim, "verdict": v.verdict,
             "route": ROUTE[v.verdict], "quote": v.quote, "source": v.source,
             "conflict_quotes": v.conflict_quotes, "arithmetic": v.arithmetic,
             "note": v.note, "decision": None, "corrections": rounds}
    if rounds:
        entry["final_claim"] = current
        if v.verdict == "SUPPORTED":
            entry["route"] = "published_corrected"
        elif v.verdict == "NUMBER_OFF":
            entry["route"] = "corrected"
        else:
            entry["route"] = "escalated"
    return entry


def _expected_route(verdict, corrections):
    """The only route a verdict may carry (published_corrected needs
    correction rounds and a SUPPORTED recheck)."""
    if verdict == "SUPPORTED":
        return "published_corrected" if corrections else "published"
    if verdict == "NUMBER_OFF":
        return "corrected"
    return "escalated"


def _route_result(entries, already_complete=False):
    out = {"published": [], "corrected": [], "escalated": [],
           "already_complete": already_complete}
    for e in entries:
        if e.get("verdict") not in VERDICTS:
            raise SystemExit(f"route ditolak: verdict tidak dikenal {e.get('verdict')!r}")
        want = _expected_route(e["verdict"], e.get("corrections"))
        if e.get("route") != want:
            raise SystemExit(f"route ditolak: verdict {e['verdict']} route "
                             f"{e.get('route')!r} != {want!r}")
        item = {"claim": e.get("final_claim", e["claim"]), "verdict": e["verdict"],
                "quote": e["quote"], "source": e["source"],
                "conflict_quotes": e["conflict_quotes"],
                "arithmetic": e["arithmetic"], "note": e["note"],
                "decision": e["decision"], "corrections": e["corrections"]}
        if e["route"] in ("published", "published_corrected"):
            item["action"] = ("published with verbatim quote" if e["route"] == "published"
                              else "corrected number rechecked SUPPORTED, published")
            if already_complete:
                # Resume of a COMPLETE checkpoint must not hand the
                # caller a fresh published list to publish twice.
                item["action"] = "already published in the completed run; not republished"
                out.setdefault("previously_published", []).append(item)
            else:
                out["published"].append(item)
        elif e["route"] == "corrected":
            item["action"] = "returned to drafter with recomputed value"
            out["corrected"].append(item)
        else:
            item["action"] = ("STOP - escalated to human, not published"
                              if e["decision"] is None else
                              f"human decision stored: {e['decision']}")
            out["escalated"].append(item)
    return out


def run_loop(draft=None, sources=None, correct_numbers=False):
    draft = draft if draft is not None else generator()
    sources = sources if sources is not None else DEMO_SOURCES
    facts = numeric_facts(sources)
    counter = [0]
    entries = [_process_claim(i, c, sources, facts, correct_numbers, counter)
               for i, c in enumerate(split_claims(draft))]
    result = _route_result(entries)
    result["checker_calls"] = counter[0]
    return result


def _fingerprint(draft, sources):
    return hashlib.sha256(
        json.dumps([draft, sources], ensure_ascii=False).encode()).hexdigest()


def _chain(prev, entry):
    body = {k: v for k, v in entry.items() if k != "chain"}
    return hashlib.sha256(
        (prev + json.dumps(body, ensure_ascii=False, sort_keys=True)).encode()
    ).hexdigest()


def _seal(state):
    """Chain entries, then seal the whole header+entries into
    state_chain. pending_decisions, decision_history, checker_calls,
    total, mode, versions and the complete flag are all inside the
    seal, so a casual edit to any of them is rejected on load.
    Tamper-evidence only, not cryptography (no secret)."""
    prev = state["fingerprint"]
    for e in state["done"]:
        e["chain"] = _chain(prev, e)
        prev = e["chain"]
    body = {k: v for k, v in state.items() if k != "state_chain"}
    state["state_chain"] = hashlib.sha256(
        (prev + json.dumps(body, ensure_ascii=False, sort_keys=True)).encode()
    ).hexdigest()
    return state


def _save(path, state):
    _seal(state)
    directory = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".ckpt-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(state, f, ensure_ascii=False, indent=1)
            f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)
        dfd = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def _validate_decisions(decisions, total):
    """Reject human decisions that cannot ever apply, loudly.

    An out-of-range/negative index (a judge typo like --decide 99=reject
    on a 5-claim draft) must fail with rc!=0 instead of being stored
    silently in pending_decisions where the decision is lost. Unknown
    decision words and non-integer indices are rejected the same way.
    """
    for k, v in decisions.items():
        if isinstance(k, bool) or not isinstance(k, int):
            raise SystemExit(f"--decide {k!r}={v}: indeks bukan angka bulat, "
                             f"keputusan ditolak")
        if not 0 <= k < total:
            raise SystemExit(f"--decide {k}={v} ditolak: indeks di luar rentang "
                             f"0..{total - 1} (total {total} klaim)")
        if v not in ("approve", "reject"):
            raise SystemExit(f"--decide {k}={v} ditolak: keputusan tidak dikenal, "
                             f"hanya approve|reject")


_STATE_KEYS = {"schema_version", "checker_version", "fingerprint", "total",
               "correct_numbers", "checker_calls", "done",
               "pending_decisions", "decision_history", "complete",
               "state_chain"}
_ENTRY_KEYS = {"index", "claim", "verdict", "route", "quote", "source",
               "conflict_quotes", "arithmetic", "note", "decision",
               "corrections", "chain"}
_HISTORY_KINDS = {"decision", "correction", "pending", "pending_correction"}


def _load(path, draft, sources, claims, correct_numbers=False):
    """Load and validate a checkpoint WITHOUT calling the checker.

    Explicit if+exception throughout (no assert: python -O must not
    strip checkpoint validation)."""
    def bad(msg):
        raise ValueError(msg)
    try:
        with open(path) as f:
            state = json.load(f)
        if not isinstance(state, dict):
            bad("checkpoint bukan objek JSON")
        if set(state) != _STATE_KEYS:
            bad(f"field checkpoint tidak dikenal/kurang: "
                f"{sorted(set(state) ^ _STATE_KEYS)} (skema asing ditolak)")
        if isinstance(state["schema_version"], bool) or \
                state["schema_version"] != SCHEMA_VERSION:
            bad(f"schema_version asing {state['schema_version']!r}, "
                f"hanya {SCHEMA_VERSION} diterima; buang checkpoint lama")
        if state["checker_version"] != _checker_version():
            bad("versi kode checker berubah sejak checkpoint ditulis; "
                "vonis lama tidak dipakai ulang, buang checkpoint")
        if state["fingerprint"] != _fingerprint(draft, sources):
            bad("checkpoint basi: draft/sumber berubah")
        if isinstance(state["total"], bool) or state["total"] != len(claims):
            bad("checkpoint total tidak cocok")
        if not isinstance(state["correct_numbers"], bool):
            bad("mode correct_numbers checkpoint rusak")
        if state["correct_numbers"] != bool(correct_numbers):
            bad("mode --correct-numbers beda dari checkpoint "
                f"({state['correct_numbers']}); ulangi flag yang sama saat resume")
        if not isinstance(state["complete"], bool):
            bad("flag complete checkpoint rusak")
        if not isinstance(state["done"], list) or len(state["done"]) > len(claims):
            bad("done checkpoint rusak")
        if state["complete"] != (len(state["done"]) == len(claims)):
            bad("flag complete tidak konsisten dengan done/total")
        pending = state["pending_decisions"]
        if not isinstance(pending, dict):
            bad("pending_decisions checkpoint rusak")
        for k, v in pending.items():
            if not isinstance(k, str) or not re.fullmatch(r"[0-9]+", k):
                bad(f"pending_decisions indeks bukan angka: {k!r}")
            if not 0 <= int(k) < len(claims):
                bad(f"pending_decisions indeks di luar rentang: {k}")
            if int(k) < len(state["done"]):
                bad(f"pending_decisions untuk klaim selesai: {k}")
            if v not in ("approve", "reject"):
                bad(f"pending_decisions keputusan tidak dikenal: {v!r}")
        history = state["decision_history"]
        if not isinstance(history, list):
            bad("decision_history checkpoint rusak")
        last_decision = {}
        for n, h in enumerate(history, 1):
            if not isinstance(h, dict) or set(h) != {"seq", "index", "decision",
                                                     "previous", "kind"}:
                bad("entri decision_history rusak")
            if h["seq"] != n or isinstance(h["index"], bool) or \
                    not isinstance(h["index"], int) or \
                    not 0 <= h["index"] < len(claims):
                bad("seq/index decision_history rusak")
            if h["decision"] not in ("approve", "reject") or \
                    h["previous"] not in (None, "approve", "reject") or \
                    h["previous"] == h["decision"] or \
                    h["kind"] not in _HISTORY_KINDS:
                bad("isi decision_history rusak")
            last_decision[h["index"]] = h["decision"]
        prev = state["fingerprint"]
        recomputed_calls = 0
        for i, e in enumerate(state["done"]):
            if not isinstance(e, dict) or \
                    set(e) not in (_ENTRY_KEYS, _ENTRY_KEYS | {"final_claim"}):
                bad(f"field entri {i} tidak dikenal/kurang")
            if e["index"] != i or e["claim"] != claims[i]:
                bad("urutan klaim checkpoint tidak cocok draft")
            if e["verdict"] not in VERDICTS:
                bad("verdict checkpoint tidak dikenal")
            if not isinstance(e["corrections"], list) or len(e["corrections"]) > 3:
                bad("corrections checkpoint rusak")
            for r in e["corrections"]:
                if not isinstance(r, dict) or set(r) != {"from", "to", "arithmetic"} or \
                        not isinstance(r["from"], str) or not isinstance(r["to"], str) or \
                        not isinstance(r["arithmetic"], dict):
                    bad("entri corrections rusak")
            if bool(e["corrections"]) != ("final_claim" in e):
                bad("final_claim tidak konsisten dengan corrections")
            if "final_claim" in e and not isinstance(e["final_claim"], str):
                bad("final_claim rusak")
            if e["route"] != _expected_route(e["verdict"], e["corrections"]):
                bad(f"route {e['route']!r} tidak cocok verdict {e['verdict']}")
            if e["decision"] not in (None, "approve", "reject"):
                bad("decision checkpoint tidak dikenal")
            if e["decision"] is not None and e["route"] != "escalated":
                bad("keputusan manusia hanya untuk eskalasi")
            if e["decision"] is not None and \
                    last_decision.get(i) != e["decision"]:
                bad("decision tanpa riwayat append-only yang cocok")
            if not isinstance(e["quote"], str):
                bad("quote checkpoint rusak")
            # source is a 0-based index, or -1 when there is no quote
            if isinstance(e["source"], bool) or \
                    not isinstance(e["source"], int) or \
                    not -1 <= e["source"] < len(sources):
                bad("source checkpoint rusak")
            if e["verdict"] == "SUPPORTED" and (not e["quote"] or e["source"] < 0):
                bad("SUPPORTED tanpa quote/source")
            if not isinstance(e["conflict_quotes"], list) or any(
                    not isinstance(q, dict) or
                    set(q) not in ({"source", "quote"},
                                   {"source", "value", "quote"}) or
                    not isinstance(q["quote"], str) or
                    isinstance(q["source"], bool) or
                    not isinstance(q["source"], int) or
                    not 0 <= q["source"] < len(sources)
                    for q in e["conflict_quotes"]):
                bad("conflict_quotes checkpoint rusak")
            if e["arithmetic"] is not None and not isinstance(e["arithmetic"], dict):
                bad("arithmetic checkpoint rusak")
            if e["verdict"] == "NUMBER_OFF" and not isinstance(e["arithmetic"], dict):
                bad("NUMBER_OFF tanpa arithmetic")
            if not isinstance(e["note"], str):
                bad("note checkpoint rusak")
            if e["chain"] != _chain(prev, e):
                bad("rantai hash checkpoint rusak (palsu/rusak)")
            prev = e["chain"]
            recomputed_calls += 1 + len(e["corrections"])
        for k, v in pending.items():
            if last_decision.get(int(k)) != v:
                bad("pending_decisions tanpa riwayat yang cocok")
        if isinstance(state["checker_calls"], bool) or \
                not isinstance(state["checker_calls"], int) or \
                state["checker_calls"] != recomputed_calls:
            bad(f"checker_calls {state['checker_calls']!r} != hitung ulang "
                f"dari entri {recomputed_calls}")
        body = {k: v for k, v in state.items() if k != "state_chain"}
        seal = hashlib.sha256(
            (prev + json.dumps(body, ensure_ascii=False, sort_keys=True)).encode()
        ).hexdigest()
        if state["state_chain"] != seal:
            bad("seal header checkpoint rusak (pending/history/counter/mode diedit)")
        return state
    except (ValueError, KeyError, TypeError, OSError) as e:
        raise SystemExit(f"CHECKPOINT REJECTED: {e}")


def _record_decision(state, index, want, kind):
    """Append-only human-decision history; a change is a correction
    entry naming the previous value, never a silent overwrite."""
    previous = None
    for h in reversed(state["decision_history"]):
        if h["index"] == index:
            previous = h["decision"]
            break
    if previous == want:
        return False
    if previous is not None and kind == "decision":
        kind = "correction"
    if previous is not None and kind == "pending":
        kind = "pending_correction"
    state["decision_history"].append(
        {"seq": len(state["decision_history"]) + 1, "index": index,
         "decision": want, "previous": previous, "kind": kind})
    return True


def _apply_decisions(state, decisions, interactive):
    """Store human decisions for escalated claims; caller saves (seals)."""
    for e in state["done"]:
        want = decisions.get(e["index"])
        if want is None and interactive and e["route"] == "escalated" \
                and e["decision"] is None:
            print(f"ESCALATED claim {e['index']}: {e['claim']}")
            for q in e["conflict_quotes"]:
                print(f"  source {q['source'] + 1}: {q['quote']}")
            if e["note"]:
                print(f"  note: {e['note']}")
            want = input("Human decision [approve/reject/skip]: ").strip().lower()
            want = want if want in ("approve", "reject") else None
        if want is not None:
            if e["route"] != "escalated":
                raise SystemExit(f"--decide {e['index']}: klaim tidak dieskalasi "
                                 f"(route={e['route']}), keputusan ditolak")
            state["pending_decisions"].pop(str(e["index"]), None)
            if e["decision"] != want:
                _record_decision(state, e["index"], want, "decision")
                e["decision"] = want
                print(f"DECISION claim {e['index']}: {want} (stored in checkpoint)")


def run_with_checkpoint(stop_after=None, draft=None, sources=None,
                        checkpoint=CKPT, decisions=None,
                        correct_numbers=False, resume=False, interactive=False):
    """Process claims one by one, checkpointing each finished claim.

    stop_after=N stops after N claims total (simulating a crash/pause).
    resume=True continues from the checkpoint in this (new) process:
    finished claims and stored human decisions are reused and the
    checker is not called again for them. Resuming a COMPLETE
    checkpoint returns already_complete=True with published=[] (the
    earlier list is under previously_published) so nothing publishes
    twice; a new human decision may still be recorded.
    """
    draft = draft if draft is not None else generator()
    sources = sources if sources is not None else DEMO_SOURCES
    decisions = decisions or {}
    claims = split_claims(draft)
    _validate_decisions(decisions, len(claims))
    if resume:
        if not os.path.exists(checkpoint):
            raise SystemExit("CHECKPOINT REJECTED: resume tanpa checkpoint")
        state = _load(checkpoint, draft, sources, claims, correct_numbers)
        for e in state["done"]:
            print(f"REUSE claim {e['index']}: {e['verdict']} route={e['route']} "
                  f"decision={e['decision']} (from checkpoint, checker not called)")
    else:
        state = {"schema_version": SCHEMA_VERSION,
                 "checker_version": _checker_version(),
                 "fingerprint": _fingerprint(draft, sources),
                 "total": len(claims), "correct_numbers": bool(correct_numbers),
                 "checker_calls": 0, "done": [], "pending_decisions": {},
                 "decision_history": [], "complete": False,
                 "state_chain": ""}
    for k, v in decisions.items():
        if k >= len(state["done"]):
            if state["pending_decisions"].get(str(k)) != v:
                _record_decision(state, k, v, "pending")
                state["pending_decisions"][str(k)] = v
    effective = {int(k): v for k, v in state["pending_decisions"].items()}
    effective.update(decisions)
    if state["complete"]:
        _apply_decisions(state, effective, interactive)
        _save(checkpoint, state)
        print(f"ALREADY COMPLETE: {len(state['done'])}/{len(claims)} claims, "
              f"checker_calls={state['checker_calls']}; published list not "
              f"returned again (already_complete)")
        result = _route_result(state["done"], already_complete=True)
        result["checker_calls"] = state["checker_calls"]
        return result
    counter = [state["checker_calls"]]
    facts = numeric_facts(sources)
    while len(state["done"]) < len(claims):
        i = len(state["done"])
        entry = _process_claim(i, claims[i], sources, facts,
                               correct_numbers, counter)
        state["done"].append(entry)
        state["checker_calls"] = counter[0]
        _apply_decisions(state, effective, interactive)
        state["complete"] = len(state["done"]) == len(claims)
        _save(checkpoint, state)
        if stop_after is not None and len(state["done"]) >= stop_after \
                and len(state["done"]) < len(claims):
            print(f"STOPPED halfway: {len(state['done'])}/{len(claims)} "
                  f"checkpointed, checker_calls={counter[0]}")
            return None
    _apply_decisions(state, effective, interactive)
    state["complete"] = True
    _save(checkpoint, state)
    print(f"COMPLETE: {len(state['done'])}/{len(claims)} claims processed, "
          f"checker_calls={counter[0]}")
    result = _route_result(state["done"])
    result["checker_calls"] = counter[0]
    return result


# ---------------------------------------------------------------- live agent
# A real model drafts and calls claimguard_check as a tool. The model
# proposes; deterministic code disposes: publication requires the last
# checked draft to be all-SUPPORTED and the published text to equal that
# draft, and the checker always runs against the caller's trusted
# sources (sources the model passes must equal the trusted sources
# exactly or the tool call is rejected, so the model cannot invent a
# source that supports its own claim). Every
# model call, tool call, verdict and decision lands in an audit trail.
# No retry on provider errors: 402/429 (or any HTTP error) stops the
# loop and escalates, so a free-tier key can never be drained by loops.
# Truncation (finish_reason="length", 31 Dec judge run: reasoning ate
# all 800 max_tokens, content empty, the identical nudge was resent
# 4x and burned the whole call budget): reasoning is capped from the
# first call (OpenRouter unified `reasoning.max_tokens`; it counts
# against max_tokens, so max_tokens leaves room for visible output),
# a truncated response is never executed (no tool call, no decision
# parsed from partial content), and each length advances a recovery
# ladder -- bigger max_tokens, smaller reasoning cap, a different
# instruction, then forced tool call, then forced JSON decision with
# reasoning off. No payload is ever resent identical, recovery is
# capped at 3 length responses, and max_model_calls is unchanged:
# the ladder spends the same budget, it never extends it. Endpoints
# that reject the `reasoning` field can set CLAIMGUARD_LLM_REASONING=off.

LIVE_MAX_TOKENS = 1600
LIVE_REASONING_TOKENS = 512
# (max_tokens, reasoning, tool_choice, instruction) per length stage.
_LENGTH_LADDER = (
    (3200, {"max_tokens": 256, "exclude": True}, "auto",
     "Your previous reply was truncated (finish_reason=length) before "
     "any usable output. Do not deliberate. Take the shortest path "
     "now: if verdicts already exist, delete every non-SUPPORTED "
     "claim from the checked draft and call claimguard_check once on "
     "the repaired draft, or reply with the escalate JSON only. If no "
     "verdicts exist yet, call claimguard_check once on your draft. "
     "No explanation, no prose."),
    (3200, {"max_tokens": 64, "exclude": True},
     {"type": "function", "function": {"name": "claimguard_check"}},
     "Truncated again (length, recovery 2). You must call "
     "claimguard_check in this reply -- no decision text. Draft: "
     "only verbatim SUPPORTED sentences from the sources (drop every "
     "claim the verdicts did not support), sources exactly as given."),
    (1200, {"enabled": False, "exclude": True}, "none",
     "Truncated again (length, recovery 3, final). Tools are off for "
     "this reply. Reply with the JSON decision only, nothing else: "
     "publish only if the last checked draft was all-SUPPORTED, "
     "otherwise escalate with that exact checked draft as text."),
)

LIVE_SYSTEM = (
    "You are a drafting agent guarded by ClaimGuard. Draft factual claims "
    "ONLY as sentences copied verbatim from the trusted sources given in "
    "the task; never paraphrase a fact and never add a fact that is not "
    "in the sources. Before publishing you MUST call the claimguard_check "
    "tool with your draft and the trusted sources exactly as given. "
    "Then decide from the verdicts: if every claim is SUPPORTED, reply "
    "with JSON only: {\"action\":\"publish\",\"text\":\"<the exact checked "
    "draft>\",\"reason\":\"...\"}. If any claim is NUMBER_OFF, CONFLICT or "
    "QUARANTINE, either repair the draft (use the recomputed number, or "
    "remove/replace the unsupported or conflicting claim with a verbatim "
    "supported sentence) and call claimguard_check again on the repaired "
    "draft, or, if the task requires that exact claim, reply with JSON "
    "only: {\"action\":\"escalate\",\"text\":\"<the checked draft>\","
    "\"reason\":\"...\"}. Never publish a draft that was not just checked "
    "all-SUPPORTED. Reply with the JSON decision only, no prose around it."
)

TOOL_SPEC = {
    "type": "function",
    "function": {
        "name": "claimguard_check",
        "description": ("Check every claim in a draft against the trusted "
                        "sources. Returns SUPPORTED/CONFLICT/NUMBER_OFF/"
                        "QUARANTINE per claim with verbatim quotes. "
                        "Publish only an all-SUPPORTED draft; repair and "
                        "recheck, or escalate CONFLICT/QUARANTINE to a human."),
        "parameters": {
            "type": "object",
            "properties": {
                "draft": {"type": "string"},
                "sources": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["draft", "sources"],
            "additionalProperties": False,
        },
    },
}


_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _live_gate_error(model, base_url, key, allow_paid):
    """Rp0 gate for the live path; returns an error string or None.

    Keyless only for an exact localhost/127.0.0.1/::1 hostname;
    remote requires a key; a :free name is trusted only on
    openrouter.ai; anything else needs allow_paid == "1"."""
    if not model:
        return ("live agent: set CLAIMGUARD_LLM_MODEL (a :free model id "
                "or a local model keeps the run at Rp0)")
    try:
        url = urllib.parse.urlparse(base_url or "")
        host = (url.hostname or "").lower()
    except ValueError:
        return f"live agent: CLAIMGUARD_LLM_BASE_URL is not a valid URL: {base_url!r}"
    if url.scheme not in ("http", "https") or not host:
        return f"live agent: CLAIMGUARD_LLM_BASE_URL refused: {base_url!r}"
    if host in _LOCAL_HOSTS:
        return None
    if not key:
        return ("live agent: remote endpoint requires CLAIMGUARD_LLM_API_KEY "
                "in the environment (never commit a key); keyless is allowed "
                "only for a localhost base URL")
    if allow_paid == "1":
        return None
    if not (model.endswith(":free") or model == "openrouter/free"):
        return (f"live agent: model {model!r} is not a :free model; "
                "refusing to spend. Set CLAIMGUARD_LLM_ALLOW_PAID=1 "
                "only if you accept paid calls.")
    if host != "openrouter.ai":
        return (f"live agent: model name {model!r} is not proof of Rp0 "
                f"billing on remote host {host}; use openrouter.ai, a "
                "localhost server, or set CLAIMGUARD_LLM_ALLOW_PAID=1 "
                "consciously.")
    return None


def _env_transport(payload):
    """Default transport: OpenAI-compatible endpoint, key from env only.

    Returns (http_status, response_dict). The key is never logged.
    Network/timeout/invalid-JSON failures return a non-200 status so
    the loop escalates with an audit record instead of crashing.
    """
    base = os.environ.get("CLAIMGUARD_LLM_BASE_URL",
                          "https://openrouter.ai/api/v1").rstrip("/")
    key = os.environ.get("CLAIMGUARD_LLM_API_KEY") or \
        os.environ.get("OPENROUTER_API_KEY")
    host = (urllib.parse.urlparse(base).hostname or "").lower()
    if not key and host not in _LOCAL_HOSTS:
        raise SystemExit("live agent: remote endpoint requires "
                         "CLAIMGUARD_LLM_API_KEY in the environment "
                         "(never commit a key); keyless is allowed only "
                         "for a localhost base URL")
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(
        base + "/chat/completions", data=json.dumps(payload).encode(),
        method="POST", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            raw = r.read(MAX_RESPONSE_CHARS + 1)
            if len(raw) > MAX_RESPONSE_CHARS:
                return 502, {"error": "provider response too large"}
            return r.status, json.loads(raw.decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:500]
        return e.code, {"error": body}
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        return 502, {"error": f"{type(e).__name__}: {e}"[:500]}


def _norm_text(t):
    return " ".join(str(t).split())


def _draft_sha256(text):
    return hashlib.sha256(_norm_text(text).encode()).hexdigest()


def _is_publishable(draft, verdicts, publish_text=None):
    """Deterministic publish gate, outside the model: a non-empty
    checked draft, a non-empty verdict list with every verdict
    SUPPORTED, and publish text whose normalized sha256 equals the
    checked draft's. Empty draft / empty verdicts never publish."""
    if not isinstance(draft, str) or not draft.strip():
        return False
    if not isinstance(verdicts, list) or not verdicts:
        return False
    if any(not isinstance(v, dict) or v.get("verdict") != "SUPPORTED"
           or not str(v.get("claim") or "").strip() for v in verdicts):
        return False
    if publish_text is not None:
        if not isinstance(publish_text, str) or not publish_text.strip():
            return False
        if _draft_sha256(publish_text) != _draft_sha256(draft):
            return False
    return True


def _parse_decision(content):
    if not isinstance(content, str) or not content.strip() or \
            len(content) > MAX_CONTENT_CHARS:
        return None
    text = content.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        d = json.loads(text)
    except ValueError:
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            return None
        try:
            d = json.loads(m.group(0))
        except ValueError:
            return None
    if not isinstance(d, dict) or set(d) - {"action", "text", "reason"}:
        return None
    if d.get("action") not in ("publish", "escalate"):
        return None
    if not isinstance(d.get("text"), str) or \
            len(d["text"]) > MAX_DRAFT_CHARS:
        return None
    if "reason" in d and (not isinstance(d["reason"], str) or
                          len(d["reason"]) > 2000):
        return None
    return d


def run_live_agent(task, sources, model=None, transport=None,
                   max_model_calls=5, audit_path=None):
    """Model drafts -> claimguard_check tool -> repair/recheck or
    publish/escalate, enforced by code. Returns outcome + audit trail.

    transport(payload) -> (status, response_dict); injectable so tests
    can supply a credentialed transport without a key in env or files.
    Hardening (30 Dec audit): exactly one tool call per response with
    a unique tool_call_id, strict tool arguments (draft + the exact
    trusted sources; model-invented sources are rejected, not
    silently swapped), bounded task/draft/sources/model/tool calls
    and response size, transport errors escalate with an audit
    record, publish and escalate text must hash-match the checked
    draft, and an empty draft/verdict list never publishes.
    """
    if not isinstance(task, str) or not task.strip() or \
            len(task) > MAX_TASK_CHARS:
        raise SystemExit("live agent: task kosong/terlalu panjang ditolak")
    if not isinstance(sources, list) or not sources or any(
            not isinstance(s, str) or not s.strip() or
            len(s) > MAX_SOURCE_CHARS for s in sources) or \
            sum(len(s) for s in sources) > MAX_SOURCES_CHARS:
        raise SystemExit("live agent: sources kosong/terlalu besar ditolak")
    if isinstance(max_model_calls, bool) or \
            not isinstance(max_model_calls, int) or \
            not 1 <= max_model_calls <= MAX_MODEL_CALLS:
        raise SystemExit(f"live agent: max_model_calls harus 1..{MAX_MODEL_CALLS}")
    model = model or os.environ.get("CLAIMGUARD_LLM_MODEL")
    if transport is None:
        # Real env transport: full Rp0 gate (keyless localhost only,
        # :free trusted only on openrouter.ai).
        err = _live_gate_error(
            model,
            os.environ.get("CLAIMGUARD_LLM_BASE_URL",
                           "https://openrouter.ai/api/v1"),
            os.environ.get("CLAIMGUARD_LLM_API_KEY") or
            os.environ.get("OPENROUTER_API_KEY"),
            os.environ.get("CLAIMGUARD_LLM_ALLOW_PAID"))
        if err:
            raise SystemExit(err)
    else:
        # Caller-injected transport (offline tests): no billing is
        # possible through it, but keep the paid-name refusal so a
        # paid id is never silently accepted.
        if not model:
            raise SystemExit("live agent: set CLAIMGUARD_LLM_MODEL (a :free "
                             "model id keeps the run at Rp0)")
        if not (model.endswith(":free") or model == "openrouter/free") and \
                os.environ.get("CLAIMGUARD_LLM_ALLOW_PAID") != "1":
            raise SystemExit(f"live agent: model {model!r} is not a :free model; "
                             "refusing to spend. Set CLAIMGUARD_LLM_ALLOW_PAID=1 "
                             "only if you accept paid calls.")
    transport = transport or _env_transport
    audit, usage_total = [], {"prompt_tokens": 0, "completion_tokens": 0,
                              "total_tokens": 0, "cost": 0}

    def log(event):
        event = {"seq": len(audit) + 1, **event}
        audit.append(event)
        print("AUDIT", json.dumps(event, ensure_ascii=False))
        if audit_path:
            with open(audit_path, "a") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")

    messages = [
        {"role": "system", "content": LIVE_SYSTEM},
        {"role": "user", "content":
            f"Task: {task}\n\nTrusted sources (copy claim sentences "
            f"verbatim from these, pass them unchanged to the tool):\n"
            + json.dumps(sources, ensure_ascii=False)},
    ]
    last_draft, last_verdicts, calls, tool_calls_total = None, None, 0, 0
    seen_tool_ids = set()
    outcome = None
    length_stage = 0  # 0 = normal call; 1..3 = recovery ladder rung
    nudges = 0
    reasoning_off = os.environ.get("CLAIMGUARD_LLM_REASONING") == "off"
    while calls < max_model_calls and outcome is None:
        calls += 1
        if length_stage:
            max_tokens, reasoning, tool_choice, _instr = \
                _LENGTH_LADDER[length_stage - 1]
        else:
            max_tokens, tool_choice = LIVE_MAX_TOKENS, "auto"
            reasoning = {"max_tokens": LIVE_REASONING_TOKENS,
                         "exclude": True}
        payload = {"model": model, "messages": messages,
                   "tools": [TOOL_SPEC], "tool_choice": tool_choice,
                   "temperature": 0, "max_tokens": max_tokens}
        if not reasoning_off:
            payload["reasoning"] = reasoning
        try:
            status, resp = transport(payload)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
            status, resp = 502, {"error": f"{type(e).__name__}: {e}"[:500]}
        if not isinstance(resp, dict) or \
                len(json.dumps(resp, ensure_ascii=False, default=str)) \
                > MAX_RESPONSE_CHARS:
            status, resp = 502, {"error": "provider response invalid/too large"}
        usage = resp.get("usage") if isinstance(resp.get("usage"), dict) else {}
        for k in usage_total:
            if isinstance(usage.get(k), (int, float)) and \
                    not isinstance(usage.get(k), bool):
                usage_total[k] += usage[k]
        if status != 200:
            log({"type": "provider_error", "model": model, "http": status,
                 "error": str(resp.get("error", ""))[:500], "usage": usage,
                 "action": "stop_no_retry_escalate"})
            outcome = {"outcome": "escalated", "text": last_draft or "",
                       "reason": f"provider HTTP {status}; stopped without "
                                 "retry, human decides"}
            break
        choices = resp.get("choices")
        choice = choices[0] if isinstance(choices, list) and choices \
            and isinstance(choices[0], dict) else {}
        msg = choice.get("message") if isinstance(choice.get("message"), dict) else {}
        tool_calls = msg.get("tool_calls") or []
        if not isinstance(tool_calls, list):
            tool_calls = [tool_calls]
        log({"type": "model_call", "model": resp.get("model", model),
             "finish_reason": choice.get("finish_reason"),
             "tool_calls": [t.get("function", {}).get("name")
                            if isinstance(t, dict) else None
                            for t in tool_calls],
             "max_tokens": max_tokens,
             "reasoning": None if reasoning_off else reasoning,
             "tool_choice": tool_choice if isinstance(tool_choice, str)
                            else "forced:claimguard_check",
             "length_stage": length_stage,
             "usage": usage})
        if choice.get("finish_reason") == "length":
            # Truncated: partial content/tool args are never executed
            # or parsed, and the identical request is never resent --
            # advance the ladder (different caps, tool_choice and
            # instruction) or, after the last rung, escalate inside
            # the same budget instead of burning the remaining calls.
            if length_stage >= len(_LENGTH_LADDER):
                log({"type": "length_exhausted",
                     "length_responses": length_stage + 1,
                     "action": "escalate_no_more_retries"})
                outcome = {"outcome": "escalated",
                           "text": last_draft or "",
                           "reason": "model reply truncated "
                                     "(finish_reason=length) after "
                                     f"{len(_LENGTH_LADDER)} changed-strategy "
                                     "recoveries; human decides"}
                break
            length_stage += 1
            nxt = _LENGTH_LADDER[length_stage - 1]
            log({"type": "length_recovery", "stage": length_stage,
                 "next_max_tokens": nxt[0], "next_reasoning": nxt[1],
                 "next_tool_choice": nxt[2] if isinstance(nxt[2], str)
                                     else "forced:claimguard_check",
                 "truncated_tool_calls_discarded": len(tool_calls),
                 "truncated_content_chars":
                     len(msg["content"]) if isinstance(
                         msg.get("content"), str) else 0})
            if isinstance(msg.get("content"), str) and msg["content"].strip():
                messages.append({"role": "assistant",
                                 "content": msg["content"][:2000]})
            messages.append({"role": "user", "content": nxt[3]})
            continue
        length_stage = 0  # usable reply: next call is a normal call
        if tool_calls:
            messages.append({"role": "assistant",
                             "content": msg.get("content"),
                             "tool_calls": tool_calls})
            if len(tool_calls) != 1:
                log({"type": "tool_rejected",
                     "why": f"{len(tool_calls)} tool calls in one response; "
                            "exactly one allowed, none executed"})
                for tc in tool_calls:
                    messages.append(
                        {"role": "tool",
                         "tool_call_id": tc.get("id", "call")
                         if isinstance(tc, dict) else "call",
                         "content": json.dumps(
                             {"error": "exactly one claimguard_check call "
                                       "per response"})})
                continue
            tc = tool_calls[0] if isinstance(tool_calls[0], dict) else {}
            fn = tc.get("function") if isinstance(tc.get("function"), dict) else {}
            tc_id = tc.get("id")
            tool_calls_total += 1
            reject = None
            if tool_calls_total > MAX_TOOL_CALLS:
                reject = f"tool-call budget {MAX_TOOL_CALLS} exhausted"
            elif not isinstance(tc_id, str) or not tc_id or \
                    tc_id in seen_tool_ids:
                reject = "tool_call_id missing or not unique"
            seen_tool_ids.add(tc_id)
            args = None
            if reject is None:
                try:
                    args = fn.get("arguments")
                    if isinstance(args, str):
                        args = json.loads(args)
                except ValueError:
                    args = None
                if fn.get("name") != "claimguard_check" or \
                        not isinstance(args, dict) or \
                        set(args) != {"draft", "sources"}:
                    reject = "call claimguard_check with exactly {draft, sources}"
                elif not isinstance(args["draft"], str) or \
                        not args["draft"].strip() or \
                        len(args["draft"]) > MAX_DRAFT_CHARS:
                    reject = "draft empty or too large"
                elif args["sources"] != sources:
                    reject = ("sources differ from the trusted sources; "
                              "model-supplied sources are rejected")
            if reject is not None:
                log({"type": "tool_rejected", "name": fn.get("name"),
                     "why": reject})
                result = {"error": reject}
            else:
                try:
                    verdicts = check_document(args["draft"], sources)
                except Exception as e:  # checker error: escalate, recorded
                    log({"type": "tool_error", "name": "claimguard_check",
                         "error": f"{type(e).__name__}: {e}"[:500],
                         "action": "escalate"})
                    outcome = {"outcome": "escalated",
                               "text": last_draft or "",
                               "reason": "checker tool error; human decides"}
                    break
                last_draft = args["draft"]
                last_verdicts = [{"claim": v.claim, "verdict": v.verdict,
                                  "quote": v.quote, "source": v.source,
                                  "conflict_quotes": v.conflict_quotes,
                                  "arithmetic": v.arithmetic,
                                  "note": v.note} for v in verdicts]
                # Compact verdicts back to the model (full quotes stay
                # in the local audit): less prompt to deliberate over.
                result = {"verdicts": [
                              {"claim": v["claim"], "verdict": v["verdict"],
                               "note": v["note"],
                               "arithmetic": v["arithmetic"]}
                              for v in last_verdicts],
                          "draft_sha256": _draft_sha256(last_draft),
                          "publishable": _is_publishable(
                              last_draft, last_verdicts, last_draft),
                          "sources_note": "trusted sources used"}
                log({"type": "tool_call", "name": "claimguard_check",
                     "draft": last_draft,
                     "draft_sha256": _draft_sha256(last_draft),
                     "sources_mismatch": False,
                     "verdicts": [v["verdict"] for v in last_verdicts]})
            messages.append({"role": "tool",
                             "tool_call_id": tc_id or "call",
                             "content": json.dumps(result,
                                                   ensure_ascii=False)})
            continue
        decision = _parse_decision(msg.get("content"))
        if decision is None:
            log({"type": "decision_rejected", "why": "no strict JSON decision",
                 "content_preview": str(msg.get("content"))[:200]})
            messages.append({"role": "assistant",
                             "content": msg.get("content")})
            nudges += 1
            messages.append({"role": "user", "content":
                             f"(attempt {nudges}) Call claimguard_check "
                             "on your draft first, then reply with the "
                             "JSON decision only, no prose."})
            continue
        if last_verdicts is None:
            log({"type": "decision_rejected",
                 "why": "decision before any claimguard_check call"})
            messages.append({"role": "assistant",
                             "content": msg.get("content")})
            messages.append({"role": "user", "content":
                             "You have not called claimguard_check yet. "
                             "Call it on your draft before deciding."})
            continue
        if decision["action"] == "escalate":
            if _draft_sha256(decision["text"]) != _draft_sha256(last_draft):
                log({"type": "decision_rejected",
                     "why": "escalate text differs from the checked draft"})
                messages.append({"role": "assistant",
                                 "content": msg.get("content")})
                messages.append({"role": "user", "content":
                                 "Escalate with the exact checked draft "
                                 "as text, or repair and recheck."})
                continue
            log({"type": "decision", "action": "escalate",
                 "reason": decision.get("reason", ""),
                 "draft_sha256": _draft_sha256(last_draft),
                 "verdicts": [v["verdict"] for v in last_verdicts]})
            outcome = {"outcome": "escalated", "text": last_draft,
                       "reason": decision.get("reason", "model escalated")}
        elif _is_publishable(last_draft, last_verdicts, decision["text"]):
            log({"type": "decision", "action": "publish",
                 "reason": decision.get("reason", ""),
                 "draft_sha256": _draft_sha256(last_draft),
                 "verdicts": [v["verdict"] for v in last_verdicts]})
            outcome = {"outcome": "published", "text": last_draft,
                       "reason": decision.get("reason", "all SUPPORTED")}
        else:
            log({"type": "publish_blocked",
                 "verdicts": [v["verdict"] for v in last_verdicts],
                 "why": "publish requires the exact last checked draft "
                        "with every claim SUPPORTED"})
            messages.append({"role": "assistant",
                             "content": msg.get("content")})
            messages.append({"role": "user", "content":
                             "Publish blocked by code: the last checked "
                             "draft is not all-SUPPORTED or your text "
                             "differs from it. Repair the draft and call "
                             "claimguard_check again, or escalate."})
    if outcome is None:
        log({"type": "budget_exhausted", "max_model_calls": max_model_calls,
             "action": "escalate"})
        outcome = {"outcome": "escalated", "text": last_draft or "",
                   "reason": f"model-call budget {max_model_calls} exhausted "
                             "without a publishable draft; human decides"}
    outcome.update({"model": model, "model_calls": calls,
                    "usage": usage_total, "verdicts": last_verdicts or [],
                    "audit": audit})
    log({"type": "final", "outcome": outcome["outcome"],
         "model_calls": calls, "usage": usage_total})
    return outcome



def _parse(argv):
    opts = {"sources": [], "source_files": [], "decisions": {}}
    i = 0
    while i < len(argv):
        a = argv[i]
        def nxt():
            nonlocal i
            i += 1
            if i >= len(argv):
                raise SystemExit(f"{a} butuh nilai")
            return argv[i]
        if a == "--draft":
            opts["draft"] = nxt()
        elif a == "--draft-file":
            opts["draft"] = open(nxt()).read()
        elif a == "--source":
            opts["sources"].append(nxt())
        elif a == "--source-file":
            opts["source_files"].append(nxt())
        elif a == "--checkpoint":
            opts["checkpoint"] = nxt()
        elif a == "--stop-after":
            opts["stop_after"] = int(nxt())
        elif a == "--decide":
            raw = nxt()
            k, sep, v = raw.partition("=")
            if not sep:
                raise SystemExit(f"--decide {raw!r} ditolak: format INDEX=approve|reject")
            if not re.fullmatch(r"-?[0-9]+", k):
                raise SystemExit(f"--decide {raw!r} ditolak: indeks bukan angka")
            if v not in ("approve", "reject"):
                raise SystemExit(f"--decide {raw!r} ditolak: keputusan tidak dikenal, "
                                 f"hanya approve|reject")
            if int(k) in opts["decisions"]:
                raise SystemExit(f"--decide {raw!r} ditolak: indeks {k} sudah "
                                 f"diberi keputusan, duplikat tidak disimpan diam-diam")
            opts["decisions"][int(k)] = v
        elif a == "--resume":
            opts["resume"] = True
        elif a == "--correct-numbers":
            opts["correct_numbers"] = True
        elif a == "--interactive":
            opts["interactive"] = True
        elif a == "--live":
            opts["live"] = True
        elif a == "--task":
            opts["task"] = nxt()
        elif a == "--model":
            opts["model"] = nxt()
        elif a == "--max-model-calls":
            opts["max_model_calls"] = int(nxt())
        elif a == "--audit-file":
            opts["audit_file"] = nxt()
        else:
            raise SystemExit(f"argumen tidak dikenal: {a}")
        i += 1
    for p in opts.pop("source_files"):
        opts["sources"].append(open(p).read())
    return opts


if __name__ == "__main__":
    opts = _parse(sys.argv[1:])
    if opts.get("live"):
        if not opts.get("task") or not opts["sources"]:
            raise SystemExit("--live needs --task and at least one "
                             "--source/--source-file")
        result = run_live_agent(
            opts["task"], opts["sources"], model=opts.get("model"),
            max_model_calls=opts.get("max_model_calls", 5),
            audit_path=opts.get("audit_file"))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        print("LIVE AGENT", result["outcome"].upper(),
              f"model_calls={result['model_calls']}")
        sys.exit(0)
    draft = opts.get("draft")
    sources = opts["sources"] or None
    checkpoint = opts.get("checkpoint", CKPT)
    if opts.get("stop_after") is not None or opts.get("resume") \
            or opts["decisions"] or opts.get("interactive"):
        total = len(split_claims(draft if draft is not None else generator()))
        _validate_decisions(opts["decisions"], total)
        n = opts.get("stop_after")
        if n is not None and not 1 <= n <= total:
            raise SystemExit(f"stop-after di luar 1..{total}")
        if n is not None and not opts.get("resume") and os.path.exists(checkpoint):
            print(f"WARNING: --stop-after tanpa --resume menghapus checkpoint "
                  f"lama {checkpoint} termasuk keputusan manusia di dalamnya")
            os.remove(checkpoint)
        result = run_with_checkpoint(
            stop_after=n, draft=draft, sources=sources, checkpoint=checkpoint,
            decisions=opts["decisions"],
            correct_numbers=opts.get("correct_numbers", False),
            resume=opts.get("resume", False),
            interactive=opts.get("interactive", False))
        if result is not None:
            print(json.dumps(result, ensure_ascii=False, indent=2))
            if opts.get("resume"):
                print("CHECKPOINT PASS")
        sys.exit(0)
    result = run_loop(draft, sources,
                      correct_numbers=opts.get("correct_numbers", False))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if draft is None and sources is None and not opts.get("correct_numbers"):
        if not (len(result["published"]) == 3 and len(result["corrected"]) == 1
                and len(result["escalated"]) == 2
                and {e["verdict"] for e in result["escalated"]}
                == {"CONFLICT", "QUARANTINE"}):
            raise SystemExit(f"AGENT LOOP FAIL: {result}")
        print("AGENT LOOP OK: 3 published, 1 corrected, 2 escalated to human")
