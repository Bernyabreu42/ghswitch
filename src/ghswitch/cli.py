"""Command-line entry point for ghswitch."""
from __future__ import annotations

import atexit
import os
import signal
import sys
import threading
import traceback

import click

from ghswitch import gh, tui
from ghswitch.git import detect_repo


def _detect_dark_background() -> bool:
    """Best-effort detection of whether the terminal has a dark background.

    Checks COLORF env var (set by many terminals: 0=light, 1=dark, 2=auto)
    and falls back to True (most common case).
    """
    colorfgbg = os.environ.get("COLORFGBG", "")
    if colorfgbg:
        try:
            parts = colorfgbg.split(";")
            if len(parts) >= 2:
                bg = int(parts[1])
                # Default xterm palette: 0=black, 15=white. 8 is "bright black"
                # which is typically a dark grey on light backgrounds.
                return bg < 7
        except ValueError:
            pass
    # Windows Terminal sets WT_SESSION which doesn't tell us the scheme.
    # Default to dark because that's what 90%+ of dev terminals use.
    return True


@click.command()
@click.option(
    "--version", is_flag=True, help="Print ghswitch version and exit."
)
@click.option(
    "--check", is_flag=True,
    help="Print detected accounts and exit (no TUI). Useful for scripting.",
)
@click.option(
    "--theme",
    type=click.Choice(["auto", "dark", "light"], case_sensitive=False),
    default="auto",
    help="Color theme: dark (catppuccin-mocha), light (catppuccin-latte), or auto-detect.",
)
def main(version: bool, check: bool, theme: str) -> None:
    """ghswitch — multi-account GitHub TUI."""
    if version:
        from ghswitch import __version__
        click.echo(f"ghswitch {__version__}")
        return

    if not gh.is_gh_installed():
        click.echo(
            "ERROR: gh CLI not found on PATH.\n"
            "Install it with: winget install --id GitHub.cli",
            err=True,
        )
        sys.exit(1)

    if check:
        _print_status()
        return

    # Resolve theme
    if theme == "auto":
        theme = "catppuccin-mocha" if _detect_dark_background() else "catppuccin-latte"
    else:
        theme = "catppuccin-mocha" if theme == "dark" else "catppuccin-latte"

    # Launch the TUI with a safety net: restore the terminal on every exit path.
    _restored = threading.Event()

    def _restore_terminal() -> None:
        """Best-effort terminal restoration. Idempotent (safe to call multiple times)."""
        if _restored.is_set():
            return
        _restored.set()
        try:
            # Leave alternate screen, show cursor, reset attributes, reset kitty kbd
            sys.stdout.write("\x1b[?1049l\x1b[?25h\x1b[0m\x1b[>0u")
            sys.stdout.flush()
        except Exception:
            pass

    atexit.register(_restore_terminal)

    # CRITICAL FIX: Textual's Windows driver hardcodes the alternate screen
    # enter/exit sequences in the driver itself, with no opt-out. On Windows
    # Terminal, if the process is killed without restoring the alt screen
    # (e.g. closing the terminal tab while the TUI is running), the terminal
    # ends up in the alternate screen buffer and shows black. This is the
    # #1 source of "ghswitch left my terminal black" reports.
    #
    # We patch the driver's `write` method to filter out the alt-screen-enter
    # sequence. The driver still restores correctly on graceful exit (we also
    # have the Windows console control handler as a safety net for the
    # reverse sequence on the way out).
    _patch_alt_screen = False
    if sys.platform == "win32":
        try:
            import textual.drivers.windows_driver as _wd

            _orig_write = _wd.WindowsDriver.write

            def _patched_write(self, data: str) -> None:
                # Strip the alt-screen-enter sequence and the kitty kbd
                # protocol pop. Keep the rest intact.
                if data:
                    data = data.replace("\x1b[?1049h", "")
                    # Also drop the corresponding "leave" sequence so the
                    # terminal never enters the alt screen in the first place.
                    data = data.replace("\x1b[?1049l", "")
                _orig_write(self, data)

            _wd.WindowsDriver.write = _patched_write
            _patch_alt_screen = True
        except Exception:
            pass

    # On Windows, also register a native console control handler. This is the
    # ONLY reliable way to restore the terminal when the process is killed by
    # the OS (Ctrl+C, Ctrl+Break, closing the window, logoff, shutdown).
    # atexit and signal handlers are NOT called in these scenarios.
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

            # BOOL WINAPI HandlerRoutine(DWORD dwCtrlType)
            CTRL_C_EVENT = 0
            CTRL_BREAK_EVENT = 1
            CTRL_CLOSE_EVENT = 2
            CTRL_LOGOFF_EVENT = 5
            CTRL_SHUTDOWN_EVENT = 6

            @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.DWORD)
            def _win_handler(ctrl_type):
                # CTRL_CLOSE_EVENT (2) and CTRL_SHUTDOWN_EVENT (6) get a tiny
                # budget before the OS kills the process. We must write the
                # restore sequence to the console handle directly, bypassing
                # Python's stdout buffering.
                if ctrl_type in (CTRL_CLOSE_EVENT, CTRL_SHUTDOWN_EVENT,
                                 CTRL_LOGOFF_EVENT, CTRL_BREAK_EVENT,
                                 CTRL_C_EVENT):
                    try:
                        # Get the stdout console handle
                        STD_OUTPUT_HANDLE = -11
                        h = _kernel32.GetStdHandle(STD_OUTPUT_HANDLE)
                        if h and h != ctypes.c_void_p(-1).value:
                            restore = b"\x1b[?1049l\x1b[?25h\x1b[0m"
                            _kernel32.WriteConsoleA(h, restore, len(restore),
                                                     None, None)
                    except Exception:
                        pass
                    return True  # handled
                return False

            _kernel32.SetConsoleCtrlHandler(_win_handler, True)
        except Exception:
            pass  # best-effort

    # POSIX signal handlers (no-op on Windows, but harmless to register)
    def _signal_handler(signum, frame):
        _restore_terminal()
        sys.exit(128 + signum)

    for sig_name in ("SIGTERM", "SIGABRT", "SIGBREAK", "SIGINT"):
        sig = getattr(signal, sig_name, None)
        if sig is None:
            continue
        try:
            signal.signal(sig, _signal_handler)
        except (ValueError, OSError, AttributeError):
            pass

    # Run the app. Textual restores the terminal on its own when run() returns
    # normally (via q, Ctrl+C, etc.). The _restore_terminal safety net is a
    # belt-and-suspenders fallback for crashes or hard termination.
    try:
        app = tui.GhswitchApp(theme=theme)
        try:
            app.run()
        finally:
            _restore_terminal()
    except KeyboardInterrupt:
        _restore_terminal()
        sys.exit(130)
    except SystemExit:
        _restore_terminal()
        raise
    except Exception as e:
        tb = traceback.format_exc()
        log_path = os.path.join(os.path.expanduser("~"), ".ghswitch-crash.log")
        try:
            with open(log_path, "w", encoding="utf-8") as f:
                f.write(f"ghswitch crashed\ntheme: {theme}\nterminal: {os.environ.get('TERM', '?')}\n\n")
                f.write(tb)
        except Exception:
            pass
        _restore_terminal()
        sys.stderr.write(f"\n[FATAL] ghswitch crashed: {e}\n")
        sys.stderr.write(f"Traceback written to: {log_path}\n")
        sys.stderr.flush()
        sys.exit(1)


def _print_status() -> None:
    """Print accounts + repo context in plain text."""
    click.echo(f"gh {gh.get_gh_version()}")
    try:
        accounts = gh.list_accounts()
    except (OSError, RuntimeError) as error:
        raise click.ClickException(str(error)) from error
    if not accounts:
        click.echo("No accounts logged in. Run: gh auth login")
        return
    click.echo(f"{len(accounts)} account(s) logged in:")
    for acc in accounts:
        marker = " (active)" if acc.active else ""
        status = (
            "invalid"
            if acc.state != "success"
            else "active"
            if acc.active
            else "ready"
        )
        click.echo(f"  [{status}] {acc.display_name} @ {acc.host}{marker}")
    repo = detect_repo()
    if repo.in_repo:
        click.echo(f"\nCurrent repo: {repo.display}")
        if repo.current_user_email:
            click.echo(f"  user: {repo.current_user_name} <{repo.current_user_email}>")


if __name__ == "__main__":
    main()
