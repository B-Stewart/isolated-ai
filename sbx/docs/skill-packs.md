# Skill packs

| Mixin | Skills | Profiles |
| --- | --- | --- |
| `skills` | Repo-owned `runtime-selection` and `verification` | Both |
| [`skills-engineering`](../mixins/skills-engineering/skills-lock.json) | Code review, codebase design, diagnosis, domain modeling, handoff, implementation, architecture improvement, prototyping, research, resolving merge conflicts, TDD, thermo-nuclear code quality review, wayfinding, writing for agents | Both |
| [`skills-browser`](../mixins/skills-browser/skills-lock.json) | `agent-browser`, alongside the separate browser CLI kit | Both |
| [`skills-planning`](../mixins/skills-planning/skills-lock.json) | `ask-matt`, `grill-me`, `grill-with-docs`, `grilling`, setup, teaching, questionnaires, specs, tickets, triage, `wait-what`, `wizard` | OMO |

The initial external locks were generated with the skills CLI against GitHub
revisions whose skill directories matched the active development environment.
Only installed directories were counted; the global lock also has stale entries.
Built-in and plugin-provided skills remain with their owner. Separately installed
`context7-mcp`, `clonedeps`, `codemap`, `loop-engineering`, `reflect`, `simplify`,
and `playwright-cli` are outside these external locks. Some assume a host path,
plugin callback, specialist, or CLI absent from these profiles. Review their
source and runtime requirements before including them.

Each pack restores its own `skills-lock.json` during the image build with the
major-selected skills CLI and `--frozen-lockfile`. Its output is copied to a
distinct `/opt/isoai/mixins/skills-*` directory. The kit's OpenCode fragment
registers that directory; the existing assembler merges the selected paths.
Local snapshot preparation rejects duplicate skill names in the same profile.
Installing skills does not grant a child agent permission to use them.

## Update a pack

Use an empty temporary directory, copy in **one pack's** lockfile, and use the
`skills@…` selector from that pack's Dockerfile. For example:

```bash
# Start at the repository root. Edit the pack/source/skill choices as needed.
pack="$PWD/sbx/mixins/skills-engineering"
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
