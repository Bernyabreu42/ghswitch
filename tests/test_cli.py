from __future__ import annotations

from unittest.mock import patch

from click.testing import CliRunner

from ghswitch.cli import main
from ghswitch.gh import Account
from ghswitch.git import RepoContext


def test_check_output_is_ascii_safe() -> None:
    accounts = [
        Account("github.com", "active", True, "success", "keyring"),
        Account("github.com", "ready", False, "success", "keyring"),
    ]
    no_repo = RepoContext(False, None, None, None, None, None)
    with (
        patch("ghswitch.cli.gh.is_gh_installed", return_value=True),
        patch("ghswitch.cli.gh.get_gh_version", return_value="gh version test"),
        patch("ghswitch.cli.gh.list_accounts", return_value=accounts),
        patch("ghswitch.cli.detect_repo", return_value=no_repo),
    ):
        result = CliRunner().invoke(main, ["--check"])

    assert result.exit_code == 0
    assert "[active] @active" in result.output
    assert "[ready] @ready" in result.output
    result.output.encode("ascii")
