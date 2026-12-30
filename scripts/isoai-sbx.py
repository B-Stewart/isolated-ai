"""Host launcher for persistent, per-profile SBX environments in a workspace."""

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import uuid


PROFILES = ("opencode", "omo-pocock", "codex", "claude", "opencode-pstack", "codex-pstack",
            "opencode-superpowers", "codex-superpowers", "opencode-gstack", "codex-gstack")
# Older saved snapshots retain their original filename and composition.
SAVED_PROFILES = (*PROFILES, "opencode-omo")


def arguments(argv):
    parser = argparse.ArgumentParser(prog="isoai sbx", allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog="Available SBX profiles:\n  " + "\n  ".join(PROFILES),
                                     usage="%(prog)s {list,refresh} | rm NAME | [--profile PROFILE] [stop | rm | -- COMMAND ...]")
    parser.add_argument("--profile", choices=SAVED_PROFILES, metavar="PROFILE",
                        help="profile for this workspace (opencode-omo: saved sandboxes only)")
    parser.add_argument("action", nargs="?", choices=["list", "refresh", "stop", "rm"],
                        help="list remembered sandboxes, refresh future kit builds, stop or remove a workspace sandbox")
    parser.add_argument('name', nargs='?', help='exact remembered sandbox name from isoai sbx list (rm only)')
    command = []
    if "--" in argv:
        i = argv.index("--")
        argv, command = argv[:i], argv[i + 1:]
        if not command:
            parser.error("-- requires a guest command")
    args = parser.parse_args(argv)
    if args.name is not None and (args.action != 'rm' or args.profile is not None):
        parser.error('a sandbox name is only accepted by rm without --profile')
    if args.action and command:
        parser.error(f"{args.action} takes no guest command")
    if args.profile and args.action in ('list', 'refresh'):
        parser.error(f"{args.action} applies across profiles; omit --profile")
    return args, command


def separate(workspace, path):
    path = path.resolve()
    if path.is_relative_to(workspace) or workspace.is_relative_to(path):
        raise ValueError(f"workspace {workspace} overlaps trusted host path {path}; use a separate clone")


def sandbox_name(key, bundle):
    return f"isoai-{key}-{bundle.removeprefix('sbx-local-').replace('_', '-')}"


def workspace_key(path):
    return hashlib.sha256(os.fsencode(path)).hexdigest()[:16]


def prepare(directory, workspace, profile, source, config):
    if source is None:
        raise ValueError(f"put the absolute path of your trusted isolated-ai checkout in {config}")
    script = source / "sbx/tools/prepare-local.py"
    if not script.is_file():
        raise ValueError(f"no preparation script at {script}; check {config}")
    generation = directory.parent / 'build-generation'
    extra = ['--build-generation', generation.read_text().strip()] if generation.exists() else []
    result = subprocess.run([sys.executable, "-I", script, "--profile", profile, "--output-parent", directory, *extra],
                            stdout=subprocess.PIPE, text=True, check=True)
    bundle = Path(result.stdout.rstrip("\n"))
    if bundle.parent != directory:
        raise ValueError("preparation did not return a workspace-local snapshot")
    if not (bundle / 'profiles' / f'{profile}.yaml').is_file():
        raise ValueError(f"preparation did not produce profile {profile}; check {source}")
    return {"workspace": str(workspace), "profile": profile, "bundle": bundle.name,
            "name": sandbox_name(directory.name, bundle.name), "phase": "pending"}


def save(path, record):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(record, indent=2) + "\n")
    temporary.replace(path)


@contextmanager
def locked(path):
    with path.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def record_paths(directory):
    yield from directory.glob('environment.json')
    yield from sorted(directory.glob('environment-*.json'))


