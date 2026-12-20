#!/usr/bin/env bash
# glm_probe.sh - why is z-ai/glm-5.4 answering 429 through OpenRouter in the lead bench?
# Two minimal requests: plain, and with one tool. Prints status, the error body and the provider if given.
set -uo pipefail
set -a; . /home/lukas/.hermes/.env; set +a
call() {
  curl -s --max-time 60 -w '\nHTTP %{http_code}\n' https://openrouter.ai/api/v1/chat/completions \
    -H "Authorization: Bearer $OPENROUTER_API_KEY" -H 'Content-Type: application/json' \
    -d "$1" | sed -E 's/sk-[A-Za-z0-9_-]+/<key>/g' | python3 -I -B -c '
import sys, json
raw = sys.stdin.read()
body, _, code = raw.rpartition("\nHTTP ")
print("status", code.strip())
try:
    d = json.loads(body)
except Exception:
    print(body[:300]); raise SystemExit
if "error" in d:
    e = d["error"]; print("error:", str(e.get("message"))[:300]); print("code:", e.get("code"), "| metadata:", str(e.get("metadata"))[:200])
else:
    m = d["choices"][0]["message"]; print("ok:", str(m.get("content"))[:80], "| tool_calls:", len(m.get("tool_calls") or []), "| provider:", d.get("provider"))
'
}
echo "1) plain, no tools, max_tokens 50"
call '{"model":"z-ai/glm-5.4","max_tokens":50,"messages":[{"role":"user","content":"Reply with the single word OK."}]}'
echo "2) one tool, strict schema"
call '{"model":"z-ai/glm-5.4","max_tokens":200,"messages":[{"role":"user","content":"Call ping with n=1."}],"tools":[{"type":"function","function":{"name":"ping","description":"Ping.","strict":true,"parameters":{"type":"object","properties":{"n":{"type":"integer"}},"required":["n"],"additionalProperties":false}}}]}'
echo "3) same tool without strict and without additionalProperties"
call '{"model":"z-ai/glm-5.4","max_tokens":200,"messages":[{"role":"user","content":"Call ping with n=1."}],"tools":[{"type":"function","function":{"name":"ping","description":"Ping.","parameters":{"type":"object","properties":{"n":{"type":"integer"}},"required":["n"]}}}]}'
