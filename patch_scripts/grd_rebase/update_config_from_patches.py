#!/usr/bin/env python3
# Copyright (c) 2026 Alex313031 and gz83.
"""Refresh derived GRD rebase config from the current patch series.

This script intentionally updates only configuration that can be derived from
patch structure:

* feature_patch_message_ownership.csv
* file_allowlist.csv

Reviewed message exceptions and external XTB additions remain manually owned.
"""

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
from typing import Iterable

REPO_ROOT = Path(__file__).resolve().parents[2]

GRD_SUFFIXES = (".grd", ".grdp")
MESSAGE_OPEN_RE = re.compile(r"<message\b")
DIFF_RE = re.compile(r"^diff --git a/(.+?) b/(.+)$")
SERIES_CONDITION_RE = re.compile(r"^\[[^\]]+\]\s+")


@dataclass(frozen=True, order=True)
class PatchFileChange:
    patch_path: str
    chromium_path: str
    message_ids: tuple[str, ...]


def normalize_path(value: str | Path) -> str:
    return str(value).replace("\\", "/").strip()


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        return list(reader.fieldnames or []), list(reader)


def write_csv(path: Path, fieldnames: list[str], rows: Iterable[dict[str, str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=fieldnames,
            lineterminator="\n",
            quoting=csv.QUOTE_ALL,
        )
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})


def parse_series(series_path: Path) -> list[str]:
    patch_paths: list[str] = []
    seen: set[str] = set()
    for raw_line in series_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        line = SERIES_CONDITION_RE.sub("", line).strip()
        if ":" in line:
            line = line.split(":", 1)[1].strip()
        if not line.endswith(".patch"):
            continue
        patch_path = normalize_path(line)
        if patch_path not in seen:
            patch_paths.append(patch_path)
            seen.add(patch_path)
    return patch_paths


def extract_patch_changes(repo_root: Path, patch_paths: Iterable[str], source_root: Path | None = None) -> list[PatchFileChange]:
    changes: list[PatchFileChange] = []
    for patch_path in patch_paths:
        full_path = repo_root / patch_path
        if not full_path.is_file():
            raise FileNotFoundError(f"series patch is missing: {patch_path}")
        changes.extend(extract_one_patch(full_path, patch_path, source_root))
    return sorted(changes)


def extract_one_patch(full_path: Path, patch_path: str, source_root: Path | None = None) -> list[PatchFileChange]:
    changes: list[PatchFileChange] = []
    chromium_path = ""
    lines: list[str] = []

    def finish() -> None:
        if chromium_path:
            changes.append(PatchFileChange(
                patch_path, chromium_path,
                tuple(sorted(extract_message_ids_from_diff(
                    lines, source_root / chromium_path if source_root else None,
                    context=f"{patch_path}:{chromium_path}",
                ))),
            ))

    with full_path.open(encoding="utf-8", errors="replace") as stream:
        for raw_line in stream:
            line = raw_line.rstrip("\r\n")
            match = DIFF_RE.match(line)
            if match:
                finish()
                name = normalize_path(match.group(2))
                chromium_path = name if name.endswith(GRD_SUFFIXES) else ""
                lines = []
            if chromium_path:
                lines.append(line)
    finish()
    return changes


def validate_config_coverage(
    changes: list[PatchFileChange],
    file_rows: list[dict[str, str]],
    feature_rows: list[dict[str, str]],
) -> None:
    """Require current patch declarations to have reviewed config entries."""
    expected = {(c.patch_path, c.chromium_path, name) for c in changes for name in c.message_ids}
    recorded = {(r["patch_path"], r["chromium_path"], r["message_id"])
                for r in feature_rows if r["patch_path"].startswith("other/")}
    files = {r["chromium_path"]: r for r in file_rows}
    missing_files = sorted({c.chromium_path for c in changes
                            if c.chromium_path not in files
                            or files[c.chromium_path].get("from_patch", "").lower() != "true"})
    if expected != recorded or missing_files:
        raise ValueError(
            "GRD patch config is stale: "
            f"missing ownership {sorted(expected - recorded)}, "
            f"obsolete ownership {sorted(recorded - expected)}, "
            f"missing patch file registrations {missing_files}. "
            "Run update_config_from_patches.py and review the translation strategies."
        )