def read_record(path):
    error = f'invalid saved environment in {path}; inspect it before retrying'
    try:
        record = json.loads(path.read_text())
    except (ValueError, RecursionError) as exc:
        raise ValueError(error) from exc
    if not isinstance(record, dict) or not all(isinstance(record.get(key), str)
            for key in ('workspace', 'bundle', 'profile', 'phase', 'name')):
        raise ValueError(error)
    workspace = Path(record['workspace'])
    if (not workspace.is_absolute() or workspace_key(workspace) != path.parent.name
            or record['phase'] not in ('pending', 'ready') or record['profile'] not in SAVED_PROFILES
            or not re.fullmatch(r'sbx-local-[a-z0-9_]+', record['bundle'])
            or record['name'] != sandbox_name(path.parent.name, record['bundle'])):
        raise ValueError(error)
    return record


def saved_profiles(directory):
    saved = {}
    bundles = set()
    for path in record_paths(directory):
        record = read_record(path)
        if record['profile'] in saved or record['bundle'] in bundles:
            raise ValueError(f'duplicate saved environment in {path}; inspect it before retrying')
        saved[record['profile']] = path, record
        bundles.add(record['bundle'])
    return saved


def remembered_environments(root):
    for directory in sorted(root.iterdir()):
        if directory.is_dir():
            yield from saved_profiles(directory).values()


def named_environment(root, name):
    match = re.fullmatch(r'isoai-([0-9a-f]{16})-[a-z0-9-]+', name)
    if match and root.is_dir():
        directory = root / match[1]
        with locked(root / 'registry.lock'):
            for path, row in saved_profiles(directory).values():
                if row['name'] == name:
                    return path, row
    raise ValueError(f'no remembered sandbox named {name!r}; check isoai sbx list')


def overlapping_workspaces(root, workspace, already_remembered):
    remembered = (Path(row['workspace']) for _, row in remembered_environments(root))
    overlaps = {other for other in remembered
                if other.is_relative_to(workspace) or workspace.is_relative_to(other)}
    if not already_remembered:
        for parent in workspace.parents:
            if parent in overlaps:
                raise ValueError(f"parent workspace {parent} has a remembered sandbox; "
                                 f"cd {shlex.quote(str(parent))} and rerun from there")
    return overlaps


def select_environment(directory, workspace, requested, existing_only, source, config):
    confirmed = set()
    while True:
        # Check and reserve atomically; never hold this host-wide lock during user input or SBX calls.
        with locked(directory.parent / 'registry.lock'):
            saved = saved_profiles(directory)
            if requested is None and saved:
                if len(saved) > 1:
                    raise ValueError(f"multiple sandboxes share {workspace}; choose --profile from: {', '.join(saved)}")
                requested = next(iter(saved))
            if requested in saved:
                return saved[requested]
            overlaps = overlapping_workspaces(directory.parent, workspace, bool(saved))
            if existing_only:
                raise ValueError(f"no remembered sandbox for {requested or workspace}")
            if requested == 'opencode-omo':
                raise ValueError("opencode-omo is for existing snapshots only; use omo-pocock for a new sandbox")
            if requested and overlaps <= confirmed:
                path = directory / (f'environment-{requested}.json' if saved else 'environment.json')
                directory.mkdir(exist_ok=True)
                record = prepare(directory, workspace, requested, source, config)
                save(path, record)
                return path, record
        if not requested:
            if not sys.stdin.isatty():
                raise ValueError(f"first launch requires --profile without a terminal; choose from {', '.join(PROFILES)}")
            requested = input(f"Choose profile ({' / '.join(PROFILES)}): ").strip()
            if requested not in PROFILES:
                raise ValueError(f"expected one of {', '.join(PROFILES)}")
        else:
            print(f"The {requested} sandbox would share the same writable files with: "
                  f"{', '.join(map(str, sorted(overlaps)))}.", file=sys.stderr)
            if not sys.stdin.isatty():
                raise ValueError("rerun in a terminal to confirm creating another sandbox")
            print("Create another sandbox? [y/N] ", end='', file=sys.stderr, flush=True)
            if sys.stdin.readline().strip().lower() not in ('y', 'yes'):
                raise ValueError("cancelled; no sandbox created")
            confirmed = overlaps


def environment_options(path, record):
    profile = path.parent / record['bundle'] / 'profiles' / (record['profile'] + '.yaml')
    if not profile.is_file():
        raise ValueError(f"saved profile missing: {profile}; restore the snapshot before resuming {record['name']}")
    return ['--env-arg', f"workspace={record['workspace']}", '--name', record['name'], str(profile)]


