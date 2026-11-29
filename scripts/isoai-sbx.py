"""Host launcher for persistent, per-profile SBX environments in a workspace."""

import argparse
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


PROFILES = ("opencode", "omo-pocock", "codex", "claude", "opencode-pstack", "codex-pstack")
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
    if not profile:
        if not sys.stdin.isatty():
            raise ValueError(f"first launch requires --profile without a terminal; choose from {', '.join(PROFILES)}")
        profile = input(f"Choose profile ({' / '.join(PROFILES)}): ").strip()
        if profile not in PROFILES:
            raise ValueError(f"expected one of {', '.join(PROFILES)}")
    result = subprocess.run([sys.executable, "-I", script, "--output-parent", directory],
                            stdout=subprocess.PIPE, text=True, check=True)
    bundle = Path(result.stdout.rstrip("\n"))
    if bundle.parent != directory:
        raise ValueError("preparation did not return a workspace-local snapshot")
    return {"workspace": str(workspace), "profile": profile, "bundle": bundle.name,
            "name": sandbox_name(directory.name, bundle.name), "phase": "pending"}


def save(path, record):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(record, indent=2) + "\n")
    temporary.replace(path)


def select_environment(directory, workspace, requested, stopping, source, config):
    # Leave the original record and all snapshot paths intact on upgrade.
    primary = directory / "environment.json"
    saved = {}
    for path in [primary, *sorted(directory.glob('environment-*.json'))]:
        if not path.exists():
            continue
        record = json.loads(path.read_text())
        if (not isinstance(record, dict) or record.get("workspace") != str(workspace)
                or record.get("phase") not in ("ready", "pending") or record.get("profile") not in SAVED_PROFILES
                or not re.fullmatch(r"sbx-local-[a-z0-9_]+", str(record.get("bundle")))
                or record.get("name") != sandbox_name(directory.name, record['bundle'])
                or record['profile'] in saved):
            raise ValueError(f"invalid saved environment in {path}; inspect it before retrying")
        saved[record['profile']] = (path, record)

    choices = ', '.join(saved)
    if requested is None and saved:
        if len(saved) > 1:
            raise ValueError(f"multiple sandboxes share {workspace}; choose --profile from: {choices}")
        return next(iter(saved.values()))
    if requested in saved:
        return saved[requested]
    if stopping:
        raise ValueError(f"no remembered sandbox for {requested}; available: {choices}")
    if requested == 'opencode-omo':
        raise ValueError("opencode-omo is for existing snapshots only; use omo-pocock for a new sandbox")
    if saved:
        print(f"This workspace already has: {choices}. A new {requested} sandbox would share "
              f"the same writable files in {workspace}; edits in either are visible to both.", file=sys.stderr)
        if not sys.stdin.isatty():
            raise ValueError("rerun in a terminal to confirm creating another sandbox")
        print(f"Create the {requested} sandbox? [y/N] ", end='', file=sys.stderr, flush=True)
        if sys.stdin.readline().strip().lower() not in ('y', 'yes'):
            raise ValueError("cancelled; no sandbox created")
    path = directory / f'environment-{requested}.json' if saved else primary
    record = prepare(directory, workspace, requested, source, config)
    save(path, record)  # Retain the same identity even after an interrupted create.
    return path, record


def launch():
    args, command = arguments(sys.argv[1:])
    if not shutil.which("sbx"):
        raise ValueError("sbx is not on PATH; run this launcher on the SBX host")
    home = Path.home()
    workspace = Path.cwd().resolve()
    config = home / ".config/isoai/sbx-source"
    root = home / ".local/state/isoai/sbx"
    for protected in (root, config.parent, Path(__file__).resolve().parent):
        separate(workspace, protected)
    source = None
    if config.is_file():
        separate(workspace, config)
        source = Path(config.read_text().rstrip("\n"))
        if not source.is_absolute():
            raise ValueError(f"expected an absolute checkout path in {config}")
        separate(workspace, source)
    key = workspace_key(workspace)
    directory = root / key
    path = directory / "environment.json"
    if not path.is_file():
        for parent in workspace.parents:
            if (root / workspace_key(parent) / "environment.json").is_file():
                raise ValueError(f"parent workspace {parent} has a remembered sandbox; "
                                 f"cd {shlex.quote(str(parent))} and rerun from there")
        if args.action == "stop":
            raise ValueError("this workspace has no remembered sandbox")
    os.umask(0o077)
    directory.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, BUILDX_BUILDER="sbx-local")
    # Serialize first creation, but never hold the lock during an agent session.
    with (directory / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path, record = select_environment(directory, workspace, args.profile, args.action == 'stop', source, config)
        name = record["name"]
        if args.action == "stop":
            invocation = ["sbx", "stop", name]
        else:
            profile = directory / record["bundle"] / "profiles" / (record["profile"] + ".yaml")
            if not profile.is_file():
                raise ValueError(f"saved profile missing: {profile}; restore the snapshot before resuming {name}")
            options = ["--env-arg", f"workspace={workspace}", "--name", name, str(profile)]
            if record["phase"] == "pending":
                print(f"Preparing {name} ({record['profile']}); saved environment: {path}", file=sys.stderr)
                for action in ("plan", "create"):
                    subprocess.run(["sbx", "env", action, *options], env=env, check=True)
                record["phase"] = "ready"
                save(path, record)
            if command:
                flags = ["-it"] if sys.stdin.isatty() and sys.stdout.isatty() else ["-i"]
                invocation = ["sbx", "env", "exec", *flags, *options, "--", *command]
            else:
                invocation = ["sbx", "env", "run", *options]
    os.execvpe("sbx", invocation, env)


if __name__ == "__main__":
    try:
        launch()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode if error.returncode > 0 else 128 - error.returncode)
    except (ValueError, OSError, EOFError) as error:
        sys.exit(f"isoai sbx: {error}")
