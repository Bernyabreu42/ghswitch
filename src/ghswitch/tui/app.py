"""Main Textual app for ghswitch."""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from rich.text import Text
from textual import events
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import DataTable, Static

from ghswitch import __version__, gh
from ghswitch.git import RepoContext, detect_repo

if TYPE_CHECKING:
    from ghswitch.gh import Account


# Catppuccin Mocha palette (hex, valid in Rich markup)
COLORS = {
    "subtext1": "#bac2de",
    "overlay0": "#6c7086",
    "mauve": "#cba6f7",
    "lavender": "#b4befe",
    "blue": "#89b4fa",
    "sapphire": "#74c7ec",
    "green": "#a6e3a1",
    "yellow": "#f9e2af",
    "peach": "#fab387",
    "red": "#f38ba8",
    "maroon": "#eba0ac",
    "base": "#1e1e2e",
    "mantle": "#181825",
    "surface0": "#313244",
    "surface1": "#45475a",
}


# ---------------------------------------------------------------------------
# Widgets
# ---------------------------------------------------------------------------


class TopBar(Static):
    """Command-center chrome with its primary actions."""

    def __init__(self) -> None:
        super().__init__(id="top-bar")

    def compose(self) -> ComposeResult:
        yield Static(
            f"[bold #89b4fa]ghswitch[/bold #89b4fa]"
            "  [#6c7086]│[/#6c7086]  "
            "[bold #cdd6f4]Command Center[/bold #cdd6f4]"
            "  [#6c7086]│[/#6c7086]  "
            f"[#9399b2]v{__version__}[/#9399b2]",
            id="top-left",
            markup=True,
        )
        yield Static(
            "[@click=app.new_account]"
            "[bold #a6e3a1]+ Add account[/bold #a6e3a1][/]"
            "  [#6c7086]│[/#6c7086]  "
            "[@click=app.refresh_all]"
            "[#cdd6f4]r Refresh[/#cdd6f4][/]"
            "  [#6c7086]│[/#6c7086]  "
            "[@click=app.help]"
            "[#cdd6f4]? Help[/#cdd6f4][/]",
            id="top-right",
            markup=True,
        )


class ActiveAccountBar(Static):
    """Prominent active-account and working-repository statement."""

    def __init__(self) -> None:
        super().__init__(id="active-account", markup=True)
        self._active_login: str | None = None
        self._host = "github.com"
        self._repo = RepoContext(False, None, None, None, None, None)
        self._working_path = Path.cwd()

    def set_accounts(self, accounts: list[Account]) -> None:
        active = next((account for account in accounts if account.active), None)
        self._active_login = active.login if active else None
        self._host = active.host if active else "github.com"
        self.refresh()

    def set_repo(self, repo: RepoContext) -> None:
        self._repo = repo
        self.refresh()

    def set_working_path(self, path: Path) -> None:
        self._working_path = path
        self.refresh()

    def render(self) -> Text:
        content = Text()
        if self._active_login:
            content.append_text(Text.from_markup(
                "[bold #cdd6f4]Active Account:[/bold #cdd6f4]  "
                f"[bold #89b4fa]@{self._active_login}[/bold #89b4fa]"
                "  [bold #cdd6f4]on[/bold #cdd6f4]  "
                f"[bold #89b4fa]{self._host}[/bold #89b4fa]"
            ))
        else:
            content.append_text(Text.from_markup(
                "[bold #cdd6f4]Active Account:[/bold #cdd6f4]  "
                "[bold #f9e2af]none[/bold #f9e2af]"
            ))

        content.append("\n")
        if self._repo.in_repo:
            content.append_text(Text.from_markup(
                "[#7f849c]Repository:[/#7f849c]     "
                f"[bold #cba6f7]{self._repo.display}[/bold #cba6f7]"
            ))
            if self._repo.current_branch:
                content.append_text(Text.from_markup(
                    "  [#6c7086]•[/#6c7086]  "
                    f"[#bac2de]branch[/#bac2de] "
                    f"[bold #cdd6f4]{self._repo.current_branch}[/bold #cdd6f4]"
                ))
        elif self._repo.detection_error:
            content.append_text(Text.from_markup(
                "[#7f849c]Repository:[/#7f849c]     "
                f"[bold #f38ba8]{self._repo.detection_error}[/bold #f38ba8]"
            ))
        else:
            content.append_text(Text.from_markup(
                "[#7f849c]Repository:[/#7f849c]     "
                "[#f9e2af]not detected in this directory[/#f9e2af]"
            ))
        content.append("\n")
        content.append("Path:", style="#7f849c")
        content.append("           ")
        content.append(str(self._working_path), style="#bac2de")
        content.no_wrap = True
        content.overflow = "ellipsis"
        return content


