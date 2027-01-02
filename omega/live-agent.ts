import { agent, chatCompletionsModel, runAgent, InMemoryTraceSink } from "@future-agi/omega-core";
import { canPublish, createClaimGuardTool, draftSha256 } from "./tools.js";
import { evaluateLiveGate } from "./live-gate.ts";

// Live Omega agent: a real model drafts, calls claimguard_check, then
// repairs/rechecks or escalates. Trusted sources are fixed HERE by the
// caller in createClaimGuardTool(sources); the model sends only a
// draft and cannot invent sources. Publication is decided after the
// run by the deterministic canPublish gate outside the model: the
// model's JSON decision alone publishes nothing. Provider/key come
// from the environment only (never a file): CLAIMGUARD_LLM_MODEL,
// CLAIMGUARD_LLM_API_KEY, optional CLAIMGUARD_LLM_BASE_URL (default
// OpenRouter). The Rp0 gate (live-gate.ts, unit-tested offline)
// allows keyless ONLY for a localhost/127.0.0.1/::1 base URL (local
// Ollama/LM Studio/vLLM, no Authorization header, no billing);
// remote endpoints require a key, a :free name is trusted only on
// openrouter.ai, and anything else needs CLAIMGUARD_LLM_ALLOW_PAID=1
// set consciously. Provider retries are off so a 402/429 stops
// instead of draining a free quota. Without env this exits 2 and
// claims nothing; the keyless proof stays tool-test +
// scripted-test (scriptedModel is not a live provider).
const apiKey = process.env.CLAIMGUARD_LLM_API_KEY || process.env.OPENROUTER_API_KEY;
const gate = evaluateLiveGate({
  model: process.env.CLAIMGUARD_LLM_MODEL,
  apiKey,
  baseUrl: process.env.CLAIMGUARD_LLM_BASE_URL,
  allowPaid: process.env.CLAIMGUARD_LLM_ALLOW_PAID,
});
if (!gate.ok) {
  console.error(`OMEGA LIVE NOT RUN: ${gate.reason}.`);
  process.exit(2);
}
const { model, baseUrl } = gate;
const sources = [
  "The program budget is 5000 dollars. The deadline is 8 January. Winners are paid by bank wire.",
  "The program budget is 3000 dollars. The deadline is 8 January. Winners are paid by bank wire."
];
const provider = chatCompletionsModel({
  id: "claimguard-live", baseUrl, model, retry: false,
  // Keyless local server: omit apiKey entirely so no Authorization
  // header is sent (Omega local-model docs).
  ...(gate.keylessLocal ? {} : { apiKey })
});
const cg = agent({
  name: "ClaimGuard",
  instructions: "Draft claim sentences copied verbatim from the trusted sources. You MUST call claimguard_check with only {\"draft\": ...} before publishing; sources are fixed by the caller, never send sources. Then reply with JSON only: {\"action\":\"publish\",\"text\":\"<exact checked draft>\",\"reason\":\"...\"} if every claim is SUPPORTED, or repair the draft and call claimguard_check again, or {\"action\":\"escalate\",\"text\":\"<exact checked draft>\",\"reason\":\"...\"}. Never publish an unchecked or paraphrased claim.",
  model: provider.id,
  tools: [createClaimGuardTool(sources)]
});
const task = process.argv[2] ||
  "Draft a two-sentence announcement about the deadline and how winners are paid, check it with claimguard_check, then publish it if all SUPPORTED or escalate.";
const sink = new InMemoryTraceSink();
const result: any = await runAgent(cg,
  `${task}\n\nTrusted sources:\n${JSON.stringify(sources)}`,
  { providers: [provider], trace: sink } as any);
console.log("TOOL RESULTS", JSON.stringify(result.toolResults?.map((c: any) => [c.name, c.ok])));
console.log("LOCAL TRACE EVENTS", sink.events.length);
console.log(result.content);
const toolResults = (result.toolResults ?? []).filter(
  (c: any) => c.name === "claimguard_check" && c.ok);
if (toolResults.length === 0) {
  console.error("OMEGA LIVE FAIL: model did not call claimguard_check");
  process.exit(1);
}
// Deterministic policy gate outside the model.
const last = toolResults[toolResults.length - 1];
const output = last.content ?? last.output ?? last.result ?? last;
const checked = {
  draftSha256: output.draft_sha256 ?? output.draftSha256,
  verdicts: output.verdicts ?? []
};
let decision: any = null;
try {
  const m = String(result.content ?? "").match(/\{[\s\S]*\}/);
  decision = m ? JSON.parse(m[0]) : null;
} catch { decision = null; }
if (!decision || !["publish", "escalate"].includes(decision.action) ||
    typeof decision.text !== "string") {
  console.error("OMEGA LIVE BLOCKED: no strict JSON publish/escalate decision");
  process.exit(1);
}
if (decision.action === "publish") {
  if (!canPublish(checked, decision.text)) {
    console.error("OMEGA LIVE BLOCKED: canPublish gate refused " +
      "(not all SUPPORTED, empty verdicts, or text differs from checked draft)");
    process.exit(1);
  }
  console.log("PUBLISHED (canPublish gate passed):", decision.text);
} else {
  if (draftSha256(decision.text) !== checked.draftSha256) {
    console.error("OMEGA LIVE BLOCKED: escalate text differs from checked draft");
    process.exit(1);
  }
  console.log("ESCALATED to human:", decision.text);
}
console.log("OMEGA LIVE PASS", model);
