#!/bin/bash
set -euo pipefail
major=0
version=$(git ls-remote --tags --refs https://github.com/openai/codex.git "refs/tags/rust-v$major.*" |
    sed -n 's|^.*refs/tags/rust-v||p' | grep -E "^$major\\.[0-9]+\\.[0-9]+$" | sort -V | tail -1)
asset=codex-package-x86_64-unknown-linux-musl.tar.gz
release="https://github.com/openai/codex/releases/download/rust-v$version"
cd "$(mktemp -d)"
curl -fsSLO "$release/$asset"
curl -fsSLO "$release/codex-package_SHA256SUMS"
grep -F "  $asset" codex-package_SHA256SUMS | sha256sum -c -
mkdir -p /opt/isoai/codex
tar -xzf "$asset" --no-same-owner -C /opt/isoai/codex
ln -s /opt/isoai/codex/bin/codex /usr/local/bin/codex
rm "$asset" codex-package_SHA256SUMS
