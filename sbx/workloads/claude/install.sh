#!/bin/bash
set -euo pipefail
major=2
version=$(/opt/isoai/bin/tooling-npm view "@anthropic-ai/claude-code@$major" version --json |
    jq -r 'if type == "array" then .[] else . end' | grep -E "^$major\\.[0-9]+\\.[0-9]+$" | sort -V | tail -1)
release="https://downloads.claude.ai/claude-code-releases/$version"
sha=$(curl -fsSL "$release/manifest.json" | jq -er '.platforms["linux-x64"].checksum')
mkdir -p /opt/isoai/claude/bin
cd /opt/isoai/claude/bin
curl -fsSL "$release/linux-x64/claude" -o claude
echo "$sha  claude" | sha256sum -c -
chmod 0755 claude
