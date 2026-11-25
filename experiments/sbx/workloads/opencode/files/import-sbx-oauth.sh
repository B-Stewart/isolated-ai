#!/bin/sh
set -eu

# SBX owns this sentinel-only file; OpenCode v2 owns its SQLite credential store.
auth="$HOME/.local/share/opencode/sbx-openai.json"
[ -f "$auth" ] || exit 0
umask 077
payload=$(mktemp)
trap 'rm -f "$payload"' EXIT
jq -e '
  .openai |
  if .type == "oauth"
    and .access == "oai-oat01-proxy-managed"
    and .refresh == "oai-ort01-proxy-managed"
    and (.expires | type == "number" and . >= 0 and . == floor)
  then [{
    id: "sbx-openai", integrationID: "openai", label: "Sandbox OpenAI", active: true,
    value: {type: "oauth", methodID: "chatgpt-browser",
      access: .access, refresh: .refresh, expires: .expires}
  }]
  else error("Expected SBX-managed OpenAI OAuth sentinels and numeric expiry")
  end
' "$auth" > "$payload"
# Import skips this stable ID when present, preserving OpenCode-refreshed expiry.
/opt/isoai/opencode/bin/opencode auth import --standalone "$payload" >/dev/null