class AccountRow:
    """Render helper for the three account table cells."""

    def __init__(self, account: Account) -> None:
        self.account = account

    def render_cells(self) -> tuple[Text, Text, Text]:
        a = self.account
        account = Text()
        account.append("▸  ", style="#b4befe")
        account.append(f"@{a.login}", style="bold #ffffff")
        host = Text(a.host, style="#a6adc8")
        status = Text()
        if a.active:
            status.append("● active", style="bold #a6e3a1")
        elif a.state != "success":
            status.append("✕ expired", style="bold #f38ba8")
        else:
            status.append("○ ready", style="#bac2de")
        return account, host, status


class AccountTable(DataTable):
    """DataTable that activates a row on the first mouse click."""

    async def _on_click(self, event: events.Click) -> None:
        previous_row = self.cursor_row
        await super()._on_click(event)
        clicked_row = event.style.meta.get("row")
        if (
            isinstance(clicked_row, int)
            and clicked_row >= 0
            and clicked_row != previous_row
            and clicked_row < self.row_count
        ):
            self._post_selected_message()


class AccountListPanel(Static):
    """Master pane with a structured account table."""

    def __init__(self) -> None:
        super().__init__(id="accounts-panel")

    def compose(self) -> ComposeResult:
        with Horizontal(id="account-columns"):
            yield Static("ACCOUNT", classes="account-column account-name-column")
            yield Static("HOST", classes="account-column account-host-column")
            yield Static("STATUS", classes="account-column account-status-column")
        yield AccountTable(
            id="accounts",
            cursor_type="row",
            show_header=False,
            show_row_labels=False,
            zebra_stripes=False,
        )
        yield Static("[#6c7086]0 accounts[/#6c7086]", id="account-count", markup=True)

    def on_mount(self) -> None:
        table = self.query_one("#accounts", DataTable)
        table.cell_padding = 1
        table.add_column("ACCOUNT", key="account", width=49)
        table.add_column("HOST", key="host", width=24)
        table.add_column("STATUS", key="status", width=12)
        self.call_after_refresh(self.fit_columns)

    def on_resize(self, event: events.Resize) -> None:
        self.fit_columns(event.size.width)

    def fit_columns(self, panel_width: int | None = None) -> None:
        """Keep all three columns visible at the current panel width."""
        table = self.query_one("#accounts", DataTable)
        width = panel_width if panel_width is not None else self.size.width
        # Reserve one cell for the panel divider in addition to cell padding.
        usable = max(width - (table.cell_padding * 6) - 1, 30)
        status_width = 9
        remaining = max(usable - status_width, 21)
        account_width = max(17, round(remaining * 0.67))
        host_width = max(10, usable - account_width - status_width)
        widths = (account_width, host_width, status_width)
        for column, width in zip(table.ordered_columns, widths, strict=True):
            column.width = width
        table.refresh(layout=True)

    def set_counter(
        self, shown: int, total: int, filter_query: str = ""
    ) -> None:
        noun = "account" if shown == 1 else "accounts"
        if filter_query:
            counter = f"{shown} of {total} {noun}"
        else:
            counter = f"{shown} {noun}"
        self.query_one("#account-count", Static).update(
            Text.from_markup(f"[#6c7086]{counter}[/#6c7086]")
        )


