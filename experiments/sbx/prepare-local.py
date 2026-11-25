#!/usr/bin/env python3
"""Bundle self-contained SBX kit contexts without publishing a base image."""

from pathlib import Path
import argparse
import shutil
import tempfile

import yaml


SOURCE = Path(__file__).resolve().parent


def write_yaml(path, document, frontend=False):
    header = "# syntax=docker/sandbox-kit:3\n" if frontend else ""
    path.write_text(header + yaml.safe_dump(document, sort_keys=False))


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
        del document["args"]["base_image"]
        for kit in document["kits"]:
            arguments = kit.get("args", {})
            arguments.pop("base_image", None)
            if not arguments:
                kit.pop("args", None)
        write_yaml(profile, document)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-parent", type=Path, default=SOURCE.parents[1] / "_ignore")
    output_root = parser.parse_args().output_parent
    output_root.mkdir(exist_ok=True)
    destination = Path(tempfile.mkdtemp(prefix="sbx-local-", dir=output_root))
    prepare(destination)
    print(destination)
