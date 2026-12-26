#!/usr/bin/env python3
"""ClaimGuard demo UI — stdlib only, no model, no network beyond localhost.
Run: python3 app.py  ->  http://127.0.0.1:8765
The page calls the same deterministic core as lab.py (claimguard.py);
no verdict logic is duplicated in JavaScript."""
import json, os, sys
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, HTTPServer
from claimguard import check_document, DEMO_DRAFT, DEMO_SOURCES

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ClaimGuard — claims that must quote their source</title>
<style>
body{font-family:system-ui,sans-serif;max-width:980px;margin:2rem auto;padding:0 1rem;line-height:1.45}
textarea{width:100%;min-height:6rem} .grid{display:grid;grid-template-columns:1fr 1fr;gap:1rem}@media(max-width:640px){.grid{grid-template-columns:1fr}}
button{font-size:1rem;padding:.5rem 1.2rem;cursor:pointer}
table{border-collapse:collapse;width:100%;margin-top:1rem}td,th{border:1px solid #bbb;padding:.45rem;vertical-align:top}
.SUPPORTED{color:#0a6b2d;font-weight:700}.CONFLICT{color:#b35c00;font-weight:700}
.NUMBER_OFF{color:#a00;font-weight:700}.QUARANTINE{color:#555;font-weight:700}
small{color:#444}
</style></head><body>
<h1>ClaimGuard</h1>
<p>Every claim must quote a verbatim quote from its source. No quote &rarr; quarantine.
Sources that disagree &rarr; conflict shown side by side, never silently resolved.
Numbers are recomputed deterministically.</p>
<label>Draft<textarea id="draft"></textarea></label>
<div class="grid">
<label>Source 1<textarea id="s1"></textarea></label>
<label>Source 2<textarea id="s2"></textarea></label>
</div>
<p><button id="run">Check claims</button> <span id="summary" aria-live="polite"></span></p>
<div id="out"></div>
<script>
const demo = DEMO_JSON;
draft.value = demo.draft; s1.value = demo.sources[0]; s2.value = demo.sources[1] || "";
const esc = s => s.replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
async function run(){
  const r = await fetch("/check", {method:"POST", headers:{"Content-Type":"application/json"},
    body: JSON.stringify({draft:draft.value, sources:[s1.value, s2.value].filter(x=>x.trim())})});
  const rows = await r.json();
  const counts = {};
  rows.forEach(v => counts[v.verdict] = (counts[v.verdict]||0)+1);
  summary.textContent = Object.entries(counts).map(([k,n])=>k+": "+n).join("  ·  ");
  out.innerHTML = "<table><caption>Claim verdicts with evidence</caption><tr><th scope='col'>Claim</th><th scope='col'>Verdict</th><th scope='col'>Evidence</th></tr>" +
    rows.map(v => {
      let ev = "";
      if (v.conflict_quotes.length) ev = v.conflict_quotes.map(s =>
        "Source "+(s.source+1)+": &ldquo;"+esc(s.quote)+"&rdquo;").join("<br>");
      else if (v.quote) ev = "Source "+(v.source+1)+": &ldquo;"+esc(v.quote)+"&rdquo;";
      if (v.arithmetic && v.arithmetic.difference !== undefined)
        ev += "<br>Recomputed: "+v.arithmetic.recomputed+" (difference "+v.arithmetic.difference+")";
      if (v.note) ev += "<br><small>"+esc(v.note)+"</small>";
      return "<tr><td>"+esc(v.claim)+"</td><td class='"+v.verdict+"'>"+v.verdict+"</td><td>"+ev+"</td></tr>";
    }).join("") + "</table>";
}
document.getElementById("run").onclick = run;
run();
</script></body></html>"""

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/":
            self.send_response(404); self.end_headers(); return
        body = PAGE.replace("DEMO_JSON", json.dumps(
            {"draft": DEMO_DRAFT, "sources": DEMO_SOURCES})).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers(); self.wfile.write(body)

    def do_POST(self):
        if self.path != "/check":
            self.send_response(404); self.end_headers(); return
        try:
            length = int(self.headers["Content-Length"])
            if length > 200_000:
                raise ValueError("body too large")
            data = json.loads(self.rfile.read(length))
            draft, sources = data["draft"], data["sources"]
            if not isinstance(draft, str) or not isinstance(sources, list) \
                    or not all(isinstance(s, str) for s in sources):
                raise ValueError("draft must be text, sources a list of texts")
        except (ValueError, KeyError, TypeError):
            body = b'{"error":"expected JSON {draft: text, sources: [text]}"}'
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers(); self.wfile.write(body); return
        out = json.dumps([asdict(v) for v in
                          check_document(draft, sources)]).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers(); self.wfile.write(out)

    def log_message(self, *a):
        pass

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get("PORT", "8765"))
    print(f"ClaimGuard demo: http://127.0.0.1:{port}")
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
