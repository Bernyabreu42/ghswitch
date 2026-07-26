"""Helpers to read/write git config in the current repo and detect remotes."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RepoContext:
    """Information about the git repository in the current working directory."""

    in_repo: bool
    root: Path | None
    remote_url: str | None
    remote_owner: str | None  # e.g. "torvalds" for git@github.com:torvalds/linux.git
    current_user_name: str | None
    current_user_email: str | None
    current_branch: str | None = None
    detection_error: str | None = None

    @property
    def display(self) -> str:
        if not self.in_repo:
            return "(no git repo)"
        name = self.root.name if self.root else "?"
        if self.remote_owner:
            return f"{self.remote_owner}/{name}"
        return name


_REMOTE_REGEX = re.compile(
    r"""^(?:
        (?:https?|git)://[^/]+/[/:] |    # https://host/owner/repo  or  git://host:owner/repo
        git@[^:]+:                         # git@host:owner/repo
    )([^/]+)/[^/]+?\.?git$""",
    re.VERBOSE,
)


def _resolve_git() -> str:
    """Locate Git, including the common Windows and Hermes locations."""
    for name in ("git.exe", "git"):
        path = shutil.which(name)
        if path:
            return path

    if sys.platform == "win32":
        candidates: list[Path] = []
        for variable in ("ProgramFiles", "ProgramFiles(x86)"):
            if root := os.environ.get(variable):
                candidates.extend(
                    (
                        Path(root) / "Git" / "cmd" / "git.exe",
                        Path(root) / "Git" / "bin" / "git.exe",
                    )
                )
        if local_app_data := os.environ.get("LOCALAPPDATA"):
            local_root = Path(local_app_data)
            candidates.extend(
                (
                    local_root / "hermes" / "git" / "cmd" / "git.exe",
                    local_root / "Programs" / "Git" / "cmd" / "git.exe",
                    local_root / "Microsoft" / "WinGet" / "Links" / "git.exe",
                )
            )
        for candidate in candidates:
            if candidate.is_file():
                return str(candidate)

    raise FileNotFoundError(
        "git executable not found. Install Git or add it to PATH."
    )


def _run_git(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    git = _resolve_git()
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    return subprocess.run(
        [git, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        cwd=str(cwd) if cwd else None,
        creationflags=flags,
    )


def detect_repo(cwd: Path | None = None) -> RepoContext:
    """Detect the current git repo context. Safe to call from anywhere."""
    try:
        root_proc = _run_git("rev-parse", "--show-toplevel", cwd=cwd)
    except (FileNotFoundError, OSError):
        return RepoContext(
            in_repo=False,
            root=None,
            remote_url=None,
            remote_owner=None,
            current_user_name=None,
            current_user_email=None,
        )
    if root_proc.returncode != 0 or not root_proc.stdout.strip():
        stderr = root_proc.stderr.lower()
        detection_error = (
            "blocked by Git ownership"
            if "dubious ownership" in stderr
            else None
        )
        return RepoContext(
            in_repo=False, root=None, remote_url=None, remote_owner=None,
            current_user_name=None, current_user_email=None,
            detection_error=detection_error,
        )

    root = Path(root_proc.stdout.strip())
    remote_proc = _run_git("remote", "get-url", "origin", cwd=root)
    remote_url = remote_proc.stdout.strip() or None
    remote_owner = _parse_remote_owner(remote_url) if remote_url else None

    name_proc = _run_git("config", "--get", "user.name", cwd=root)
    email_proc = _run_git("config", "--get", "user.email", cwd=root)
    branch_proc = _run_git("branch", "--show-current", cwd=root)

    return RepoContext(
        in_repo=True,
        root=root,
        remote_url=remote_url,
        remote_owner=remote_owner,
        current_user_name=name_proc.stdout.strip() or None,
        current_user_email=email_proc.stdout.strip() or None,
        current_branch=branch_proc.stdout.strip() or None,
    )


def _parse_remote_owner(url: str) -> str | None:
    """Extract the owner from a GitHub remote URL (HTTPS or SSH)."""
    m = _REMOTE_REGEX.match(url)
    if m:
        return m.group(1)
    # Fallback: take the second-to-last path component
    cleaned = url.rstrip("/").removesuffix(".git")
    parts = cleaned.replace(":", "/").split("/")
    if len(parts) >= 2:
        return parts[-2]
    return None


def set_local_identity(
    name: str, email: str, repo_root: Path, scope: str = "local"
) -> None:
    """Set user.name and user.email at the given scope (local/global)."""
    _run_git("config", f"--{scope}", "user.name", name, cwd=repo_root)
    _run_git("config", f"--{scope}", "user.email", email, cwd=repo_root)


def get_local_identity(repo_root: Path) -> tuple[str | None, str | None]:
    """Read user.name and user.email from local config."""
    name = _run_git("config", "--get", "user.name", cwd=repo_root).stdout.strip() or None
    email = _run_git("config", "--get", "user.email", cwd=repo_root).stdout.strip() or None
    return name, email
