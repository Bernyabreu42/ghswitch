"""Smoke tests for the Textual application lifecycle."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from textual.widgets import DataTable, Static

from ghswitch.gh import Account
from ghswitch.git import RepoContext
from ghswitch.tui.app import (
    ActiveAccountBar,
    ConfirmSwitchScreen,
    GhswitchApp,
    TopBar,
)


@pytest.mark.asyncio
async def test_app_mounts_with_no_accounts() -> None:
    with (
        patch("ghswitch.tui.app.gh.list_accounts", return_value=[]),
        patch("ghswitch.tui.app.gh.get_gh_version", return_value="gh version test"),
    ):
        app = GhswitchApp(theme="catppuccin-mocha")
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            assert app.query_one("#accounts", DataTable).row_count == 0
            assert app.query_one(TopBar) is not None
            assert "Command Center" in app.query_one("#top-left", Static).render().plain
            context = app.query_one(ActiveAccountBar).render().plain
            assert "Active Account:" in context
            assert f"Path:           {Path.cwd()}" in context
            actions = app.query_one("#top-right", Static).render().plain
            assert actions == "+ Add account  │  r Refresh  │  ? Help"
            assert not app.query("#filter-input")
            assert not app.query("#footer-hints")
            assert not app.query("#scope-tabs")
            assert not app.query("#preview-loading")


@pytest.mark.asyncio
async def test_help_and_account_list() -> None:
    accounts = [
        Account("github.com", "personal", True, "success", "keyring"),
        Account("github.com", "work", False, "success", "keyring"),
    ]
    with (
        patch(
            "ghswitch.tui.app.detect_repo",
            return_value=RepoContext(False, None, None, None, None, None),
        ),
        patch("ghswitch.tui.app.gh.list_accounts", return_value=accounts),
        patch("ghswitch.tui.app.gh.get_gh_version", return_value="gh version test"),
        patch("ghswitch.tui.app.gh.fetch_user_details", return_value={}),
    ):
        app = GhswitchApp(theme="catppuccin-mocha")
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            assert app.query_one("#accounts", DataTable).row_count == 2
            active = app.query_one(ActiveAccountBar).render().plain
            assert "Active Account:" in active
            assert "@personal" in active

            await pilot.press("?")
            await pilot.pause()
            assert len(app.screen_stack) == 2
            await pilot.press("escape")


@pytest.mark.asyncio
async def test_connect_account_header_action_runs_login_and_reloads() -> None:
    account = Account("github.com", "personal", True, "success", "keyring")
    with (
        patch(
            "ghswitch.tui.app.gh.list_accounts",
            side_effect=[[], [account]],
        ) as list_accounts,
        patch("ghswitch.tui.app.gh.get_gh_version", return_value="gh version test"),
        patch("ghswitch.tui.app.gh.fetch_user_details", return_value={}),
        patch("ghswitch.tui.app.gh.open_login_flow", return_value=0) as login,
    ):
        app = GhswitchApp(theme="catppuccin-mocha")
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.click("#top-right", offset=(2, 0))
            await app.workers.wait_for_complete()
            await pilot.pause()

            login.assert_called_once_with()
            assert list_accounts.call_count == 2
            assert app.query_one("#accounts", DataTable).row_count == 1
            assert "@personal" in app.query_one(ActiveAccountBar).render().plain


@pytest.mark.asyncio
async def test_clicking_inactive_account_prompts_and_switches() -> None:
    accounts = [
        Account("github.com", "active", True, "success", "keyring"),
        Account("github.com", "inactive", False, "success", "keyring"),
    ]
    with (
        patch(
            "ghswitch.tui.app.detect_repo",
            return_value=RepoContext(False, None, None, None, None, None),
        ),
        patch("ghswitch.tui.app.gh.list_accounts", return_value=accounts),
        patch("ghswitch.tui.app.gh.get_gh_version", return_value="gh version test"),
        patch("ghswitch.tui.app.gh.fetch_user_details", return_value={}),
        patch("ghswitch.tui.app.gh.switch_account") as switch_account,
    ):
        app = GhswitchApp(theme="catppuccin-mocha")
        async with app.run_test(size=(147, 40)) as pilot:
            await pilot.pause()
            await pilot.click("#accounts", offset=(5, 1))
            await pilot.pause()

            assert isinstance(app.screen, ConfirmSwitchScreen)
            assert app.screen.account.login == "inactive"

            await pilot.press("enter")
            await app.workers.wait_for_complete()
            await pilot.pause()

            switch_account.assert_called_once_with("github.com", "inactive")


@pytest.mark.asyncio
async def test_switch_refreshes_git_identity_used_by_next_confirmation() -> None:
    repo_before = RepoContext(
        True,
        Path("C:/work/starsisa-erp"),
        None,
        None,
        "Berny Abreu",
        "berny@example.com",
        "main",
    )
    repo_after = RepoContext(
        True,
        Path("C:/work/starsisa-erp"),
        None,
        None,
        "Starsisa",
        "Starsisa@users.noreply.github.com",
        "main",
    )
    accounts_before = [
        Account("github.com", "Bernyabreu42", True, "success", "keyring"),
        Account("github.com", "Starsisa", False, "success", "keyring"),
    ]
    accounts_after = [
        Account("github.com", "Starsisa", True, "success", "keyring"),
        Account("github.com", "Bernyabreu42", False, "success", "keyring"),
    ]
    with (
        patch(
            "ghswitch.tui.app.detect_repo",
            side_effect=[repo_before, repo_after],
        ) as detect_repo,
        patch(
            "ghswitch.tui.app.gh.list_accounts",
            side_effect=[accounts_before, accounts_after],
        ),
        patch("ghswitch.tui.app.gh.get_gh_version", return_value="gh version test"),
        patch(
            "ghswitch.tui.app.gh.fetch_user_details",
            side_effect=lambda login: {"name": login},
        ),
        patch("ghswitch.tui.app.gh.switch_account"),
        patch("ghswitch.git.set_local_identity") as set_local_identity,
    ):
        app = GhswitchApp(theme="catppuccin-mocha")
        async with app.run_test(size=(147, 40)) as pilot:
            app.details_cache["Starsisa"] = {
                "name": "Starsisa",
                "email": "Starsisa@users.noreply.github.com",
            }
            await pilot.click("#accounts", offset=(5, 1))
            await pilot.pause()
            assert isinstance(app.screen, ConfirmSwitchScreen)
            await pilot.press("enter")
            await app.workers.wait_for_complete()
            await pilot.pause()

            set_local_identity.assert_called_once_with(
                "Starsisa",
                "Starsisa@users.noreply.github.com",
                repo_before.root,
                scope="local",
            )
            assert detect_repo.call_count == 2
            assert app.repo.current_user_name == "Starsisa"
            assert (
                app.repo.current_user_email
                == "Starsisa@users.noreply.github.com"
            )

            next_confirmation = ConfirmSwitchScreen(
                accounts_after[1],
                app.repo,
            )
            assert next_confirmation.repo.current_user_name == "Starsisa"
            assert (
                next_confirmation.repo.current_user_email
                == "Starsisa@users.noreply.github.com"
            )


@pytest.mark.asyncio
async def test_repository_context_and_responsive_layout() -> None:
    repo = RepoContext(
        True,
        Path("C:/work/starsisa-erp"),
        "git@github.com:Starsisa/starsisa-erp.git",
        "Starsisa",
        "Berny Abreu",
        "berny@example.com",
        "main",
    )
    accounts = [Account("github.com", "Bernyabreu42", True, "success", "keyring")]
    with (
        patch("ghswitch.tui.app.detect_repo", return_value=repo),
        patch("ghswitch.tui.app.gh.list_accounts", return_value=accounts),
        patch("ghswitch.tui.app.gh.get_gh_version", return_value="gh version test"),
        patch("ghswitch.tui.app.gh.fetch_user_details", return_value={}),
    ):
        app = GhswitchApp(theme="catppuccin-mocha")
        async with app.run_test(size=(150, 40)) as pilot:
            await pilot.pause()
            context = app.query_one(ActiveAccountBar).render().plain
            assert "Starsisa/starsisa-erp" in context
            assert "branch main" in context

            await pilot.resize_terminal(120, 36)
            await pilot.pause()
            assert app.screen.has_class("medium")
            table = app.query_one("#accounts", DataTable)
            table_width = sum(column.width for column in table.ordered_columns)
            table_width += table.cell_padding * 6
            assert table_width <= app.query_one("#accounts-panel").size.width

            await pilot.resize_terminal(90, 36)
            await pilot.pause()
            assert app.screen.has_class("compact")
            assert app.query_one("#accounts-panel").size.width >= 88
            assert app.query_one("#preview").size.width >= 84


@pytest.mark.asyncio
async def test_repository_ownership_error_is_visible() -> None:
    blocked_repo = RepoContext(
        False,
        None,
        None,
        None,
        None,
        None,
        detection_error="blocked by Git ownership",
    )
    with (
        patch("ghswitch.tui.app.detect_repo", return_value=blocked_repo),
        patch("ghswitch.tui.app.gh.list_accounts", return_value=[]),
        patch("ghswitch.tui.app.gh.get_gh_version", return_value="gh version test"),
    ):
        app = GhswitchApp(theme="catppuccin-mocha")
        async with app.run_test(size=(120, 30)) as pilot:
            await pilot.pause()
            context = app.query_one(ActiveAccountBar).render().plain
            assert "Repository:     blocked by Git ownership" in context
