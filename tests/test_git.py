"""Tests for the git helper."""
from __future__ import annotations

from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

from ghswitch import git
from ghswitch.git import _parse_remote_owner


def test_parse_remote_owner_https() -> None:
    assert _parse_remote_owner("https://github.com/torvalds/linux.git") == "torvalds"


def test_parse_remote_owner_https_no_dotgit() -> None:
    assert _parse_remote_owner("https://github.com/cli/cli") == "cli"


def test_parse_remote_owner_ssh() -> None:
    assert _parse_remote_owner("git@github.com:torvalds/linux.git") == "torvalds"


def test_parse_remote_owner_ssh_protocol() -> None:
    assert _parse_remote_owner("ssh://git@github.com/cli/cli.git") == "cli"


def test_parse_remote_owner_ghe() -> None:
    assert _parse_remote_owner("git@ghe.acme.com:team/repo.git") == "team"


def test_parse_remote_owner_invalid() -> None:
    assert _parse_remote_owner("not a url") is None
    assert _parse_remote_owner("") is None


def test_resolve_git_uses_hermes_windows_install() -> None:
    expected = Path("C:/Users/Berny/AppData/Local/hermes/git/cmd/git.exe")
    with (
        patch.object(git.sys, "platform", "win32"),
        patch.object(git.shutil, "which", return_value=None),
        patch.dict(
            git.os.environ,
            {"LOCALAPPDATA": "C:/Users/Berny/AppData/Local"},
            clear=True,
        ),
        patch.object(Path, "is_file", side_effect=lambda: True),
    ):
        assert Path(git._resolve_git()) == expected


def test_detect_repo_is_safe_when_git_is_missing() -> None:
    with patch.object(git, "_resolve_git", side_effect=FileNotFoundError):
        context = git.detect_repo()

    assert context.in_repo is False
    assert context.root is None


def test_detect_repo_includes_repository_and_branch() -> None:
    results = [
        CompletedProcess([], 0, "C:/work/starsisa-erp\n", ""),
        CompletedProcess([], 0, "git@github.com:Starsisa/starsisa-erp.git\n", ""),
        CompletedProcess([], 0, "Berny Abreu\n", ""),
        CompletedProcess([], 0, "berny@example.com\n", ""),
        CompletedProcess([], 0, "main\n", ""),
    ]
    with patch.object(git, "_run_git", side_effect=results):
        context = git.detect_repo(Path("C:/work/starsisa-erp"))

    assert context.in_repo is True
    assert context.display == "Starsisa/starsisa-erp"
    assert context.current_branch == "main"


def test_detect_repo_reports_dubious_ownership() -> None:
    result = CompletedProcess(
        [],
        128,
        "",
        "fatal: detected dubious ownership in repository at 'C:/work/repo'",
    )
    with patch.object(git, "_run_git", return_value=result):
        context = git.detect_repo(Path("C:/work/repo"))

    assert context.in_repo is False
    assert context.detection_error == "blocked by Git ownership"
