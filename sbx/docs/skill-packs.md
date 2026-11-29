# Skill packs

| Mixin | Contents | Profiles |
| --- | --- | --- |
| [`skills-common`](../mixins/skills-common/skills-lock.json) | `wait-what`, `handoff`, `diagnosing-bugs`, `thermo-nuclear-code-quality-review` | All |
| [`browser`](../mixins/browser/skills-lock.json) | `agent-browser`, paired with its CLI | All except gstack |
| [`skills-pocock`](../mixins/skills-pocock/skills-lock.json) | Remaining 22 external skills, plus the two repository starters `runtime-selection` and `verification` | `omo-pocock` |
| [`skills-pstack`](../mixins/skills-pstack/skills-lock.json) | Standalone skills from [backnotprop/pstack](https://github.com/backnotprop/pstack), including `poteto-help`, `setup-pstack`, and `poteto-mode` | `codex-pstack`, `opencode-pstack` |
| [`skills-superpowers`](../mixins/skills-superpowers/skills-lock.json) | All 15 standalone workflow skills from [Superpowers v7.0.2](https://github.com/obra/superpowers/tree/v7.0.2/skills), including `using-superpowers`, `brainstorming`, and `writing-plans` | `codex-superpowers`, `opencode-superpowers` |
| [`gstack`](../mixins/gstack/skills-lock.json) | Native host integration, including generated skills and the `browse` runtime | `codex-gstack`, `opencode-gstack` |

To start a Superpowers session, ask the agent to load `using-superpowers`. These profiles use native skill discovery, without the upstream plugin's automatic session hook.

The pstack lock was created with `npx skills@1 add backnotprop/pstack --skill '*' --agent opencode -y` in an empty staging directory. The mixin ships the frozen skill directories, including Codex-specific `agents/openai.yaml` files. It does not install a Cursor or Claude plugin, plugin-only agents, or automations. Try `poteto-help` first. Pocock and pstack both define `tdd` and `teach`, so profiles choose one or the other.

The common and Pocock external locks were generated with the skills CLI against GitHub
revisions whose skill directories matched the active development environment.
Only installed directories were counted; the global lock also has stale entries.
Built-in and plugin-provided skills remain with their owner. Separately installed
`context7-mcp`, `clonedeps`, `codemap`, `loop-engineering`, `reflect`, `simplify`,
and `playwright-cli` are outside these external locks. Some assume a host path,
plugin callback, specialist, or CLI absent from these profiles. Review their
source and runtime requirements before including them.

Each standalone skill pack restores its own `skills-lock.json` during the image build with the
major-selected skills CLI and `--frozen-lockfile`. Its output is copied to a
distinct `/opt/isoai/mixins/skills-*` directory. The kit's OpenCode fragment
registers that directory for OpenCode. Codex and Claude Code launchers link the selected skills into the guest user’s `~/.agents/skills/` or `~/.claude/skills/`, respectively.
Local snapshot preparation rejects duplicate skill names in the same profile.
Installing skills does not grant a child agent permission to use them.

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
