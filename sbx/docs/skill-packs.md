# Skill packs

| Mixin | Contents | Profiles |
| --- | --- | --- |
| [`skills-common`](../mixins/skills-common/skills-lock.json) | `wait-what`, `handoff`, `diagnosing-bugs`, `thermo-nuclear-code-quality-review` | All |
| [`browser`](../mixins/browser/skills-lock.json) | `agent-browser`, paired with its CLI | All except gstack |
| [`skills-pocock`](../mixins/skills-pocock/skills-lock.json) | 28 selected Pocock skills, including the three shared with common and one retired upstream, plus the repository starters `runtime-selection` and `verification` | `omo-pocock` |
| [`skills-pstack`](../mixins/skills-pstack/skills-lock.json) | Standalone skills from [backnotprop/pstack](https://github.com/backnotprop/pstack), including `poteto-help`, `setup-pstack`, and `poteto-mode` | `codex-pstack`, `opencode-pstack` |
| [`skills-superpowers`](../mixins/skills-superpowers/skills-lock.json) | All 15 standalone workflow skills from [Superpowers v7.1.0](https://github.com/obra/superpowers/tree/v7.1.0/skills), including `using-superpowers`, `brainstorming`, and `writing-plans` | `codex-superpowers`, `opencode-superpowers` |
| [`gstack`](../mixins/gstack/skills-lock.json) | [gstack v1.116.2.0](https://github.com/garrytan/gstack/releases/tag/v1.116.2.0) native host integration, including generated skills and the `browse` runtime | `codex-gstack`, `opencode-gstack` |

To start a Superpowers session, ask the agent to load `using-superpowers`. These profiles use native skill discovery, without the upstream plugin's automatic session hook.

The pstack lock was created with `npx skills@1 add backnotprop/pstack --skill '*' --agent opencode -y` in an empty staging directory. The mixin ships the frozen skill directories, including Codex-specific `agents/openai.yaml` files. It does not install a Cursor or Claude plugin, plugin-only agents, or automations. Try `poteto-help` first. Pocock and pstack both define `tdd` and `teach`, so profiles choose one or the other.

Built-in and plugin-provided skills remain with their owner. Separately installed
`context7-mcp`, `clonedeps`, `codemap`, `loop-engineering`, `reflect`, `simplify`,
and `playwright-cli` are outside these external locks. Some assume a host path,
plugin callback, specialist, or CLI absent from these profiles. Review their
source and runtime requirements before including them.

Each standalone skill pack restores its own `skills-lock.json` during the image build with the
major-selected skills CLI and `--frozen-lockfile`. Its output is copied to a
distinct `/opt/isoai/mixins/skills-*` directory. The kit's OpenCode fragment
registers that directory for OpenCode. Codex and Claude Code launchers link the selected skills into the guest user’s `~/.agents/skills/` or `~/.claude/skills/`, respectively.
OpenCode profiles may select two packs with the same skill if their lock entries are identical. Snapshot preparation rejects other duplicate names, including all duplicates for Codex and Claude, whose launchers need one symlink target per skill.
Installing skills does not grant a child agent permission to use them.

## Pocock skills: adoption review

At [upstream `255351f` (2026-11-29)](https://github.com/mattpocock/skills/tree/255351f0a1d3a3a1b6fcf87200c1110f5e8c5777/skills), `skills-pocock` covers all 27 engineering and productivity skills. Update `diagnosing-bugs`, `handoff`, and `wait-what` in both locks so their pins stay identical. The Pocock pack also keeps `resolving-merge-conflicts` at `84fdeffd`: upstream [retired it without a replacement](https://github.com/mattpocock/skills/commit/daa01d8aa68ad5c61b68970ec2018d0ce9567be6).

`pr`, `retro`, and `implement-spec` are Pocock-only. Matt's `pr` prescribes a PR-body template; both [pstack's worker](https://github.com/backnotprop/pstack/blob/942df8d2113ac7fb8197b0a648956b9e4165943a/skills/poteto-mode/worker.md) and [gstack's ship](https://github.com/garrytan/gstack/blob/0b7af8acfd2756e4ad99b6080c93844f88943c8f/ship/sections/pr-body.md) prescribe their own. [gstack's `retro`](https://github.com/garrytan/gstack/blob/0b7af8acfd2756e4ad99b6080c93844f88943c8f/retro/SKILL.md) is a weekly engineering retrospective; Matt's reviews a single coding session. `implement-spec` uses Pocock's `tdd` and `code-review` to implement tickets on one integration branch.

**Four miscellaneous skills** are narrower choices: `git-guardrails-claude-code` installs Claude-specific Git hooks; `setup-pre-commit` configures Husky and lint-staged; `migrate-to-shoehorn` replaces TypeScript test assertions with partial fixtures; `scaffold-exercises` creates course exercise layouts.

**Eight upstream betas** are outside the plugin and may change or disappear:

| Use case | Candidates |
| --- | --- |
| Multi-session coordination | `chief-of-staff` (delegation and a dated wiki), `claude-handoff` (requires `claude --bg`; the common `handoff` already writes a portable summary) |
| Workflow design | `loop-me` (interview toward workflow specs), `software-factory` (shared vocabulary for automation tasks and services) |
| TypeScript architecture | `setup-ts-deep-modules` (enforce module boundaries with dependency-cruiser) |
| Article writing | `writing-fragments` (collect material), `writing-beats` (sequence ideas), `writing-shape` (draft paragraph by paragraph) |

Refresh verification: both locks restored with `--frozen-lockfile`; the 24 refreshed and three newly packaged skill directories matched upstream byte-for-byte. Both mixins built through their v3 YAML descriptors. A fresh SBX guest was not tested (SBX CLI unavailable).

## gstack

The gstack kit builds the [pinned upstream checkout](../mixins/gstack/skills-lock.json),
including its native `browse` binary and locked Bun dependencies. On first agent launch,
upstream `setup` registers only that host in the guest home. Codex receives its generated
skills and supported hooks (review hook trust in Codex); OpenCode receives its skills
and `/gstack-*` commands. Try `office-hours` in Codex or `/gstack-office-hours` in OpenCode.
Workflows that consult a second agent still require that CLI and its authentication.

Before the first browser task, provision Chromium and its Linux libraries as the guest
user. From the project directory on the host (use `opencode-gstack` instead for OpenCode):

```bash
isoai sbx --profile codex-gstack -- /opt/isoai/mixins/gstack/bin/gstack-browser-ensure --with-deps
isoai sbx --profile codex-gstack -- /opt/isoai/mixins/gstack/bin/gstack-browser-ensure --check
```

`BROWSER_OK` means gstack launched Chromium and rendered its test page. Provisioning
persists in that sandbox. To update the integration, change the commit in the gstack lock,
rebuild the kit, and create a fresh sandbox; the standalone skills CLI isn't used for gstack.

Verification: the changed v3 kits built through the YAML frontend. Disposable Docker
guests passed host registration and repeat launch for both agents. OpenCode exposed
`gstack-office-hours` in its skill API, and the gstack browser helper rendered its
inline test page with Chromium 158.0.8127.18. Launch and browser provisioning under
SBX's network policy still need a field test; the SBX CLI was unavailable here.

## Update a pack

Use an empty temporary directory, copy in **one pack's** lockfile, and use the
`skills@…` selector from that pack's Dockerfile. For example:

```bash
# Start at the repository root. Edit the pack/source/skill choices as needed.
pack="$PWD/sbx/mixins/skills-common"
cli=skills@1  # Match --package in the selected pack's Dockerfile.
work=$(mktemp -d)
cp "$pack/skills-lock.json" "$work/"
cd "$work"
npx --yes "$cli" install --agent opencode --frozen-lockfile
# Add or replace a skill at a deliberately selected upstream commit:
# npx --yes "$cli" add https://github.com/OWNER/REPO/tree/COMMIT -a opencode -s NAME -y
diff -u "$pack/skills-lock.json" skills-lock.json
```

Review the changed skill files and Git commits before copying back **only the
lockfile**. Rebuild the affected kit and run the profile and image tests. To
change which sandbox gets a pack, edit `profiles/*.yaml`; existing sandboxes
retain their installed skills.
