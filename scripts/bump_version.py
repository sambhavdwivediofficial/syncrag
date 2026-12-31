from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
PYPROJECT_PATH = REPO_ROOT / "pyproject.toml"
CARGO_TOML_PATH = REPO_ROOT / "rust" / "Cargo.toml"
CHANGELOG_PATH = REPO_ROOT / "CHANGELOG.md"

_SEMVER_PATTERN = re.compile(r"^\d+\.\d+\.\d+$")


def _read_current_version() -> str:
    text = PYPROJECT_PATH.read_text()
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, flags=re.MULTILINE)
    if match is None:
        raise RuntimeError(f"could not find a version field in {PYPROJECT_PATH}")
    return match.group(1)


def _write_version(path: Path, new_version: str) -> None:
    text = path.read_text()
    updated, count = re.subn(
        r'^version\s*=\s*"[^"]+"',
        f'version = "{new_version}"',
        text,
        count=1,
        flags=re.MULTILINE,
    )
    if count == 0:
        raise RuntimeError(f"could not find a version field to update in {path}")
    path.write_text(updated)


def _insert_changelog_entry(new_version: str) -> None:
    text = CHANGELOG_PATH.read_text()
    marker = "## [Unreleased]"
    if marker not in text:
        raise RuntimeError(f"could not find '{marker}' in {CHANGELOG_PATH}")

    replacement = f"{marker}\n\n## [{new_version}]"
    updated = text.replace(marker, replacement, 1)
    CHANGELOG_PATH.write_text(updated)


def bump(new_version: str) -> None:
    if not _SEMVER_PATTERN.match(new_version):
        raise ValueError(
            f"version must be in MAJOR.MINOR.PATCH form, got '{new_version}'"
        )

    current = _read_current_version()
    if current == new_version:
        raise ValueError(f"version is already {new_version}")

    _write_version(PYPROJECT_PATH, new_version)
    _write_version(CARGO_TOML_PATH, new_version)
    _insert_changelog_entry(new_version)

    print(f"bumped version: {current} -> {new_version}")
    print(f"updated: {PYPROJECT_PATH}")
    print(f"updated: {CARGO_TOML_PATH}")
    print(f"updated: {CHANGELOG_PATH} (added '## [{new_version}]' section)")
    print("remember to fill in the changelog entry before committing")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bump the syncrag version everywhere it appears.")
    parser.add_argument("new_version", help="new version in MAJOR.MINOR.PATCH form")
    args = parser.parse_args(argv)

    try:
        bump(args.new_version)
    except (ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
