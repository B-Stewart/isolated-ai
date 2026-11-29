#!/bin/sh
set -eu
case "$1" in codex|opencode) ;; *) exit 2 ;; esac
cd /opt/isoai/mixins/gstack
state="$HOME/.local/state/isoai"
mkdir -p "$state"
exec 9>"$state/gstack.lock"
flock 9
stamp="$state/gstack-$1.ready"
[ ! -f "$stamp" ] || exit 0
# Use the real CLIs for setup's version probes (avoid re-entering the launchers).
export PATH="/opt/isoai/codex/bin:/opt/isoai/opencode/vendor/node_modules/.bin:/opt/isoai/tooling/node/bin:$PATH"
log="$state/gstack-$1-setup.log"
echo "Registering gstack for $1 (log: $log)" >&2
if ! ./setup --global --host "$1" --no-browser --no-team >"$log" 2>&1 9>&-; then
    tail -30 "$log" >&2
    exit 1
fi
if [ "$1" = opencode ]; then
    # Upstream commands use frontmatter names; OpenCode v2 loads by directory ID.
    for file in "$HOME"/.config/opencode/commands/gstack-*.md; do
        grep -qF '<!-- gstack-managed command (./setup --host opencode)' "$file" || continue
        id=$(basename "$file" .md)
        sed -i "s/^Load the \x60[^\x60]*\x60 skill/Load the \x60$id\x60 skill/" "$file"
    done
fi
touch "$stamp"
