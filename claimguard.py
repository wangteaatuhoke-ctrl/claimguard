#!/usr/bin/env python3
"""ClaimGuard core — deterministic, stdlib only, no model, no network.

Verdicts per claim:
  SUPPORTED   verbatim quote found in a source (quote shown)
  CONFLICT    sources disagree on the same numeric fact (both quotes shown)
  NUMBER_OFF  arithmetic in the claim does not recompute (difference shown)
  QUARANTINE  no verbatim support (incl. paraphrase candidates, flagged)
"""
import re, json, sys
from dataclasses import dataclass, field, asdict

NUM = re.compile(r"\d[\d,]*(?:\.\d+)?%?")
WORD = re.compile(r"[a-z0-9]+")

def norm(s): return re.sub(r"\s+", " ", s.strip().lower())
def nums(s): return [float(x.replace(",", "").rstrip("%")) for x in NUM.findall(s)]
ABBREV = re.compile(r"\b(Dr|Mr|Mrs|Ms|Prof|St)\.\s+")
def sentences(text):
    protected = ABBREV.sub(r"\1<dot> ", text.strip())
    return [s.replace("<dot>", ".").strip()
            for s in re.split(r"(?<=[.!?])\s+", protected) if s.strip()]

def key_before(sentence, num_span_start):
    """Subject key = last 3 content words before a number."""
    words = [w for w in WORD.findall(sentence[:num_span_start].lower())
             if w not in {"the","a","an","is","are","was","were","of","to","in","on","at","and","or","total","from"}]
    return " ".join(words[-3:])


UNITS={"dollars","dollar","seats","participants","teams","percent","rupiah","usd","people"}
FUNC={"for","per","the","a","an","of","to","in","on","at","and","or","is","are","total","overall","altogether"}
def qualifier(text_after):
    words=[w for w in WORD.findall(text_after.lower()) if w not in UNITS and w not in FUNC and w not in {"thousand","million","billion"}]
    return " ".join(words)

MONTHS={"january","february","march","april","may","june","july","august",
        "september","october","november","december"}
SCALE={"thousand":1000.0,"million":1000000.0,"billion":1000000000.0}
WORDNUM={"zero":0,"one":1,"two":2,"three":3,"four":4,"five":5,"six":6,"seven":7,
         "eight":8,"nine":9,"ten":10,"eleven":11,"twelve":12,"thirteen":13,
         "fourteen":14,"fifteen":15,"sixteen":16,"seventeen":17,"eighteen":18,
         "nineteen":19,"twenty":20,"thirty":30,"forty":40,"fifty":50,
         "sixty":60,"seventy":70,"eighty":80,"ninety":90,"hundred":100}

def fact_key(sentence, start, end):
    """Canonical fact key; '8 January' and 'January 9' share one key."""
    k = key_before(sentence, start); q = qualifier(sentence[end:])
    qwords = q.split()
    if qwords and qwords[0] in MONTHS:
        return k + "|" + qwords[0]
    kwords = k.split()
    if kwords and kwords[-1] in MONTHS:
        return " ".join(kwords[:-1]) + "|" + kwords[-1]
    return k + "|" + q

def numeric_facts(sources):
    """{(key): [(source_idx, value, span_sentence), ...]}"""
    facts = {}
    for i, doc in enumerate(sources):
        for sent in sentences(doc):
            for m in NUM.finditer(sent):
                k = fact_key(sent, m.start(), m.end())
                value = float(m.group().replace(",", "").rstrip("%"))
                after = WORD.findall(sent[m.end():].lower())
                if after and after[0] in SCALE:
                    value *= SCALE[after[0]]
                if k:
                    facts.setdefault(k, []).append((i, value, sent))
            # number words, incl. compounds: "twenty-five thousand dollars",
            # "five hundred thousand seats". Requires a unit or scale tail.
            words = list(re.finditer(r"[a-z]+", sent.lower()))
            j = 0
            while j < len(words):
                if words[j].group() not in WORDNUM and words[j].group() not in SCALE:
                    j += 1; continue
                total, current, end, k, saw_scale = 0.0, 0.0, words[j].end(), j, False
                while k < len(words):
                    w = words[k].group()
                    if w in WORDNUM and WORDNUM[w] < 100:
                        current += WORDNUM[w]
                    elif w == "hundred":
                        current = max(current, 1) * 100
                    elif w in SCALE:
                        total += max(current, 1) * SCALE[w]; current = 0.0; saw_scale = True
                    else:
                        break
                    end = words[k].end(); k += 1
                value = total + current
                tail = words[k].group() if k < len(words) else ""
                if value and (tail in UNITS or saw_scale):
                    key = fact_key(sent, words[j].start(), end)
                    facts.setdefault(key, []).append((i, value, sent))
                j = max(k, j + 1)
    return facts

