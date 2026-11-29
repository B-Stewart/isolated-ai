#!/usr/bin/env python3
"""Bundle self-contained SBX kit contexts without publishing a base image."""

from pathlib import Path
import argparse
import json
import shutil
import tempfile

import yaml


SOURCE = Path(__file__).resolve().parents[1]


def write_yaml(path, document, frontend=False):
    header = "# syntax=docker/sandbox-kit:3\n" if frontend else ""
    path.write_text(header + yaml.safe_dump(document, sort_keys=False))


def check_skill_names(profile, kits):
    owners = {}
    for kit in kits:
        source = profile.parent / kit['source']
        lock = source / 'skills-lock.json'
        names = list(json.loads(lock.read_text())['skills']) if lock.exists() else []
        for skill in source.glob('skills/*/SKILL.md'):
            frontmatter = skill.read_text().split('---', 2)[1]
            names.append(yaml.safe_load(frontmatter)['name'])
        for name in names:
            if name in owners:
                raise ValueError(f"{profile.name}: skill '{name}' in both {owners[name]} and {source.name}")
            owners[name] = source.name


def prepare_kit(relative, destination, base_stage):
    directory = destination / relative
    shutil.copytree(SOURCE / relative, directory)
    descriptor = directory / f'{directory.name}.yaml'
    document = yaml.safe_load(descriptor.read_text())
    del document['args']['base_image']
    if not document['args']:
        del document['args']
    write_yaml(descriptor, document, frontend=True)

    dockerfile = descriptor.with_suffix('.dockerfile')
    original = dockerfile.read_text()
    declaration = 'ARG BASE_IMAGE=local/isoai-sbx-base:scaffold\n'
    if not original.startswith(declaration) or 'FROM ${BASE_IMAGE}' not in original:
        raise ValueError(f'Unexpected base-image wiring in {dockerfile}')
    body = original.removeprefix(declaration).replace('FROM ${BASE_IMAGE}', 'FROM isoai-local-base')
    dockerfile.write_text(base_stage + '\n' + body)
    shutil.copytree(SOURCE / 'base', directory / 'base')


def prepare(destination, profile=None):
    base = (SOURCE / "base/agentic-sbx-base.dockerfile").read_text()
    first, rest = base.split("\n", 1)
    base_stage = first + " AS isoai-local-base\n" + rest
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
                prepare_kit(relative, destination, base_stage)
                prepared.add(relative)
            arguments = kit.get("args", {})
            arguments.pop("base_image", None)
            if not arguments:
                kit.pop("args", None)
        output = destination / 'profiles' / path.name
        check_skill_names(output, document['kits'])
        write_yaml(output, document)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-parent", type=Path, default=SOURCE.parent / "_ignore")
    parser.add_argument('--profile', choices=sorted(p.stem for p in (SOURCE / 'profiles').glob('*.yaml')))
    args = parser.parse_args()
    output_root = args.output_parent
    output_root.mkdir(exist_ok=True)
    destination = Path(tempfile.mkdtemp(prefix="sbx-local-", dir=output_root))
    try:
        prepare(destination, args.profile)
    except BaseException:
        shutil.rmtree(destination)
        raise
    print(destination)
