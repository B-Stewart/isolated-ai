#!/usr/bin/env python3
"""Network-disabled image smoke tests; build the YAML kits before running.

Copies their files into disposable Docker images to exercise guest behavior.
This does not validate SBX's composition engine, mounts, or network policy.
"""

import json
import os
import shlex
from pathlib import Path
import subprocess
import unittest
import uuid

import yaml


IMAGE_PREFIX = os.environ.get("SBX_TEST_IMAGE_PREFIX", "local/isoai-sbx-")
PROFILES = Path(__file__).resolve().parents[2] / "sbx/profiles"


def docker(*args, **kwargs):
    result = subprocess.run(["docker", *args], text=True, capture_output=True,
                            timeout=120, **kwargs)
    if result.returncode:
        raise RuntimeError(f"docker {args[0]} failed ({result.returncode}):\n{result.stdout}{result.stderr}")
    return result.stdout


class SandboxImageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        suffix = uuid.uuid4().hex[:12]
        cls.images = {name: f"local/isoai-sbx-smoke:{suffix}-{name}" for name in (p.stem for p in PROFILES.glob("*.yaml"))}
        cls.addClassCleanup(cls.remove_images)
        for variant in cls.images:
            profile = variant + ".yaml"
            kits = yaml.safe_load((PROFILES / profile).read_text())["kits"]
            sources = [Path(kit["source"]) for kit in kits]
            if sources[0].parent.name != "workloads" or any(s.parent.name != "mixins" for s in sources[1:]):
                raise ValueError(f"{profile}: expected one workload followed by mixins")
            workload, *mixins = [f"{IMAGE_PREFIX}{s.name}:scaffold" for s in sources]
            for image in (workload, *mixins):
                docker("image", "inspect", image)
            recipe = f"FROM {workload}\n" + "".join(f"COPY --from={image} / /\n" for image in mixins)
            docker("build", "--network", "none", "-t", cls.images[variant], "-", input=recipe)

    @classmethod
    def remove_images(cls):
        for image in cls.images.values():
            subprocess.run(["docker", "image", "rm", image], capture_output=True, timeout=30)

    def guest(self, image, script):
        return docker("run", "--rm", "--network", "none", "--entrypoint", "/bin/sh",
                      image, "-ec", script)

    def opencode_images(self):
        return [(name, self.images[name]) for name in ("opencode", "omo-pocock", "opencode-pstack")]

    def test_codex_managed_daemon_starts(self):
        self.guest(self.images['codex-pstack'], '''
            codex app-server daemon start
            # A separate client must see the servers without launcher CLI overrides.
            /opt/isoai/codex/bin/codex mcp get context7 >/dev/null
            /opt/isoai/codex/bin/codex mcp get codegraph >/dev/null
            codex app-server daemon stop
        ''')

    def test_browser_renders_loopback_page_without_provisioning(self):
        self.guest(self.images['codex-pstack'], '''
            test "$(id -u)" = 1000
            tooling-node --input-type=module <<'JS'
import { createServer } from 'node:http';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import assert from 'node:assert/strict';
const run = promisify(execFile);
const server = createServer((req, res) => {
    res.setHeader('Content-Type', 'text/html');
    res.end('<script>document.title = "Rendered in Chromium"</script>');
});
try {
    await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
    await run('agent-browser', ['open', `http://127.0.0.1:${server.address().port}`]);
    const { stdout } = await run('agent-browser', ['get', 'title']);
    assert.equal(stdout.trim(), 'Rendered in Chromium');
    await run('agent-browser', ['close']);
} finally {
    server.close();
    server.closeAllConnections();
}
JS
        ''')

    def test_native_agent_entrypoints_and_skill_discovery_roots(self):
        common = {"agent-browser", "handoff", "diagnosing-bugs", "wait-what", "thermo-nuclear-code-quality-review"}
        for profile in ("codex", "codex-pstack", "codex-superpowers", "codex-gstack", "claude"):
            with self.subTest(profile=profile):
                agent = "claude" if profile == "claude" else "codex"
                root = ".claude" if agent == "claude" else ".agents"
                entrypoint = json.loads(docker('image', 'inspect', '--format', '{{json .Config.Entrypoint}}', self.images[profile]))
                script = f"""
                    test "$(id -u)" = 1000
                    test ! -e /opt/isoai/runtime/assemble-opencode.mjs
                    test ! -e /opt/isoai/opencode/base.json
                    {agent} --version >&2
                    test -s "$HOME/{root}/skills/handoff/SKILL.md"
                    {shlex.join(entrypoint)} --version >&2
                    cd "$HOME/{root}/skills"
                    for d in *; do test -s "$d/SKILL.md" && echo "$d"; done
                """
                found = set(self.guest(self.images[profile], script).splitlines())
                expected = common.copy()
                if profile == "codex-gstack":
                    expected.remove("agent-browser")
                elif profile.startswith("codex-"):
                    pack = profile.removeprefix("codex-")
                    expected.update(json.loads((PROFILES.parent / f"mixins/skills-{pack}/skills-lock.json").read_text())["skills"])
                self.assertEqual(found, expected)

    def test_tools_in_all_bash_modes(self):
        for variant, image in self.opencode_images():
            for mode in ("-c", "-lc", "-ic", "-lic"):
                with self.subTest(profile=variant, mode=mode):
                    self.guest(image, f"""
                        test "$(id -u)" = 1000
                        bash {mode} 'set -eu
                            for tool in opencode node tooling-node tooling-npm codegraph agent-browser; do
                                command -v "$tool"
                            done
                            opencode --version
                        '
                    """)

    def test_opencode_consumes_the_generated_configuration(self):
        for variant, image in self.images.items():
            if not (variant.startswith('opencode') or variant == 'omo-pocock'):
                continue
            with self.subTest(profile=variant):
                result = json.loads(self.guest(image, """
                    opencode debug config > /tmp/parsed.json
                    tooling-node -e '
                        const fs = require("node:fs");
                        const read = p => JSON.parse(fs.readFileSync(p, "utf8"));
                        console.log(JSON.stringify({
                            sources: read("/tmp/parsed.json"),
                            generated: read(process.env.HOME + "/.config/opencode/opencode.json"),
                            sidecar: fs.existsSync(process.env.HOME + "/.config/opencode/oh-my-opencode-slim.json"),
                            package: fs.existsSync("/opt/isoai/mixins/omo/vendor/node_modules/oh-my-opencode-slim")
                        }));
                    '
                """))
                document = next(source["info"] for source in result["sources"]
                                if source.get("path", "").endswith("/opencode.json"))
                servers = document["mcp"]["servers"]
                self.assertEqual(set(servers), {"context7", "codegraph"})
                self.assertEqual(servers["codegraph"]["command"], [
                    "/opt/isoai/mixins/codegraph/codegraph", "serve", "--mcp",
                ])
                self.assertEqual(servers, result["generated"]["mcp"]["servers"])
                packs = ["skills-common"] if variant == "opencode-gstack" else ["skills-browser", "skills-common"]
                if variant not in ("opencode", "opencode-gstack"):
                    packs.append("skills-" + variant.split("-")[1])
                self.assertEqual(document["skills"], [f"/opt/isoai/mixins/{pack}" for pack in packs])
                self.assertEqual(document["plugins"], result["generated"]["plugins"])
                self.assertEqual(result["sidecar"], variant == "omo-pocock")
                self.assertEqual(result["package"], variant == "omo-pocock")

    def test_gstack_registers_the_selected_host_and_owns_browsing(self):
        for agent, root in [('codex', '.codex'), ('opencode', '.config/opencode')]:
            with self.subTest(agent=agent):
                self.guest(self.images[f'{agent}-gstack'], f'''
                    {agent} --version
                    {agent} --version
                    test -s "$HOME/{root}/skills/gstack-office-hours/SKILL.md"
                    test -s "$HOME/{root}/skills/gstack-browse/SKILL.md"
                    test -x "$HOME/{root}/skills/gstack/browse/dist/browse"
                    test -x "$HOME/{root}/skills/gstack/bin/gstack-browser-ensure"
                    if [ {agent} = opencode ]; then
                        grep -F 'Load the `gstack-office-hours` skill' "$HOME/{root}/commands/gstack-office-hours.md"
                    fi
                    test ! -e /opt/isoai/mixins/skills-browser
                    test ! -e /opt/isoai/mixins/browser
                    ! command -v agent-browser
                ''')

    def test_opencode_runtime_plugins_and_agents(self):
        omo = json.loads((PROFILES.parent / "mixins/omo/files/oh-my-opencode-slim.json").read_text())
        preset = omo["presets"][omo["preset"]]
        builtins = {"explore", "general"}
        for variant, image in self.images.items():
            if not (variant.startswith('opencode') or variant == 'omo-pocock'):
                continue
            with self.subTest(profile=variant):
                agent = "orchestrator" if variant == "omo-pocock" else "build"
                result = json.loads(self.guest(image, f"""
                    git init -q /workspace
                    cd /workspace
                    # Start the real runtime but stop before inference at model selection.
                    status=0
                    timeout 30 /opt/isoai/runtime/launch-opencode run \
                        --agent {agent} --model openai/isoai-smoke-unavailable 'Reply OK' \
                        >/tmp/run.out 2>/tmp/run.err || status=$?
                    if [ "$status" -eq 0 ] || [ "$status" -eq 124 ]; then
                        cat /tmp/run.out /tmp/run.err >&2
                        exit 1
                    fi
                    if ! grep -q 'Model unavailable: openai/isoai-smoke-unavailable' /tmp/run.err; then
                        cat /tmp/run.out /tmp/run.err >&2
                        exit 1
                    fi
                    opencode debug agents > /tmp/agents.json
                    opencode plugin list > /tmp/plugins.txt
                    tooling-node -e '
                        const fs = require("node:fs");
                        console.log(JSON.stringify({{
                            agents: JSON.parse(fs.readFileSync("/tmp/agents.json", "utf8")),
                            plugins: fs.readFileSync("/tmp/plugins.txt", "utf8")
                        }}));
                    '
                """))
                agents = {agent["id"]: agent for agent in result["agents"]}
                self.assertIn("@slkiser/opencode-quota", result["plugins"])
                if variant == "omo-pocock":
                    self.assertTrue(builtins.isdisjoint(agents))
                    self.assertIn("oh-my-opencode-slim", result["plugins"])
                    for name in ("orchestrator", "oracle", "explorer", "designer", "fixer"):
                        model = agents[name]["model"]
                        self.assertEqual(f"{model['providerID']}/{model['id']}", preset[name]["model"])
                    for action in ("edit", "subagent"):
                        self.assertIn({"action": action, "resource": "*", "effect": "deny"},
                                      agents["fast-generic"]["permissions"])
                    for server in ("gh_grep", "context7", "codegraph"):
                        self.assertIn({"action": f"{server}_*", "resource": "*", "effect": "allow"},
                                      agents["explorer"]["permissions"])
                else:
                    self.assertTrue(builtins <= agents.keys())
                    self.assertTrue(set(preset).isdisjoint(agents))
                    self.assertNotIn("fast-generic", agents)
                    self.assertNotIn("oh-my-opencode-slim", result["plugins"])

    def test_project_node_does_not_replace_tooling_node(self):
        self.guest(self.images["opencode"], """
            mkdir -p /tmp/project /opt/isoai/mise/installs/node/0.0.0/bin
            printf '%s\n' '#!/bin/sh' 'echo project-node' > /opt/isoai/mise/installs/node/0.0.0/bin/node
            chmod +x /opt/isoai/mise/installs/node/0.0.0/bin/node
            printf '%s\n' '[tools]' 'node = "0.0.0"' > /tmp/project/mise.toml
            cd /tmp/project
            mise trust
            mise reshim
            for mode in -c -lc -ic -lic; do
                bash "$mode" 'set -eu
                    test "$(node --version)" = project-node
                    test "$(tooling-node --version)" = "$(/opt/isoai/tooling/node/bin/node --version)"
                    tooling-npm --version
                    opencode --version
                    codegraph --version
                    agent-browser --version
                '
            done
        """)

    def test_opencode_survives_mise_node_removal(self):
        self.guest(self.images['opencode'], """
            version=$(tooling-node -p process.versions.node)
            project_node=$(mise where "node@$version")
            mise uninstall "node@$version"
            test ! -e "$project_node"
            test "$(tooling-node -p process.versions.node)" = "$version"
            tooling-npm --version
            /opt/isoai/runtime/launch-opencode debug config >/dev/null
        """)

    def test_sbx_oauth_expired_placeholder_stays_usable_across_launches(self):
        for variant, image in self.opencode_images():
            with self.subTest(profile=variant):
                result = json.loads(self.guest(image, """
                    opencode auth list --standalone >/dev/null
                    auth="$HOME/.local/share/opencode/sbx-openai.json"
                    cat > "$auth" <<'EOF'
{"openai":{"type":"oauth","access":"oai-oat01-proxy-managed","refresh":"oai-ort01-proxy-managed","expires":1}}
EOF
                    opencode debug config >/dev/null
                    /opt/isoai/runtime/launch-opencode debug config >/dev/null
                    jq -e '.openai.expires == 1' "$auth" >/dev/null
                    opencode auth export --standalone
                """))
                self.assertEqual(len(result), 1)
                credential = result[0]
                self.assertEqual(credential["id"], "sbx-openai")
                self.assertEqual(credential["integrationID"], "openai")
                self.assertTrue(credential["active"])
                self.assertEqual(credential["value"], {
                    "type": "oauth", "methodID": "chatgpt-browser",
                    "access": "oai-oat01-proxy-managed",
                    "refresh": "oai-ort01-proxy-managed", "expires": 4102444800000,
                })

    def test_sbx_oauth_repair_replaces_only_the_managed_account(self):
        result = json.loads(self.guest(self.images['opencode'], """
            cli=/opt/isoai/opencode/vendor/node_modules/.bin/opencode
            cat > "$HOME/.local/share/opencode/sbx-openai.json" <<'EOF'
{"openai":{"type":"oauth","access":"oai-oat01-proxy-managed","refresh":"oai-ort01-proxy-managed","expires":1}}
EOF
            "$cli" auth import --standalone <<'EOF'
[{"id":"other","integrationID":"openai","label":"Other","active":false,"value":{"type":"key","key":"synthetic"}},
 {"id":"sbx-openai","integrationID":"openai","label":"Sandbox OpenAI","active":true,"value":{"type":"oauth","methodID":"chatgpt-browser","access":"oai-oat01-proxy-managed","refresh":"oai-ort01-proxy-managed","expires":1}}]
EOF
            /opt/isoai/opencode/import-sbx-oauth --repair
            opencode auth export --standalone
        """))
        accounts = {row['id']: row for row in result}
        self.assertEqual(set(accounts), {'other', 'sbx-openai'})
        self.assertEqual(accounts['other']['value']['key'], 'synthetic')
        self.assertEqual(accounts['sbx-openai']['value']['expires'], 4102444800000)
        self.assertTrue(accounts['sbx-openai']['active'])

    def test_sbx_oauth_import_rejects_non_sentinel_credentials(self):
        self.guest(self.images["opencode"], """
            cat > "$HOME/.local/share/opencode/sbx-openai.json" <<'EOF'
{"openai":{"type":"oauth","access":"synthetic-unmanaged-token","refresh":"synthetic-unmanaged-refresh","expires":4102444800000}}
EOF
            if /opt/isoai/runtime/launch-opencode debug config >/tmp/result 2>/tmp/error; then
                echo 'Unexpectedly accepted unmanaged credentials' >&2
                exit 1
            fi
            grep -q 'Expected SBX-managed OpenAI OAuth sentinels' /tmp/error
            rm "$HOME/.local/share/opencode/sbx-openai.json"
            test "$(opencode auth export --standalone)" = '[]'
        """)


if __name__ == "__main__":
    unittest.main(verbosity=2)
