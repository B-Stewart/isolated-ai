#!/bin/bash
set -euo pipefail
major=$1
[[ $major =~ ^[1-9][0-9]*$ ]] || { echo 'Expected a numeric OpenCode major' >&2; exit 1; }

install_dir=/opt/isoai/opencode/vendor
mkdir -p "$install_dir"
/opt/isoai/bin/tooling-npm install --prefix "$install_dir" --no-audit --no-fund --omit=dev \
    "@opencode/cli@$major" @slkiser/opencode-quota@6
/opt/isoai/bin/tooling-npm ls --prefix "$install_dir" --depth=0
