"""Tests for the gh wrapper. Uses real gh CLI when available, mocks otherwise."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from ghswitch import gh


def test_resolve_gh_uses_standard_windows_install_path() -> None:
    expected = Path("C:/Program Files/GitHub CLI/gh.exe")
    with (
        patch.object(gh.sys, "platform", "win32"),
        patch.object(gh.shutil, "which", return_value=None),
        patch.dict(gh.os.environ, {"ProgramFiles": "C:/Program Files"}, clear=True),
        patch.object(Path, "is_file", return_value=True),
    ):
        assert Path(gh._resolve_gh()) == expected


def test_open_login_flow_uses_visible_windows_console() -> None:
    completed = subprocess.CompletedProcess([], 0)
    with (
        patch.object(gh.sys, "platform", "win32"),
        patch.object(gh, "_resolve_gh", return_value="gh.exe"),
        patch.object(gh.subprocess, "run", return_value=completed) as run,
    ):
        assert gh.open_login_flow() == 0

    command = run.call_args.args[0]
    assert command[:3] == ["gh.exe", "auth", "login"]
    assert "--web" in command
    assert run.call_args.kwargs["creationflags"] == subprocess.CREATE_NEW_CONSOLE


def _fake_status_output() -> str:
    """Sample output from `gh auth status --json hosts` (shape from gh 2.96.0)."""
    return json.dumps(
        {
            "hosts": {
                "github.com": [
                    {
                        "state": "success",
                        "active": True,
                        "host": "github.com",
                        "login": "Bernyabreu42",
                        "tokenSource": "keyring",
                        "scopes": "gist, read:org, repo, workflow",
                        "gitProtocol": "https",
                    }
                ]
            }
        }
    )


def test_parse_accounts_from_json() -> None:
    data = json.loads(_fake_status_output())
    accounts = gh._parse_accounts_from_json(data)
    assert len(accounts) == 1
    a = accounts[0]
    assert a.login == "Bernyabreu42"
    assert a.host == "github.com"
    assert a.active is True
    assert a.state == "success"
    assert a.scopes == ("gist", "read:org", "repo", "workflow")
    assert a.token_source == "keyring"
    assert a.git_protocol == "https"


def test_parse_accounts_multiple_hosts() -> None:
    data = json.loads(
        json.dumps(
            {
                "hosts": {
                    "github.com": [
                        {
                            "state": "success",
                            "active": True,
                            "host": "github.com",
                            "login": "personal",
                            "tokenSource": "keyring",
                            "scopes": "repo",
                            "gitProtocol": "https",
                        },
                        {
                            "state": "success",
                            "active": False,
                            "host": "github.com",
                            "login": "work",
                            "tokenSource": "keyring",
                            "scopes": "repo, read:org",
                            "gitProtocol": "https",
                        },
                    ],
                    "ghe.example.com": [
                        {
                            "state": "failed",
                            "active": False,
                            "host": "ghe.example.com",
                            "login": "expired",
                            "tokenSource": "plaintext",
                            "scopes": "",
                            "gitProtocol": "ssh",
                        }
                    ],
                }
            }
        )
    )
    accounts = gh._parse_accounts_from_json(data)
    assert len(accounts) == 3
    by_login = {a.login: a for a in accounts}
    assert by_login["personal"].active is True
    assert by_login["work"].active is False
    assert by_login["expired"].state == "failed"
    assert by_login["expired"].scopes == ()


def test_account_status_glyph() -> None:
    data = json.loads(_fake_status_output())
    a = gh._parse_accounts_from_json(data)[0]
    assert a.status_glyph == "●"  # active + success


def test_account_display_name() -> None:
    data = json.loads(_fake_status_output())
    a = gh._parse_accounts_from_json(data)[0]
    assert a.display_name == "@Bernyabreu42"


def test_parse_accounts_empty() -> None:
    accounts = gh._parse_accounts_from_json({"hosts": {}})
    assert accounts == []


@pytest.mark.skipif(not gh.is_gh_installed(), reason="gh CLI not installed")
def test_list_accounts_real() -> None:
    """If gh is installed and logged in, list_accounts should return >= 1."""
    try:
        accounts = gh.list_accounts()
    except RuntimeError as error:
        pytest.skip(f"gh CLI is installed but unavailable: {error}")
    assert len(accounts) >= 1
    assert all(a.login for a in accounts)
