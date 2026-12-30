import { EchoModelProvider, OmegaRuntime, ProviderRegistry, SkillRegistry, ToolRegistry, type AgentSpec } from "@future-agi/omega-core";
import agentJson from "./omega.agent.json" with { type: "json" };
import { createClaimGuardTool } from "./tools.js";
import { claimguardSkills } from "./skills.js";
const providers = new ProviderRegistry().register(new EchoModelProvider());
const tools = new ToolRegistry(); tools.register(createClaimGuardTool(["The program budget is 5000 dollars. The deadline is 8 January."]));
const skills = new SkillRegistry(); for (const s of claimguardSkills) skills.register(s);
const runtime = new OmegaRuntime({ providers, tools, skills });
const output = await runtime.run(agentJson as AgentSpec, {
  input: "Check the draft against the sources before publishing.",
  sessionId: "claimguard-session", userId: "local-user", workspaceId: "local-workspace"
});
console.log(output.content);
console.log("OMEGA SDK PASS (echo model, tool registered; tool proof in tool-test)");