class PreviewPanel(Static):
    """Detail pane for the highlighted account."""

    def __init__(self) -> None:
        super().__init__(id="preview", markup=True)
        self._account: Account | None = None
        self._details: dict | None = None
        self._compact = False

    def compose(self) -> ComposeResult:
        yield Static(
            "[#6c7086]Select an account to see details[/#6c7086]",
            id="preview-body",
        )

    def show(self, account: Account | None, details: dict | None) -> None:
        self._account = account
        self._details = details
        self._refresh()

    def set_compact(self, compact: bool) -> None:
        if compact != self._compact:
            self._compact = compact
            if self.is_mounted:
                self._refresh()

    def _refresh(self) -> None:
        from rich.text import Text as RichText

        body = self.query_one("#preview-body", Static)
        separator = "──────────────────────" if self._compact else "──────────────────────────────────────────"

        if not self._account:
            body.update(
                RichText.from_markup(
                    "[bold #cba6f7]IDENTITY[/bold #cba6f7]  "
                    f"[#45475a]{separator}[/#45475a]\n\n"
                    "[#6c7086]Select an account to view its identity and connection.[/#6c7086]"
                )
            )
            return

        a = self._account
        d = self._details or {}
        name = d.get("name") or a.login
        repos = d.get("public_repos", "—")
        followers = d.get("followers", "—")
        url = d.get("html_url") or f"https://{a.host}/{a.login}"

        if a.state != "success":
            status = "[bold #f38ba8]expired  •  invalid[/bold #f38ba8]"
            token = "[bold #f38ba8]✕ Authentication required[/bold #f38ba8]"
        elif a.active:
            status = "[bold #a6e3a1]active  •  verified[/bold #a6e3a1]"
            token = "[#a6e3a1]✓[/#a6e3a1] [#cdd6f4]Authenticated[/#cdd6f4]"
        else:
            status = "[#bac2de]ready  •  verified[/#bac2de]"
            token = "[#a6e3a1]✓[/#a6e3a1] [#cdd6f4]Authenticated[/#cdd6f4]"

        identity = [
            "[bold #cba6f7]IDENTITY[/bold #cba6f7]  "
            f"[#45475a]{separator}[/#45475a]",
            "",
            f"[#7f849c]Login[/#7f849c]           [#cdd6f4]@{a.login}[/#cdd6f4]",
            f"[#7f849c]Name[/#7f849c]            [#cdd6f4]{name}[/#cdd6f4]",
        ]
        connection = [
            "[bold #cba6f7]CONNECTION[/bold #cba6f7]  "
            f"[#45475a]{separator}[/#45475a]",
            "",
            f"[#7f849c]Host[/#7f849c]            [#cdd6f4]{a.host}[/#cdd6f4]",
            f"[#7f849c]Status[/#7f849c]          {status}",
            f"[#7f849c]Token[/#7f849c]           {token}",
        ]
        profile = [
            "[bold #cba6f7]PROFILE[/bold #cba6f7]  "
            f"[#45475a]{separator}[/#45475a]",
            "",
            f"[#7f849c]Public repos[/#7f849c]    [#cdd6f4]{repos}[/#cdd6f4]",
            f"[#7f849c]Followers[/#7f849c]       [#cdd6f4]{followers}[/#cdd6f4]",
            f"[#7f849c]URL[/#7f849c]             [#89b4fa]{url}[/#89b4fa]",
        ]
        scopes = [
            f"[bold #cba6f7]SCOPES[/bold #cba6f7] [bold #cdd6f4]({len(a.scopes)})[/bold #cdd6f4]  "
            f"[#45475a]{separator}[/#45475a]",
            "",
        ]
        if a.scopes:
            if self._compact:
                joined_scopes = "  /  ".join(a.scopes)
                scopes.append(f"[#cba6f7]•[/#cba6f7] [#cdd6f4]{joined_scopes}[/#cdd6f4]")
            else:
                scopes.extend(
                    f"[#cba6f7]•[/#cba6f7]  [#cdd6f4]{scope}[/#cdd6f4]"
                    for scope in a.scopes
                )
        else:
            scopes.append("[#6c7086]No scopes reported[/#6c7086]")

        gap = [""] if self._compact else ["", ""]
        lines = identity + gap + connection + gap + profile + gap + scopes
        body.update(RichText.from_markup("\n".join(lines)))


