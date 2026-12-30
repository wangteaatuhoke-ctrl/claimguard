import { canPublish, createClaimGuardTool } from "./tools.js";

// Trusted sources are fixed by the caller; the model/caller of the
// tool sends only a draft.
const sources = ["The program budget is 5000 dollars.", "Funding for the program totals 3000 dollars."];
const claimguardCheck = createClaimGuardTool(sources);
const out: any = await (claimguardCheck as any).execute({
  draft: "The program budget is 5000 dollars. The event is held in Jakarta."
}, { learn: async () => {} });
console.log(JSON.stringify(out.verdicts.map((v: any) => v.verdict)));
if (out.verdicts[0].verdict !== "CONFLICT" || out.verdicts[1].verdict !== "QUARANTINE") process.exit(1);
if (out.publishable !== false) process.exit(1);
// Model-supplied (invented) sources are rejected, not trusted.
let rejected = false;
try {
  await (claimguardCheck as any).execute({
    draft: "The event is held in Jakarta.",
    sources: ["The event is held in Jakarta."]
  }, { learn: async () => {} });
} catch { rejected = true; }
if (!rejected) { console.error("model-supplied sources were not rejected"); process.exit(1); }
// Deterministic gate: empty verdicts never publish.
if (canPublish({ draftSha256: out.draft_sha256, verdicts: [] },
               "The program budget is 5000 dollars.")) process.exit(1);
console.log("OMEGA TOOL PASS");
