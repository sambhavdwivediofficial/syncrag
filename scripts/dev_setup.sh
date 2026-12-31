#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

echo "syncrag dev setup starting in $REPO_ROOT"

if ! command -v python3 >/dev/null 2>&1; then
    echo "python3 was not found on PATH; install Python 3.10+ before continuing"
    exit 1
fi

if ! command -v cargo >/dev/null 2>&1; then
    echo "cargo was not found on PATH; install Rust via https://rustup.rs before continuing"
    exit 1
fi

echo "installing maturin"
python3 -m pip install --upgrade maturin

echo "building and installing the syncrag package"
maturin build --release
WHEEL_PATH=$(find target/wheels -name "syncrag-*.whl" | sort | tail -n 1)
if [ -z "$WHEEL_PATH" ]; then
    echo "no wheel was produced by maturin build"
    exit 1
fi
python3 -m pip install "$WHEEL_PATH" --force-reinstall

echo "installing development dependencies"
python3 -m pip install -e ".[dev]"

echo "installing pre-commit hooks"
python3 -m pip install pre-commit
pre-commit install

echo "running test suite"
pytest

echo "running cargo tests"
(cd rust && cargo test)

echo "dev setup complete"