class StatusBar(Static):
    """Invisible notification bridge retained for application messages."""

    def __init__(self) -> None:
        super().__init__(id="status-bar")
        self._context_text: str = ""
        self._last_message: str = ""
        self._last_kind: str = "info"

    def set_context(self, text: str) -> None:
        """Retain diagnostic context without adding persistent chrome."""
        self._context_text = text

    def flash(self, text: str, kind: str = "info") -> None:
        """Retain operational feedback without adding visual overlays."""
        self._last_message = text
        self._last_kind = kind

    def set_message(self, text: str, kind: str = "info") -> None:
        """Compatibility alias used by account operations."""
        self.flash(text, kind)


# ---------------------------------------------------------------------------
# Main App
# ---------------------------------------------------------------------------


class GhswitchApp(App):
    """Multi-account GitHub TUI."""

    CSS = """
    Screen {
        layout: vertical;
        background: #121625;
        color: #cdd6f4;
    }

    #top-bar {
        layout: horizontal;
        height: 2;
        background: #121625;
        padding: 0 2;
        border-bottom: solid #45475a;
    }

    #top-left, #top-right {
        height: 100%;
        content-align: left middle;
    }

    #top-left {
        width: 1fr;
    }

    #top-right {
        width: auto;
        content-align: right middle;
    }

    #active-account {
        height: 4;
        padding: 0 2;
        background: #121625;
        content-align: left middle;
        border-bottom: solid #45475a;
    }

    #main {
        height: 1fr;
        width: 100%;
        background: #121625;
    }

    #accounts-panel {
        width: 51%;
        height: 100%;
        padding: 0;
        background: #121625;
        border-right: solid #45475a;
    }

    #account-columns {
        height: 2;
        padding: 0 4;
        background: #121625;
        border-bottom: solid #45475a;
    }

    .account-column {
        height: 100%;
        content-align: left middle;
        color: #cba6f7;
        text-style: bold;
    }

    .account-name-column {
        width: 57%;
    }

    .account-host-column {
        width: 31%;
    }

    .account-status-column {
        width: 12%;
    }

    #accounts {
        height: 1fr;
        border: none;
        padding: 0;
        background: #121625;
        scrollbar-size-horizontal: 0;
    }

    #accounts:focus {
        border: none;
        background-tint: transparent;
    }

    #accounts > .datatable--cursor,
    #accounts:focus > .datatable--cursor {
        color: #ffffff;
        background: #1f2a52;
        text-style: none;
    }

    #accounts > .datatable--hover {
        background: #1a2035;
    }

    #account-count {
        height: 2;
        padding: 0 5;
        background: #121625;
        content-align: left middle;
    }

    #preview {
        width: 1fr;
        height: 100%;
        padding: 0 4;
        background: #121625;
    }

    #status-bar {
        display: none;
    }

    Screen.medium #preview {
        padding: 0 2;
    }

    Screen.compact #main {
        layout: vertical;
    }

    Screen.compact #accounts-panel {
        width: 100%;
        height: 5;
        border-right: none;
        border-bottom: solid #45475a;
    }

    Screen.compact #account-columns {
        padding: 0 2;
    }

    Screen.compact #account-count {
        display: none;
    }

    Screen.compact #preview {
        width: 100%;
        height: 1fr;
        padding: 1 2;
        overflow-y: auto;
    }
    """

    TITLE = "ghswitch"
    SUB_TITLE = f"multi-account GitHub TUI · v{__version__}"

    BINDINGS = [
        Binding("q,ctrl+c", "quit", "Quit", priority=True),
        Binding("?", "help", "Help"),
        Binding("up", "cursor_up", "↑", show=False),
        Binding("down", "cursor_down", "↓", show=False),
        Binding("k", "cursor_up", "↑", show=False),
        Binding("j", "cursor_down", "↓", show=False),
        Binding("home,g", "cursor_top", "Top", show=False),
        Binding("end,G", "cursor_bottom", "Bottom", show=False),
        Binding("enter", "switch", "Switch"),
        Binding("n", "new_account", "Connect"),
        Binding("r", "refresh_all", "Sync"),
        Binding("R", "refresh_all", "Sync", show=False),
        Binding("ctrl+t", "app.toggle_theme", "Theme", show=False),
    ]

    def __init__(self, theme: str = "catppuccin-mocha") -> None:
        super().__init__()
        self.accounts: list[Account] = []
        self.filtered: list[Account] = []
        self.details_cache: dict[str, dict] = {}
        self.repo = detect_repo()
        self.working_path = Path.cwd()
        self._initial_theme = theme
        self._announce_next_load = False

    def compose(self) -> ComposeResult:
        yield TopBar()
        yield ActiveAccountBar()
        with Horizontal(id="main"):
            yield AccountListPanel()
            yield PreviewPanel()
        yield StatusBar()

    # -- Lifecycle ---------------------------------------------------------

    def on_mount(self) -> None:
        self.theme = self._initial_theme
        self.query_one(ActiveAccountBar).set_repo(self.repo)
        self.query_one(ActiveAccountBar).set_working_path(self.working_path)
        self._initial_status()
        # Focus the account list so arrow keys work immediately
        self.query_one("#accounts", DataTable).focus()
        # Load accounts synchronously on first mount so the list is populated
        # before the user can interact. Subsequent refreshes go through workers.
        self._load_accounts_sync()
        self._set_responsive_mode(self.size.width)

    def on_resize(self, event: events.Resize) -> None:
        if self.is_mounted:
            self._set_responsive_mode(event.size.width)

    def _set_responsive_mode(self, width: int) -> None:
        screen = self.screen
        screen.remove_class("medium", "compact")
        if width < 100:
            screen.add_class("compact")
        elif width < 140:
            screen.add_class("medium")
        self.query_one(PreviewPanel).set_compact(width < 140)
        self.call_after_refresh(self.query_one(AccountListPanel).fit_columns)

    def _initial_status(self) -> None:
        parts = [gh.get_gh_version()]
        if self.repo.in_repo:
            parts.append(f"repo: {self.repo.display}")
        else:
            parts.append("no repository context")
        self.query_one(StatusBar).set_context("  ·  ".join(parts))

    def _refresh_repo_context(self) -> None:
        """Reload repository metadata and immediately update visible context."""
        self.repo = detect_repo()
        self.working_path = Path.cwd()
        active_bar = self.query_one(ActiveAccountBar)
        active_bar.set_repo(self.repo)
        active_bar.set_working_path(self.working_path)
        self._initial_status()

    # -- Data loading ------------------------------------------------------

    def _load_accounts_sync(self) -> None:
        """First load: synchronous, populates the list before the user sees it."""
        try:
            accounts = gh.list_accounts()
        except Exception as e:
            self.query_one(StatusBar).set_message(f"Error: {e}", "error")
            return
        self._on_accounts_loaded(accounts)

    def _load_accounts(self) -> None:
        """Subsequent reloads: async, runs in a worker thread."""
        self.run_worker(self._load_accounts_worker, thread=True, exclusive=True)

    def _load_accounts_worker(self) -> None:
        try:
            accounts = gh.list_accounts()
        except Exception as e:
            self.call_from_thread(self._on_load_error, str(e))
            return
        self.call_from_thread(self._on_accounts_loaded, accounts)

    def _on_load_error(self, msg: str) -> None:
        self.query_one(StatusBar).set_message(f"Error: {msg}", "error")

    def _on_accounts_loaded(self, accounts: list[Account]) -> None:
        self.accounts = accounts
        self.query_one(ActiveAccountBar).set_accounts(accounts)
        self._apply_filter()
        if accounts and self._announce_next_load:
            self.query_one(StatusBar).set_message(
                f"Synced {len(accounts)} account(s)", "success"
            )
        elif not accounts:
            self.query_one(StatusBar).set_message(
                "No accounts connected. Press n to connect GitHub.", "warning"
            )
        self._announce_next_load = False

    def _apply_filter(self) -> None:
        self.filtered = list(self.accounts)
        self._rebuild_list()

    def _rebuild_list(self) -> None:
        table = self.query_one("#accounts", DataTable)
        table.clear(columns=False)
        for acc in self.filtered:
            table.add_row(
                *AccountRow(acc).render_cells(),
                key=f"{acc.host}:{acc.login}",
                height=1,
            )
        self.query_one(AccountListPanel).set_counter(
            len(self.filtered), len(self.accounts)
        )
        if self.filtered:
            table.move_cursor(row=0, column=0, animate=False)
            self._update_preview_for(self.filtered[0])
        else:
            self.query_one(PreviewPanel).show(None, None)

    # -- Preview update ----------------------------------------------------

    def _update_preview_for(self, account: Account | None) -> None:
        if not account:
            self.query_one(PreviewPanel).show(None, None)
            return
        cached = self.details_cache.get(account.login)
        self.query_one(PreviewPanel).show(account, cached)
        if not cached:
            self.run_worker(
                lambda: self._fetch_details_worker(account),
                thread=True,
                exclusive=False,
            )

    def _fetch_details_worker(self, account: Account) -> None:
        try:
            details = gh.fetch_user_details(account.login)
        except Exception as e:
            details = {"_error": str(e)}
        self.call_from_thread(self._on_details_loaded, account.login, details)

    def _on_details_loaded(self, login: str, details: dict) -> None:
        self.details_cache[login] = details
        if self.filtered:
            table = self.query_one("#accounts", DataTable)
            idx = table.cursor_row
            if 0 <= idx < len(self.filtered) and self.filtered[idx].login == login:
                self.query_one(PreviewPanel).show(self.filtered[idx], details)

    # -- Event handlers ----------------------------------------------------

    def on_data_table_row_highlighted(
        self, event: DataTable.RowHighlighted
    ) -> None:
        idx = event.cursor_row
        if event.data_table.id == "accounts" and 0 <= idx < len(self.filtered):
            self._update_preview_for(self.filtered[idx])

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Switch from both mouse clicks and DataTable's Enter action."""
        if event.data_table.id == "accounts":
            self.action_switch()

    # -- Actions -----------------------------------------------------------

    def action_cursor_up(self) -> None:
        self.query_one("#accounts", DataTable).action_cursor_up()

    def action_cursor_down(self) -> None:
        self.query_one("#accounts", DataTable).action_cursor_down()

    def action_cursor_top(self) -> None:
        table = self.query_one("#accounts", DataTable)
        if table.row_count:
            table.move_cursor(row=0, column=0, animate=False)

    def action_cursor_bottom(self) -> None:
        table = self.query_one("#accounts", DataTable)
        if table.row_count:
            table.move_cursor(
                row=table.row_count - 1, column=0, animate=False
            )

    def action_help(self) -> None:
        self.push_screen(HelpScreen())

    def action_refresh_all(self) -> None:
        self._refresh_repo_context()
        self.details_cache.clear()
        self._announce_next_load = True
        self.query_one(StatusBar).set_message("Syncing GitHub accounts…")
        self._load_accounts()

    def action_new_account(self) -> None:
        self.query_one(StatusBar).set_message(
            "Opening GitHub sign-in in a new terminal window…", "info"
        )
        self.run_worker(self._login_worker, thread=True, exclusive=True)

    def _login_worker(self) -> None:
        try:
            rc = gh.open_login_flow()
        except Exception as error:
            self.call_from_thread(
                self.query_one(StatusBar).set_message,
                f"Could not open GitHub sign-in: {error}",
                "error",
            )
            return
        self.call_from_thread(self._on_login_done, rc)

    def _on_login_done(self, rc: int) -> None:
        if rc == 0:
            self.query_one(StatusBar).set_message(
                "New account added. Reloading…", "success"
            )
            self._load_accounts()
        else:
            self.query_one(StatusBar).set_message(
                f"Login cancelled (exit {rc})", "warning"
            )

    def action_switch(self) -> None:
        if not self.filtered:
            return
        table = self.query_one("#accounts", DataTable)
        idx = table.cursor_row
        if not (0 <= idx < len(self.filtered)):
            return
        account = self.filtered[idx]
        if account.active:
            self.query_one(StatusBar).set_message(
                f"@{account.login} is already the active account", "info"
            )
            return
        self.push_screen(
            ConfirmSwitchScreen(account, self.repo),
            lambda confirmed: self._do_switch(account) if confirmed else None,
        )

    def _do_switch(self, account: Account) -> None:
        self.query_one(StatusBar).set_message(
            f"Switching to {account.login}…", "info"
        )
        self.run_worker(
            lambda: self._switch_worker(account),
            thread=True,
            exclusive=True,
        )

    def _switch_worker(self, account: Account) -> None:
        try:
            gh.switch_account(account.host, account.login)
        except Exception as e:
            self.call_from_thread(
                self.query_one(StatusBar).set_message, f"Switch failed: {e}", "error"
            )
            return
        message = f"Switched active account to {account.login}"
        if self.repo.in_repo:
            try:
                from ghswitch.git import set_local_identity
                details = self.details_cache.get(account.login) or {}
                name = details.get("name") or account.login
                email = details.get("email") or f"{account.login}@users.noreply.github.com"
                if self.repo.root:
                    set_local_identity(name, email, self.repo.root, scope="local")
                message += f" · set git identity to {name} <{email}>"
            except Exception as e:
                message += f" (git identity failed: {e})"
        self.call_from_thread(self._on_switch_complete, message)

    def _on_switch_complete(self, message: str) -> None:
        """Refresh every account and repository value affected by a switch."""
        self._refresh_repo_context()
        self.query_one(StatusBar).set_message(message, "success")
        self._load_accounts()


