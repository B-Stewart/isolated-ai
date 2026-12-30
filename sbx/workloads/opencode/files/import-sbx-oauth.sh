#!/bin/sh
set -eu

# SBX owns this sentinel-only file; OpenCode v2 owns its SQLite credential store.
auth="$HOME/.local/share/opencode/sbx-openai.json"
if [ ! -f "$auth" ]; then
    [ "$1" = --repair ] || exit 0
    echo 'No SBX OpenAI credential file to repair' >&2
    exit 1
fi
umask 077
payload=$(mktemp)
trap 'rm -f "$payload"' EXIT
# Only the proxy placeholders are long-lived (2100-01-01 UTC). Copying SBX's
# original expiry makes OpenCode try to refresh them before the first request.
# SBX owns the real tokens and their expiry.
jq -e '
  .openai |
  if .type == "oauth"
    and .access == "oai-oat01-proxy-managed"
    and .refresh == "oai-ort01-proxy-managed"
    and (.expires | type == "number" and . >= 0 and . == floor)
  then [{
    id: "sbx-openai", integrationID: "openai", label: "Sandbox OpenAI", active: true,
    value: {type: "oauth", methodID: "chatgpt-browser",
      access: .access, refresh: .refresh, expires: 4102444800000}
  }]
  else error("Expected SBX-managed OpenAI OAuth sentinels and numeric expiry")
  end
' "$auth" > "$payload"
# Import skips existing IDs. Only an explicit repair of an older guest replaces
# the managed account, after the replacement payload has passed validation.
cli=$1
if [ "$1" = --repair ]; then
    export PATH="/opt/isoai/tooling/node/bin:$PATH"
    cli=/opt/isoai/opencode/vendor/node_modules/.bin/opencode
    "$cli" auth logout --standalone openai sbx-openai </dev/null >/dev/null
fi
"$cli" auth import --standalone "$payload" </dev/null >/dev/null
if [ "$1" = --repair ]; then
    # Logout can activate another saved account, which import won't displace.
    "$cli" auth switch --standalone openai sbx-openai </dev/null >/dev/null
fi
