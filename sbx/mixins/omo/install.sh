#!/bin/bash
set -euo pipefail
. /opt/isoai/versions.env
root=/opt/isoai/mixins/omo
mkdir -p "$root/vendor"
/opt/isoai/bin/tooling-npm install --prefix "$root/vendor" --no-audit --no-fund "oh-my-opencode-slim@${OMO_MAJOR}"
/opt/isoai/bin/tooling-npm ls --prefix "$root/vendor" --depth=0