# ---------------------------------------------------------------------------
# Modal screens
# ---------------------------------------------------------------------------


class ConfirmSwitchScreen(ModalScreen[bool]):
    BINDINGS = [
        Binding("escape", "dismiss(False)", "Cancel", show=False),
        Binding("enter", "dismiss(True)", "Confirm", show=False),
    ]

    DEFAULT_CSS = """
    ConfirmSwitchScreen {
        align: center middle;
    }
    #confirm-dialog {
        width: 64;
        height: auto;
        padding: 1 2;
        border: round #89b4fa;
        background: #181825;
    }
    """

    def __init__(self, account, repo) -> None:
        super().__init__()
        self.account = account
        self.repo = repo

    def compose(self) -> ComposeResult:
        with Vertical():
            with Static(id="confirm-dialog"):
                yield Static(
                    f"[bold]Switch active account to[/bold]\n\n"
                    f"  [bold #89b4fa]@{self.account.login}[/bold #89b4fa] @ [#6c7086]{self.account.host}[/#6c7086]\n"
                )
                if self.repo.in_repo:
                    yield Static(
                        f"\n[#6c7086]This will also set the local git identity in:[/#6c7086]"
                        f"\n  [bold #f9e2af]{self.repo.display}[/bold #f9e2af]"
                        f"\n  current: {self.repo.current_user_name or '?'} <{self.repo.current_user_email or '?'}>"
                    )
                yield Static(
                    "\n[#6c7086]Press [bold #a6e3a1]Enter[/bold #a6e3a1] to confirm, "
                    "[bold #f38ba8]Esc[/bold #f38ba8] to cancel.[/#6c7086]"
                )