NEG = {"not","no","never","n't"}
def find_verbatim(claim, sources):
    """Whole-sentence verbatim only.

    A proper substring is NOT support: dropping a qualifier ("for students",
    "if they submit tax forms", "until 8 January") or an attribution frame
    ("critics claim ... but officials deny it") widens the claim beyond its
    quote. Fail-closed: the claim must equal a full source sentence after
    case/whitespace normalization (terminal punctuation ignored).
    """
    c = norm(claim).rstrip(".!?")
    restrictive = ("only", "if ", "unless", "until", "for ", "when ", "provided")
    for i, doc in enumerate(sources):
        sents = sentences(doc)
        for idx, sent in enumerate(sents):
            if norm(sent).rstrip(".!?") != c:
                continue
            if sent.rstrip()[-1:] in "?!":
                continue  # a question/exclamation is not a factual assertion
            neighbours = [sents[idx-1] if idx else "", sents[idx+1] if idx+1 < len(sents) else ""]
            blocked = False
            for nb in neighbours:
                n = norm(nb).rstrip(".!?")
                # qualifier spilled into a neighbouring sentence, fragment or
                # not: "Students only." / "Offer valid until 8 January."
                markers = restrictive + ("valid", "required", "applies to",
                                         "subject to", " only", "limited",
                                         "except", "excluding", "deny",
                                         "denies", "claim the following",
                                         "monday", "tuesday", "wednesday",
                                         "thursday", "friday", "saturday",
                                         "sunday")
                if n and any(mk in n for mk in markers):
                    blocked = True
            if not blocked:
                return i, sent
    return None

def copula_facts(sources):
    """{'venue': [(src,'jakarta',span),...]} from 'the venue is jakarta.'"""
    facts = {}
    for i, doc in enumerate(sources):
        for sent in sentences(doc):
            m = re.match(r"(?:the\s+)?([a-z ]+?)\s+(?:is|are|was|were)\s+([a-z][a-z ]*?)\.?$", norm(sent))
            if m and not NUM.search(sent):
                facts.setdefault(m.group(1).strip(), []).append((i, re.sub(r"^(in|on|at)\s+","",m.group(2).strip()), sent))
    return facts

def overlap(claim, sources):
    cw = set(WORD.findall(claim.lower())) - {"the","a","an","is","are","of","to","in"}
    best = (0.0, None, None)
    for i, doc in enumerate(sources):
        for sent in sentences(doc):
            sw = set(WORD.findall(sent.lower()))
            if cw:
                score = len(cw & sw) / len(cw)
                if score > best[0]:
                    best = (score, i, sent)
    return best

def check_arithmetic(claim):
    """'total X from A and B' / 'X% of Y is Z' style recomputation."""
    low = claim.lower(); ns = nums(claim)
    if re.search(r"total\s+(?:is\s+)?\d", low) and len(ns) >= 3:
        total, parts = ns[0], ns[1:]
        if abs(sum(parts) - total) > 0.01:
            return {"stated_total": total, "parts": parts,
                    "recomputed": sum(parts), "difference": round(total - sum(parts), 4)}
    m2 = re.search(r"\b(in total|comprising|consisting of)\b", low)
    if m2 and len(ns) >= 3:
        total, parts = ns[0], ns[1:]
        if abs(sum(parts) - total) > 0.01:
            return {"stated_total": total, "parts": parts,
                    "recomputed": sum(parts), "difference": round(total - sum(parts), 4)}
    mp = re.search(r"(\d[\d,]*(?:\.\d+)?)\s+plus\s+(\d[\d,]*(?:\.\d+)?)\s+equals\s+(\d[\d,]*(?:\.\d+)?)", low)
    if mp:
        a, b, stated = (float(mp.group(1).replace(",", "")),
                        float(mp.group(2).replace(",", "")),
                        float(mp.group(3).replace(",", "")))
        if abs(a + b - stated) > 0.01:
            return {"stated_total": stated, "parts": [a, b],
                    "recomputed": a + b, "difference": round(stated - (a + b), 4)}
    m = re.search(r"(\d+(?:\.\d+)?)(?:%|\s+percent)\s+of\s+(\d[\d,]*(?:\.\d+)?)\s+(?:is|equals)\s+(\d[\d,]*(?:\.\d+)?)", low)
    if m:
        pct, base, stated = (float(m.group(1)), float(m.group(2).replace(",", "")),
                             float(m.group(3).replace(",", "")))
        recomputed = pct / 100 * base
        if abs(recomputed - stated) > 0.01:
            return {"stated_total": stated, "parts": [pct, base],
                    "recomputed": recomputed, "difference": round(stated - recomputed, 4)}
    return None