def sandbox_exists(sbx, env, directory, name):
    inventory = subprocess.check_output([sbx, 'ls', '--json'], cwd=directory, env=env, text=True)
    rows = json.loads(inventory)
    if not isinstance(rows, list) or not all(isinstance(row, dict) and isinstance(row.get('name'), str) for row in rows):
        raise ValueError('unexpected sbx ls output; keeping launcher record')
    return any(row['name'] == name for row in rows)


def remove_environment(sbx, env, path, record, by_name):
    directory = path.parent
    name = record['name']
    if record['phase'] == 'pending' and not sandbox_exists(sbx, env, directory, name):
        print(f'No sandbox named {name} in SBX; removing its pending record and snapshot.', file=sys.stderr)
    else:
        print(f'Removing {name}: guest-only state will be lost; host workspace files are not removed.', file=sys.stderr)
        removal = [sbx, 'rm', name] if by_name else [sbx, 'env', 'rm', *environment_options(path, record)]
        subprocess.run(removal, cwd=directory, env=env, check=True)
        if sandbox_exists(sbx, env, directory, name):
            raise ValueError(f'{name} still exists; keeping launcher record')
    with locked(directory.parent / 'registry.lock'):
        bundle = directory / record['bundle']
        if bundle.exists():
            shutil.rmtree(bundle)
        path.unlink()


def ensure_builder(root, workspace, env):
    name = env['BUILDX_BUILDER']
    docker = shutil.which('docker', path=f"{Path.home() / '.local/bin'}:{env['PATH']}")
    if not docker:
        raise ValueError('install Docker with the Buildx plugin on the SBX host, then retry')
    separate(workspace, Path(docker))

    def run(*args, check=True):
        return subprocess.run([docker, *args], cwd=root, env=env, check=check,
                              capture_output=not check, text=True)

    def inspect(*flags):
        result = run('buildx', 'inspect', *flags, name, check=False)
        # Buildx can exit zero while reporting a node/daemon error on stdout.
        errors = re.findall(r'^Error:\s*(.+)$', result.stdout, re.MULTILINE)
        error = ''
        if result.returncode or errors:
            error = '\n'.join([*errors, result.stderr.strip()]).strip() or f'buildx inspect exited {result.returncode}'
        return result.stdout, error

    with locked(root / 'builder.lock'):
        info, error = inspect()
        if error == f'ERROR: no builder "{name}" found':
            print(f'Creating Buildx builder {name} for SBX kit builds.', file=sys.stderr)
            run('buildx', 'create', '--driver', 'docker-container', '--name', name)
        elif error:
            raise ValueError(f'cannot inspect {name}; check docker buildx inspect {name}:\n{error}')
        elif not re.search(r'^Driver:\s+docker-container$', info, re.MULTILINE):
            raise ValueError(f'{name} must use the docker-container driver; check docker buildx inspect {name}')
        elif re.findall(r'^Status:\s+(\S+)', info, re.MULTILINE) == ['running']:
            return

        _, error = inspect('--bootstrap')
        if not error:
            return
        endpoints = re.findall(r'^Endpoint:\s+(\S+)', info, re.MULTILINE)
        stale_mount = 'bind source path does not exist: /run/desktop/mnt/host/wsl/docker-desktop-bind-mounts/'
        if (stale_mount not in error or len(endpoints) != 1
                or re.findall(r'^Name:\s+(\S+)', info, re.MULTILINE) != [name, name + '0']):
            raise ValueError(f'cannot start {name}; check docker buildx inspect --bootstrap {name}:\n{error}')

        # Target the builder's recorded endpoint, which need not be the current context.
        endpoint, = endpoints
        container = f'buildx_buildkit_{name}0'
        print(f'{error}\nDocker Desktop lost a WSL mount. Repair will recreate the stopped {container} '
              f'container on {endpoint}, keeping its builder configuration and cache volume.', file=sys.stderr)
        if not sys.stdin.isatty():
            raise ValueError('rerun in a terminal to confirm builder repair')
        print('Repair the shared builder and retry? [y/N] ', end='', file=sys.stderr, flush=True)
        if sys.stdin.readline().strip().lower() not in ('y', 'yes'):
            raise ValueError('builder repair cancelled')
        run('--host' if '://' in endpoint else '--context', endpoint, 'container', 'rm', container)
        _, error = inspect('--bootstrap')
        if error:
            raise ValueError(f'builder repair did not restore {name}; check Docker Desktop WSL integration:\n{error}')


