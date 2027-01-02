// Offline unit test for the Rp0 live gate. No network, no key, no
// Omega runtime: `npm run live-gate-test` (or plain node >= 22.18
// type-stripping). Exits 1 on the first failed case.
import { evaluateLiveGate } from "./live-gate.ts";

const cases: Array<[string, Parameters<typeof evaluateLiveGate>[0], boolean]> = [
  ["no model refused", {}, false],
  ["remote default no key refused", { model: "x/y:free" }, false],
  ["openrouter :free with key ok",
    { model: "x/y:free", apiKey: "dummy" }, true],
  ["openrouter/free with key ok",
    { model: "openrouter/free", apiKey: "dummy" }, true],
  ["openrouter non-free refused",
    { model: "x/y", apiKey: "dummy" }, false],
  ["openrouter non-free allow-paid ok",
    { model: "x/y", apiKey: "dummy", allowPaid: "1" }, true],
  ["remote :free name on other host refused",
    { model: "x/y:free", apiKey: "dummy", baseUrl: "https://paid.example/v1" }, false],
  ["remote :free other host allow-paid ok",
    { model: "x/y:free", apiKey: "dummy", baseUrl: "https://paid.example/v1", allowPaid: "1" }, true],
  ["keyless localhost ollama ok",
    { model: "qwen2.5:3b", baseUrl: "http://localhost:11434/v1" }, true],
  ["keyless 127.0.0.1 ok",
    { model: "qwen2.5:3b", baseUrl: "http://127.0.0.1:1234/v1" }, true],
  ["keyless ::1 ok",
    { model: "qwen2.5:3b", baseUrl: "http://[::1]:11434/v1" }, true],
  ["localhost with key ok",
    { model: "qwen2.5:3b", apiKey: "dummy", baseUrl: "http://localhost:11434/v1" }, true],
  ["lookalike host localhost.evil refused keyless",
    { model: "qwen2.5:3b", baseUrl: "http://localhost.evil.example/v1" }, false],
  ["lookalike host 127.0.0.1.evil refused keyless",
    { model: "qwen2.5:3b", baseUrl: "http://127.0.0.1.evil.example/v1" }, false],
  ["userinfo trick refused keyless",
    { model: "qwen2.5:3b", baseUrl: "http://localhost@evil.example/v1" }, false],
  ["invalid URL refused",
    { model: "qwen2.5:3b", baseUrl: "not a url" }, false],
  ["non-http scheme refused",
    { model: "qwen2.5:3b", baseUrl: "file:///etc/passwd" }, false],
  ["blank key treated as no key remote",
    { model: "x/y:free", apiKey: "  " }, false],
];

let failed = 0;
for (const [name, env, want] of cases) {
  const got = evaluateLiveGate(env);
  if (got.ok !== want) {
    failed += 1;
    console.error(`FAIL ${name}: want ok=${want}, got`, got);
  } else {
    console.log(`ok ${name}`);
  }
}
const local = evaluateLiveGate({ model: "qwen2.5:3b", baseUrl: "http://localhost:11434/v1" });
if (!local.ok || !local.keylessLocal) {
  failed += 1;
  console.error("FAIL keylessLocal flag", local);
}
if (failed > 0) {
  console.error(`OMEGA LIVE GATE FAIL ${failed}/${cases.length + 1}`);
  process.exit(1);
}
console.log(`OMEGA LIVE GATE PASS ${cases.length + 1}/${cases.length + 1}`);