@dataclass
class Verdict:
    claim: str
    verdict: str
    quote: str = ""
    source: int = -1
    conflict_quotes: list = field(default_factory=list)
    arithmetic: dict = field(default_factory=dict)
    note: str = ""

def check_claim(claim, sources, facts=None):
    facts = facts if facts is not None else numeric_facts(sources)
    arith = check_arithmetic(claim)
    # conflict: claim number for a key, sources disagree on that key.
    # Digit claims scan directly; word-number claims ("five thousand
    # dollars") reuse numeric_facts on the claim itself for their keys.
    claim_keys = [fact_key(claim, m.start(), m.end()) for m in NUM.finditer(claim)]
    if not claim_keys:
        claim_keys = list(numeric_facts([claim]).keys())
    for k in claim_keys:
        entries = facts.get(k, [])
        if not entries:
            base = k.split("|")[0] + "|"
            entries = [e for kk, vv in facts.items() if kk.startswith(base) for e in vv]
        values = {v for _, v, _ in entries}
        srcs = {i for i, _, _ in entries}
        if len(values) > 1:
            spans = []
            seen = set()
            for i, v, sent in entries:
                if (i, v) not in seen:
                    seen.add((i, v)); spans.append({"source": i, "value": v, "quote": sent})
            return Verdict(claim, "CONFLICT", conflict_quotes=spans,
                           arithmetic=arith or {},
                           note=f"sources disagree on '{k}': {sorted(values)}")
    cm = re.match(r"(?:the\s+)?([a-z ]+?)\s+(?:is|are|was|were)\s+([a-z][a-z ]*?)\.?$", norm(claim))
    if cm and not NUM.search(claim):
        entries = copula_facts(sources).get(cm.group(1).strip(), [])
        vals = {v for _, v, _ in entries}; srcs = {i for i, _, _ in entries}
        if len(vals) > 1:
            spans = [{"source": i, "value": v, "quote": s} for i, v, s in entries]
            return Verdict(claim, "CONFLICT", conflict_quotes=spans,
                           note=f"sources disagree on '{cm.group(1).strip()}': {sorted(vals)}")
    # negated restatement of the claim's own number in any source = conflict
    claim_nums = set(nums(claim))
    if claim_nums:
        for i, doc in enumerate(sources):
            for sent in sentences(doc):
                if (set(nums(sent)) & claim_nums
                        and re.search(r"\b(not|never|no longer)\b", sent.lower())
                        and norm(sent).rstrip(".!?") != norm(claim).rstrip(".!?")):
                    return Verdict(claim, "CONFLICT",
                                   conflict_quotes=[{"source": i, "value": sorted(claim_nums)[0], "quote": sent}],
                                   note="a source negates the claimed number")
    hit = find_verbatim(claim, sources)
    if hit and not arith:
        return Verdict(claim, "SUPPORTED", quote=hit[1], source=hit[0])
    if arith:
        return Verdict(claim, "NUMBER_OFF", arithmetic=arith,
                       quote=hit[1] if hit else "", source=hit[0] if hit else -1,
                       note="stated number does not recompute from its own parts")
    score, i, sent = overlap(claim, sources)
    note = ("paraphrase candidate (word overlap %.2f) — verbatim quote required" % score
            if score >= 0.6 else "no supporting quote in any source")
    return Verdict(claim, "QUARANTINE", note=note,
                   quote=sent if score >= 0.6 else "", source=i if score >= 0.6 else -1)

def check_document(draft, sources):
    facts = numeric_facts(sources)
    return [check_claim(c, sources, facts) for c in sentences(draft)]

DEMO_DRAFT = ("The program budget is 5000 dollars. The deadline is 8 January. "
              "The total 120 participants from two groups of 50 and 60 joined. "
              "Winners are paid by bank wire. The event is held in Jakarta. "
              "Registration costs nothing for students.")
DEMO_SOURCES = [
    "The program budget is 5000 dollars. The deadline is 8 January. "
    "Winners are paid by bank wire. Registration costs nothing for students.",
    "The program budget is 3000 dollars. The deadline is 8 January. "
    "Winners are paid by bank wire.",
]

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "demo":
        for v in check_document(DEMO_DRAFT, DEMO_SOURCES):
            print(json.dumps(asdict(v), ensure_ascii=False))
    else:
        data = json.load(sys.stdin)
        out = [asdict(v) for v in check_document(data["draft"], data["sources"])]
        print(json.dumps(out, ensure_ascii=False, indent=2))
