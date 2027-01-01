# SBX field-test checklist

Status: **plain SBX creation, guest identity, parsed configuration, host-managed
OAuth import, initial inference, and OAuth restart persistence passed;
refresh and remaining gates pending**.
Local Docker builds and offline checks are recorded
in [README.md](../README.md#verification); they do not establish sandbox behavior.
The Windows KVM fix is reported installed on the affected AMD host. Native WSL2
field tests can proceed once the host-readiness checks below pass. The previous
blocker is tracked in [WSL #41917](https://github.com/microsoft/WSL/issues/41917).
Use the [WSL2 walkthrough](../README.md#wsl2-host-setup) for setup commands.

Track dated progress and observed results in [TESTING-LOG.md](TESTING-LOG.md).

Record the date, Windows build, WSL/kernel version, SBX version, image digests,
and result for each gate. Keep credentials, transcripts, and diagnostic logs
private. Leave unchecked items pending rather than treating builds as substitutes.

## 1. Host readiness

- [ ] After installing the Windows fix and rebooting, record `wsl --version`
  and `wsl -l -v` from PowerShell.
- [ ] In Ubuntu, `sudo kvm-ok` reports usable acceleration. `/dev/kvm` exists
  and is readable/writable by the account running SBX. On this AMD machine,
  confirm `grep -m1 -w svm /proc/cpuinfo` returns the virtualization flag.
- [ ] Install/check Linux `sbx` using Docker's current installation guide;
  record `sbx version`. Docker Desktop working is not a replacement for KVM.
- [ ] Initialize and record the host-global SBX network preset before creation
  (`sbx policy init balanced` for this walkthrough).
- [ ] Prepare [self-contained local kit contexts](../README.md#local-source-testing-no-publishing)
  and record their directory and source commit, or publish the shared base to a
  registry reachable by the SBX builder and record its immutable digest. Local
  Docker tags and `sbx template load` are not the v3 kit distribution path.
- [ ] For local source builds, select an OCI-capable Buildx builder (the documented
  `docker-container` driver) in the shell running SBX. A successful `--load`
  build with the classic `docker` driver does not satisfy this requirement.

Stop here if KVM is still unavailable. A Windows-native SBX test would be a
separate environment result.

## 2. Plans, creation, and isolation

Use disposable project clones outside this trusted configuration checkout.
Follow the [local source commands](../README.md#local-source-testing-no-publishing),
supplying `workspace`, or the [registry-backed launch commands](../README.md#launch-and-lifecycle),
supplying both `workspace` and the registry-accessible `base_image`. Use different sandbox names
and separate clones for the plain and OMO profiles.

- [ ] `sbx env plan` accepts each profile and resolves the intended workload,
  mixins, base image, workspace, and resource limits. Review the plan before
  approving creation.
- [ ] Create both sandboxes. Confirm the guest user is UID 1000 and the selected
  project is writable. No unrelated host directories or Docker socket are mounted.
- [ ] Confirm SBX's shared skills store is disabled, no host-global MCP
  registrations were added, and no host OpenCode configuration/state was imported.
- [ ] In the plain guest, inspect the generated OpenCode config: Context7 and
  CodeGraph are present under `mcp.servers`, skills point to kit-owned guest
  paths, and there is no OMO plugin or OMO sidecar configuration.
- [ ] Run `/opt/isoai/runtime/launch-opencode debug config` and confirm the
  parsed CodeGraph `command` includes `serve` and `--mcp`. Inspecting only the
  generated JSON would miss fields silently dropped by OpenCode.
- [ ] In the OMO guest, confirm those same integrations remain present and only
  this composition includes OMO's plugin, package, and sidecar configuration.
- [ ] In both guests, confirm `opencode plugin list` includes `@slkiser/opencode-quota`
  after initialization. Open `/quota` and check provider reporting with SBX OAuth.
- [ ] Plain OpenCode retains `explore` and `general`. OMO replaces them with its
  specialists. Check `fast-generic` denies `edit` and `subagent`. Confirm `gh_grep`
  connects in OMO and Explorer can search for a public example.
- [ ] Inspect the launcher's `plugin list` and `debug agents` after runtime
  initialization. OMO must register orchestrator, oracle, explorer, designer,
  and fixer with the intended models; a parsed plugin path alone is insufficient.
  Confirm the TUI opens with the OMO integration and no plugin-load errors.
- [ ] Re-launching the agent produces the same generated configuration without
  permission errors. Changing compositions uses a new/recreated sandbox, not a
  claim that reattaching hot-swaps installed kits.

## 3. Tools, project runtimes, and integrations

- [ ] Verify `opencode`, `bun`, `mise`, `gh`, `tooling-node`, and `tooling-npm`
  versions in the guest. Verify `agent-browser` and `codegraph` are on PATH.
  Check `bash -c`, `bash -lc`, `bash -ic`, and `bash -lic`; interactive login
  shells must retain the tooling paths too.
- [ ] In a disposable project, declare and deliberately trust/install a different
  supported Node version through mise. Project commands resolve that version in
  interactive and non-interactive shells; tooling wrappers retain the image's
  pinned Node/npm. Record any missing download destinations and allow only those
  required for the test.
- [ ] OpenCode reports Context7 connected; make one known library-documentation
  query. Confirm the local stdio server can reach its API without registering it
  through SBX's host MCP gateway.
- [ ] Initialize/index the disposable project with CodeGraph, then connect its
  MCP server and perform one code exploration query. A started process alone is
  not a successful tool-call test.
- [ ] Each selected pack is discovered: load `handoff` from common; in `omo-pocock`, also load `verification`. Replace/extend the
  starter collection deliberately; none of the host's skills should appear merely
  because they exist on the host.
- [ ] If GitHub integration is wanted, authenticate inside the guest through an
  approved mechanism and perform a read-only `gh` query. No host credentials are
  assumed to have been copied.
- [ ] On a fresh browser-mixin guest, follow the [browser checks](../mixins/browser/README.md)
  without provisioning. Open a known page headlessly, inspect its rendered content
  and save a screenshot. Check a loopback project URL from the agent tool shell
  too; if it fails, compare with the guest-shell probe. Record the browser version.

## 4. Subscription sign-in and optional agent tests

- [ ] Complete [host-managed OpenAI OAuth](../README.md#openai-subscription-sign-in)
  with `sbx secret set openai --oauth` before creation. Confirm the intended
  ChatGPT account and approve the required runtime credential binding.
- [ ] Use a regenerated bundle and new sandbox name for the OAuth workload.
  The launcher's `auth list` shows `Sandbox OpenAI`; a repeated launch does not
  duplicate the connection. Keep tokens and login codes out of test logs.
  Do not run guest `auth login` or export real credentials for diagnostics.
- [ ] **Only after opting into subscription usage**, perform one small plain-agent
  request and confirm ordinary approval behavior is retained. Verify the request
  uses the subscription connection; stored credentials alone do not prove routing.
- [ ] Verify continued inference after token expiry/refresh through SBX's proxy;
  do not equate successful initial authentication with working refresh.
- [ ] Check OMO's compatibility with the pinned OpenCode version and inspect its
  effective models. The kit explicitly selects `openai/gpt-6-astra-ultrafast`
  for built-in agents; verify that it loaded and project overrides have not
  changed the provider/model. Model selection alone does not prove compatibility.
- [ ] **Only after opting into additional subscription usage**, perform one bounded OMO
  delegation and verify the intended specialist, provider/model, MCPs, and skills.

## 5. Persistence and removal

- [ ] Stop and restart each sandbox. Installed project runtimes, guest config,
  and intended agent state persist; MCPs/skills still work after reconnecting.
  Use the [lifecycle commands](../README.md#stop-restart-and-remove).
- [ ] Preserve any desired private files before removing the test environments
  with the matching profile, arguments, and names. Direct-mounted project files
  remain intact; guest-only state is removed. Do not use global `sbx reset` for
  this test.

Acceptance requires the applicable gates above plus a recorded explanation for
any deliberate skips. Browser and agent-inference gates can remain explicitly pending
if those features are not yet being adopted.

## Launcher integration

**Passed on WSL (operator-reported).** See the [field-test record](TESTING-LOG.md#post-promotion-launcher-field-test).

To repeat the test, install the updated launcher with
`./scripts/install-isoai` from the trusted checkout on WSL, then run the steps
below in a fresh disposable clone. A pre-existing sandbox uses its saved kits
and cannot validate the new source path, tool selectors, or skill locks. Record
the resolved tool versions; check the selected packs in OpenCode and load one
skill from each. Use `omo-pocock` to cover the Pocock pack and check
Orchestrator is available.

On the SBX host, follow the [launcher setup](../../README.md#docker-sandboxes-sbx).
Use a new disposable clone of a representative project, outside the trusted kit
checkout. Run each launcher command from that same clone root:

1. Run `isoai sbx --profile opencode` (or `omo-pocock`). Review the workspace
   and kits in the plan, then confirm OpenCode opens. Record the sandbox name.
2. Make a small tracked-source edit in the guest. Run the project's documented
   build and tests there, recording commands/results and any missing destinations.
3. Compare `isoai sbx -- git diff` with host `git diff`; expect the same edit.
4. Run `isoai sbx stop`, then `isoai sbx`. Confirm the same sandbox resumes,
   the edit remains, and the launcher does not prepare new kits or create again.

This test does not establish OAuth refresh after expiry or workspace survival
after removal. Keep the existing field-test sandboxes intact.

## New agent/profile gates (pending on WSL)

Use a separate disposable clone for each profile. Check the workload, pack list,
workspace and credential binding at plan/create; never paste tokens into a log.
For `codex` and `claude`, launch the TUI and find `handoff` in the agent’s skills.
For both `*-pstack` profiles also find `poteto-help` and check that the Pocock pack
is absent. For `omo-pocock`, check Orchestrator and the two selected packs. After
opting into subscription usage, send one minimal request for each new agent,
then stop and resume from the same workspace. Record the outcome separately
from Docker builds and offline tests.

## Run record

Copy this table into your private test notes for each profile. Record failures
and deliberate skips as well as passes; keep the committed checklist unchecked
until an actual SBX run establishes the result.

| Item | Recorded value/result |
| --- | --- |
| Date and repository commit | |
| Windows build; WSL/kernel; SBX version | |
| Profile, sandbox name, disposable workspace | |
| Local bundle directory and source commit, or shared base digest and kit source commit | |
| KVM and workspace access | |
| Plan, creation, and isolation | |
| Shell modes and project/tooling Node | |
| Context7 query; CodeGraph exploration; skills | |
| Browser version, rendering, loopback access, screenshot | |
| Effective models; plain/OMO inference or skip reason | |
| Stop/restart persistence; removal | |
