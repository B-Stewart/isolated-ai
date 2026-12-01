#!/usr/bin/env python3
"""Bundle self-contained SBX kit contexts without publishing a base image."""

from pathlib import Path
import argparse
import json
import re
import shutil
import tempfile

import yaml


SOURCE = Path(__file__).resolve().parents[1]


def write_yaml(path, document, frontend=False):
    header = "# syntax=docker/sandbox-kit:3\n" if frontend else ""
    path.write_text(header + yaml.safe_dump(document, sort_keys=False))


def check_skill_names(profile, kits, *, allow_identical_locks=False):
    owners = {}
    for kit in kits:
        source = profile.parent / kit['source']
        lock = source / 'skills-lock.json'
        entries = list(json.loads(lock.read_text())['skills'].items()) if lock.exists() else []
        for skill in source.glob('skills/*/SKILL.md'):
            frontmatter = skill.read_text().split('---', 2)[1]
            entries.append((yaml.safe_load(frontmatter)['name'], None))
        for name, entry in entries:
            if name in owners:
                previous, pin = owners[name]
                if allow_identical_locks and entry and entry.get('computedHash') and entry == pin:
                    continue
                raise ValueError(f"{profile.name}: skill '{name}' in both {previous} and {source.name}")
            owners[name] = source.name, entry


def prepare_kit(relative, destination, base_stage, generation):
    directory = destination / relative
    shutil.copytree(SOURCE / relative, directory)
    descriptor = directory / f'{directory.name}.yaml'
    document = yaml.safe_load(descriptor.read_text())
    del document['args']['base_image']
    if not document['args']:
        del document['args']
    write_yaml(descriptor, document, frontend=True)

    dockerfile = descriptor.with_suffix('.dockerfile')
    dockerfile.write_text(base_stage + '\n' + dockerfile.read_text())
    shutil.copytree(SOURCE / 'base', directory / 'base')
    if generation:
        # COPYed before the first installer RUN; changes both SBX's source
        # identity and BuildKit's install layers without changing selectors.
        with (directory / 'base/versions.env').open('a') as versions:
            versions.write(f'\n# isoai build generation: {generation}\n')


def prepare(destination, profile=None, generation=None):
    if generation is not None and not re.fullmatch('[0-9a-f]{32}', generation):
        raise ValueError('expected a 32-character hex build generation')
    base = (SOURCE / "base/agentic-sbx-base.dockerfile").read_text()
    # Only ARGs before the first FROM select images. In local builds this
    # preamble selects the embedded stage; standalone kits keep their default.
    base_stage = 'ARG BASE_IMAGE=isoai-local-base\n' + base
    profiles = SOURCE / 'profiles'
    (destination / 'profiles').mkdir()
    prepared = set()
    for path in ([profiles / f'{profile}.yaml'] if profile else sorted(profiles.glob('*.yaml'))):
        document = yaml.safe_load(path.read_text())
        del document["args"]["base_image"]
        for kit in document["kits"]:
            relative = (profiles / kit['source']).resolve().relative_to(SOURCE)
            if len(relative.parts) != 2 or relative.parts[0] not in ('workloads', 'mixins'):
                raise ValueError(f'{path}: invalid local kit source {relative}')
            kit['source'] = f'../{relative}'
            if relative not in prepared:
                prepare_kit(relative, destination, base_stage, generation)
                prepared.add(relative)
            arguments = kit.get("args", {})
            arguments.pop("base_image", None)
            if not arguments:
                kit.pop("args", None)
        output = destination / 'profiles' / path.name
        # OpenCode discovers by name across pack directories. Native launchers
        # instead need a single symlink target per name.
        check_skill_names(output, document['kits'], allow_identical_locks=document['agent'] == 'opencode')
        write_yaml(output, document)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-parent", type=Path, default=SOURCE.parent / "_ignore")
    parser.add_argument('--profile', choices=sorted(p.stem for p in (SOURCE / 'profiles').glob('*.yaml')))
    parser.add_argument('--build-generation', help='refresh token supplied by isoai sbx refresh')
    args = parser.parse_args()
    output_root = args.output_parent
    output_root.mkdir(exist_ok=True)
    # The launcher maps '_' to '-' for SBX names, which must end in an alphanumeric.
    destination = Path(tempfile.mkdtemp(prefix="sbx-local-", suffix="0", dir=output_root))
    try:
        prepare(destination, args.profile, args.build_generation)
    except BaseException:
        shutil.rmtree(destination)
        raise
    print(destination)
