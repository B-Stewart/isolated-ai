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


PROFILES = ("opencode", "omo-pocock", "codex", "claude", "opencode-pstack", "codex-pstack",
            "opencode-superpowers", "codex-superpowers", "opencode-gstack", "codex-gstack")
# Older saved snapshots retain their original filename and composition.
SAVED_PROFILES = (*PROFILES, "opencode-omo")


def arguments(argv):
    parser = argparse.ArgumentParser(prog="isoai sbx", allow_abbrev=False,
                                     usage="%(prog)s [--profile PROFILE] [stop | -- COMMAND ...]")
    parser.add_argument("--profile", choices=SAVED_PROFILES, help="profile for this workspace (opencode-omo: saved sandboxes only)")
    parser.add_argument("action", nargs="?", choices=["stop"])
    command = []
    if "--" in argv:
        i = argv.index("--")
        argv, command = argv[:i], argv[i + 1:]
        if not command:
            parser.error("-- requires a guest command")
    args = parser.parse_args(argv)
    if args.action and command:
        parser.error("stop takes no guest command")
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
    result = subprocess.run([sys.executable, "-I", script, "--profile", profile, "--output-parent", directory],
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


def saved_profiles(directory, workspace):
    saved = {}
    for path in record_paths(directory):
        record = json.loads(path.read_text())
        if (not isinstance(record, dict) or record.get("workspace") != str(workspace)
                or record.get("phase") not in ("ready", "pending") or record.get("profile") not in SAVED_PROFILES
                or not re.fullmatch(r"sbx-local-[a-z0-9_]+", str(record.get("bundle")))
                or record.get("name") != sandbox_name(directory.name, record['bundle'])
                or record['profile'] in saved):
            raise ValueError(f"invalid saved environment in {path}; inspect it before retrying")
        saved[record['profile']] = path
    return saved


def remembered_workspaces(root):
    for directory in root.iterdir():
        if directory.is_dir():
            for path in record_paths(directory):
                record = json.loads(path.read_text())
                other = record.get('workspace') if isinstance(record, dict) else None
                if not isinstance(other, str) or not Path(other).is_absolute():
                    raise ValueError(f'invalid saved workspace in {path}; inspect it before retrying')
                yield Path(other)


def overlapping_workspaces(root, workspace, already_remembered):
    overlaps = {other for other in remembered_workspaces(root)
                if other.is_relative_to(workspace) or workspace.is_relative_to(other)}
    if not already_remembered:
        for parent in workspace.parents:
            if parent in overlaps:
                raise ValueError(f"parent workspace {parent} has a remembered sandbox; "
                                 f"cd {shlex.quote(str(parent))} and rerun from there")
    return overlaps


def select_environment(directory, workspace, requested, stopping, source, config):
    confirmed = set()
    while True:
        # Check and reserve atomically; never hold this host-wide lock during user input or SBX calls.
        with locked(directory.parent / 'registry.lock'):
            saved = saved_profiles(directory, workspace)
            if requested is None and saved:
                if len(saved) > 1:
                    raise ValueError(f"multiple sandboxes share {workspace}; choose --profile from: {', '.join(saved)}")
                return next(iter(saved.values()))
            if requested in saved:
                return saved[requested]
            overlaps = overlapping_workspaces(directory.parent, workspace, bool(saved))
            if stopping:
                raise ValueError(f"no remembered sandbox for {requested or workspace}")
            if requested == 'opencode-omo':
                raise ValueError("opencode-omo is for existing snapshots only; use omo-pocock for a new sandbox")
            if requested and overlaps <= confirmed:
                path = directory / (f'environment-{requested}.json' if saved else 'environment.json')
                directory.mkdir(exist_ok=True)
                save(path, prepare(directory, workspace, requested, source, config))
                return path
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


def launch():
    args, command = arguments(sys.argv[1:])
    home = Path.home()
    workspace = Path.cwd().resolve()
    config = home / ".config/isoai/sbx-source"
    root = home / ".local/state/isoai/sbx"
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
    if config.is_file():
        separate(workspace, config)
        source = Path(config.read_text().rstrip("\n"))
        if not source.is_absolute():
            raise ValueError(f"expected an absolute checkout path in {config}")
        separate(workspace, source)
    key = workspace_key(workspace)
    directory = root / key
    os.umask(0o077)
    root.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, BUILDX_BUILDER="sbx-local")
    path = select_environment(directory, workspace, args.profile, args.action == 'stop', source, config)
    with locked(path.with_suffix('.lock')):
        record = json.loads(path.read_text())
        name = record["name"]
        if args.action == "stop":
            invocation = [sbx, "stop", name]
        else:
            profile = directory / record["bundle"] / "profiles" / (record["profile"] + ".yaml")
            if not profile.is_file():
                raise ValueError(f"saved profile missing: {profile}; restore the snapshot before resuming {name}")
            options = ["--env-arg", f"workspace={workspace}", "--name", name, str(profile)]
            if record["phase"] == "pending":
                print(f"Preparing {name} ({record['profile']}); saved environment: {path}", file=sys.stderr)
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