XML_TOKEN_RE = re.compile(r"<!--.*?-->|<(?:[^>\"']|\"[^\"]*\"|'[^']*')*>|[^<]+|<", re.DOTALL)
MESSAGE_BLOCK_RE = re.compile(r"<message\b(?:[^>\"']|\"[^\"]*\"|'[^']*')*>.*?</message\s*>", re.DOTALL)


def _hunk_side(lines, sign):
    parts, changed, offset = [], [], 0
    for line in lines:
        if line[0] not in (" ", sign):
            continue
        text = line[1:] + "\n"
        parts.append(text)
        if line[0] == sign:
            changed.append((offset, offset + len(text)))
        offset += len(text)
    return "".join(parts), changed


def _scan_message_fragments(text, changed):
    """Associate changed tokens with message tags, including multiline tags."""
    names, touched = set(), set()
    current = None
    needs_context = False
    for token in XML_TOKEN_RE.finditer(text):
        value = token[0]
        if value.startswith("<!--"):
            continue
        edited = any(start < token.end() and end > token.start() for start, end in changed)
        if MESSAGE_OPEN_RE.match(value):
            opening = ET.fromstring(value if value.endswith("/>") else value + "</message>")
            current = opening.get("name")
            if not current:
                raise ValueError("GRD patch message tag has no name attribute")
            names.add(current)
        if edited:
            if current:
                touched.add(current)
            elif (value.strip() and not value.startswith("<")) or re.match(r"</?(?:message|ph)\b", value) or value == "<":
                needs_context = True
        if value.startswith("</message"):
            current = None
    return names, touched, needs_context


def _messages_in_document(text):
    # A partial context fallback must be based on a complete, valid resource.
    ET.fromstring(text)
    messages = {}
    for block in MESSAGE_BLOCK_RE.finditer(re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)):
        name = ET.fromstring(block[0]).attrib["name"]
        messages.setdefault(name, []).append(block[0])
    return {name: sorted(blocks) for name, blocks in messages.items()}


def _resolve_partial_hunk(before, after, source_path, context):
    if source_path is None or not source_path.is_file():
        raise ValueError(f"{context}: partial message hunk needs full GRD context; "
                         "pass --source-root or refresh the patch with more context")
    source = source_path.read_text(encoding="utf-8")
    # Prefer the more informative side for pure insertions/deletions. The
    # shorter side may be just a closing tag repeated throughout the file.
    sides = sorted(((before, after, True), (after, before, False)),
                   key=lambda side: len(side[0]), reverse=True)
    for needle, replacement, is_before in sides:
        if not needle:
            continue
        results = set()
        offset = 0
        while (offset := source.find(needle, offset)) >= 0:
            other = source[:offset] + replacement + source[offset + len(needle):]
            old = _messages_in_document(source if is_before else other)
            new = _messages_in_document(other if is_before else source)
            results.add(frozenset(name for name in new if new[name] != old.get(name)))
            offset += len(needle)
        if len(results) == 1:
            return set(results.pop())
        if results:
            break
    raise ValueError(f"{context}: cannot unambiguously resolve partial message hunk "
                     f"against {source_path}; provide the matching resource or more patch context")


def extract_message_ids_from_diff(diff_lines: list[str], source_path: Path | None = None,
                                  *, context="GRD patch") -> set[str]:
    """Read both sides of hunks; never silently accept unowned message edits."""
    hunks = []
    current = None
    for line in diff_lines:
        if line.startswith("@@ "):
            current = []
            hunks.append(current)
        elif current is not None and line and line[0] in " +-":
            current.append(line)
    message_ids = set()
    for hunk in hunks:
        before, removed = _hunk_side(hunk, "-")
        after, added = _hunk_side(hunk, "+")
        _, old_touched, old_partial = _scan_message_fragments(before, removed)
        new_names, new_touched, new_partial = _scan_message_fragments(after, added)
        if old_partial or new_partial:
            message_ids.update(_resolve_partial_hunk(before, after, source_path, context))
        else:
            # Completely removed declarations no longer require translation ownership.
            message_ids.update(new_touched | (old_touched & new_names))
    return message_ids


