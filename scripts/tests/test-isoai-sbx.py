"""Exercise the installed launcher with real kit preparation and a recording SBX CLI."""

import json
import os
import pty
from pathlib import Path
import select
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]


class LauncherTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.workspace = self.home / "project with spaces"
        self.workspace.mkdir()
        self.bin = self.home / ".local/bin"
        subprocess.run([ROOT / "scripts/install-isoai"], env=dict(os.environ, HOME=str(self.home)),
                       cwd=self.workspace, check=True, capture_output=True)
        self.config = self.home / ".config/isoai/sbx-source"
        self.log = self.home / "calls"
        self.log.touch()
        sbx = self.bin / "sbx"
        sbx.write_text('''#!/usr/bin/env python3
import json, os, sys
with open(os.environ['LOG'], 'a') as log:
    print(json.dumps([os.environ['BUILDX_BUILDER'], *sys.argv[1:]]), file=log)
if os.environ.get('FAIL') in sys.argv[1:3]: sys.exit(37)
if sys.argv[1:] == ['ls', '--json']: print(os.environ.get('INVENTORY', '[]'))
if os.environ.get('PAUSE_CREATE') and sys.argv[1:3] == ['env', 'create']:
    print('creating', flush=True)
    sys.stdin.readline()
''')
        sbx.chmod(0o700)
        self.builder = self.home / 'builder-state'
        self.builder.write_text('running')
        docker = self.bin / 'docker'
        docker.write_text('''#!/usr/bin/env python3
from pathlib import Path
import sys
state = Path.home() / 'builder-state'
value = state.read_text()
args = sys.argv[1:]
if args == ['buildx', 'create', '--driver', 'docker-container', '--name', 'sbx-local'] and value == 'missing':
    state.write_text('stopped')
elif args == ['--context', 'desktop-linux', 'container', 'rm', 'buildx_buildkit_sbx-local0'] and value == 'stale':
    state.write_text('stopped')
elif args in (['buildx', 'inspect', 'sbx-local'], ['buildx', 'inspect', '--bootstrap', 'sbx-local']):
    if value == 'missing':
        sys.exit('ERROR: no builder "sbx-local" found')
    if value == 'offline':
        print('Error: Cannot connect to the Docker daemon')
        sys.exit(0)
    if '--bootstrap' in args:
        if value == 'stale':
            sys.exit('ERROR: bind source path does not exist: /run/desktop/mnt/host/wsl/docker-desktop-bind-mounts/Ubuntu/abc')
        state.write_text('running')
    print('Name: sbx-local', 'Driver: docker-container', 'Nodes:', 'Name: sbx-local0',
          'Endpoint: desktop-linux', 'Status: ' + ('running' if state.read_text() == 'running' else 'stopped'), sep='\\n')
else:
    sys.exit('unexpected docker invocation: ' + repr(args))
''')
        docker.chmod(0o700)

    def launch(self, *args, fail="", status=0, answer=None, path=None):
        env = dict(os.environ, PATH=path if path is not None else os.environ['PATH'], HOME=str(self.home),
                   LOG=str(self.log), FAIL=fail, BUILDX_BUILDER="wrong")
        stdin = subprocess.DEVNULL
        if answer is not None:
            master, stdin = pty.openpty()
            self.addCleanup(os.close, master)
            self.addCleanup(os.close, stdin)
            os.write(master, (answer + '\n').encode())
        result = subprocess.run([self.bin / "isoai", "sbx", *args], cwd=self.workspace, env=env,
                                stdin=stdin, capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, status, result.stderr)
        self.output = result.stdout
        return result.stderr

    def calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def test_help_lists_current_profiles(self):
        expected = [p.stem for p in (ROOT / 'sbx/profiles').glob('*.yaml')]
        for args in [('help',), ('sbx', '--help')]:
            output = subprocess.check_output([self.bin / 'isoai', *args], cwd=self.workspace,
                                             env={'HOME': str(self.home)}, text=True)
            profiles = output.split('Available SBX profiles', 1)[1].split('\n', 1)[1]
            profiles = profiles.split('Saved sandboxes only:', 1)[0]
            self.assertCountEqual(profiles.replace(',', ' ').split(), expected)
        self.assertEqual(self.calls(), [])

    def test_missing_builder_created_before_first_build_only(self):
        self.builder.write_text('missing')
        self.launch('--profile', 'codex')
        self.assertEqual(self.builder.read_text(), 'running')
        self.builder.write_text('offline')
        for args in [(), ('--', 'pwd'), ('stop',), ('refresh',), ('list',), ('rm',)]:
            self.launch(*args)

    def test_builder_errors_leave_pending_snapshot_retryable(self):
        self.builder.write_text('offline')
        self.assertIn('Cannot connect', self.launch('--profile', 'codex', status=1))
        self.builder.write_text('stale')
        self.assertIn('rerun in a terminal', self.launch(status=1))
        self.assertIn('repair cancelled', self.launch(answer='', status=1))
        self.assertEqual(self.builder.read_text(), 'stale')
        self.assertEqual(self.calls(), [])
        self.launch('list')
        name = self.output.splitlines()[1].split('\t')[-1]
        self.launch(answer='y')
        self.assertEqual(self.builder.read_text(), 'running')
        self.assertEqual(self.calls()[-1][-2], name)

    def test_refresh_applies_to_future_snapshots_across_workspaces(self):
        self.launch('--profile', 'codex', fail='plan', status=37)
        options = self.calls()[-1][3:]
        old = Path(options[-1]).parents[1] / 'workloads/codex/base/versions.env'
        original = old.read_bytes()
        self.launch('refresh')
        self.launch('--profile', 'codex')
        self.assertEqual(self.calls()[-1][3:], options)
        self.assertEqual(old.read_bytes(), original)
        for profile in ('claude', 'omo-pocock'):
            self.workspace = self.home / profile
            self.workspace.mkdir()
            self.launch('--profile', profile)
            bundle = Path(self.calls()[-1][-1]).parents[1]
            versions = {p.read_bytes() for p in bundle.glob('*/*/base/versions.env')}
            self.assertEqual(len(versions), 1)
            content = versions.pop()
            self.assertTrue(content.startswith(original) and content != original)
            if profile == 'claude':
                first = content
            else:
                self.assertEqual(content, first)
        self.launch('list')
        for profile in ('codex', 'claude', 'omo-pocock'):
            self.assertIn(f'\t{profile}\tready\t', self.output)

    def test_rm_checks_result_and_preserves_siblings_and_workspace(self):
        self.launch('rm', status=1)
        self.launch('--profile', 'codex')
        options = self.calls()[-1][3:]
        bundle = Path(options[-1]).parents[1]
        marker = self.workspace / 'keep.txt'
        marker.touch()
        self.launch('--profile', 'opencode', answer='yes')
        sibling = self.calls()[-1]
        self.launch('rm', status=1)
        self.assertEqual(self.calls()[-1], sibling)
        self.launch('--profile', 'codex', 'rm', fail='rm', status=37)
        expected = ['sbx-local', 'env', 'rm', *options]
        self.assertEqual(self.calls()[-1], expected)
        with patch.dict(os.environ, INVENTORY=json.dumps([{'name': options[-2]}])):
            self.launch('--profile', 'codex', 'rm', status=1)
        self.assertTrue(bundle.is_dir())
        self.launch('--profile', 'codex', 'rm')
        self.assertEqual(self.calls()[-2], expected)
        self.assertTrue(marker.is_file())
        self.assertFalse(bundle.exists())
        self.launch()
        self.assertEqual(self.calls()[-1], sibling)
        self.launch('--profile', 'codex', answer='yes')
        self.assertNotEqual(self.calls()[-1][-2], options[-2])

    def test_rm_pending_without_guest(self):
        for by_name in (True, False):
            with self.subTest(by_name=by_name):
                self.launch('--profile', 'codex', fail='plan', status=37)
                name, profile = self.calls()[-1][-2:]
                self.launch('list')
                self.assertIn(f'\tpending\t{name}', self.output)
                args = ('rm', name) if by_name else ('--profile', 'codex', 'rm')
                self.launch(*args, fail='rm')  # No guest for SBX to remove.
                self.launch('list')
                self.assertNotIn(name, self.output)
                self.assertFalse(Path(profile).parents[1].exists())

    def test_rm_pending_requires_reliable_inventory(self):
        self.launch('--profile', 'codex', fail='create', status=37)
        name, profile = self.calls()[-1][-2:]
        self.launch('rm', name, fail='ls', status=37)
        with patch.dict(os.environ, INVENTORY='{}'):
            self.launch('rm', name, status=1)
        with patch.dict(os.environ, INVENTORY=json.dumps([{'name': name}])):
            self.launch('rm', name, fail='rm', status=37)
            self.launch('rm', name, status=1)  # Still present after removal.
        self.launch('list')
        self.assertIn(name, self.output)
        self.assertTrue(Path(profile).is_file())

    def test_rm_by_exact_name_after_workspace_deleted(self):
        original = self.workspace
        self.launch('--profile', 'codex')
        self.launch('--profile', 'claude', answer='yes')
        self.launch('list')
        names = {row.split('\t')[1]: row.split('\t')[3] for row in self.output.splitlines()[1:]}
        name = names['claude']
        shutil.rmtree(original)
        self.workspace = self.home  # unrelated cwd, even one containing the launcher state
        self.config.unlink()
        before = self.calls()
        self.launch('rm', name[:-1], status=1)
        self.launch('--profile', 'codex', 'rm', name, status=2)
        self.assertEqual(self.calls(), before)
        self.launch('rm', name, fail='rm', status=37)
        self.launch('list')
        self.assertIn(name, self.output)
        self.launch('rm', name)
        self.assertEqual(self.calls()[-2:], [['sbx-local', 'rm', name], ['sbx-local', 'ls', '--json']])
        self.launch('list')
        self.assertNotIn(name, self.output)
        self.assertIn(names['codex'], self.output)
        self.assertFalse(original.exists())

    def test_corrupt_records_are_reported_consistently_before_sbx_calls(self):
        self.launch('--profile', 'codex')
        before = self.calls()
        name, profile = before[-1][-2:]
        path = Path(profile).parents[2] / 'environment.json'
        record = json.loads(path.read_text())
        for content in ('[]', '{broken', json.dumps(dict(record, workspace='/other')),
                        json.dumps(dict(record, bundle='../other'))):
            path.write_text(content)
            for args in [('list',), ('rm', name), ('--profile', 'codex', 'rm'), ('stop',)]:
                with self.subTest(content=content, args=args):
                    error = self.launch(*args, status=1)
                    self.assertIn(f'invalid saved environment in {path}', error)
                    self.assertNotIn('Traceback', error)
        self.assertEqual(self.calls(), before)
        self.assertTrue(Path(profile).is_file())

    def test_launch_ignores_project_path(self):
        self.launch('--profile', 'codex', path=str(self.workspace / '.venv/bin'))
        self.assertEqual([call[2] for call in self.calls()], ['plan', 'create', 'run'])

    def test_installed_launcher_ignores_shell_startup_file(self):
        startup = self.workspace / 'bash-env'
        startup.write_text('echo unexpected-shell-startup >&2\n')
        with patch.dict(os.environ, BASH_ENV=str(startup)):
            stderr = self.launch('--profile', 'codex')
        self.assertNotIn('unexpected-shell-startup', stderr)

    def test_only_selected_profile_and_kits_must_be_valid_before_reservation(self):
        source = self.home / 'trusted'
        shutil.copytree(ROOT / 'sbx', source / 'sbx')
        self.config.write_text(str(source))
        (source / 'sbx/profiles/omo-pocock.yaml').write_text(': [broken')
        profile_path = source / 'sbx/profiles/codex.yaml'
        profile_path.unlink()
        self.launch('--profile', 'codex', status=2)
        state = self.home / '.local/state/isoai/sbx'
        self.assertFalse(list(state.glob('*/*.json')))
        shutil.copyfile(ROOT / 'sbx/profiles/codex.yaml', profile_path)
        descriptor = source / 'sbx/workloads/codex/codex.yaml'
        descriptor.unlink()
        self.launch('--profile', 'codex', status=1)
        self.assertFalse(list(state.glob('*/*.json')))
        self.assertFalse(list(state.glob('*/sbx-local-*')))
        self.assertEqual(self.calls(), [])
        shutil.copyfile(ROOT / 'sbx/workloads/codex/codex.yaml', descriptor)
        self.launch('--profile', 'codex')
        profile = Path(self.calls()[-1][-1])
        self.assertEqual(list(profile.parent.iterdir()), [profile])
        self.assertFalse((profile.parents[1] / 'workloads/opencode').exists())

    def test_reinstall_preserves_trust_selection(self):
        env = dict(os.environ, HOME=str(self.home))
        installer = [ROOT / "scripts/install-isoai"]
        subprocess.run(installer, env=env, check=True, capture_output=True)
        self.assertEqual(self.config.read_text(), f"{ROOT}\n")
        self.config.write_text("/other/checkout\n")
        result = subprocess.run(installer, env=env, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.config.read_text(), "/other/checkout\n")

    def test_full_lifecycle_from_installed_copy(self):
        self.launch("--profile", "omo-pocock")
        plan, create, run = self.calls()
        options = plan[3:]
        self.assertEqual(plan[:3], ["sbx-local", "env", "plan"])
        self.assertEqual(options[:3], ["--env-arg", f"workspace={self.workspace}", "--name"])
        name, profile = options[3:]
        self.assertEqual(Path(profile).name, "omo-pocock.yaml")
        self.assertTrue(Path(profile).is_relative_to(self.home / ".local/state/isoai/sbx"))
        self.assertTrue(Path(profile).is_file())
        self.assertEqual(create, ["sbx-local", "env", "create", *options])
        self.assertEqual(run, ["sbx-local", "env", "run", *options])
        self.config.unlink()  # Resume must not need or regenerate the source checkout.
        self.launch("stop")
        self.launch()
        self.launch("--", "a b", "--profile", "", "*", fail="exec", status=37)
        self.assertEqual(self.calls()[3:], [["sbx-local", "stop", name], run,
                         ["sbx-local", "env", "exec", "-i", *options, "--", "a b", "--profile", "", "*"]])
        self.assertIn("rerun in a terminal", self.launch("--profile", "opencode", status=1))
        Path(profile).unlink()
        self.assertIn("saved profile missing", self.launch(status=1))
        self.assertEqual(len(self.calls()), 6)
        self.assertEqual(list(self.workspace.iterdir()), [])
        self.assertFalse((self.home / ".agents").exists())

    def test_failed_provisioning_retries_same_snapshot(self):
        self.launch("--profile", "opencode", fail="plan", status=37)
        self.config.unlink()
        self.launch(fail="create", status=37)
        self.launch()
        calls = self.calls()
        self.assertEqual([c[2] for c in calls], ["plan", "plan", "create", "plan", "create", "run"])
        self.assertTrue(all(c[3:] == calls[0][3:] for c in calls))

    def test_additional_profile_requires_confirmation_then_has_independent_lifecycle(self):
        self.launch('--profile', 'opencode')
        first = self.calls()[-1]
        directory = next(self.home.glob('.local/state/isoai/sbx/*/environment.json')).parent
        original_files = set(directory.iterdir())
        for answer in ('', 'no'):
            warning = self.launch('--profile', 'omo-pocock', answer=answer, status=1)
            self.assertIn('same writable files', warning)
            self.assertIn('[y/N]', warning)
            self.assertEqual(set(directory.iterdir()), original_files)
        self.launch('--profile', 'omo-pocock', 'stop', status=1)
        self.assertEqual(len(self.calls()), 3)

        self.launch('--profile', 'omo-pocock', answer='yes', fail='create', status=37)
        self.config.unlink()  # Retry and resume both profiles from the saved snapshots.
        self.launch('--profile', 'omo-pocock')
        second = self.calls()[-1]
        self.assertEqual(self.calls()[3][3:], second[3:])
        self.assertEqual(first[3:6], second[3:6])  # Identical workspace mount.
        self.assertNotEqual(first[-2], second[-2])  # Different SBX names.
        self.assertNotEqual(Path(first[-1]).parents[1], Path(second[-1]).parents[1])
        for args in [(), ('stop',), ('--', 'git', 'diff')]:
            self.assertIn('choose --profile', self.launch(*args, status=1))
        self.launch('--profile', 'opencode')
        self.assertEqual(self.calls()[-1], first)
        self.launch('--profile', 'omo-pocock', '--', 'pwd')
        self.assertEqual(self.calls()[-1], ['sbx-local', 'env', 'exec', '-i', *second[3:], '--', 'pwd'])
        self.launch('--profile', 'omo-pocock', 'stop')
        self.assertEqual(self.calls()[-1], ['sbx-local', 'stop', second[-2]])

    def test_ready_profile_executes_while_sibling_is_creating(self):
        self.launch('--profile', 'codex')
        # Reserve the second profile, then retry without an interactive prompt.
        self.launch('--profile', 'opencode', answer='yes', fail='plan', status=37)
        env = dict(os.environ, HOME=str(self.home), LOG=str(self.log), PAUSE_CREATE='1')
        with subprocess.Popen([self.bin / 'isoai', 'sbx', '--profile', 'opencode'],
                              env=env, cwd=self.workspace, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as creating:
            try:
                self.assertTrue(select.select([creating.stdout], [], [], 10)[0], 'create did not start')
                self.assertEqual(creating.stdout.readline(), 'creating\n')
                self.launch('--profile', 'codex', '--', 'pwd')
                self.assertEqual(self.calls()[-1][2], 'exec')
            finally:
                _, error = creating.communicate(input='continue\n', timeout=10)
            self.assertEqual(creating.returncode, 0, error)

    def test_renamed_profile_resumes_an_old_snapshot(self):
        self.launch("--profile", "omo-pocock")
        record_path, = self.home.glob('.local/state/isoai/sbx/*/environment.json')
        record = json.loads(record_path.read_text())
        profile = Path(self.calls()[-1][-1])
        old = profile.with_name('opencode-omo.yaml')
        profile.rename(old)
        record['profile'] = 'opencode-omo'
        record_path.write_text(json.dumps(record))
        self.launch()
        self.assertEqual(self.calls()[-1], [*self.calls()[2][:-1], str(old)])
        self.launch('stop')
        self.assertEqual(self.calls()[-1], ['sbx-local', 'stop', record['name']])

    def test_new_subdirectory_points_to_remembered_workspace(self):
        parent = self.workspace
        self.launch("--profile", "opencode")
        before = self.calls()
        state = self.home / ".local/state/isoai/sbx"
        directories = set(state.iterdir())
        self.workspace = parent / "src/package"
        self.workspace.mkdir(parents=True)
        for args in [(), ("--profile", "omo-pocock"), ("--", "git", "status"), ("stop",)]:
            self.assertIn(f"cd '{parent}'", self.launch(*args, status=1))
        self.assertEqual(self.calls(), before)
        self.assertEqual(set(state.iterdir()), directories)

    def test_remembered_child_still_resumes_if_parent_has_a_sandbox(self):
        parent = self.workspace
        child = parent / "child"
        child.mkdir()
        self.workspace = child
        self.launch("--profile", "opencode")
        child_run = self.calls()[-1]
        self.workspace = parent
        self.assertIn(str(child), self.launch('--profile', 'omo-pocock', status=1))
        self.launch('--profile', 'omo-pocock', answer='no', status=1)
        self.assertEqual(len(self.calls()), 3)
        self.launch("--profile", "omo-pocock", answer='yes')
        self.workspace = child
        self.launch()
        self.assertEqual(self.calls()[-1], child_run)

    def test_surviving_secondary_record_guards_overlapping_mounts(self):
        self.launch('--profile', 'opencode')
        self.launch('--profile', 'claude', answer='yes')
        claude = self.calls()[-1]
        directory = Path(claude[-1]).parents[2]
        (directory / 'environment.json').unlink()
        self.launch()
        self.assertEqual(self.calls()[-1], claude)
        before = self.calls()
        self.assertIn('same writable files', self.launch('--profile', 'codex', status=1))
        self.workspace /= 'subdir'
        self.workspace.mkdir()
        self.assertIn('parent workspace', self.launch('--profile', 'codex', status=1))
        self.assertEqual(self.calls(), before)

    def test_rejected_invocations_do_not_provision(self):
        self.launch("stop", status=1)
        self.launch(status=1)  # No implicit profile in a noninteractive shell.
        for args in [("--",), ("--docker",), ("--image", "gd"), ("--profile", "unknown"), ("stop", "--", "ls")]:
            self.launch(*args, status=2)
        self.config.write_text(str(self.workspace))
        self.assertIn("overlaps", self.launch("--profile", "opencode", status=1))
        self.assertEqual(self.calls(), [])


if __name__ == "__main__":
    unittest.main()
