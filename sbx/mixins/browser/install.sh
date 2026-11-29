#!/bin/bash
set -euo pipefail
. /opt/isoai/versions.env
root=/opt/isoai/mixins/browser
mkdir -p "$root/vendor" "$root/bin"
/opt/isoai/bin/tooling-npm install --prefix "$root/vendor" --no-audit --no-fund "agent-browser@${AGENT_BROWSER_MAJOR}"
/opt/isoai/bin/tooling-npm ls --prefix "$root/vendor" --depth=0
cat > "$root/bin/agent-browser" <<'EOF'
#!/bin/bash
set -euo pipefail
export PATH="/opt/isoai/tooling/node/bin:$PATH"
exec /opt/isoai/mixins/browser/vendor/node_modules/.bin/agent-browser "$@"
EOF
chmod 0755 "$root/bin/agent-browser"
cat > "$root/install-browser" <<'EOF'
#!/bin/bash
set -euo pipefail
exec /opt/isoai/mixins/browser/bin/agent-browser install --with-deps "$@"
EOF
chmod 0755 "$root/install-browser"
