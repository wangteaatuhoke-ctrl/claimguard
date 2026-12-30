import { jsonObjectSchema, tool, type JsonObject } from "@future-agi/omega-core";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

// Real ClaimGuard tool: deterministic Python checker over stdin JSON.
// Trusted sources come from the CALLER via createClaimGuardTool(
// trustedSources); the model sends only a draft. A model that tries to
// supply its own sources is rejected, so it cannot invent support for
// its own claim. No model in the verdict path; publication is decided
// by the deterministic canPublish gate below, outside the model.
//
// Checker CLI contract: ../claimguard.py reads ONE JSON object
// {"draft": string, "sources": string[]} on stdin and writes ONE JSON
// array of verdict objects on stdout. Nothing else goes to stdout.
const here = dirname(fileURLToPath(import.meta.url));
const checker = join(here, "..", "claimguard.py");

export const MAX_DRAFT_CHARS = 20000;
export const MAX_SOURCE_CHARS = 100000;
export const MAX_SOURCES_CHARS = 400000;
const VERDICTS = new Set(["SUPPORTED", "CONFLICT", "NUMBER_OFF", "QUARANTINE"]);

export interface CheckedDraft {
  draftSha256: string;
  verdicts: Array<{ claim?: unknown; verdict?: unknown }>;
}

export function draftSha256(text: string): string {
  const normalized = text.split(/\s+/).filter(Boolean).join(" ");
  return createHash("sha256").update(normalized, "utf8").digest("hex");
}

// Deterministic publish gate, outside the model: the checked draft was
// non-empty, its verdict list is non-empty and all SUPPORTED, and the
// text to publish hash-matches the checked draft. Empty draft or
// empty verdicts never publish; a model "publish" decision alone
// publishes nothing -- the caller must pass this gate.
export function canPublish(checked: CheckedDraft | null | undefined,
                           publishText: unknown): boolean {
  if (!checked || typeof publishText !== "string" || !publishText.trim()) {
    return false;
  }
  if (typeof checked.draftSha256 !== "string" || !checked.draftSha256) {
    return false;
  }
  if (!Array.isArray(checked.verdicts) || checked.verdicts.length === 0) {
    return false;
  }
  if (checked.verdicts.some((v) => !v || v.verdict !== "SUPPORTED" ||
      typeof v.claim !== "string" || !v.claim.trim())) {
    return false;
  }
  return draftSha256(publishText) === checked.draftSha256;
}

function validateTrustedSources(trustedSources: unknown): string[] {
  if (!Array.isArray(trustedSources) || trustedSources.length === 0 ||
      trustedSources.some((s) => typeof s !== "string" || !s.trim() ||
        s.length > MAX_SOURCE_CHARS) ||
      trustedSources.reduce((n, s) => n + (s as string).length, 0) >
        MAX_SOURCES_CHARS) {
    throw new Error("createClaimGuardTool: trustedSources must be a " +
      "non-empty array of non-empty strings within size bounds");
  }
  return Object.freeze([...trustedSources]) as string[];
}

export function createClaimGuardTool(trustedSources: string[]) {
  const sources = validateTrustedSources(trustedSources);
  return tool({
    name: "claimguard_check",
    description: "Check every claim in a draft against the caller's trusted sources (the model sends only the draft; sources are fixed by the caller). Returns SUPPORTED/CONFLICT/NUMBER_OFF/QUARANTINE per claim with verbatim quotes, the checked draft's sha256, and a deterministic publishable flag. Publish only when publishable is true and the text is exactly the checked draft; escalate CONFLICT and QUARANTINE to a human.",
    inputSchema: jsonObjectSchema({
      draft: { type: "string" }
    }, { additionalProperties: false, required: ["draft"] }),
    annotations: {
      title: "ClaimGuard Check", readOnly: true, destructive: false, idempotent: true, risk: "low",
      approval: { mode: "never", reason: "Local deterministic read-only check, no external effect." },
      evidence: { required: true, kinds: ["argument_keys", "content_preview"], maxPreviewChars: 1200 },
      provenance: { kind: "local", source: "claimguard ../claimguard.py" }
    },
    async execute(input: JsonObject) {
      const keys = Object.keys(input ?? {});
      // The Omega runtime injects callId into the tool input; that
      // runtime key is allowed, every model-supplied extra key
      // (above all sources) is rejected.
      const modelKeys = keys.filter((k) => k !== "callId");
      if (modelKeys.length !== 1 || modelKeys[0] !== "draft") {
        throw new Error("claimguard_check takes exactly {draft}; " +
          "sources are fixed by the caller and model-supplied " +
          `sources are rejected (got keys: ${keys.join(",") || "none"})`);
      }
      const draft = input.draft;
      if (typeof draft !== "string" || !draft.trim() ||
          draft.length > MAX_DRAFT_CHARS) {
        throw new Error("claimguard_check: draft empty or too large");
      }
      const r = spawnSync("python3", [checker], {
        input: JSON.stringify({ draft, sources }),
        encoding: "utf8", timeout: 30000, maxBuffer: 4 * 1024 * 1024
      });
      if (r.error) throw new Error(`claimguard failed to start: ${r.error.message}`);
      if (r.status !== 0) {
        throw new Error(`claimguard failed: ${String(r.stderr).slice(0, 500)}`);
      }
      let verdicts: unknown;
      try {
        verdicts = JSON.parse(r.stdout);
      } catch {
        throw new Error("claimguard failed: stdout is not JSON");
      }
      if (!Array.isArray(verdicts) || verdicts.some((v: any) =>
          !v || typeof v !== "object" || !VERDICTS.has(v.verdict) ||
          typeof v.claim !== "string")) {
        throw new Error("claimguard failed: stdout is not a verdict array");
      }
      const checked: CheckedDraft = { draftSha256: draftSha256(draft), verdicts };
      return {
        verdicts,
        draft_sha256: checked.draftSha256,
        publishable: canPublish(checked, draft)
      } as JsonObject;
    }
  });
}
