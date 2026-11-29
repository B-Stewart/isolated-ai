# SBX testing log

Current status: **plain workflow and corrected OMO loading/delegation/model selection/restart passed; remaining checks tracked separately**.
KVM acceleration and non-root access are available on Ubuntu 24.04.5 LTS.
SBX v0.54.1 runs and exposes the experimental environment interface. The user
prefers local testing without publishing images and OpenAI subscription sign-in.
Skill testing is sufficient for now by user decision; retain OMO's default Explorer restrictions.
Windows, WSL, and kernel
version capture remains pending.

Use [TESTING.md](TESTING.md) for acceptance criteria and
[README.md](../README.md) for the setup and launch commands. Append dated results
here as checks are completed; keep credentials and private diagnostic logs out
of this document.

## Progress

| Check | Status | Evidence / next action |
| --- | --- | --- |
| Linux amd64 architecture | PASS | Host reports `x86_64`. |
| KVM acceleration | PASS | `sudo kvm-ok` reports acceleration can be used. |
| Non-root KVM access | PASS | Explicit access check reached the PASS branch in the supplied output (pasted as `KVM access: PAS`). |
| Linux distribution | PASS | Ubuntu 24.04.5 LTS, Noble; meets the Ubuntu 24.04+ prerequisite. |
| Windows, WSL, and kernel versions | PENDING | Record remaining host versions. |
| Linux SBX CLI and environment interface discovery | PASS | `sbx version` reports v0.54.1; environment help and plain-profile plan succeed. |
| Offline configuration and assembly checks | PASS | 8 Python checks and 3 Node tests passed in the development container. |
| Local Docker image smoke tests | PASS | All 6 tests passed, including real OMO runtime registration and OAuth import; all six local kit tags are available to that Docker daemon. |
| Local-only base/kit build path | PASS | Plain and corrected OMO sandboxes started from generated local bundles without publishing images. Detailed SBX build output was supplied for the plain profile. |
| Host-global SBX network policy | BLOCKER RESOLVED | Creation now succeeds; policy initialization output and effective preset were not supplied. |
| Registry-accessible base image | DEFERRED | User selected local testing; publication is not the intended next step. |
| Plain profile plan | PASS | OpenAI revision displays the expected five kits and disposable workspace; user approved the plan. |
| Plain profile creation | PASS | SBX assembled five kits into 26 layers and reported successful creation. |
| Plain guest execution and identity | PASS | `env exec` started the sandbox and returned UID/GID 1000 (`agent`). Flags-first arguments work. |
| Plain OpenCode configuration parsing | PASS | OpenAI model, complete MCP commands, kit-local skills, and empty plugin list confirmed by `debug config`. |
| Plain guest workspace access and mount inventory | PASS | Workspace writes demonstrated by the code/runtime tests; `findmnt` shows the intended workspace as the only project host mount, with no host-home, agent-state, SSH-directory, or Docker-socket mount. |
| Plain profile tools, MCPs, and skills | PASS | Actual MCP calls, both starter skills, and shell/runtime checks passed; details below. |
| SBX browser provisioning and smoke test | PASS | Provisioning and inline-page headless smoke passed twice; real project-page testing remains pending. |
| Host OpenAI OAuth sign-in | PASS | User reports `Saved OAuth token openai (global)` from host SBX login. |
| SBX OpenAI OAuth guest import | PASS | Fresh sandbox imported `Sandbox OpenAI`; subsequent inference provides end-to-end evidence for the configured proxy path. Refresh after expiry remains pending. |
| Plain-agent request | PASS (USER-REPORTED) | User reports the minimal request works after SBX OAuth import. Exact selected model and response were not supplied. |
| OAuth restart persistence | PASS | Stop/start preserved `Sandbox OpenAI`; import skipped the existing credential, and the user reports another successful prompt. |
| Plain MCP connections | PASS | Launcher's `mcp list` reports CodeGraph and Context7 connected; both actual tool-call checks also passed. |
| Context7 tool calls | PASS | React library resolution and documentation query succeeded; response cited React's useState updater documentation. |
| CodeGraph indexing and exploration | PASS | User reports successful indexing of `calculator.py`; MCP returned function locations and the `total → add` call relationship. |
| Kit-local skill discovery and loading | PASS | Skill tool loaded `runtime-selection` and `verification` from `/opt/isoai/mixins/skills/` and summarized their expected guidance. |
| Browser provisioning in SBX | PASS (TWO RUNS) | Second run required no package changes and recognized Chrome `158.0.8127.88` as already installed. |
| Browser headless smoke in SBX | PASS (TWO RUNS) | CLI `0.39.2` opened the inline page, returned its title/heading, saved a nonempty screenshot, and closed on both runs. User agent reports `HeadlessChrome/158.0.0.0`. |
| Guest Bash-mode tool discovery | PASS | All eight checked tools resolve in `-c`, `-lc`, `-ic`, and `-lic`; tooling Node `v24.22.1` and npm `11.19.1` match in every mode. |
| Project/tooling Node separation in SBX | PASS | Node `v22.23.5` selected in a disposable project; tooling Node/npm and agent/tool versions remained correct in all four Bash modes. No blocked downloads reported. |
| OMO guest startup and configuration | PASS | Fresh sandbox started, imported OAuth, and parsed the OMO plugin alongside both MCPs and skills. |
| OMO plugin loading | PASS | Corrected SBX guest shows Orchestrator; `plugin list` reports the local adapter's `server.js`. Docker tests also verify five enabled agents/models and plain-profile exclusion. |
| OMO delegation and model selection | PASS | One background Explorer task completed and returned to Orchestrator. Parent transcript and user inspection of the child session confirm GPT-6 Astra Ultrafast for both. |
| OMO restart persistence | PASS (USER-REPORTED) | User reports the post-restart Orchestrator/no-tools prompt check works without reporting repeat sign-in. |
| OMO MCP connections | PASS | Corrected guest's `mcp list` reports both CodeGraph and Context7 connected after the restart test. |
| OMO delegated Context7 query | PASS (USER TRANSCRIPT) | Explorer returned React useState documentation through the delegated lookup. |
| OMO parent kit-skill loading | PASS | Orchestrator loaded both starter skills from `/opt/isoai/mixins/skills/`. |
| OMO Explorer skill access | ACCEPTED RESTRICTION | User accepts the current test coverage and default `skill/*: deny`; no Explorer skill grant added. Parent skill loading passed. |
| Stop/restart persistence and removal | RESTART PASS; REMOVAL PENDING | Both profiles retained authentication and inference across restart. Workspace-preserving removal/recreation remains untested. |
| `isoai sbx` launcher integration | OFFLINE PASS; WSL PASS (USER-REPORTED) | Installed-copy tests passed with a recording CLI. The operator also confirmed the [post-promotion launcher field test](#post-promotion-launcher-field-test). |

## 2026-11-20 — Initial host readiness

- Evidence: user-supplied terminal output from `miste@Cooler-v2:~/dev`.
- Target: WSL2 Linux host; exact distro, Windows, WSL, and kernel versions pending.
- Configuration checkout at log creation: `9a80b66838fdb9592854908724764fbf0d1bf448`.
- SBX version, base digest, sandbox names, and disposable workspaces: not yet recorded.

| Command | Observed result | Assessment |
| --- | --- | --- |
| `uname -m` | `x86_64` | Matches the experiment's architecture. |
| `sudo kvm-ok` | `INFO: /dev/kvm exists`; `KVM acceleration can be used` | Acceleration check passed. |
| `ls -l /dev/kvm` | `crw-rw---- 1 root kvm 10, 232 Nov 20 10:34 /dev/kvm` | Device exists with group read/write access. |
| `test -r /dev/kvm && test -w /dev/kvm` | No output; exit status not captured. | Does not establish whether the non-root access check passed. |
| `sbx version` | `Command 'sbx' not found` | CLI unavailable on current PATH. |
| `sbx env --help` | `Command 'sbx' not found` | Environment interface not yet checked. |

### Next host checks

Run in the same WSL host shell:

```bash
cat /etc/os-release
uname -r
id -nG
if test -r /dev/kvm && test -w /dev/kvm; then
  echo 'PASS: current user can read and write /dev/kvm'
else
  echo 'FAIL: current user cannot read and write /dev/kvm'
fi
```

If access fails and the account is missing the `kvm` group, follow the
[group setup instructions](../README.md#wsl2-host-setup), start a new login session,
and repeat the check.

On Ubuntu 24.04 or later, install `docker-sbx` using the
[host setup guide](../README.md#wsl2-host-setup) and
[Docker's installation instructions](https://docs.docker.com/ai/sandboxes/install/).
Then capture:

```bash
sbx version
sbx env --help
```

Also record from PowerShell:

```powershell
Get-ComputerInfo | Select-Object WindowsVersion, OsBuildNumber
wsl --version
wsl -l -v
```

### Local preflight baseline

These checks were rerun by the coding agent in the development container on
2026-11-20, separately from the user-supplied host checks:

| Command | Result |
| --- | --- |
| `uv run --no-project --with 'pyyaml>=6,<7' python scripts/tests/test-sbx-configs.py` | 7 passed. |
| `node --test experiments/sbx/runtime/tests/assemble-opencode.test.mjs` | 3 passed. |
| `python3 scripts/tests/test-sbx-images.py` | 3 passed, using existing local kit images. |

No images were rebuilt or published during this preflight. The Docker tests
exercise temporary plain/OMO compositions, configuration parsing, shell tool
discovery, and project/tooling Node separation. They do not validate SBX itself.

## 2026-11-21 — Distro and KVM access confirmed; SBX package unavailable

Evidence: user-supplied follow-up host output.

| Check | Observed result | Assessment |
| --- | --- | --- |
| `/etc/os-release` | Ubuntu 24.04.5 LTS; `VERSION_ID="24.04"`; `VERSION_CODENAME=noble` | Supported Ubuntu release family. |
| Explicit non-root KVM access check | `KVM access: PAS`, followed by pasted install command text | PASS branch reported; final character appears truncated in the paste. |
| Apt package index update | Only `archive.ubuntu.com` and `security.ubuntu.com` listed | Docker's repository was not shown as an active source. |
| `sudo apt-get install -y docker-sbx` | `E: Unable to locate package docker-sbx` | Installation blocked at package discovery. |
| `sbx version` and `sbx env --help` | `Command 'sbx' not found` | CLI remains unavailable; no SBX runtime checks completed. |

Likely cause: Docker's apt repository has not been configured in this WSL distro.
The next action is Docker's documented SBX-only repository setup, then installation.
Run on the WSL host:

```bash
curl -fsSL https://get.docker.com | sudo REPO_ONLY=1 sh
sudo apt-get update
apt-cache policy docker-sbx
sudo apt-get install -y docker-sbx
sbx version
sbx env --help
```

Expected checkpoint: apt update includes `download.docker.com`, package policy
shows an installable candidate, and both SBX commands succeed. If repository
setup or candidate discovery fails, capture that output before continuing.
The `REPO_ONLY=1` invocation configures the repository without installing Docker
Engine. Source: [Docker's SBX installation guide](https://docs.docker.com/ai/sandboxes/install/),
checked 2026-11-21.

### Repository setup: WSL notice

The user reported the repository setup script printing:

```text
WSL DETECTED: We recommend using Docker Desktop for Windows.
Please get Docker Desktop from https://www.docker.com/products/docker-desktop/
```

This notice alone is not an installation failure. Inspection of Docker's
[installer source](https://github.com/docker/docker-install/blob/master/install.sh)
on 2026-11-21 confirms that the WSL branch prints the notice, pauses for 20
seconds, then continues. With `REPO_ONLY=1`, the Ubuntu branch exits after
repository configuration, before Docker Engine installation.

Next action: let the running script finish, or rerun the same repository-only
command if it was interrupted. Then continue with apt update, package-candidate
inspection, and SBX installation above. Repository setup completion and SBX
installation remain unconfirmed.

## 2026-11-24 — SBX CLI installation confirmed

Evidence: user-supplied terminal output from `miste@Cooler-v2:~/dev`.

```text
sbx version v0.54.1 3df896d5784200e8dfe6dca28ebd7102fe064169
```

`sbx env --help` displays the experimental-command notice and describes managing
a sandbox declared in an `sbxenv.yaml` file, including agent, kits, workspace
mounts, environment variables, secrets, and credential bindings. The pasted help
is partial; it confirms interface discovery, not successful plan/create/run
operations or v3 kit compatibility.

The missing-CLI blocker is resolved. Next, follow
[build and distribution](../README.md#build-and-distribution): confirm the shared
base is available to the host Docker client, publish it to the intended registry,
record its immutable digest, and configure SBX registry access. Then test the
plain profile's plan and creation with a disposable workspace. Base publication
and all SBX runtime checks remain pending.

### Local-testing preference — publication deferred

The user requested local testing rather than publishing the base image. This
supersedes the publication next step above; no push has been reported.

Docker's [kit distribution guide](https://docs.docker.com/ai/sandboxes/customize/author/distribute/)
confirms that SBX can build kits from local source directories, while published
kit references cannot resolve images stored only in the host Docker image store.
The current profiles already select local kit directories, but their Dockerfiles
depend on a separately built `BASE_IMAGE`. Visibility of that host-local base
inside SBX's builder has not been established.

Recommended next change: make local kit build contexts self-contained, including
the shared base build inputs, so SBX can build from source without publishing the
custom base. Keep shared base sources authoritative rather than maintaining
duplicate installers. This is a proposed build-layout change, not an implemented
or verified local workflow. Downloading upstream images and packages would still
be required; local-only testing here means no publishing of our images.

### Local source preparation implemented

Added `prepare-local.py` to generate a fresh `_ignore/sbx-local-*` bundle from
the authoritative sources. Each base-dependent kit builds the base as an
internal Dockerfile stage; generated profiles require only the workspace
argument. Original profiles keep the separate-base override. The skills kit is
copied unchanged. Preparation needs Python 3 and PyYAML, and does not publish
images or execute installers on the host.

The offline suite now passes 8 checks, including generated source completeness,
profile composition preservation, and removal of external base-image wiring.
The first generated-kit Docker build attempt hit the development container's
unavailable credential helper before building. The retry with an isolated empty
Docker client configuration succeeded: all six generated kits built through the
v3 YAML frontend (`sandbox-kit 3.0.0-m.13`), and all 3 image smoke tests passed
using `SBX_TEST_IMAGE_PREFIX=local/isoai-sbx-local-`. This is separate from the
WSL host's SBX test. Nothing was published and no inference requests were made.

The 3 Node assembly tests, 8 root image-installer checks, 5 SSH-helper checks,
and launcher regression suite also passed after the local preparation change.

Next host checkpoint: follow [local source testing](../README.md#local-source-testing-no-publishing)
through `sbx env plan`, then record its output before creation.

## 2026-11-24 — Plain-profile SBX plan passed

Evidence: user-supplied `sbx env plan "${env_options[@]}"` output.

- Sandbox name: `sbx-plain-1795547572`.
- Profile: `/home/miste/repos/isolated-ai/_ignore/sbx-local-kchls90e/profiles/opencode.yaml`.
- Workspace: `/home/miste/sbx-fieldtests/plain.opPulI`.
- Agent: `opencode`; memory: `4g`; CPUs: `2`; shared skills: `off`.
- Local kits: `opencode`, `mcp-context7`, `mcp-codegraph`, `skills`, `browser`.
  No OMO kit appears in the plain plan.
- Summary: `6 to add · 0 to change · 0 to destroy · 1 needs approval`.
- The existing disposable workspace is not yet recorded as applied; SBX reports
  that applying will ask for approval once. This is expected first-use behavior.

This establishes that SBX accepts the generated profile and reports the intended
composition. It does not establish successful kit builds in SBX, VM startup,
credential injection, or actual mount isolation.

Next: store the Anthropic API key requested by the current workload with
`sbx secret set anthropic`, run `sbx env create "${env_options[@]}"`, then run
`sbx env exec "${env_options[@]}" -- /opt/isoai/runtime/launch-opencode debug config`.
The configuration check does not request inference. Keep the same profile,
workspace, and name; do not regenerate the bundle for this checkpoint.

### Provider correction — OpenAI subscription

The user selected their active OpenAI subscription instead of Anthropic API
billing. This supersedes the credential/create instructions in the preceding
entry. No creation or login result has been reported.

- Removed the Anthropic proxy-managed API-key capability from the workload.
- Replaced the Anthropic destination with `auth.openai.com:443` and
  `chatgpt.com:443` for guest-local device authorization, refresh, and inference.
- Set plain and OMO built-in agent defaults to `openai/gpt-6-astra-ultrafast`,
  matching this session. Subscription availability must be confirmed after login.
- Checked `auth login` help and the model ID in the pinned OpenCode v2.1.3 image.
  Catalog inspection used a synthetic key with networking disabled; this does
  not verify OAuth or subscription entitlement. The requested v2 documentation
  URLs now redirect to consolidated docs that describe ChatGPT/device-code login.
- All 8 offline SBX checks passed. The changed workload and OMO kits rebuilt
  through the YAML frontend, and all 3 image smoke tests passed. No inference or
  authentication request was made by the coding agent.

Next: regenerate the bundle from updated sources, select its plain profile and
a fresh sandbox name, and repeat `sbx env plan`. The disposable workspace
`/home/miste/sbx-fieldtests/plain.opPulI` can be reused for this sequential test.
After creation and configuration inspection, run the launcher's interactive
`auth login openai` and select the offered device-code method. Complete login
in the host browser. Record only success/failure and method labels, not codes or
tokens. SBX OAuth/network behavior and subscription inference remain unverified.

### First OpenAI creation attempt — OCI exporter blocker

User-reported environment:

- Name: `sbx-openai-1795547961`.
- Profile: `/home/miste/repos/isolated-ai/_ignore/sbx-local-5px25ewa/profiles/opencode.yaml`.
- Workspace: `/home/miste/sbx-fieldtests/plain.opPulI`.
- SBX reported Docker account sign-in as `braydens`, then a no-keychain/on-disk
  credential-storage notice. This is not OpenCode subscription authentication.
- The plan retained the expected five kits, 2 CPUs, 4g memory, and shared skills
  off. The user approved it.
- Workload build failed with `OCI exporter is not supported for the docker driver`.
  No successful sandbox creation was reported.
- The subsequent command failed with `no sbxenv.yaml found at
  /home/miste/repos/isolated-ai/--env-arg/sbxenv.yaml`, indicating an argument
  parsing issue. Retry with all environment flags before the profile path after
  creation succeeds; this workaround is not yet confirmed on the host.

The coding agent reproduced the exact OCI-export error with a minimal scratch
Dockerfile on the default builder. A temporary `docker-container` builder,
selected using `BUILDX_BUILDER`, successfully exported both a minimal image and
the actual skills YAML kit as OCI archives. Temporary verification builder and
archives were removed. This confirms exporter support, not an end-to-end SBX fix.
Earlier `--load` image smoke checks did not cover SBX's OCI export requirement.

Next: create/reuse a host `docker-container` builder named `sbx-local`, export
`BUILDX_BUILDER=sbx-local`, bootstrap it, and retry the same environment with
flags-first arguments. Reuse the current bundle; no kit regeneration or image
publication is needed for this builder change. Stop if creation fails before
attempting configuration inspection or OpenAI login.

### OCI blocker resolved; network policy initialization required

The host created `sbx-local` with driver `docker-container`, node `sbx-local0`,
BuildKit `v0.35.1`, endpoint `unix:///var/run/docker.sock`, and status `running`.
With `BUILDX_BUILDER=sbx-local` exported, the same OpenAI environment successfully
built all selected local kits:

| Kit | SBX source image | Reported build duration |
| --- | --- | --- |
| OpenCode | `sbx-kit-src:opencode-7dfe86e85309` | 1m52s |
| Context7 | `sbx-kit-src:mcp-context7-3e63f063e02f` | 10s |
| CodeGraph | `sbx-kit-src:mcp-codegraph-4f1691d8de4f` | 16s |
| Skills | `sbx-kit-src:skills-829cbc86e2fa` | 1s |
| Browser | `sbx-kit-src:browser-b26583f67e1b` | 10s |

SBX reported the image ready and the intended read-write workspace, 2 CPUs, and
4g memory. Creation then failed with:

```text
412 Precondition Failed: global network policy has not been initialized;
run: sbx policy init <allow-all|balanced|deny-all>;
remove this environment's sandbox and provisioned secrets
```

This confirms the local builder fix and actual SBX kit builds. It does not
confirm a running guest. Workspace approval no longer appeared in the retry
plan. Flags-first arguments worked for `create`; `exec` remains untested.

Next host actions: initialize `balanced` as the host-global local-network preset,
remove only `sbx-openai-1795547961` using the saved profile/arguments with
`sbx env rm "${env_options[@]}"`, then retry `sbx env create "${env_options[@]}"`.
The directly mounted disposable workspace should remain. Keep the same bundle
and builder to allow build-cache reuse. Policy initialization, partial cleanup,
and the next creation result are pending.

### Plain OpenAI sandbox created successfully

User-reported retry of `sbx env create "${env_options[@]}"` succeeded for
`sbx-openai-1795547961`, using the same profile, workspace, and kit source IDs
recorded above. The user approved the workspace plan again. All five kits were
cached; SBX loaded them, assembled a 26-layer image, and reported:

```text
Created sandbox sbx-openai-1795547961
```

The HTTP 412 blocker is resolved. Separate policy-initialization and partial
cleanup outputs were not provided, so the effective preset is not yet recorded.
This establishes successful SBX creation and kit assembly, not guest command
execution, OpenCode launch, mount isolation, MCP connections, or subscription
authentication. The trailing suggested command in the pasted output was
truncated; continue using the full name from the successful creation line.

Next: use the existing flags-first `env_options` to run guest `id` and the
launcher's `debug config`. Confirm UID 1000, the OpenAI default model, both MCP
commands, kit-local skills, and no OMO plugin before beginning device-code login.

### Guest execution and parsed configuration passed

In `sbx-openai-1795547961`, the user ran `sbx env exec "${env_options[@]}" -- id`.
SBX reported the sandbox started and returned:

```text
uid=1000(agent) gid=1000(agent) groups=1000(agent)
```

The launcher's `debug config` then successfully parsed
`/home/agent/.config/opencode/opencode.json` with:

- Model: provider `openai`, model `gpt-6-astra-ultrafast`.
- Updates: `disable`.
- Context7: local command `/opt/isoai/mixins/context7/context7`.
- CodeGraph: local command `/opt/isoai/mixins/codegraph/codegraph`, `serve`, `--mcp`.
- Skills: `/opt/isoai/mixins/skills`.
- Plugins: empty list, as expected for the plain profile.

This also confirms the flags-first `env exec` workaround. It establishes guest
execution, identity, configuration assembly, and actual OpenCode parsing. MCP
connections/tool calls, skill discovery, subscription authentication, workspace
write access, and mount isolation remain pending.

Next: run the launcher's interactive `auth login openai`, choose the offered
device-code method, and finish authorization in the host browser. After a
successful login, inspect `auth list` to confirm an OpenAI OAuth connection.

### OpenAI browser callback could not reach the guest

The user reported Firefox failing to connect to `localhost:45499` after signing
in. This is consistent with a loopback callback listener inside the sandbox
while Firefox resolves localhost on the host. The exact selected authentication
method and callback listener were not inspected; successful credential storage
has not been established.

Next: cancel the pending guest login with Ctrl+C, rerun `auth login openai`, and
select an explicitly labeled ChatGPT/Codex device-code method. Device-code
authorization does not require a host-browser callback to the guest. If the
pinned CLI does not offer such a method, collect only the option labels before
choosing another approach. Do not record authorization URLs, codes, or tokens.

### Authentication architecture clarification

The user expects SBX-managed authentication. Docker's credential documentation
confirms that supported integrations keep credentials on the host and inject
them into matching outbound requests. The built-in Codex workflow explicitly
supports host OAuth via `sbx secret set openai --oauth`; Docker's OpenCode guide
documents provider API-key injection, not equivalent ChatGPT OAuth integration.

Our custom OpenCode workload currently declares no credential capability and
uses guest-local OAuth instead. This was an implementation choice during the
provider switch, not a demonstrated SBX limitation. The host proxy does not
automatically forward an arbitrary guest login's localhost callback. OpenCode
v2 compatibility with SBX-managed OpenAI OAuth needs verification before claiming
the host OAuth command alone will authenticate this workload. Pause the guest
login workaround while resolving this integration choice.

### Host-managed OpenAI OAuth wiring (2026-11-24)

The user requested subscription usage and SBX-managed OAuth. API keys use the
separate API budget; current OpenAI documentation also describes a separately
claimed API-credit benefit for eligible Pro/Business subscriptions, explicitly
excluding Codex usage through API keys.

Docker's upstream v3 OpenCode example declares ChatGPT OAuth, and its contributed
OpenCode kit includes a v2 credential-import bridge. This supersedes the earlier
uncertainty based only on Docker's user-facing OpenCode guide. Our workload now
requires runtime service `openai`, with `chatgpt.com` as resource host and
`auth.openai.com/oauth/token` as the intercepted refresh endpoint. Only sentinel
tokens are rendered; no API-key fallback or OAuth passthrough is declared.

The launcher imports the sentinel-only `sbx-openai.json` file using OpenCode's
documented `auth import --standalone` format, stable ID `sbx-openai`, and method
`chatgpt-browser`. The pinned v2.1.3 binary did not import a synthetic legacy
`auth.json` automatically in the local check, so an explicit bridge is necessary.
An explicit synthetic import succeeded; a second import skipped the existing ID.
The bridge rejects non-sentinel tokens and retains stored expiry on repeat launch.

All six regenerated YAML kits built successfully using frontend
`sandbox-kit 3.0.0-m.13 (cc033f80)` from bundle `_ignore/sbx-local-r_yvw72l`.
All five network-disabled image tests passed, including sentinel import into an
existing v2 database, repeat-launch idempotence in plain/OMO compositions, and
rejection of unmanaged tokens. Eight offline configuration checks, three Node
assembly tests, eight root installer checks, five SSH-helper checks, and the
launcher regression suite passed. Shell syntax and diff whitespace checks passed.
Builds used a temporary empty Docker client config; no images were published.
Actual SBX credential rendering, host token
substitution, refresh, and subscription inference remain unverified. The existing
bundle `_ignore/sbx-local-5px25ewa` and sandbox `sbx-openai-1795547961` predate this
capability and cannot establish it. Next host test: cancel pending guest login,
run `sbx secret set openai --oauth`, regenerate kits, then plan/create a fresh
sandbox and inspect the launcher's `auth list` without exposing token values.

### Host OpenAI OAuth token saved

The user reports `Saved OAuth token openai (global)` after running the host
OAuth flow. This establishes successful SBX credential storage. Guest binding,
proxy substitution, refresh, model entitlement, and inference remain pending.
Next: prepare a new local bundle, select a fresh sandbox name and disposable
workspace, and inspect the flags-first environment plan before creation.

### Fresh OAuth environment plan accepted

The user generated `_ignore/sbx-local-5zfraq5i` and successfully planned:

- Sandbox: `sbx-oauth-1795550598`.
- Profile: `/home/miste/repos/isolated-ai/_ignore/sbx-local-5zfraq5i/profiles/opencode.yaml`.
- Workspace: `/home/miste/sbx-fieldtests/oauth.yOMbzA`, initialized as an empty Git repository.
- Composition: OpenCode, Context7, CodeGraph, skills, and browser; 2 CPUs, 4g
  memory, shared SBX skills off.
- Plan: six additions, no changes or removals, workspace approval pending.

The displayed plan did not list an OpenAI credential binding, so it establishes
composition planning only. Host OAuth storage passed earlier; binding and guest
sentinel import must still be confirmed during creation/startup. Next: create
with the saved flags-first arguments, then run the launcher's `auth list` and
look for `Sandbox OpenAI`. No inference has been attempted.

### Fresh SBX guest imported the OpenAI connection

The user ran the launcher's `auth list` through the saved environment arguments.
SBX started `sbx-oauth-1795550598` and returned:

```text
Imported 1 credential
OpenAI  Sandbox OpenAI              stored
```

This establishes that the fresh sandbox can start and the bridge imports the
SBX-rendered sentinel credential into OpenCode v2. Separate creation/build output
was not supplied. Stored credentials do not yet establish successful outbound
token substitution, model entitlement, subscription inference, or refresh.
Next: attach to OpenCode, check the selected model, and send one minimal prompt
without tools. Record the model and response/error; this uses subscription quota.

### Subscription inference passed (user-reported)

After being instructed to attach to the fresh sandbox, check the model, and send
a minimal no-tools prompt, the user reported `works`. This establishes a
successful plain-agent request following host OAuth and sentinel import. The
exact selected model and response were not supplied, so entitlement to the
configured default model is not independently established. No request trace was
collected; the successful request is end-to-end evidence for the configured
OAuth path, not a separate inspection of proxy headers.

Host-managed OAuth now passes the initial sign-in, guest import, and inference
field-test sequence. Token refresh after expiry, restart persistence, MCP tool
calls, skills, browser behavior, and OMO integration remain pending.

### OAuth connection and inference survived restart

The user stopped `sbx-oauth-1795550598`, then ran the launcher's `auth list`
through `sbx env exec`. SBX restarted the sandbox and returned:

```text
Imported 0 credentials, skipped 1 already present
OpenAI  Sandbox OpenAI              stored
```

The user also reported that the prompt works after restart. This confirms
credential persistence, idempotent import across SBX stop/start, and continued
inference without a reported repeat sign-in. The selected model was not supplied.
This does not establish token refresh after expiry. Next: inspect MCP connection
status, then verify actual Context7 and CodeGraph tool calls independently.

### Both guest MCP servers connected

The user ran the launcher's `mcp list` in the fresh OAuth sandbox. It skipped
the existing credential and reported:

```text
✓ codegraph  connected
✓ context7   connected
```

This confirms both configured local MCP servers connect in the SBX guest.
Actual Context7 API access and CodeGraph indexing/exploration remain unverified.
Next: request one Context7 library lookup and documentation query from OpenCode,
then test CodeGraph against a small disposable indexed project separately.

### Context7 library resolution and documentation retrieval passed

The user supplied an OpenCode transcript showing successful
`context7.resolve-library-id` for React, followed by `context7.query-docs` using
`/reactjs/react.dev`. The answer correctly summarized pure updater functions,
pending state, and ordered application, citing:
`https://react.dev/reference/react/useState#updating-state-based-on-the-previous-state`.

This establishes actual Context7 tool execution and documentation retrieval from
the SBX guest, beyond connection status. Next: create a small disposable code
sample in the test workspace, initialize/index it with CodeGraph, and verify an
MCP exploration returns the sample's source and call relationship.

### CodeGraph indexing and MCP exploration passed

The user supplied a successful test report from the disposable workspace
`/home/miste/sbx-fieldtests/oauth.yOMbzA`. OpenCode created `calculator.py`,
consulted CLI help, and ran `codegraph init --yes .`. The subsequent
`codegraph.codegraph_explore` call used query `add total` and the workspace as
`projectPath`.

The result located `add(a, b)` at `calculator.py:1–2`, `total(values)` at
`calculator.py:5–9`, and the call `add(result, value)` at line 8. It identified
the `total → add` relationship and one caller of `add`. This establishes actual
guest indexing and MCP exploration, beyond the earlier connection check.
Next: verify discovery and loading of the two kit-owned starter skills.

### Both kit-local skills loaded successfully

The user supplied successful skill-tool calls for `runtime-selection` and
`verification`. Reported source directories were
`/opt/isoai/mixins/skills/runtime-selection` and
`/opt/isoai/mixins/skills/verification`. Their summaries match the bundled
guidance on separating project/tooling runtimes and choosing proportionate
verification with explicit evidence limits. This establishes discovery and
loading of both starter skills, not an inventory of all guest-visible skills.

Next: run the browser kit's provisioning helper as the guest user, then perform
the documented inline-page headless smoke test. Browser provisioning has passed
in ordinary Docker containers but remains unverified through SBX's proxy/policy.

### First browser provisioning in SBX passed

The user supplied the end of the guest provisioning log: system dependencies
installed successfully, followed by a completed 198 MB Chrome for Testing
download from `storage.googleapis.com`. The installer reported Chrome
`158.0.8127.88` installed at
`/home/agent/.agent-browser/browsers/chrome-158.0.8127.88`.

This establishes first-run dependency installation and browser download in SBX.
Headless launch, page inspection, screenshot creation, and repeat provisioning
remain pending. Next: run the documented inline-page smoke test in a named
browser session and verify that its screenshot is nonempty.

### First headless browser smoke test in SBX passed

The user supplied the smoke-test output: `agent-browser 0.39.2` opened the inline
page, returned title `SBX browser smoke` and heading `Browser ready`, and reported
`HeadlessChrome/158.0.0.0` on Linux x86_64. The screenshot was saved to
`/tmp/sbx-browser-smoke.png`, and the browser closed successfully. No failure
from the command's nonempty-file assertion was reported.

This establishes headless launch, page inspection, and screenshot creation in
SBX. Screenshot pixels were not reviewed. Repeat provisioning and a second smoke
test remain pending, as does testing a real project page under the network policy.

### Repeat browser provisioning passed

The user supplied the second provisioning result: apt reported zero upgrades,
new installations, removals, or pending upgrades; system dependencies passed;
and Chrome `158.0.8127.88` was recognized as already installed. This confirms
repeat provisioning succeeds without reinstalling the browser. The second
headless smoke-test result has not yet been supplied.

### Second headless browser smoke test passed

The user reran the complete inline-page command after repeat provisioning.
CLI `0.39.2` again returned the expected title and heading, reported
`HeadlessChrome/158.0.0.0`, saved `/tmp/sbx-browser-smoke.png`, passed the
nonempty-file check without a reported error, and closed the browser.

Browser provisioning and the inline smoke test have now passed twice in SBX.
Real project-page testing remains pending. Next: verify tool discovery and
tooling Node availability in all four guest Bash modes before testing a
different project-selected runtime.

### Tool discovery passed in all four guest Bash modes

The user supplied successful results for `bash -c`, `-lc`, `-ic`, and `-lic`.
Every mode resolved `opencode`, `bun`, `mise`, `gh`, `tooling-node`,
`tooling-npm`, `codegraph`, and `agent-browser` at the expected image paths.
Tooling Node reported `v24.22.1` and tooling npm `11.19.1` in every mode.
Interactive modes emitted the expected no-TTY/job-control warnings; commands
still succeeded.

This establishes shell initialization and tool discovery in SBX. It does not
yet prove separation from a different project-selected Node version. Next:
create a dedicated disposable runtime-test directory, explicitly trust a minimal
Node 22 mise configuration, install it, and check project versus tooling runtime
resolution in the same four shell modes.

### Project-selected Node remained separate from agent tooling

The user reports creating `runtime-test.CbH3Gd/mise.toml` with Node 22,
explicitly trusting it, and successfully installing Node without blocked
downloads. Every check exited zero in Bash modes `-c`, `-lc`, `-ic`, and `-lic`:

| Command | Reported version in every mode |
| --- | --- |
| `node` | `v22.23.5` |
| `tooling-node` | `v24.22.1` |
| `tooling-npm` | `11.19.1` |
| `opencode` | `v2.1.3` |
| `codegraph` | `1.6.2` |
| `agent-browser` | `0.39.2` |

Only expected interactive no-TTY/job-control warnings appeared. The user reports
global runtime settings were unchanged. This establishes project/tooling runtime
separation in actual SBX, beyond the earlier Docker-only test. Workspace writes
are demonstrated by this project and the earlier CodeGraph sample; actual mount
inventory and isolation remain pending. Next: inspect guest mounts before moving
to the separate OMO composition.

### Plain guest mount inventory passed

The user supplied `findmnt -rn -o TARGET,SOURCE,FSTYPE`. The intended workspace
appears as a virtiofs mount at `/home/miste/sbx-fieldtests/oauth.yOMbzA` from
`host[/home/miste/sbx-fieldtests/oauth.yOMbzA]`. The remaining mounts are the
overlay root, proc, dev/sys/run and related virtual filesystems, tmpfs
`/run/secrets`, cgroups, and the runtime's virtiofs `/etc/resolv.conf` binding.

No host-home, agent-state, SSH-directory, or Docker-socket mount is listed.
Combined with the earlier workspace writes, this passes the planned mount
inventory check; it is not a comprehensive security audit. Next: use the same
generated kit bundle's OMO profile with a separate disposable workspace and
sandbox name, preserving the plain environment's saved arguments.

### OMO composition plan accepted

The user successfully planned the OMO environment from the same generated
bundle `_ignore/sbx-local-5zfraq5i`:

- Sandbox: `sbx-omo-1795553955`.
- Profile: `/home/miste/repos/isolated-ai/_ignore/sbx-local-5zfraq5i/profiles/opencode-omo.yaml`.
- Workspace: `/home/miste/sbx-fieldtests/omo.cG3phX`, a separate empty Git repository.
- Kits: OpenCode, Context7, CodeGraph, skills, browser, and OMO.
- Settings: 2 CPUs, 4g memory, shared SBX skills off.
- Plan: seven additions, no changes or removals, workspace approval pending.

This passes OMO composition planning. Creation, guest configuration parsing,
plugin loading, effective agent models, and delegation remain pending. Next:
create with the saved `omo_options`, then inspect the launcher's `debug config`.

### OMO guest startup and parsed configuration passed

The user ran the launcher's `debug config` in `sbx-omo-1795553955`. SBX started
the sandbox and the bridge reported `Imported 1 credential`. OpenCode parsed
the expected OpenAI model `gpt-6-astra-ultrafast`, disabled updates, both complete
local MCP commands, and `/opt/isoai/mixins/skills`. The plugin list contains:

```text
file:/opt/isoai/mixins/omo/vendor/node_modules/oh-my-opencode-slim
```

This establishes OMO sandbox startup, initial credential import, and correct
configuration composition. Separate creation/build output was not supplied.
Plugin initialization, effective agent models, and delegation remain pending;
the plugin's presence in parsed configuration alone does not prove loading.
Next: inspect `plugin list` and `debug agents` through the launcher. These
subcommands were confirmed against the pinned OpenCode v2.1.3 image's CLI help.

### OMO loading failure diagnosed; entrypoint adapter probe passed

The user reports `No plugins found` and only built-in agents from `debug agents`.
The same symptom was reproduced in disposable network-disabled Docker
compositions after initializing an empty Git workspace. Existing image tests
only established package/configuration presence and therefore missed this failure.

Pinned OpenCode v2.1.3 source and runtime probes distinguish two issues:

- `file:/...` is treated as an npm target, not a local path. Starting a session
  reports `NpmInstallFailedError` with `EPERM` while trying to chmod the root-owned
  package's CLI through its cached local installation.
- An absolute directory avoids npm installation, but this pinned host resolves
  local directories via root-level `server`/`index` files. It does not use OMO's
  package exports pointing to `dist/server/index.js` and `dist/tui2.js`. The
  current consolidated documentation describes newer local-package behavior.

Source evidence: `packages/core/src/config/plugin/source.ts`,
`packages/core/src/plugin/module.ts`, and `packages/plugin/src/host.ts` in
`anomalyco/opencode` tag `v2.1.3`.

A temporary adapter directory with `server.js` and `tui.js` re-exporting OMO's
existing v2 entries fixed runtime registration in a disposable container.
`plugin list` reported `oh-my-opencode-slim` as local, and `debug agents` included
orchestrator, oracle, explorer, designer, and fixer, each with the configured
OpenAI `gpt-6-astra-ultrafast` model. The probe used an intentionally unavailable
model (`openai/sbx-probe`) to initialize the runtime without making inference;
it failed at model availability instead of missing-agent lookup. No credentials
or network access were supplied. Temporary compositions were removed.

Proposed repository change: add the two small adapter entry files to the OMO
mixin, copy them into its image, point its fragment at that local directory,
and add a runtime registration regression test. This config change awaits user
confirmation. TUI rendering and actual SBX delegation remain unverified.

### OMO entrypoint fix approved and applied

The user approved the proposed change. Added `files/plugin/server.js` and
`files/plugin/tui.js` to the OMO mixin, copied to
`/opt/isoai/mixins/omo/oh-my-opencode-slim/`. They re-export the pinned package's
existing v2 entries; the fragment now points directly at that absolute directory.

Before changing the mixin, the new runtime-registration test ran against the old
images and failed on the exact symptom: `Agent not found: "orchestrator"`. Its
plain-profile control passed. The test initializes an empty Git workspace and
starts the actual runtime with an intentionally unavailable model, expecting a
model-selection failure without network access or inference. It then checks
the OMO agent registrations/models and their absence from the plain composition.

Eight offline SBX checks, three assembly tests, eight root installer checks,
five SSH-helper checks, and the launcher regression suite passed. The affected
OMO kit rebuilt through its YAML descriptor using bundle
`_ignore/sbx-local-28t_7_1t`. All six image tests passed, including the new
runtime-registration check that failed before the fix. Builds used a temporary
empty Docker client config; no images were published and no inference was made.
The existing host bundle and OMO sandbox still contain the old
entrypoint configuration and need a regenerated bundle/fresh sandbox for retest.

### Corrected OMO environment plan accepted

The user generated `_ignore/sbx-local-dncrnkdq` and successfully planned the
corrected OMO composition:

- Sandbox: `sbx-omo-fixed-1795555216`.
- Profile: `/home/miste/repos/isolated-ai/_ignore/sbx-local-dncrnkdq/profiles/opencode-omo.yaml`.
- Workspace: `/home/miste/sbx-fieldtests/omo-fixed.CqEC6o`, a fresh Git repository.
- All six intended kits, 2 CPUs, 4g memory, shared SBX skills off.
- Seven additions, no changes/removals, workspace approval pending.

Next: create using `omo_fixed_options`, then inspect plugin registration in the
fresh guest. The accepted plan does not itself establish runtime loading.

### Corrected OMO plugin loaded in SBX

The user reports that Orchestrator appears after launching OpenCode in
`sbx-omo-fixed-1795555216`. The subsequent launcher's `plugin list` skipped the
existing OAuth credential and returned:

```text
ID                   VERSION  SOURCE
oh-my-opencode-slim  local    /opt/isoai/mixins/omo/oh-my-opencode-slim/server.js
```

This confirms the adapter fix resolves the actual SBX loading failure and that
Orchestrator is visible in the running interface. Full TUI feature behavior is
not established by visibility alone. Actual delegation and the selected child
model remain pending. Next: ask Orchestrator for one bounded read-only Explorer
task in the disposable workspace and record its result and model.

### Bounded OMO delegation passed

The user supplied the Orchestrator transcript from the corrected OMO sandbox.
Exactly one background Explorer task, `List workspace top-level entries`, was
shown. The completion notification arrived and Orchestrator summarized Explorer's
result: only `.git/` was present, with no working files or other top-level
entries, including hidden entries. The reported inspection was read-only.

This establishes background delegation, child completion, and delivery of the
result to the parent in SBX. The transcript labels Orchestrator's model as
`GPT-6 Astra Ultrafast`. It does not show the child's model or individual child
tool calls, so those are not independently confirmed by this transcript. Next:
inspect the Explorer child session's model label. OMO restart persistence,
OAuth refresh after expiry, and other remaining checklist gates stay pending.

### Explorer child model confirmed (2026-11-25)

The user confirmed the Explorer child session displays GPT-6 Astra Ultrafast.
Together with the parent transcript, this passes the model-selection check for
the bounded Orchestrator/Explorer delegation. Next: stop/start the corrected OMO
sandbox, confirm Orchestrator and the saved OAuth connection persist, then make
one minimal no-tools request without repeat sign-in. OAuth refresh after expiry
remains separate from restart persistence.

### OMO restart check passed (2026-11-25)

After being asked to stop/start `sbx-omo-fixed-1795555216`, confirm Orchestrator
remains available, and send a minimal no-tools prompt without repeat sign-in,
the user reported `works`. This passes the requested OMO restart/inference
check on user-reported evidence. No separate restart transcript was supplied.
It does not establish token refresh after expiry.

Next: inspect MCP connection status in the corrected OMO guest. Both servers and
their actual tool calls passed in the plain profile; OMO's parsed configuration
retained them, but its live MCP connection status has not yet been reported.

### Both MCP servers connected in corrected OMO guest (2026-11-25)

The user ran the launcher's `mcp list` through `omo_fixed_options`. Credential
import skipped the existing record, and both `codegraph` and `context7` reported
`connected`. This confirms live MCP connections with the corrected OMO
composition after the restart check. Actual MCP and kit-local skill access from
an OMO child task remain unverified. Next: use one bounded Explorer task to
retrieve Context7 documentation and load the two bundled starter skills.

### Delegated Context7 passed; parent loaded the skills (2026-11-25)

The supplied transcript shows one Explorer delegation for React updater
documentation, followed by successful completion citing `/reactjs/react.dev`
and `https://github.com/reactjs/react.dev/blob/main/src/content/reference/react/useState.md`.
The summary describes pure updaters receiving pending state and queued execution.

However, Orchestrator explicitly split the task: it delegated the documentation
lookup, then loaded `runtime-selection` and `verification` itself. The visible
skill calls and source paths confirm parent access to both bundled skills at
`/opt/isoai/mixins/skills/<name>/SKILL.md`, not child skill-tool access. The result
reports no edits/installations. Next: delegate a skill-only task explicitly to
Explorer and ask it to report any unavailable tool rather than having the parent
perform the calls. This is an unverified boundary, not yet evidence of a tool bug.

### Explorer skill restriction confirmed (2026-11-25)

The user reports Explorer has no skill tool and therefore could not load either
starter skill. No substitute reads, edits, or further delegation were used.
Local inspection of the actual pinned OMO runtime in a disposable, network-disabled
composition confirms Explorer's effective permissions include `skill/*: deny`,
while Orchestrator has `skill/*: allow`. The checked-in sidecar only overrides
Explorer's model, leaving its skill defaults intact.

OMO's documentation describes per-agent `skills` arrays as permission grants.
Thus this is the current agent policy, not missing kit files or a failed skill
installation. The earlier test incorrectly assumed Explorer inherited the
parent's skill access. No permission change has been made. Ask whether the user
wants to keep this restriction or explicitly grant Explorer `runtime-selection`
and `verification` in the OMO sidecar, then record that decision.

### Skill coverage accepted for now (2026-11-25)

The user considers this sufficient testing for now. Retain Explorer's default
skill restriction without changing permissions. Parent skill loading and
delegated Context7 access passed; child skill loading is deliberately restricted,
not a failed installation or an outstanding fix. Further skill-access testing
is paused. Other pending field-test gates, including OAuth refresh after expiry,
remain separate and are not marked passed by this decision.

### 2026-11-25 — `isoai sbx` launcher handoff

The operator selects `opencode` or `opencode-omo` from the trusted `isolated-ai`
checkout. Each physical workspace has one remembered sandbox and a host-local
kit snapshot. Bare `isoai` retains its Docker workflow.

Development-container verification passed: three launcher tests with real kit
preparation and a fake SBX CLI, eight SBX structure checks, three assembly
tests, and the root Docker launcher, installer, and SSH-helper regressions.

**Resume on the WSL host:** follow the [launcher setup](../../README.md#docker-sandboxes-sbx),
then run the [real-repository acceptance test](TESTING.md#launcher-integration)
from a fresh disposable clone. Record the chosen profile and sandbox name,
build/test results, host/guest Git diff comparison, and stop/resume result here.
Keep the existing field-test sandboxes for follow-up; OAuth refresh after expiry
and workspace-preserving removal/recreation are separate pending checks.

### 2026-11-29 — Real-repository launcher test passed on WSL (user-reported)

The operator used `isoai sbx --profile opencode` from a disposable clone after
installing the adjacent `isoai-sbx.py` helper and configuring `sbx-source`.
The guest build and tests passed, and host and guest `git diff` showed the same
tracked edit. The operator reported that the stop/resume check looked good:
OpenCode reopened in the remembered sandbox without preparing kits or creating
another sandbox, and the edit remained visible. The sandbox name and exact
build/test commands were not supplied.

### 2026-11-29 — SBX promoted to `sbx/`; host installer added

The launcher regression now runs `scripts/install-isoai` into a temporary HOME
and uses the resulting installed launcher, helpers, and source pointer to prepare
real local kits. SBX calls in that suite are recorded by a fake CLI. The WSL
pass above predates the move. Next host check: run the installer from the updated
trusted checkout, then launch from a fresh clone so an existing snapshot cannot
mask a preparation-path error. Confirm the plan and OpenCode startup.

### 2026-11-29 — Major-selected tools and skill packs (Docker verification)

Built the shared base and all nine generated v3 kits locally. This build resolved
Bun 1.4.5, mise 2026.11.14, tooling Node 24.22.3, OpenCode 2.4.2, OMO 3.0.8,
Context7 MCP 4.9.1, CodeGraph 1.6.5, and agent-browser 0.45.0. These are
observations, not pins. The browser CLI now exposes a native executable; the
project/tooling runtime test caught the old wrapper passing it to Node. After
fixing the wrapper and rebuilding the browser kit, all six network-disabled
image tests passed for the updated compositions. Nine structure tests, four
installed launcher tests, and three assembly tests passed. All 27 external
skill directories extracted from the built kits matched the installed originals.

**Pre-merge WSL run remains pending:** follow the [updated launcher test](TESTING.md#launcher-integration)
with the OMO profile and a fresh disposable clone. The Docker checks establish
pack contents and parsed search paths, not live SBX skill calls or browser provisioning.

### 2026-11-29 — Six-profile skill matrix (Docker verification)

Built all three workloads and seven mixins through their v3 YAML descriptors.
All six profile compositions passed the applicable network-disabled image tests;
the structure, configuration assembly, and installed launcher tests also passed.
A legacy `opencode-omo` record resumed and stopped using its saved snapshot in
the recording-CLI test. In separate network-disabled discovery probes, Codex's
`skills/list` returned `handoff` and `poteto-help` from the pstack composition,
and Claude Code's initialize response listed `handoff` and `wait-what`. No live
credentials or inference were used. See the [new profile gates](TESTING.md#new-agentprofile-gates-pending-on-wsl)
for outstanding WSL launch, subscription routing, and resume checks.

### 2026-11-29 — Codex managed daemon needs `ps`

The operator reported that `omo-pocock` worked on WSL; `codex-pstack` opened
but exited while recording its managed app-server PID. Reproduced the same
`failed to invoke ps` error with `codex app-server daemon start` as the guest
user in the network-disabled Docker composition (Codex 0.172.0). The Codex
workload now installs Debian `procps`. The same regression test started and
stopped the daemon after rebuilding the v3 kit. On WSL, the operator confirmed
that a freshly recreated `codex-pstack` sandbox opened normally without
`--no-daemon` or the `ps` error. The operator confirmed that the Codex skill
picker showed both `handoff` (common) and `poteto-help` (pstack). Subscription
inference and stop/resume in this WSL sandbox remain pending.

### Post-promotion launcher field test

On 2026-11-29, the operator confirmed that the [WSL launcher field test](TESTING.md#launcher-integration) passed, closing the pre-merge launcher check. The profile and individual command outputs were not reported for this run.