def launch():
    args, command = arguments(sys.argv[1:])
    home = Path.home()
    config = home / ".config/isoai/sbx-source"
    root = home / ".local/state/isoai/sbx"
    os.umask(0o077)
    if args.action in ('list', 'refresh'):
        root.mkdir(parents=True, exist_ok=True)
        with locked(root / 'registry.lock'):
            if args.action == 'refresh':
                temporary = root / 'build-generation.tmp'
                temporary.write_text(uuid.uuid4().hex + '\n')
                temporary.replace(root / 'build-generation')
                print('Future sandbox preparations will refresh tool installs across all profiles. Existing snapshots are unchanged.')
            else:
                print('WORKSPACE\tPROFILE\tPHASE\tSANDBOX')
                for _, row in remembered_environments(root):
                    print(row['workspace'], row['profile'], row['phase'], row['name'], sep='\t')
        return
    if args.name is not None:
        path, selected = named_environment(root, args.name)
        workspace = Path(selected['workspace'])
    else:
        workspace = Path.cwd().resolve()
    # SBX may invoke Docker/buildx itself. Do not pass project PATH entries to it.
    os.environ['PATH'] = '/usr/local/bin:/usr/bin:/bin'
    user_bin = home / '.local/bin'
    for protected in (root, config.parent, user_bin, Path(__file__).resolve().parent,
                      *map(Path, os.environ['PATH'].split(':'))):
        separate(workspace, protected)
    sbx = shutil.which('sbx', path=f"{user_bin}:{os.environ['PATH']}")
    if not sbx:
        raise ValueError('install sbx in ~/.local/bin, /usr/local/bin or /usr/bin on the SBX host')
    separate(workspace, Path(sbx))
    sbx = str(Path(sbx).resolve())
    source = None
    if args.name is None and config.is_file():
        separate(workspace, config)
        source = Path(config.read_text().rstrip("\n"))
        if not source.is_absolute():
            raise ValueError(f"expected an absolute checkout path in {config}")
        separate(workspace, source)
    key = workspace_key(workspace)
    directory = root / key
    root.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, BUILDX_BUILDER="sbx-local")
    if args.name is None:
        path, selected = select_environment(directory, workspace, args.profile, args.action in ('stop', 'rm'), source, config)
    with locked(path.with_suffix('.lock')):
        record = read_record(path)
        name = record["name"]
        if name != selected['name']:
            raise ValueError('remembered sandbox changed; list sandboxes and retry')
        if args.action == 'rm':
            remove_environment(sbx, env, path, record, by_name=args.name is not None)
            return
        if args.action == "stop":
            invocation = [sbx, "stop", name]
        else:
            options = environment_options(path, record)
            if record["phase"] == "pending":
                print(f"Preparing {name} ({record['profile']}); saved environment: {path}", file=sys.stderr)
                ensure_builder(root, workspace, env)
                for action in ("plan", "create"):
                    subprocess.run([sbx, "env", action, *options], env=env, check=True)
                record["phase"] = "ready"
                save(path, record)
            if command:
                flags = ["-it"] if sys.stdin.isatty() and sys.stdout.isatty() else ["-i"]
                invocation = [sbx, "env", "exec", *flags, *options, "--", *command]
            else:
                invocation = [sbx, "env", "run", *options]
    os.execve(sbx, invocation, env)


if __name__ == "__main__":
    try:
        launch()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode if error.returncode > 0 else 128 - error.returncode)
    except (ValueError, OSError, EOFError) as error:
        sys.exit(f"isoai sbx: {error}")
