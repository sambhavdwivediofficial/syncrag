from __future__ import annotations

from pathlib import Path

import pytest

from syncrag.cli import build_parser, main


def test_parser_requires_a_subcommand() -> None:
    parser = build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args([])


def test_sync_subcommand_parses_path() -> None:
    parser = build_parser()
    args = parser.parse_args(["sync", "/some/path"])
    assert args.command == "sync"
    assert args.path == "/some/path"


def test_query_subcommand_parses_path_and_text() -> None:
    parser = build_parser()
    args = parser.parse_args(["query", "/some/path", "what is this about"])
    assert args.command == "query"
    assert args.path == "/some/path"
    assert args.text == "what is this about"
    assert args.top_k is None


def test_query_subcommand_accepts_top_k_override() -> None:
    parser = build_parser()
    args = parser.parse_args(["query", "/some/path", "text", "--top-k", "10"])
    assert args.top_k == 10


def test_status_subcommand_parses_path() -> None:
    parser = build_parser()
    args = parser.parse_args(["status", "/some/path"])
    assert args.command == "status"
    assert args.path == "/some/path"


def test_main_on_missing_index_prints_error_and_returns_nonzero(
    tmp_path: Path, capsys
) -> None:
    empty_dir = tmp_path / "no_index_here"
    empty_dir.mkdir()

    exit_code = main(["status", str(empty_dir)])

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "error:" in captured.err
