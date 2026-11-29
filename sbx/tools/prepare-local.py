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


def prepare(destination):
    base = (SOURCE / "base/agentic-sbx-base.dockerfile").read_text()
    first, rest = base.split("\n", 1)
    base_stage = first + " AS isoai-local-base\n" + rest
    for group in ("workloads", "mixins", "profiles"):
        shutil.copytree(SOURCE / group, destination / group)

    for descriptor in sorted(destination.glob("*/*/*.yaml")):
        document = yaml.safe_load(descriptor.read_text())
        if "base_image" not in document.get("args", {}):
            continue
        del document["args"]["base_image"]
        if not document["args"]:
            del document["args"]
        write_yaml(descriptor, document, frontend=True)

        dockerfile = descriptor.with_suffix(".dockerfile")
        original = dockerfile.read_text()
        declaration = "ARG BASE_IMAGE=local/isoai-sbx-base:scaffold\n"
        if not original.startswith(declaration) or "FROM ${BASE_IMAGE}" not in original:
            raise ValueError(f"Unexpected base-image wiring in {dockerfile}")
        body = original.removeprefix(declaration).replace(
            "FROM ${BASE_IMAGE}", "FROM isoai-local-base"
        )
        dockerfile.write_text(base_stage + "\n" + body)
        for directory in ("base", "runtime"):
            shutil.copytree(SOURCE / directory, descriptor.parent / directory)

    for profile in sorted((destination / "profiles").glob("*.yaml")):
        document = yaml.safe_load(profile.read_text())
        check_skill_names(profile, document['kits'])
        del document["args"]["base_image"]
        for kit in document["kits"]:
            arguments = kit.get("args", {})
            arguments.pop("base_image", None)
            if not arguments:
                kit.pop("args", None)
        write_yaml(profile, document)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-parent", type=Path, default=SOURCE.parent / "_ignore")
    output_root = parser.parse_args().output_parent
    output_root.mkdir(exist_ok=True)
    destination = Path(tempfile.mkdtemp(prefix="sbx-local-", dir=output_root))
    prepare(destination)
    print(destination)
