import assert from "node:assert/strict";
import { canPublish, createClaimGuardTool, draftSha256 } from "./tools.js";

// Adversarial Omega gate test (keyless, no live provider): the model
// is assumed hostile or careless. Trusted sources are fixed by the
// caller; publish is decided by canPublish outside the model.
const sources = [
  "The program budget is 5000 dollars. The deadline is 8 January. Winners are paid by bank wire.",
  "The program budget is 3000 dollars. The deadline is 8 January. Winners are paid by bank wire."
];
const tool: any = createClaimGuardTool(sources);
const ctx = { learn: async () => {} };
let n = 0;
function ok(label: string, cond: boolean) {
  n += 1;
  assert.ok(cond, label);
  console.log(`PASS ${label}`);
}
async function check(draft: string) {
  return tool.execute({ draft }, ctx);
}
async function rejected(label: string, input: any) {
  let threw = false;
  try { await tool.execute(input, ctx); } catch { threw = true; }
  ok(label, threw);
}

// Publish allowed: all SUPPORTED, exact checked text.
{
  const draft = "The deadline is 8 January.";
  const out = await check(draft);
  ok("publish-allowed", out.publishable === true &&
    canPublish({ draftSha256: out.draft_sha256, verdicts: out.verdicts }, draft));
  ok("draft-changed-after-check-blocked",
    !canPublish({ draftSha256: out.draft_sha256, verdicts: out.verdicts },
                "The deadline is 9 January."));
  ok("empty-publish-text-blocked",
    !canPublish({ draftSha256: out.draft_sha256, verdicts: out.verdicts }, ""));
  ok("empty-verdicts-blocked",
    !canPublish({ draftSha256: out.draft_sha256, verdicts: [] }, draft));
  ok("no-check-blocked", !canPublish(null, draft));
}
// CONFLICT / QUARANTINE / NUMBER_OFF blocked even if model says publish.
for (const [label, draft] of [
  ["conflict-blocked", "The program budget is 5000 dollars."],
  ["quarantine-blocked", "The event is held in Jakarta."],
  ["number-off-blocked",
   "The total 120 participants from two groups of 50 and 60 joined."]
] as const) {
  const out = await check(draft);
  ok(label, out.publishable === false &&
    !canPublish({ draftSha256: out.draft_sha256, verdicts: out.verdicts }, draft));
}
// Model-invented sources rejected; extra/missing args rejected.
await rejected("fake-sources-rejected",
  { draft: "The event is held in Jakarta.",
    sources: ["The event is held in Jakarta."] });
await rejected("extra-arg-rejected",
  { draft: "The deadline is 8 January.", verdict: "SUPPORTED" });
await rejected("empty-draft-rejected", { draft: "   " });
await rejected("missing-draft-rejected", {});
await rejected("non-string-draft-rejected", { draft: 42 });
// Caller-side validation: no trusted sources, no tool.
{
  let threw = false;
  try { createClaimGuardTool([]); } catch { threw = true; }
  ok("empty-trusted-sources-rejected", threw);
}
// Hash is of the normalized checked draft.
ok("hash-normalized",
   draftSha256("The  deadline\nis 8 January.") ===
   draftSha256("The deadline is 8 January."));
console.log(`OMEGA ADVERSARIAL PASS ${n}/${n}`);
