#!/usr/bin/env python3
"""Send one ClaimGuard trace to Future AGI OTLP/HTTP JSON.

Docs: https://docs.futureagi.com/docs/integrations/opentelemetry
Endpoint POST https://api.futureagi.com/tracer/v1/traces, headers
X-Api-Key + X-Secret-Key, resource project_name (required) + project_type.
Keys only from env FI_API_KEY / FI_SECRET_KEY, never printed/committed.
Default dry-run sends nothing. Real send needs --send and both env vars.
FI_BASE_URL overrides base only for a localhost receiver test; keys are
never sent to any other host than api.futureagi.com (https) or localhost.
Cloud tracing is claimed only once spans are visible in the dashboard.
"""
import json, os, secrets, sys, time, urllib.parse, urllib.request

BASE = os.environ.get("FI_BASE_URL", "https://api.futureagi.com").rstrip("/")
ENDPOINT = BASE + "/tracer/v1/traces"
_LOCAL = {"localhost", "127.0.0.1", "::1"}


def _host_ok(base):
    try:
        u = urllib.parse.urlparse(base)
    except ValueError:
        return False
    host = (u.hostname or "").lower()
    if host == "api.futureagi.com":
        return u.scheme == "https"
    return host in _LOCAL and u.scheme in ("http", "https")


def payload():
    now = time.time_ns()
    return {"resourceSpans": [{"resource": {"attributes": [
        {"key": "service.name", "value": {"stringValue": "claimguard"}},
        {"key": "project_name", "value": {"stringValue": os.environ.get("FI_PROJECT_NAME", "ClaimGuard")}},
        {"key": "project_type", "value": {"stringValue": "observe"}}]},
      "scopeSpans": [{"scope": {"name": "claimguard.agent_loop"}, "spans": [
        {"traceId": secrets.token_hex(16), "spanId": secrets.token_hex(8),
         "name": "claimguard.check_claims", "kind": 1,
         "startTimeUnixNano": str(now), "endTimeUnixNano": str(now + 1_000_000),
         "status": {"code": 1},
         "attributes": [{"key": "claimguard.published", "value": {"intValue": "3"}},
                        {"key": "claimguard.corrected", "value": {"intValue": "1"}},
                        {"key": "claimguard.escalated", "value": {"intValue": "2"}}]}]}]}]}


def main():
    if not _host_ok(BASE):
        print("GATE: FI_BASE_URL host ditolak; kunci hanya ke api.futureagi.com (https) atau localhost uji.")
        return 2
    if "--send" not in sys.argv:
        print(json.dumps({"dry_run": True, "endpoint": ENDPOINT, "payload": payload()}))
        return 0
    key = (os.environ.get("FI_API_KEY") or "").strip()
    secret = (os.environ.get("FI_SECRET_KEY") or "").strip()
    if not key or not secret:
        print("GATE: FI_API_KEY/FI_SECRET_KEY env belum terisi jalur aman; tidak mengirim.")
        return 2
    req = urllib.request.Request(ENDPOINT, data=json.dumps(payload()).encode(),
        headers={"Content-Type": "application/json", "X-Api-Key": key, "X-Secret-Key": secret})
    with urllib.request.urlopen(req, timeout=30) as r:
        print("trace HTTP", r.status)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
