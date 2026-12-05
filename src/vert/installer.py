"""Run an install command in the user's terminal.

Vert copies the command and opens a terminal that runs it. The user reads the
command, types their own password for sudo and confirms; Vert never sees it.
"""
import shlex
import shutil
import subprocess
from typing import Optional

from vert.i18n import _

# Preferred terminals, in order, with how each one runs a command.
_TERMINALS = (
    ("ptyxis", lambda argv: ["ptyxis", "--new-window", "-x", shlex.join(argv)]),
    ("kgx", lambda argv: ["kgx", "--", *argv]),
    ("gnome-terminal", lambda argv: ["gnome-terminal", "--", *argv]),
    ("konsole", lambda argv: ["konsole", "-e", *argv]),
    ("xfce4-terminal", lambda argv: ["xfce4-terminal", "-x", *argv]),
    ("xterm", lambda argv: ["xterm", "-e", *argv]),
)


def script(command: str) -> list[str]:
    """Shell that shows and runs the command, then waits so the result stays visible."""
    done = _("Done. You can close this window and go back to Vert.")
    failed = _("The command did not finish (exit code $status).")
    close = _("Press Enter to close")
    body = (
        f"printf '%s\\n\\n' {shlex.quote('$ ' + command)}; "
        f"{command}; status=$?; echo; "
        f"if [ $status -eq 0 ]; then echo {shlex.quote(done)}; "
        f"else echo \"{failed}\"; fi; "
        f"read -r -p {shlex.quote(close + ' ')} _"
    )
    return ["bash", "-c", body]


def terminal_argv(command: str) -> Optional[list[str]]:
    for name, wrap in _TERMINALS:
        if shutil.which(name):
            return wrap(script(command))
    return None


def open_in_terminal(command: str) -> bool:
    argv = terminal_argv(command)
    if argv is None:
        return False
    try:
        subprocess.Popen(argv, start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return False
    return True
