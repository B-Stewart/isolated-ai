# Docker Sandboxes (SBX)

This opt-in backend composes v3 kits for Linux amd64 guests. Bare `isoai` uses
the existing Docker workflow.
For the host launcher and remembered workspaces, see
[using `isoai sbx`](../README.md#docker-sandboxes-sbx).

For a first run on WSL2, complete [host setup](#wsl2-host-setup) and follow the
[launcher instructions](../README.md#docker-sandboxes-sbx). To exercise SBX
directly without the launcher, use [local source testing](#local-source-testing-no-publishing).

## Pattern and ownership

```text
agent-neutral base image
  Linux essentials, Git/SSH, GitHub CLI, Bun, mise, default tooling Node, Chromium
  |
  +-- OpenCode workload: installs and launches OpenCode with Quota
        +-- Context7 MCP mixin
        +-- CodeGraph MCP mixin
        +-- selected skills mixin
        +-- agent-browser mixin
        +-- optional OMO-slim mixin
```

The shared image contains no coding agent. A workload supplies one agent and
its launch command. Mixins contribute optional files/tools/configuration; a
profile is an SBX environment file selecting that composition and its workspace.
Future agents should get thin workloads over the same base, not be added to the
shared image. A published kit set is optional, not required for this layout.

### Profile selection

| `isoai sbx --profile …` | Agent | [Skill packs](docs/skill-packs.md) |
| --- | --- | --- |
| `opencode` | OpenCode | common |
| `omo-pocock` | OpenCode + OMO | common, pocock |
| `opencode-pstack` | OpenCode | common, pstack |
| `opencode-superpowers` | OpenCode | common, Superpowers |
| `opencode-gstack` | OpenCode | common, native gstack |
| `codex` | Codex CLI | common |
| `codex-pstack` | Codex CLI | common, pstack |
| `codex-superpowers` | Codex CLI | common, Superpowers |
| `codex-gstack` | Codex CLI | common, native gstack |
| `claude` | Claude Code | common |

The two gstack profiles use [gstack's browser and host setup](docs/skill-packs.md#gstack).
All other profiles include the agent-browser CLI and its skill. All disable the host shared skills store.
Every profile includes the guest-local Context7 and CodeGraph MCP servers. Check
them with `codex mcp list`, `claude mcp list`, or `opencode mcp list` inside the
corresponding sandbox. Existing snapshots keep their original selection. On the WSL
host, bind the subscription for the selected agent before creating its sandbox:
`sbx secret set openai --oauth` for OpenCode or Codex, or `sbx secret set anthropic --oauth`
for Claude Code. Approve the binding during creation. Codex uses the ChatGPT endpoint;
Claude Code reads an SBX-rendered sentinel credential in its guest home. Keep normal
agent approval and workspace trust prompts. A new profile can share the same clone
after confirmation; use separate clones for independent edits.

All four Codex profiles default to `workspace-write` with network access enabled.
Tool commands can reach any destination permitted by the guest's SBX network
policy without a second Codex domain allowlist. Existing guests keep their
configuration: to adopt the default in place, merge `sandbox_mode = "workspace-write"`
at the top level and `network_access = true` under `[sandbox_workspace_write]`
in the guest's `~/.codex/config.toml`, then start a new Codex session.

Previously created `opencode-omo` snapshots still resume with bare `isoai sbx`.
The research behind the custom-base decision is in
[the image analysis](docs/opencode-image-analysis.md).

### Adding a profile or mixin

Start from the closest checked-in example under `sbx/`. Edit those sources;
`prepare-local.py` generates disposable snapshots from them.

- **Profile:** Copy a [profile for the same agent](profiles/). Keep the explicit
  `workspace` argument, select one workload followed by its mixins, and forward
  `base_image` to every kit. Keep `sandboxOptions.skills: "off"` so only the
  selected guest skill packs are available through SBX. Inherit tool majors
  from the kits. Register the profile name in `PROFILES` in the
  [launcher](../scripts/isoai-sbx.py) and update the [profile table](#profile-selection)
  and [launcher guide](../README.md#docker-sandboxes-sbx).
- **Renaming a profile:** The name is stored in existing sandbox records and
  identifies the YAML file in each snapshot. Keep the old name in `SAVED_PROFILES`
  for resume and stop, but reject it for new sandboxes. Follow the `opencode-omo`
  [launcher regression](../scripts/tests/test-isoai-sbx.py): an old record must
  still open its original snapshot without rebuilding or renaming it.
- **Mixin:** Follow [`mcp-context7`](mixins/mcp-context7/) for an MCP or
  [`skills-common`](mixins/skills-common/) for a skill pack. In `mixins/<name>/`,
  pair `<name>.yaml` (v3, `kind: mixin`, versioned `provides`) with
  `<name>.dockerfile`. Build against `BASE_IMAGE` and copy only the mixin's
  files into the final `FROM scratch` stage. If the agent needs configuration,
  contribute a uniquely named fragment for the workload to assemble. Select
  the mixin in the profiles that need it.
- **Runtime network access:** Declare feature-specific destinations in the kit
  that needs them. For example, [`mcp-context7.yaml`](mixins/mcp-context7/mcp-context7.yaml)
  contributes `context7.com:443` only when selected. A download needed only to
  build the kit does not itself justify a guest runtime allowlist entry.
- **Verify the composition:** Update the [configuration checks](../scripts/tests/test-sbx-configs.py)
  for the intended kit selection. Follow [Verification](#verification): build
  changed kits through their YAML descriptors and check the feature in a fresh
  sandbox. For an optional mixin, also check that it is absent when unselected.

### Installation policy

**Use a supported major as the default selector for each tool a kit installs.**
For example, use `package@4` rather than `package@latest` or `package@4.2.1`.
The installing kit owns that selector; `base/versions.env` is for base tools
only. External skill *content* stays pinned in its pack's `skills-lock.json`;
the major-version rule applies to the CLI that restores it.

| Tool | Where to change the selector |
| --- | --- |
| Bun, mise, Node, GitHub CLI | [Base selectors](base/versions.env) |
| OpenCode | [`opencode_major` workload argument](workloads/opencode/opencode.yaml) |
| OpenCode Quota | [OpenCode installer](workloads/opencode/install.sh) (`@slkiser/opencode-quota@6`) |
| Codex CLI and Claude Code | [Codex installer](workloads/codex/install.sh), [Claude installer](workloads/claude/install.sh) |
| Context7 and CodeGraph | [Context7 installer](mixins/mcp-context7/install.sh), [CodeGraph installer](mixins/mcp-codegraph/install.sh) |
| Browser CLI and OMO | [Browser installer](mixins/browser/install.sh), [OMO installer](mixins/omo/install.sh) |
| Skills CLI | The selected [skill pack](docs/skill-packs.md)'s Dockerfile |

All OpenCode profiles inherit the workload default. To try another
published major in one profile, set `opencode_major` (a quoted integer) under
`args` on that profile's `../workloads/opencode` kit entry, alongside `base_image`.
Prepare fresh kits and use a new sandbox; each sandbox installs one major.
Verify config parsing, OAuth import, and any selected plugins for that major.

On an uncached build, native installers select stable tags in the chosen major and verify
the archive's upstream SHA-256; mise selects Node within its major. `gh` comes
from the selected Debian release. Each npm CLI installs at `package@major`
into its kit-owned prefix, exposes a wrapper on PATH, and logs the resolved
version with `npm ls`. No project `package.json` or lockfile is needed for these
tools. Kit `provides` versions identify the kit interface, not the resolved npm patch.
Use `--no-cache` on the base and kit builds below for an intentional tool refresh;
a cache hit or sandbox restart does not update the installation. Verify both
profiles before promoting refreshed kits, especially OpenCode/OMO compatibility.
For `isoai sbx`, run `isoai sbx refresh` once for all future profile preparations;
see the [launcher refresh and removal workflow](../README.md#docker-sandboxes-sbx).

The base installs a pinned default Node through mise during the image build.
`tooling-node` and `tooling-npm` use a separate copy: switching or uninstalling
a mise-managed Node does not remove the agent runtime. Bun and mise are available independently.
Login, interactive, and non-interactive Bash shells load the same mise/shim
setup. On a fresh guest, invoking `opencode`, `claude`, or `codex` on PATH runs
the same configuration or skill setup as starting its workload entrypoint.
Mise data/config/state are writable by the guest user so project versions can
be installed later. Project configuration must be reviewed/trusted deliberately;
the scaffold does not globally trust every checkout or automatically run project
tasks. Additional runtime downloads require appropriate sandbox network access.

### Guest-local configuration

Each mixin owns uniquely named files under `/opt/isoai/`; selected OpenCode
fragments live in `/opt/isoai/opencode/fragments.d/`. Before OpenCode starts,
the workload launcher synchronously assembles those fragments with the base
configuration into `$HOME/.config/opencode/opencode.json`. This generated file
is scaffold-owned: change its source fragments, not the generated result.
The [assembler](workloads/opencode/files/assemble-opencode.mjs) reads fragments
in filename order. Use names like `20-context7.json`; the full filename must be
unique across kits. `plugins` and `skills` append distinct entries in that order,
and `mcp.servers` merges by server name. A later filename cannot override a
conflicting definition. To replace a setting, edit the fragment that owns it.
When selected, OMO's kit-owned sidecar settings are copied into the guest home
by the launcher, rather than overlaying root-owned files onto that home.

All OpenCode profiles load Quota from the workload's installed package directory.
OpenCode 2.7 resolves its server and TUI exports without a first-run npm download.
Use `/quota` in the guest. Existing snapshots need a new or recreated sandbox.

OMO's plugin path is `/opt/isoai/mixins/omo/oh-my-opencode-slim`. Its two tiny
entry files re-export the installed package's v2 server and TUI entries. Older
OpenCode v2.1.3 discovers local `server.js`/`tui.js` files rather than resolving
this package's export map. The earlier `file:/.../vendor/node_modules/...` entry
was treated as an npm target and failed while installing the root-owned package.
Keep the adapter path absolute; configuration parsing alone does not establish
plugin loading. Recheck this compatibility adapter when updating OpenCode/OMO.

In `omo-pocock`, Slim removes undeclared OpenCode `explore` and `general`
agents at runtime. Leave those IDs out of the workload so plain profiles retain
both. The OMO [fragment](mixins/omo/files/fragments/40-omo.json) denies edits
and delegation for `fast-generic`; Slim 3.0.11 rejects the former `permission`
field in its sidecar.

Explorer handles research (formerly `librarian`) in both OMO presets. It has
guest CodeGraph, Context7 and Slim's `gh_grep` for public GitHub examples.
Only the OMO mixin adds `mcp.grep.app:443` to the runtime allowlist. Queries go
to grep.app, so use public search terms and keep private code in local searches.

OpenCode launches local MCP commands inside the guest, using native v2
`mcp.servers` configuration. Skills are kit-owned guest files selected through
OpenCode configuration. Neither uses SBX's host-global MCP registration or
shared host skills installation. OpenCode's user-global configuration here is
global only within that guest. Project configuration can still override agent
behavior; review projects before sharing them.

The OpenCode workload owns its launcher, base configuration, and assembly helper.
Codex and Claude select their own agent executable and guest skill directory.
Browser provisioning and OMO
compatibility are separate checks, not properties guaranteed by a valid YAML file.
The [skill pack inventory](docs/skill-packs.md) describes the repo-owned starters,
external lockfiles, profile selection, and how to update one pack.
The shared base installs Debian Chromium with its runtime dependencies. The browser
kit adds `agent-browser`; see [browser checks](mixins/browser/README.md) for a
rendering smoke test and how to diagnose blocked local ports. Network rules are a starter allowlist;
project registries, websites under test, and system-package mirrors may require
additional explicitly approved destinations.

## Layout

- `base/`: agent-neutral Dockerfile and build-only installation script.
- `workloads/opencode/`: v3 descriptor, Dockerfile, agent installation, and synchronous configuration assembly.
- `mixins/`: independent v3 kits for MCPs, skills, browser tooling, and OMO.
- `profiles/`: the environment files listed under [profile selection](#profile-selection).
- `tools/`: host-side kit snapshot preparation.
- `docs/`: [acceptance checklist](docs/TESTING.md), [test results](docs/TESTING-LOG.md), and design notes.

Run commands from the repository root. Experiment image builds use dedicated
contexts rather than the root `.dockerignore`, which excludes Markdown skills.
Installers execute inside image builds, never as host bootstrap scripts.

## Build and distribution

### Local source testing (no publishing)

SBX exports locally built kits as OCI archives. The classic Docker `docker`
driver cannot do this; the earlier `--load` smoke builds do not test that export
path. `isoai sbx` sets up the dedicated builder automatically. If invoking `sbx`
directly, create the builder once on the host and reuse it on later runs:

```bash
docker buildx create --name sbx-local --driver docker-container
export BUILDX_BUILDER=sbx-local
docker buildx inspect --bootstrap
```

Expect `Driver: docker-container` and a running node. Keep `BUILDX_BUILDER` set in
the shell running SBX; set it again in new terminals. This selects the builder
for the shell without changing the globally selected builder. No image registry
publication is required. SBX v0.54.1 successfully used this selection to build all
five plain-profile kits in the WSL field test.

SBX can build kits from local directories, but its builder does not necessarily
see the host Docker image store. Prepare self-contained contexts that build the
shared base as a Dockerfile stage instead of resolving a custom base image:

```bash
# On the Ubuntu host, install the preparation script's dependency once:
sudo apt-get install -y python3-yaml

# From this repository's root:
local_kits="$(python3 sbx/tools/prepare-local.py)"
```

The command prints a new directory under `_ignore/sbx-local-*`. By default it prepares
all profiles; `isoai sbx` passes `--profile NAME` to prepare only the selected
profile and its kits before recording the sandbox. It copies the kit and `base/` sources into
self-contained contexts, and generates local profiles without `base_image`
arguments. It neither installs tooling on the host nor builds or pushes images.
The same major selectors and base Dockerfile build arguments are retained.
Keep this generated directory outside the project mount. Re-run preparation
after source changes and use a new sandbox name; generated files are snapshots,
not another place to maintain installers. Upstream package/image downloads are
still needed when SBX builds the kits.

Start with an empty disposable Git workspace and inspect the plain plan:

```bash
mkdir -p "$HOME/sbx-fieldtests"
workspace="$(mktemp -d "$HOME/sbx-fieldtests/plain.XXXXXX")"
git -C "$workspace" init
profile="$local_kits/profiles/opencode.yaml"
sandbox_name="sbx-plain-$(date +%s)"
env_options=(--env-arg "workspace=$workspace" --name "$sandbox_name" "$profile")
sbx env plan "${env_options[@]}"
```

Before creation, complete [host-managed OpenAI sign-in](#openai-subscription-sign-in)
with `sbx secret set openai --oauth`. Review the plan's required OpenAI credential
binding, then create the environment. This configuration-only check makes no
inference request:

```bash
sbx env create "${env_options[@]}" && \
sbx env exec "${env_options[@]}" -- /opt/isoai/runtime/launch-opencode debug config
```

Then check `auth list` as described in the sign-in section.
Keep flags before the profile path: the v0.54.1 field test reported `env exec`
interpreting a trailing `--env-arg` as a directory. Flags-first ordering passed
both guest identity and configuration checks. Do not run guest commands after a failed create.
Continue with [guest diagnostics](#guest-shell-and-diagnostics) and
[TESTING.md](docs/TESTING.md) before inference. `sbx env run "${env_options[@]}"`
attaches to the agent. Use the same saved `env_options` for lifecycle commands.
For OMO, use the generated `omo-pocock.yaml` and a separate workspace/name.
Record the generated directory and source commit instead of a published base
digest. CLI availability does not establish SBX composition compatibility; the
first real plan/create remains a field test.

### Separate image builds and optional publishing

To rebuild **all standalone images now**, run both Bash blocks below from the
repository root in the same shell. Set `build_flags=(--no-cache)` to rerun all
installers, or leave it empty for normal cached builds. These builds are
independent of the launcher's on-demand `isoai sbx refresh` workflow.

```bash
build_flags=(--no-cache)  # use build_flags=() for cached builds
docker build --builder default "${build_flags[@]}" --pull -f sbx/base/agentic-sbx-base.dockerfile \
  -t local/isoai-sbx-base:scaffold sbx
docker run --rm local/isoai-sbx-base:scaffold bash -c \
  'id; git --version; ssh -V; gh --version; bun --version; mise --version; node --version; tooling-node --version'
```

Exact native versions and checksum overrides are optional Dockerfile build arguments.
By default the digest is looked up for the resolved release asset. Do not run an x64 build on
another architecture without adding that platform's verified artifacts.

Build all v3 descriptors with their own kit directories as contexts. These
tags are also the inputs to the image smoke tests below:

```bash
(
  set -e
  for kit in sbx/workloads/* sbx/mixins/*; do
    name="${kit##*/}"
    docker buildx build --builder default "${build_flags[@]}" --load -t "local/isoai-sbx-$name:scaffold" \
      -f "$kit/$name.yaml" "$kit"
  done
)
python3 scripts/tests/test-sbx-images.py
```

**Docker's image store is not SBX's v3 kit store.** A successful `--load` is a
local build check, not an SBX deployment. `sbx template load` is not the v3 kit
distribution mechanism. When using the original, unbundled kit directories, publish
the shared base to a registry its builder can access and pass that reference as
the required profile argument `base_image`. Kit arguments forward it to the
Dockerfiles' `BASE_IMAGE` build argument. Alternatively, build
and publish the complete v3 kits, then select their registry references in the
profiles. No build in this scaffold automatically pushes images or credentials.

Keep the base reference consistent across the workload and feature build stages.
Local-only base visibility in an SBX builder is not assumed. Use the generated
contexts above for testing without publishing; the original profiles require a
base reference that SBX's builder can resolve.

Publish the shared base explicitly to your Docker Hub namespace:

```bash
base_repository='docker.io/YOUR_NAMESPACE/isoai-sbx-base'
base_tag="$base_repository:fieldtest-$(date +%Y%m%d)"
docker login
docker tag local/isoai-sbx-base:scaffold "$base_tag"
docker push "$base_tag"
docker buildx imagetools inspect "$base_tag"
```

Copy the top-level `Digest` from that inspection into the variable below. Use
the digest, not the mutable tag, for both profiles and keep it with your test
record:

```bash
base_image="$base_repository@sha256:REPLACE_WITH_PUSHED_DIGEST"
```

The SBX builder must be able to pull this reference. Sign into the same Docker
Hub account with `sbx login`; for other registries, configure SBX registry
credentials using Docker's [credential guide](https://docs.docker.com/ai/sandboxes/configuration/credentials/).
Host `docker login` alone is not proof that SBX can pull it.

## WSL2 host setup

Run SBX on the WSL host, not inside the `isoai` development container. The
Windows KVM fix has been reported installed on the test host; verify that
host's actual readiness rather than treating the patch as a passed runtime test.
The previous AMD/WSL blocker is tracked in
[WSL #41917](https://github.com/microsoft/WSL/issues/41917).

In PowerShell, record the Windows build and WSL versions:

```powershell
Get-ComputerInfo | Select-Object WindowsVersion, OsBuildNumber
wsl --version
wsl -l -v
```

In WSL Ubuntu 24.04 or later, check CPU architecture and KVM access:

```bash
uname -m
uname -r
sudo apt-get update
sudo apt-get install -y cpu-checker
sudo kvm-ok
ls -l /dev/kvm
test -r /dev/kvm && test -w /dev/kvm
```

This kit set requires `x86_64`. If `/dev/kvm` exists but your user lacks access,
add yourself to its `kvm` group and start a new login session before repeating
the checks:

```bash
sudo usermod -aG kvm "$USER"
```

Install Linux SBX separately from Docker Desktop. Docker's
[current Ubuntu installation guide](https://docs.docker.com/ai/sandboxes/install/)
provides this SBX-only route when Docker's apt repository is not configured:

```bash
curl -fsSL https://get.docker.com | sudo REPO_ONLY=1 sh
sudo apt-get update
sudo apt-get install -y docker-sbx
sbx version
sbx env --help
sbx login
sbx policy init balanced
```

Initialize SBX's global local-network policy before environment creation.
`balanced` permits common development services and blocks other destinations
unless allowed by applicable rules or approved. This is a host-global SBX
setting, not a profile-local setting. The workload/mixin destination rules still
apply. The v0.54.1 field test reached HTTP 412 after kit builds when this setup
was missing. If creation already failed that way, remove only the partial test
environment with `sbx env rm "${env_options[@]}"`, then retry creation after
initializing the policy. Review the matching destroy plan; guest-only state is
removed, while the directly mounted workspace remains on the host.

Record the installed version and confirm its help includes v3-kit environment
operations. SBX's environment interface is experimental; the commands below
follow Docker's documentation reviewed on 2026-11-14. Docker Desktop working
does not establish KVM readiness. Stop here if the KVM checks fail.

## Launch and lifecycle

Keep this trusted configuration checkout outside every writable project mount.
Run these Bash commands from the repository root after setting `base_image`
above and completing host OAuth below. Use a disposable clone on WSL's Linux filesystem for the plain profile:

```bash
mkdir -p "$HOME/sbx-fieldtests"
workspace="$HOME/sbx-fieldtests/project-plain"
git clone --no-hardlinks /absolute/path/to/source-project "$workspace"
profile="$PWD/sbx/profiles/opencode.yaml"
sandbox_name=project-plain
env_options=(--env-arg "workspace=$workspace" \
  --env-arg "base_image=$base_image" --name "$sandbox_name" "$profile")

sbx env plan "${env_options[@]}"
sbx env create "${env_options[@]}" && \
sbx env exec "${env_options[@]}" -- /opt/isoai/runtime/launch-opencode debug config
sbx env run "${env_options[@]}"
```

`create` provisions without attaching; the `debug config` invocation assembles and parses the guest config
without requesting inference. Check that CodeGraph's parsed `command` ends in
`"serve", "--mcp"` and the plain profile has no OMO plugin. `run` attaches to
OpenCode. Verify the imported subscription connection below and follow [TESTING.md](docs/TESTING.md)
before making a model request.

For OMO, repeat with a separate clone, `profiles/omo-pocock.yaml`, and
`sandbox_name=project-omo`; rebuild `env_options` with those values. These are
Linux-host paths; Windows-native SBX is a separate test environment and needs
Windows-visible paths.

The workload selects `openai/gpt-6.3-astra` in `workloads/opencode/files/fragments/10-opencode.json`.
OMO selects per-agent models from the active `oai-fast` preset in
`mixins/omo/files/oh-my-opencode-slim.json`. Confirm the models are offered by
the signed-in subscription before inference. Other providers also need matching
authentication/network setup. Verify the plugin's effective models and any project
overrides before delegation; requests consume the account's subscription allowance.

### OpenAI subscription sign-in

Authenticate with SBX **on the host**, before creating the environment:

```bash
sbx secret set openai --oauth
```

Complete the browser flow with the intended ChatGPT account. SBX stores the real
tokens on the host. The workload requires the `openai` runtime OAuth binding;
approve it in the environment plan. No API-key fallback is declared.

SBX renders placeholder tokens into
`~/.local/share/opencode/sbx-openai.json` inside the guest. The launcher imports
only those sentinels into OpenCode v2's credential database using the
`chatgpt-browser` method and stable `sbx-openai` ID. The importer gives these
placeholders a 2100-01-01 expiry because the rendered timestamp can stay stale
after host sign-in, causing OpenCode to attempt a refresh and fail with 401
before inference. This does not extend real token lifetimes. SBX handles the
real OAuth tokens and substitutes them on requests to `chatgpt.com`. The
rendered file is left intact. Repeat launches skip the existing credential.

Cancel any pending guest `auth login` with Ctrl+C. A guest browser login caused
an unreachable localhost callback in the first field test. Regenerate local
kits and use a new sandbox name when adopting this OAuth declaration; the old
bundle and sandbox lack it. No guest login or host OpenCode-state mount is needed.

After successful creation, check the imported connection without printing tokens:

```bash
sbx env exec "${env_options[@]}" -- /opt/isoai/runtime/launch-opencode auth list
sbx env run "${env_options[@]}"
```

Expect an OpenAI connection labeled `Sandbox OpenAI`. This confirms local import,
not successful authentication with the provider. Use `/models` in OpenCode to check
model availability, then a small request to establish subscription access. Successful
API-key catalog discovery alone does not establish subscription entitlement.
The plain-profile field test passed host sign-in, guest import, and a user-reported
minimal inference request. The exact selected model was not reported; token
refresh after expiry remains unverified.

API keys use separate API billing/credits rather than the ChatGPT/Codex allowance.
Eligible Pro/Business subscriptions may offer a separately claimed
[API-credit benefit](https://developers.openai.com/api/docs/guides/chatgpt-api-credits);
that benefit does not cover Codex usage through API keys.

#### Repair an existing OpenCode sandbox

New preparations use the updated importer automatically. In an older sandbox
with `Sandbox OpenAI` already stored, close OpenCode and run the following from
the **project directory on the host**. The registered trusted checkout must
contain the updated importer. Substitute the affected profile for `opencode`.

```bash
kit=$(cat "$HOME/.config/isoai/sbx-source")
isoai sbx --profile opencode stop
isoai sbx --profile opencode -- sh -s -- --repair < "$kit/sbx/workloads/opencode/files/import-sbx-oauth.sh"
isoai sbx --profile opencode -- opencode run --standalone 'Reply with OK'
isoai sbx --profile opencode stop
isoai sbx --profile opencode -- opencode run --standalone 'Reply with OK'
```

The one-time repair replaces and selects only the guest's `sbx-openai` account
using OpenCode's CLI. Sessions and other saved accounts remain in the database.
Both requests should get a model response (subscription usage applies).
`skipped 1 already present` on subsequent imports is expected. Check again
after the host access token expires to verify SBX renewal.

### Guest shell and diagnostics

In the same host Bash session, use the saved profile, arguments, and name:

```bash
sbx env exec -it "${env_options[@]}" -- bash -l
```

Inside the guest:

```bash
id
command -v opencode node tooling-node tooling-npm codegraph agent-browser
opencode --version
opencode debug config
opencode mcp list
```

Check MCP connections in the running agent too; a generated JSON file or a
version command alone does not establish a working connection. For browser
setup and a headless smoke test, follow the [browser note](mixins/browser/README.md).

### Stop, restart, and remove

For launcher-managed sandboxes, use `isoai sbx list` and, from the listed
workspace, `isoai sbx --profile NAME rm` so launcher state is cleaned up too.
Alternatively, `isoai sbx rm SANDBOX_NAME` works from any directory, even if
the original workspace is gone. Use the exact name from `isoai sbx list`.
The direct SBX commands below apply to manually created environments.

Exit the guest shell/agent first. From the host, stop by name and restart using
the same environment invocation:

```bash
sbx ls
sbx stop "$sandbox_name"
sbx env run "${env_options[@]}"
```

Keep the profile path, workspace, base digest, and name in your test record;
recreate `env_options` from those values if you open a new host terminal.

Source is mounted read-write. Agent state, installed project runtimes, and
private files persist with the sandbox, not after its removal. Different names
mounting the same project do not isolate concurrent edits; use separate clones
for independent work. There are no host HOME, agent-state, SSH-directory, or
Docker-socket mounts in these profiles, and no agent permission-bypass flags.

Changing kit selection requires a new or recreated sandbox, not merely
reattaching. Preserve private work before removal. Prefer a new name when testing
changed kits; do not use a global `sbx reset` as routine experiment cleanup.

After preserving desired guest-only state, remove this environment explicitly:

```bash
sbx env rm "${env_options[@]}"
```

Review its destroy plan. The direct-mounted disposable clone remains on the
host; this command removes the sandbox's guest-only state. Use a new sandbox
name for rebuilt kits, or deliberately remove and recreate the old environment.

## Verification

Quota and OMO check (2026-12-31): both changed kits built through the v3 YAML
frontend. Docker smoke tests with OpenCode 2.7.0, Quota 6.7.1 and Slim 3.0.11
passed for plugin registration, agent permissions, configuration and synthetic
OAuth import. In a separate networked Docker check, `gh_grep`, Context7 and
CodeGraph connected. The SBX CLI was unavailable; check `/quota` with host OAuth
and public search through SBX's network policy in a fresh guest.

Offline structure checks use the existing PyYAML dependency. In an isolated
temporary environment, for example:

```bash
uv run --no-project --with 'pyyaml>=6,<7' python scripts/tests/test-sbx-configs.py
node --test scripts/tests/assemble-opencode.test.mjs
```

These check composition and guest-local config assembly, not Docker's v3 schema
or runtime behavior. Also run the root README's offline verification checks.
The configuration suite also checks the generated local contexts. To validate
those through the YAML frontend and run image smoke tests without replacing the
original local image tags:

```bash
local_kits="$(python3 sbx/tools/prepare-local.py)"
(
  set -e
  for kit in "$local_kits"/workloads/* "$local_kits"/mixins/*; do
    name="${kit##*/}"
    docker buildx build --load -t "local/isoai-sbx-local-$name:scaffold" \
      -f "$kit/$name.yaml" "$kit"
  done
)
SBX_TEST_IMAGE_PREFIX=local/isoai-sbx-local- python3 scripts/tests/test-sbx-images.py
```

After building the base and all YAML kits as shown above, run:

```bash
python3 scripts/tests/test-sbx-images.py
```

This network-disabled test copies kit files into temporary Docker compositions,
then checks all four Bash modes, project/tooling Node separation, OpenCode's
actual parsing of MCP arguments, and OMO package/config presence versus absence.
It also checks sentinel OAuth import into an existing OpenCode database,
repeat-launch idempotence in both compositions, and rejection of unmanaged tokens.
Credential exports in these tests contain synthetic sentinels only.
The runtime-registration check starts a session with an intentionally unavailable
model and networking disabled. It requires failure at model selection rather
than missing-agent lookup, then verifies Quota in every OpenCode profile and
checks OMO registration, preset models and permissions in `omo-pocock`.
It does not test TUI rendering or actual delegation.
It removes its temporary images afterward. It requires Docker and the local
kit tags; it neither downloads missing images nor proves SBX composition,
network policy, MCP connectivity, or provider quota reporting.

Build the affected images/kits, then validate actual SBX plans and launches on a
supported host. Check tool versions, MCP connections, skill discovery, browser
launch, and OMO loading; confirm the plain profile has no OMO plugin loaded.
Inspect the generated config inside each guest. Do not infer compatibility from
package installation alone, or infer startup/RAM performance from image size.

Verification snapshot (2026-11-14): seven offline SBX checks, three Node
assembly tests, eight root image-installer checks, five SSH-helper checks, and
the launcher regression suite passed. The base image and all six workload/mixin
images rebuilt through their documented entrypoints, including the actual v3
YAML frontend. Builds used an isolated Docker client configuration because the
development container's mounted credential helper was unavailable.

All three image smoke tests passed: OpenCode v2.1.3 retains the complete MCP
commands when parsing the assembled config; plain and OMO compositions have the
expected package/sidecar/plugin differences; all four Bash modes discover the
tools; and a fake project-selected Node does not replace tooling Node/npm or
break the agent/tool wrappers. These were ordinary Docker containers, running
as UID 1000 with networking disabled. No images were pushed and no inference
requests were made.

Browser provisioning also passed twice as UID 1000 in a disposable Docker
container with network access. Each pass launched Chrome headlessly, checked
the inline page's title/heading, and produced a nonempty screenshot; the browser
reported `HeadlessChrome/157.0.0.0`. This validates the helper and Debian libraries,
not SBX's proxy or allowlist behavior.

Local source verification (2026-11-24): all six generated kits built through the
v3 YAML frontend, and all three image smoke tests passed against the
`local/isoai-sbx-local-*` tags. Eight offline SBX checks, three Node assembly
tests, and the root offline suites passed. Builds used an isolated Docker client
configuration to bypass the development container's unavailable credential
helper. Nothing was published. SBX v0.54.1 and KVM access are confirmed on the
WSL host. The OpenAI plain-profile plan and all five local kit builds passed
using the `docker-container` builder. After resolving the uninitialized global
network policy, SBX created the plain sandbox and assembled its five kits into
26 layers. Guest execution returned UID/GID 1000, and OpenCode parsed the intended
OpenAI model, complete MCP commands, kit-local skills, and empty plugin list.
The initial guest-local sign-in attempt failed at a localhost callback; the
host-managed OAuth follow-up below succeeded. See the
[testing log](docs/TESTING-LOG.md) for current progress.

Host-managed OAuth revision (2026-11-24): all six regenerated YAML kits built,
and all five network-disabled image tests passed, including v2 sentinel import,
repeat-launch idempotence in plain/OMO compositions, and unmanaged-token rejection.
Offline SBX, Node assembly, and root regression suites also passed. In a fresh
SBX sandbox, host OAuth storage and guest import passed, followed by a successful
user-reported minimal inference request. This is end-to-end evidence for the
configured OAuth path; exact model entitlement and refresh remain unverified.
A subsequent SBX stop/start preserved the connection, skipped the existing
credential on import, and supported another user-reported successful prompt.
Both guest MCPs connected and passed actual tool calls: Context7 resolved React
and retrieved documentation; CodeGraph indexed a small Python sample and returned
its source locations and call relationship. Both kit-local starter skills loaded
successfully through OpenCode's skill tool.
First-run browser provisioning and the inline-page headless smoke test also
passed in SBX: Chrome `158.0.8127.88`, CLI `0.39.2`, expected title/heading, and
successful screenshot creation. Repeat provisioning also passed with no package
changes and the existing Chrome installation reused. The second headless smoke
test passed too; real-page testing remains pending.
All four guest Bash modes passed tool discovery. A disposable project selected
Node `v22.23.5` while tooling Node stayed at `v24.22.1` and tooling npm at
`11.19.1`; OpenCode, CodeGraph, and agent-browser version commands also passed
in every mode, with no blocked runtime downloads reported.
The plain guest's mount inventory showed the intended workspace virtiofs mount
and runtime/system mounts, with no host-home, agent-state, SSH-directory, or
Docker-socket mount. Workspace writes passed through the code/runtime tests.

The separate OMO profile plan also passed with all six intended kits, its own
workspace, and shared SBX skills off.
The OMO guest subsequently started, imported its OAuth credential, and parsed
the intended plugin alongside both MCPs and the kit-local skills. Plugin
initialization failed in SBX: plugin listing was empty and only built-in agents
were registered. The explicit v2 entrypoint adapter fix is now applied. The OMO
kit rebuilt through its YAML descriptor, and all six image tests passed. The new
runtime regression failed before the fix and now confirms OMO's five enabled
agents and configured models, with no OMO agents in the plain profile. The fresh
SBX retest also passed: Orchestrator appears in the interface and `plugin list`
reports the local adapter's `server.js`. One bounded background Explorer task
also completed and returned its workspace listing to Orchestrator, whose model
label showed GPT-6 Astra Ultrafast. The user subsequently confirmed the same model
in Explorer's child session. The user also reported successful Orchestrator
availability and a minimal request after stopping/restarting the corrected OMO
sandbox. Both MCP servers subsequently reported connected in the corrected OMO
guest. Full TUI feature behavior remains unverified.
Explorer also completed a delegated Context7 lookup, and Orchestrator loaded
both kit-local starter skills. Explorer's default permissions deny the skill
tool; our model-only override retains that policy. Giving a child skill access
requires an explicit per-agent grant in the OMO sidecar.

Not yet verified: OAuth refresh,
browser real-page testing under SBX,
and actual MCP/kit-skill use in the corrected OMO guest. Docker build results do not establish SBX runtime
behavior. Follow the [field-test checklist](docs/TESTING.md) on the patched
WSL2 host; it separates host readiness, composition,
integration, optional inference, and lifecycle checks.

## References

- [V3 workloads and mixins](https://docs.docker.com/ai/sandboxes/customize/)
- [Build and distribute kits](https://docs.docker.com/ai/sandboxes/customize/author/distribute/)
- [Environment files](https://docs.docker.com/ai/sandboxes/configuration/environment-files/)
- [Host-managed credentials](https://docs.docker.com/ai/sandboxes/configuration/credentials/)
- [V3 OAuth credential capability](https://github.com/docker/sandbox-kit-spec/blob/main/docs/spec/capabilities/com.docker.sandbox/credential@1.md)
- [Upstream OpenCode v2 OAuth bridge](https://github.com/docker/sbx-kits-contrib/blob/main/opencode/spec.yaml)
- [OpenCode v2 configuration](https://opencode.ai/v2/docs/config)
- [OpenCode v2 MCP servers](https://opencode.ai/v2/docs/mcp-servers)
