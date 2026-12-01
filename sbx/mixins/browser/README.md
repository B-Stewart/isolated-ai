# Browser checks in SBX

New SBX images include `/usr/bin/chromium`, its Linux libraries and fonts. The
browser mixin adds `agent-browser` and its skill; no guest download is needed.
The two gstack profiles use [their own browser workflow](../../docs/skill-packs.md#gstack).

## Check native rendering

In a fresh guest, as `agent`:

```bash
chromium --version
agent-browser open 'data:text/html,<title>SBX browser smoke</title><h1>Browser ready</h1>'
agent-browser get title
agent-browser screenshot /tmp/sbx-browser-smoke.png
agent-browser close
```

Expect `SBX browser smoke` and a nonempty screenshot. For a self-contained HTML
export, open its absolute `file:///…` URL with `agent-browser --allow-file-access open`.
For an app that needs HTTP, bind the dev server to `127.0.0.1` and open its URL
from the same guest. Neither workflow needs a port published on the host.

## If Codex reports a blocked port

Run this in the Codex tool shell and compare with the same command in the
[guest shell](../../README.md#guest-shell-and-diagnostics):

```bash
tooling-node -e 'require("node:net").createServer().listen(0,"127.0.0.1",function(){console.log("loopback OK");this.close()})'
```

If only Codex gets `EPERM`, the image can listen but that tool invocation cannot.
Use the normal approval flow for the specific browser test, or run it yourself
in the guest. Even an inline page can require local browser-control sockets.
If the guest probe also fails, record its error and check the SBX runtime before
changing Codex settings. External website allowlists do not grant bind permission.

Existing snapshots retain their original kit. On an older browser-mixin guest,
run `/opt/isoai/mixins/browser/install-browser` once as `agent`, or create a new
sandbox from the updated checkout.

**Verification:** In a network-disabled Docker composition of the Codex workload
and browser kit, UID 1000 rendered a JavaScript-set title over loopback and saved
a screenshot of a standalone HTML export using Debian Chromium 156.0.8078.114.
The previous composition failed the same loopback test with `Chrome not found`.
The updated image still needs a fresh SBX run from inside the Codex tool shell.