def update_feature_ownership(
    config_dir: Path,
    changes: list[PatchFileChange],
    *, write: bool = True,
) -> tuple[int, int]:
    path = config_dir / "feature_patch_message_ownership.csv"
    fieldnames, rows = read_csv(path)
    detected_keys = {
        (change.patch_path, change.chromium_path, message_id)
        for change in changes
        for message_id in change.message_ids
    }
    kept_rows: list[dict[str, str]] = []
    existing_keys: set[tuple[str, str, str]] = set()
    removed = 0

    for row in rows:
        patch_path = row.get("patch_path", "").strip()
        chromium_path = row.get("chromium_path", "").strip()
        message_id = row.get("message_id", "").strip()
        if not patch_path.startswith("other/"):
            kept_rows.append(row)
            continue
        key = (patch_path, chromium_path, message_id)
        if key in detected_keys:
            kept_rows.append(row)
            existing_keys.add(key)
            continue
        removed += 1

    added_rows: list[dict[str, str]] = []
    for key in sorted(detected_keys - existing_keys):
        patch_path, chromium_path, message_id = key
        added_rows.append(
            {
                "patch_path": patch_path,
                "chromium_path": chromium_path,
                "message_id": message_id,
                "ownership": "feature_patch",
                "destination": "keep_in_feature_patch",
                "translation_strategy": "english_source_fallback",
                "notes": (
                    "Auto-detected from current patch series; review "
                    "translation strategy before relying on localized output."
                ),
            }
        )

    merged = sorted(
        kept_rows + added_rows,
        key=lambda row: (
            row.get("patch_path", "").strip(),
            row.get("chromium_path", "").strip(),
            row.get("message_id", "").strip(),
        ),
    )
    if write:
        write_csv(path, fieldnames, merged)
    return len(added_rows), removed


def update_file_allowlist(
    config_dir: Path,
    changes: list[PatchFileChange],
    *, write: bool = True,
) -> int:
    path = config_dir / "file_allowlist.csv"
    fieldnames, rows = read_csv(path)
    by_path = {row.get("chromium_path", "").strip(): row for row in rows}
    patch_files = sorted({change.chromium_path for change in changes})
    added = 0

    for chromium_path in patch_files:
        changes_for_file = [change for change in changes if change.chromium_path == chromium_path]
        has_message_change = any(change.message_ids for change in changes_for_file)
        role = "feature_patch_messages" if has_message_change else "structural_resource"
        if chromium_path in by_path:
            row = by_path[chromium_path]
            row["from_patch"] = "True"
            if not row.get("role", "").strip():
                row["role"] = role
            continue
        by_path[chromium_path] = {
            "chromium_path": chromium_path,
            "from_overlay": "False",
            "from_patch": "True",
            "role": role,
            "notes": "Auto-detected from current patch series.",
        }
        added += 1

    existing_paths = {row.get("chromium_path", "").strip() for row in rows}
    merged = rows + [
        by_path[path]
        for path in patch_files
        if path not in existing_paths
    ]
    if write:
        write_csv(path, fieldnames, merged)
    return added


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Update low-risk GRD rebase config from patch series.",
    )
    parser.add_argument("--thorium-root", type=Path, default=REPO_ROOT)
    parser.add_argument("--source-root", type=Path,
                        help="Chromium resources before/after patches, for resolving partial message hunks.")
    parser.add_argument(
        "--series",
        type=Path,
        default=REPO_ROOT / "patch_scripts" / "series" / "series",
    )
    parser.add_argument(
        "--config-dir",
        type=Path,
        default=REPO_ROOT / "patch_scripts" / "grd_rebase" / "config",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Write reports only; leave config CSV files unchanged.",
    )
    mode.add_argument(
        "--check", action="store_true",
        help="Check current patch coverage without writing config; fail on missing or obsolete entries.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    thorium_root = args.thorium_root.resolve()
    config_dir = args.config_dir.resolve()

    patch_paths = parse_series(args.series.resolve())
    changes = extract_patch_changes(thorium_root, patch_paths, args.source_root)

    if args.check:
        _, feature_rows = read_csv(config_dir / "feature_patch_message_ownership.csv")
        _, file_rows = read_csv(config_dir / "file_allowlist.csv")
        validate_config_coverage(changes, file_rows, feature_rows)
        print("checked: GRD patch ownership and file registrations are current")
        return 0

    feature_added, feature_removed = update_feature_ownership(
        config_dir, changes, write=not args.dry_run
    )
    file_added = update_file_allowlist(config_dir, changes, write=not args.dry_run)

    mode = "dry-run" if args.dry_run else "write"
    print(
        f"{mode}: feature ownership +{feature_added}/-{feature_removed}; "
        f"file allowlist +{file_added}"
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, ET.ParseError) as error:
        sys.exit(f"error: {error}")
