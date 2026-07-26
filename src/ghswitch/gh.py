"""Wrapper around the `gh` CLI for multi-account operations.

Provides Windows-safe subprocess handling and structured access to:
- `gh auth status`           (list logged-in accounts)
- `gh auth switch`           (change active account)
- `gh auth login`            (add new account)
- `gh api`                   (fetch per-account details)
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


def _resolve_gh() -> str:
    """Locate the gh executable, including standard Windows install paths."""
    for name in ("gh.exe", "gh"):
        path = shutil.which(name)
        if path:
            return path

    if sys.platform == "win32":
        install_roots = filter(
            None,
            (
                os.environ.get("ProgramFiles"),
                os.environ.get("ProgramFiles(x86)"),
                os.environ.get("LOCALAPPDATA"),
            ),
        )
        for root in install_roots:
            root_path = Path(root)
            candidates = (
                root_path / "GitHub CLI" / "gh.exe",
                root_path / "Programs" / "GitHub CLI" / "gh.exe",
                root_path / "Microsoft" / "WinGet" / "Links" / "gh.exe",
            )
            for candidate in candidates:
                if candidate.is_file():
                    return str(candidate)

    raise FileNotFoundError(
        "gh CLI not found. Install with: winget install --id GitHub.cli"
    )


def _run_gh(*args: str, timeout: int = 15) -> subprocess.CompletedProcess[str]:
    """Run gh with output captured and no console flash on Windows."""
    gh = _resolve_gh()
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    return subprocess.run(
        [gh, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
        creationflags=flags,
    )


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Account:
    """A single GitHub account logged in via `gh auth`."""

    host: str
    login: str
    active: bool
    state: str  # "success" or "failed"
    token_source: str  # "keyring", "environment", "plaintext"
    scopes: tuple[str, ...] = field(default_factory=tuple)
    git_protocol: str = "https"

    @property
    def display_name(self) -> str:
        return f"@{self.login}" if not self.login.startswith("@") else self.login

    @property
    def status_glyph(self) -> str:
        """Status indicator for the TUI."""
        if self.state != "success":
            return "✕"  # red
        if self.active:
            return "●"  # green
        return "○"  # dim/disabled


def _parse_accounts_from_json(data: dict[str, Any]) -> list[Account]:
    """Convert the raw JSON from `gh auth status --json hosts` to Accounts."""
    accounts: list[Account] = []
    for hostname, accs in data.get("hosts", {}).items():
        for acc in accs:
            scopes = tuple(
                s.strip() for s in (acc.get("scopes") or "").split(",") if s.strip()
            )
            accounts.append(
                Account(
                    host=hostname,
                    login=acc.get("login", ""),
                    active=bool(acc.get("active", False)),
                    state=acc.get("state", "unknown"),
                    token_source=acc.get("tokenSource", "unknown"),
                    scopes=scopes,
                    git_protocol=acc.get("gitProtocol", "https"),
                )
            )
    return accounts


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def list_accounts() -> list[Account]:
    """Return all accounts currently logged in via `gh`."""
    proc = _run_gh("auth", "status", "--json", "hosts")
    if proc.returncode != 0 and not proc.stdout.strip():
        raise RuntimeError(f"gh auth status failed: {proc.stderr.strip()}")
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Cannot parse gh auth status output: {e}") from e
    return _parse_accounts_from_json(data)


def get_active_account() -> Account | None:
    """Return the currently active account, or None if there are no accounts."""
    for acc in list_accounts():
        if acc.active:
            return acc
    return None


def switch_account(host: str, login: str) -> None:
    """Set the active account for a given host."""
    proc = _run_gh("auth", "switch", "--hostname", host, "--user", login)
    if proc.returncode != 0 or "Switched" not in proc.stdout + proc.stderr:
        raise RuntimeError(
            f"gh auth switch failed: {(proc.stdout + proc.stderr).strip()}"
        )


def fetch_user_details(login: str) -> dict[str, Any]:
    """Fetch public profile data for a specific account via the API.

    Uses the active token. Returns whatever the API returns, minus any
    fields that are None.
    """
    proc = _run_gh("api", f"/users/{login}")
    if proc.returncode != 0:
        raise RuntimeError(f"gh api /users/{login} failed: {proc.stderr.strip()}")
    data = json.loads(proc.stdout)
    return {k: v for k, v in data.items() if v is not None and v != ""}


def fetch_rate_limit() -> dict[str, Any]:
    """Return current rate limit info for the active account."""
    proc = _run_gh("api", "/rate_limit")
    if proc.returncode != 0:
        return {}
    try:
        return json.loads(proc.stdout).get("rate", {})
    except json.JSONDecodeError:
        return {}


def is_gh_installed() -> bool:
    """Quick check used by the TUI's empty state."""
    try:
        _resolve_gh()
        return True
    except FileNotFoundError:
        return False


def get_gh_version() -> str:
    """Return the gh CLI version, or 'unknown' if it can't be determined."""
    try:
        proc = _run_gh("--version", timeout=5)
        if proc.returncode == 0:
            return proc.stdout.split("\n")[0].strip()
    except (subprocess.TimeoutExpired, OSError):
        pass
    return "unknown"


def open_login_flow(host: str = "github.com") -> int:
    """Launch an interactive `gh auth login` flow in a visible console."""
    gh = _resolve_gh()
    flags = subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0
    proc = subprocess.run(
        [
            gh,
            "auth",
            "login",
            "--hostname",
            host,
            "--git-protocol",
            "https",
            "--web",
        ],
        timeout=600,
        check=False,
        creationflags=flags,
    )
    return proc.returncode
