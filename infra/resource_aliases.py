#!/usr/bin/env python3

# Copyright (c) 2026 Alex313031 and gz83.

"""Materialize Chromium resource paths from shared Thorium overlay sources."""

import json
from pathlib import Path, PurePosixPath
import shutil


class ResourceAliasError(ValueError):
    """An invalid resource alias manifest or source."""


def _resource_path(value: object) -> PurePosixPath:
    if not isinstance(value, str) or not value or "\\" in value or ":" in value:
        raise ResourceAliasError(f"invalid resource path: {value!r}")
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or ".." in path.parts
        or path.as_posix() != value
        or value == "."
    ):
        raise ResourceAliasError(f"invalid resource path: {value!r}")
    return path


def load_resource_aliases(repo_root: Path) -> dict[PurePosixPath, PurePosixPath]:
    """Return destination -> canonical source paths, relative to src/."""
    manifest = repo_root / "infra/resource_aliases.json"
    try:
        groups = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as error:
        raise ResourceAliasError(f"could not read {manifest}: {error}") from error
    if not isinstance(groups, dict):
        raise ResourceAliasError(f"expected source-to-alias groups in {manifest}")

    sources = {_resource_path(name) for name in groups}
    occupied = {str(source).casefold() for source in sources}
    if len(occupied) != len(sources):
        raise ResourceAliasError(
            "resource sources collide on case-insensitive filesystems"
        )
    aliases: dict[PurePosixPath, PurePosixPath] = {}
    for name, destinations in groups.items():
        source = _resource_path(name)
        if not (repo_root / "src" / source).is_file():
            raise ResourceAliasError(f"missing canonical resource: src/{source}")
        if not isinstance(destinations, list) or not destinations:
            raise ResourceAliasError(f"expected a nonempty alias list for {source}")
        for name in destinations:
            destination = _resource_path(name)
            if str(destination).casefold() in occupied:
                raise ResourceAliasError(
                    f"duplicate or chained resource alias: {destination}"
                )
            occupied.add(str(destination).casefold())
            overlay = repo_root / "src" / destination
            if overlay.exists() or overlay.is_symlink():
                raise ResourceAliasError(
                    f"resource alias must not have a separate overlay: src/{destination}"
                )
            aliases[destination] = source
    return aliases


def resource_alias_copies(
    repo_root: Path, chromium_src: Path
) -> tuple[tuple[Path, Path], ...]:
    """Add shared resources to setup's normal copy and ownership plan."""
    return tuple(
        (repo_root / "src" / source, chromium_src / destination)
        for destination, source in load_resource_aliases(repo_root).items()
    )


def copy_resource_tree(repo_root: Path, subtree: str, destination: Path) -> None:
    """Copy an overlay subtree and its aliases into a new staging directory."""
    relative = _resource_path(subtree)
    aliases = load_resource_aliases(repo_root)
    shutil.copytree(repo_root / "src" / relative, destination)
    for alias, source in aliases.items():
        if alias.is_relative_to(relative):
            output = destination / alias.relative_to(relative)
            output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(repo_root / "src" / source, output)