class HelpScreen(ModalScreen):
    BINDINGS = [
        Binding("?,escape,q", "app.pop_screen", "Close", show=False),
    ]

    DEFAULT_CSS = """
    HelpScreen { align: center middle; }
    #help-dialog {
        width: 72;
        height: auto;
        padding: 1 2;
        border: round #cba6f7;
        background: #181825;
    }
    """

    def compose(self) -> ComposeResult:
        with Vertical():
            with Static(id="help-dialog"):
                yield Static(
                    "[bold]ghswitch — keybindings[/bold]\n\n"
                    "[#cba6f7]Navigation[/#cba6f7]\n"
                    "  [bold]↑[/bold] / [bold]↓[/bold]   Move account\n"
                    "  [bold]g[/bold] / [bold]G[/bold]   Top / bottom\n\n"
                    "[#cba6f7]Search[/#cba6f7]\n"
                    "  [bold]/[/bold]       Focus account search\n"
                    "  [bold]Esc[/bold]     Clear search and return to list\n\n"
                    "[#cba6f7]Actions[/#cba6f7]\n"
                    "  [bold]Enter[/bold]   Switch to selected account\n"
                    "  [bold]n[/bold]       Connect a GitHub account\n"
                    "  [bold]r[/bold]       Sync accounts and profile\n\n"
                    "[#cba6f7]Other[/#cba6f7]\n"
                    "  [bold]?[/bold]       Toggle this help\n"
                    "  [bold]Ctrl+T[/bold]  Switch theme\n"
                    "  [bold]q[/bold]       Quit\n"
                )
