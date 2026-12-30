import assert from "node:assert/strict";
import { agent, runAgent, InMemoryTraceSink } from "@future-agi/omega-core";
import { scriptedModel, toolOutputs } from "@future-agi/omega-core/testing";
import { canPublish, createClaimGuardTool } from "./tools.js";

// Keyless agent-loop proof (official scriptedModel path): the runtime
// really calls claimguard_check, the scripted model answers from the
// tool result it was shown. scriptedModel is NOT a live provider: this
// does NOT prove a live model behaves; that needs a provider + key
// (separate gate). Trusted sources are fixed by the caller in
// createClaimGuardTool; the model sends only the draft.
const sources = ["The program budget is 5000 dollars.", "Funding for the program totals 3000 dollars."];
const claimguardCheck = createClaimGuardTool(sources);
const cg = agent({
  name: "ClaimGuard",
  instructions: "Call claimguard_check with only the draft. Publish only SUPPORTED; escalate CONFLICT/QUARANTINE.",
  model: "openai:gpt-4o-mini",
  tools: [claimguardCheck]
});
const draft = "The program budget is 5000 dollars. The event is held in Jakarta.";
const model = scriptedModel({
  id: "openai:gpt-4o-mini",
  turns: [
    { toolCalls: [{ id: "call_1", name: "claimguard_check", arguments: { draft } }] },
    (request: any) => {
      const [out] = toolOutputs(request);
      const verdicts = (out.output.verdicts ?? []).map((v: any) => v.verdict);
      // The deterministic gate, outside the model, refuses publish.
      const gate = canPublish(
        { draftSha256: out.output.draft_sha256, verdicts: out.output.verdicts },
        draft);
      return `Escalate to human: ${verdicts.join(",")} publishable=${gate}`;
    }
  ]
});
const sink = new InMemoryTraceSink();
const result: any = await runAgent(cg, "Check the draft before publishing.", {
  providerFromModel: () => model, trace: sink
} as any);
// Local trace proof only: events stay in memory, nothing is sent to
// Future AGI cloud (that needs FI_API_KEY + FI_SECRET_KEY, a gate).
assert.ok(sink.events.length >= 8, `trace events ${sink.events.length}`);
console.log("LOCAL TRACE EVENTS", sink.events.length, sink.events.map((e: any) => e.type ?? e.kind ?? e.name ?? Object.keys(e).join("+")).join(","));
assert.deepEqual(model.requests[0].tools.map((t: any) => t.name), ["claimguard_check"]);
assert.deepEqual(result.toolResults.map((c: any) => [c.name, c.ok]), [["claimguard_check", true]]);
assert.equal(result.content, "Escalate to human: CONFLICT,QUARANTINE publishable=false");
assert.equal(model.calls, 2);
console.log("OMEGA SCRIPTED AGENT PASS", result.content);
