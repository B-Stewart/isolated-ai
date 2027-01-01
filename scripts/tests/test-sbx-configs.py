#!/usr/bin/env python3
"""Offline structure and safety checks for the experimental SBX configs."""

from pathlib import Path
import json
import os
import re
import runpy
import shutil
import subprocess
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[2]
SBX = ROOT / "sbx"
PROFILES = {p.stem: p for p in (SBX / "profiles").glob("*.yaml")}
WORKLOADS = SBX / "workloads"
MIXINS = SBX / "mixins"
FORBIDDEN = re.compile(r"/var/run/docker\.sock|/run/docker\.sock|docker\.sock|/\.ssh")

def load_yaml(path):
    return yaml.safe_load(path.read_text())


class SandboxConfigTests(unittest.TestCase):
    def test_local_bundle_is_self_contained_and_preserves_compositions(self):
        prepare = runpy.run_path(str(SBX / "tools/prepare-local.py"))["prepare"]
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            prepare(output)
            for profile_path in PROFILES.values():
                original = load_yaml(profile_path)
                bundled = load_yaml(output / "profiles" / profile_path.name)
                self.assertEqual(set(bundled["args"]), {"workspace"})
                self.assertEqual(bundled["sandboxOptions"], original["sandboxOptions"])
                self.assertEqual([k["source"] for k in bundled["kits"]],
                                 [k["source"] for k in original["kits"]])
                for kit in bundled["kits"]:
                    self.assertNotIn("base_image", kit.get("args", {}))
                    directory = (output / "profiles" / kit["source"]).resolve()
                    descriptor = directory / f"{directory.name}.yaml"
                    self.assertEqual(load_yaml(descriptor)["schemaVersion"], "3")
                    self.assertTrue(descriptor.read_text().startswith("# syntax=docker/sandbox-kit:3\n"))
                    dockerfile = descriptor.with_suffix(".dockerfile").read_text()
                    original_kit = profile_path.parent / kit['source'] / f'{directory.name}.dockerfile'
                    self.assertTrue(dockerfile.endswith(original_kit.read_text()))
                    self.assertIn((SBX / 'base/agentic-sbx-base.dockerfile').read_text(), dockerfile)
                    self.assertEqual((directory / "base/install-base.sh").read_bytes(),
                                     (SBX / "base/install-base.sh").read_bytes())
            # The checked-in profiles retain the published-base override.
            self.assertIn("base_image", load_yaml(PROFILES["opencode"])["args"])

    def test_profiles_select_v3_scaffold_and_explicit_workspace(self):
        expected_profiles = {"opencode", "omo-pocock", "claude", "codex"}
        expected_profiles.update(f"{agent}-{pack}" for agent in ("codex", "opencode")
                                 for pack in ("pstack", "superpowers", "gstack"))
        self.assertEqual(set(PROFILES), expected_profiles)
        self.assertEqual(set(runpy.run_path(str(ROOT / 'scripts/isoai-sbx.py'))['PROFILES']), expected_profiles)
        for variant, path in PROFILES.items():
            with self.subTest(profile=path.name):
                profile = load_yaml(path)
                self.assertEqual(profile["schemaVersion"], "1")
                self.assertEqual(set(profile["args"]), {"workspace", "base_image"})
                self.assertIs(profile["args"]["workspace"]["required"], True)
                self.assertIs(profile["args"]["base_image"]["required"], True)
                self.assertEqual(profile["workspace"], "${{ env.args.workspace }}")
                self.assertEqual(profile["sandboxOptions"]["skills"], "off")
                self.assertEqual(profile["sandboxOptions"]["cpus"], 2)
                self.assertEqual(profile["sandboxOptions"]["memory"], "4g")
                sources = {item["source"] for item in profile["kits"]}
                agent = "opencode" if variant == "omo-pocock" else variant.split("-")[0]
                self.assertEqual(profile["agent"], agent)
                self.assertIn(f"../workloads/{agent}", sources)
                for item in profile["kits"]:
                    self.assertEqual(item["args"]["base_image"], "${{ env.args.base_image }}")
                selected_mixins = {
                    Path(source).name for source in sources
                    if source.startswith("../mixins/")
                }
                expected = {"skills-common", "gstack" if variant.endswith("-gstack") else "browser"}
                expected.update(["mcp-codegraph", "mcp-context7"])
                if variant == "omo-pocock":
                    expected.update(["omo", "skills-pocock"])
                if variant.endswith(("-pstack", "-superpowers")):
                    expected.add("skills-" + variant.split("-")[1])
                self.assertEqual(selected_mixins, expected)
                text = path.read_text()
                self.assertNotRegex(text, FORBIDDEN)
                self.assertNotRegex(text, r"(?i)host[-_ ]?(?:mcp|skill)|lifecycle|permission.?bypass")

    def test_v3_workload_and_mixin_descriptors_are_paired_and_resolvable(self):
        descriptor_paths = [*WORKLOADS.glob("*/*.yaml"), *MIXINS.glob("*/*.yaml")]
        self.assertTrue(descriptor_paths)
        for path in descriptor_paths:
            with self.subTest(descriptor=path):
                descriptor = load_yaml(path)
                self.assertEqual(descriptor["schemaVersion"], "3")
                self.assertEqual(descriptor["kind"], "workload" if path.parent.parent == WORKLOADS else "mixin")
                for feature in descriptor.get("provides", []):
                    self.assertRegex(feature, r"^[a-z][a-z0-9-]*@[0-9]+\.[0-9]+\.[0-9]+$")
                self.assertTrue(path.with_suffix(".dockerfile").is_file())
                self.assertEqual(path.read_text().splitlines()[0], "# syntax=docker/sandbox-kit:3")
                text = path.read_text() + "\n" + path.with_suffix(".dockerfile").read_text()
                self.assertNotRegex(text, FORBIDDEN)
                self.assertNotRegex(text, r"(?i)--dangerously-skip-permissions|--yolo")
        descriptor_path = WORKLOADS / "opencode" / "opencode.yaml"
        opencode = load_yaml(descriptor_path)
        self.assertEqual(opencode["schemaVersion"], "3")
        self.assertEqual(opencode["kind"], "workload")
        dockerfile = WORKLOADS / "opencode" / "opencode.dockerfile"
        self.assertTrue(descriptor_path.read_text().splitlines()[0].startswith("# syntax=docker/sandbox-kit:3"))
        self.assertIn("/opt/isoai/runtime/launch-opencode", dockerfile.read_text())
        self.assertIn("com.docker.sandbox/sbx@1", {item["type"] for item in opencode["capabilities"]})
        self.assertIn("auth.openai.com:443", json.dumps(opencode))
        self.assertIn("chatgpt.com:443", json.dumps(opencode))
        self.assertNotIn("api.anthropic.com", json.dumps(opencode))
        credentials = [item for item in opencode["capabilities"]
                       if item["type"] == "com.docker.sandbox/credential@1"]
        self.assertEqual(len(credentials), 1)
        credential = credentials[0]
        self.assertFalse(credential.get("optional", False))
        self.assertEqual(credential["config"]["service"], "openai")
        self.assertEqual(credential["config"]["phase"], "runtime")
        self.assertNotIn("apiKey", credential["config"])
        oauth = credential["config"]["oauth"]
        self.assertFalse(oauth.get("passthrough", False))
        self.assertEqual(oauth["resourceHosts"], ["chatgpt.com"])
        self.assertEqual(oauth["tokenEndpoint"], {"host": "auth.openai.com", "path": "/oauth/token"})
        self.assertEqual(oauth["sentinels"], {
            "accessToken": "oai-oat01-proxy-managed", "refreshToken": "oai-ort01-proxy-managed",
        })
        self.assertEqual(oauth["credentialFile"], {
            "path": "~/.local/share/opencode/sbx-openai.json",
            "structure": {"openai": {
                "type": "oauth", "access": "{{.AccessToken}}",
                "refresh": "{{.RefreshToken}}", "expires": "{{.ExpiresAt}}",
            }},
        })
        self.assertNotIn("workload", opencode)
        self.assertNotIn("credentials", opencode)
        self.assertTrue(dockerfile.is_file())

    def test_profile_rejects_skill_shadowing(self):
        check = runpy.run_path(str(SBX / 'tools/prepare-local.py'))['check_skill_names']
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'custom/skills/test').mkdir(parents=True)
            (root / 'custom/skills/test/SKILL.md').write_text('---\nname: tdd\n---\n')
            with self.assertRaisesRegex(ValueError, 'tdd.*custom.*skills-pocock'):
                check(root / 'profile.yaml', [{'source': 'custom'}, {'source': str(MIXINS / 'skills-pocock')}],
                      allow_identical_locks=True)

    def test_pocock_mirrors_common_pins_without_allowing_drift(self):
        common = json.loads((MIXINS / 'skills-common/skills-lock.json').read_text())['skills']
        pocock = json.loads((MIXINS / 'skills-pocock/skills-lock.json').read_text())['skills']
        self.assertEqual({k: v for k, v in pocock.items() if k in common},
                         {k: v for k, v in common.items() if v['source'] == 'mattpocock/skills'})
        check = runpy.run_path(str(SBX / 'tools/prepare-local.py'))['check_skill_names']
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            kits = [{'source': str(MIXINS / 'skills-common')}, {'source': '.'}]
            lock = root / 'skills-lock.json'
            pin = common['handoff'].copy()
            lock.write_text(json.dumps({'skills': {'handoff': pin}}))
            with self.assertRaisesRegex(ValueError, 'handoff'):
                check(root / 'native.yaml', kits)
            pin['computedHash'] = 'f' * 64
            lock.write_text(json.dumps({'skills': {'handoff': pin}}))
            with self.assertRaisesRegex(ValueError, 'handoff'):
                check(root / 'opencode.yaml', kits, allow_identical_locks=True)

    def test_native_workloads_bind_only_the_selected_subscription(self):
        for agent, service, host, path in [
            ('codex', 'openai', 'chatgpt.com', '~/.codex/auth.json'),
            ('claude', 'anthropic', 'api.anthropic.com', '~/.claude/.credentials.json'),
        ]:
            caps = load_yaml(WORKLOADS / agent / (agent + '.yaml'))['capabilities']
            credential, = [cap['config'] for cap in caps if cap['type'] == 'com.docker.sandbox/credential@1']
            self.assertEqual((credential['service'], credential['phase']), (service, 'runtime'))
            self.assertNotIn('apiKey', credential)
            oauth = credential['oauth']
            self.assertFalse(oauth.get('passthrough', False))
            self.assertEqual(oauth['resourceHosts'], [host])
            self.assertEqual(oauth['credentialFile']['path'], path)

    def test_profiles_have_no_legacy_v2_adapters_kits_or_profiles(self):
        for path in SBX.rglob("*.yaml"):
            if "node_modules" not in path.parts:
                with self.subTest(yaml=path.relative_to(SBX)):
                    self.assertNotEqual(str(load_yaml(path).get("schemaVersion")), "2")
        self.assertFalse((SBX / "agentic-sbx.dockerfile").exists())
        legacy_kits = SBX / "kits"
        self.assertFalse(legacy_kits.exists() and any(legacy_kits.iterdir()))
        self.assertFalse((SBX / "profiles" / "base-claude.yaml").exists())
        self.assertFalse((SBX / "profiles" / "gamedev-claude.yaml").exists())

    def test_mixin_fragments_are_valid_unique_and_sandbox_local(self):
        destinations = set()
        fragments = []
        fragment_paths = [*WORKLOADS.glob("*/files/fragments/*.json"), *MIXINS.glob("*/files/fragments/*.json")]
        self.assertTrue(fragment_paths)
        for path in fragment_paths:
            with self.subTest(fragment=path):
                fragment = json.loads(path.read_text())
                fragments.append((path, fragment))
                self.assertNotRegex(path.read_text(), FORBIDDEN)
                # Fragment filenames are the stable assembly identity.
                self.assertNotIn(path.name, {item[0].name for item in fragments[:-1]})
        for kit_dir in [WORKLOADS / "opencode", *MIXINS.glob("*")]:
            for text_file in kit_dir.rglob("*"):
                if text_file.is_file() and text_file.suffix in {".yaml", ".dockerfile"}:
                    for match in re.finditer(r"/opt/isoai/opencode/fragments\.d/([^\s:'\"]+\.json)", text_file.read_text()):
                        self.assertNotIn(match.group(1), destinations)
                        destinations.add(match.group(1))
        self.assertEqual({path.name for path, _ in fragments}, destinations)

    def test_assembler_composes_plain_and_omo_when_node_is_available(self):
        node = shutil.which("node")
        if node is None:
            self.skipTest("node is unavailable; assembler integration needs a Node runtime")
        assembler = WORKLOADS / "opencode/files/assemble-opencode.mjs"
        base = WORKLOADS / "opencode/files/opencode-base.json"
        for variant, profile_path in PROFILES.items():
            if load_yaml(profile_path)["agent"] != "opencode":
                continue
            with self.subTest(profile=variant), tempfile.TemporaryDirectory() as temp:
                temp_path = Path(temp)
                fragments_dir = temp_path / "fragments"
                fragments_dir.mkdir()
                profile = load_yaml(profile_path)
                for kit in profile["kits"]:
                    source = (profile_path.parent / kit["source"]).resolve()
                    for fragment in source.glob("files/fragments/*.json"):
                        shutil.copyfile(fragment, fragments_dir / fragment.name)
                home = temp_path / "home"
                env = {
                    **os.environ,
                    "HOME": str(home),
                    "ISOAI_OPENCODE_BASE": str(base),
                    "ISOAI_OPENCODE_FRAGMENTS": str(fragments_dir),
                }
                subprocess.run([node, str(assembler)], check=True, env=env, capture_output=True, text=True)
                config_path = home / ".config" / "opencode" / "opencode.json"
                config = json.loads(config_path.read_text())
                self.assertEqual(config_path.stat().st_mode & 0o777, 0o600)
                servers = config.get("mcp", {}).get("servers", {})
                self.assertEqual(set(servers), {"context7", "codegraph"})
                self.assertTrue(config.get("skills"))
                plugins = [Path(plugin).name for plugin in config["plugins"]]
                expected = ["opencode-quota"]
                if variant == "omo-pocock":
                    expected.append("oh-my-opencode-slim")
                self.assertEqual(plugins, expected)
                self.assertEqual("fast-generic" in config.get("agents", {}), variant == "omo-pocock")

    def test_omo_models_use_the_workloads_configured_provider(self):
        workload = json.loads((WORKLOADS / "opencode/files/fragments/10-opencode.json").read_text())
        self.assertTrue(workload["model"].startswith("openai/"))
        omo = json.loads((MIXINS / "omo/files/oh-my-opencode-slim.json").read_text())
        self.assertIn(omo["preset"], omo["presets"])
        for name, preset in omo["presets"].items():
            with self.subTest(preset=name):
                for agent in ("orchestrator", "oracle", "explorer", "designer", "fixer", "council"):
                    self.assertTrue(preset[agent]["model"].startswith("openai/"))
                self.assertIn("gh_grep", preset["explorer"]["mcps"])
        caps = load_yaml(MIXINS / "omo/omo.yaml")["capabilities"]
        policy, = [cap["config"] for cap in caps if cap["type"] == "com.docker.sandbox/network-policy@1"]
        self.assertIn("mcp.grep.app:443", policy["runtime"]["allow"])

    def test_experiment_shell_scripts_parse(self):
        paths = [*SBX.rglob("*.sh"), SBX / "base/bash-env", WORKLOADS / "opencode/files/launch-opencode", SBX / "base/launch-with-skills"]
        for path in paths:
            with self.subTest(path=path):
                subprocess.run(["bash", "-n", str(path)], check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
