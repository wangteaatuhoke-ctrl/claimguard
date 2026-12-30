import { defineSkill } from "@future-agi/omega-core";
export const claimguardSkills = [defineSkill({
  name: "approval-aware-execution", version: "1.0.0",
  description: "Publish only verbatim-supported claims; escalate the rest to a human.",
  instructions: "Call claimguard_check before publishing any factual claim. Publish only SUPPORTED claims with their verbatim quote. Return NUMBER_OFF with the recomputed value. Stop and escalate CONFLICT or QUARANTINE to a human with the evidence. No quote, no claim.",
  metadata: { source: "claimguard" }
})];
