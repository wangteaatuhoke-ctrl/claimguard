// Pure Rp0 gate for the Omega live path (no imports, unit-testable
// offline via live-gate-test.ts). Rules, fail-closed:
// - A model id is always required.
// - Keyless is allowed ONLY for an explicitly local base URL whose
//   hostname is exactly localhost / 127.0.0.1 / ::1 (a local
//   Ollama/LM Studio/vLLM server, per Omega docs: no apiKey = no
//   Authorization header, no billing). Local model names need not
//   end in :free.
// - Any remote endpoint requires a key. A :free / openrouter/free
//   name is only trusted as Rp0 on openrouter.ai itself; the same
//   name on another remote host is not proof of billing and is
//   refused unless CLAIMGUARD_LLM_ALLOW_PAID=1 is set consciously.
// - An unparseable base URL, or a non-http(s) scheme, is refused.
export interface LiveGateEnv {
  model?: string;
  apiKey?: string;
  baseUrl?: string;
  allowPaid?: string;
}

export type LiveGateResult =
  | { ok: true; model: string; baseUrl: string; keylessLocal: boolean }
  | { ok: false; reason: string };

const LOCAL_HOSTS = new Set(["localhost", "127.0.0.1", "::1", "[::1]"]);
export const DEFAULT_BASE_URL = "https://openrouter.ai/api/v1";

export function evaluateLiveGate(env: LiveGateEnv): LiveGateResult {
  const model = (env.model ?? "").trim();
  const apiKey = (env.apiKey ?? "").trim();
  const baseUrl = (env.baseUrl ?? "").trim() || DEFAULT_BASE_URL;
  if (!model) {
    return { ok: false, reason: "set CLAIMGUARD_LLM_MODEL in the environment" };
  }
  let url: URL;
  try {
    url = new URL(baseUrl);
  } catch {
    return { ok: false, reason: `CLAIMGUARD_LLM_BASE_URL is not a valid URL: ${baseUrl}` };
  }
  if (url.protocol !== "http:" && url.protocol !== "https:") {
    return { ok: false, reason: `CLAIMGUARD_LLM_BASE_URL scheme ${url.protocol} refused` };
  }
  const host = url.hostname.toLowerCase();
  if (LOCAL_HOSTS.has(host)) {
    return { ok: true, model, baseUrl, keylessLocal: !apiKey };
  }
  if (!apiKey) {
    return {
      ok: false,
      reason: "remote endpoint requires CLAIMGUARD_LLM_API_KEY in the environment " +
        "(never commit a key); keyless is allowed only for a localhost base URL",
    };
  }
  const freeName = model.endsWith(":free") || model === "openrouter/free";
  if (env.allowPaid === "1") {
    return { ok: true, model, baseUrl, keylessLocal: false };
  }
  if (!freeName) {
    return {
      ok: false,
      reason: `model ${model} is not a :free model; set CLAIMGUARD_LLM_ALLOW_PAID=1 ` +
        "only if you accept paid calls",
    };
  }
  if (host !== "openrouter.ai") {
    return {
      ok: false,
      reason: `model name ${model} is not proof of Rp0 billing on remote host ${host}; ` +
        "use openrouter.ai, a localhost server, or set CLAIMGUARD_LLM_ALLOW_PAID=1 consciously",
    };
  }
  return { ok: true, model, baseUrl, keylessLocal: false };
}
