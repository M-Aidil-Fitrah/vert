"""Command line entry point."""
import argparse
import sys

from vert import config
from vert.i18n import _


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="vert")
    parser.add_argument("--version", action="store_true", help="print version and exit")
    sub = parser.add_subparsers(dest="command")

    pick = sub.add_parser("pick", help="show the format ring for files")
    pick.add_argument("files", nargs="+")

    clean = sub.add_parser("clean-office", help=argparse.SUPPRESS)
    clean.add_argument("src")
    clean.add_argument("dst")

    convert = sub.add_parser("convert", help="convert files with a preset")
    convert.add_argument("--preset", required=True)
    convert.add_argument("--no-ui", action="store_true", help="run without windows")
    convert.add_argument("--password-stdin", action="store_true",
                         help="read the password for a protecting preset from stdin")
    convert.add_argument("files", nargs="+")
    return parser


def _fail(message: str) -> int:
    print(f"vert: {message}", file=sys.stderr)
    return 2


def needs_password(preset) -> bool:
    return preset.backend == "pdftool" and preset.options.get("action") == "protect"


def pick_command(paths) -> list[str]:
    return config.vert_command() + ["pick", "--", *map(str, paths)]


def prepare_convert(preset_id: str, files: list[str], secret=None):
    """Validate a convert request. Returns (cfg, jobs) or an error message."""
    from datetime import date
    from pathlib import Path

    from vert import deps, engine, presets
    from vert.i18n import _

    cfg, _warning = presets.load()
    preset = next((p for p in cfg.presets if p.id == preset_id), None)
    if preset is None:
        return _("Unknown preset: {id}").format(id=preset_id)
    paths = [Path(f).absolute() for f in files]
    missing = [p for p in paths if not (p.is_file() or p.is_dir())]
    if missing:
        return _("File not found: {path}").format(path=missing[0])
    status = deps.cached()
    ok, reason = deps.preset_available(preset, status)
    if not ok:
        return reason
    ok, reason = deps.files_supported(preset, paths, status)
    if not ok:
        return reason
    if needs_password(preset) and not secret:
        return _("This preset needs a password")
    try:
        return cfg, engine.plan_jobs(preset, paths, status, date.today(), secret=secret)
    except ValueError as exc:  # PresetError included
        return str(exc)


def notification_app():
    """A registered application under the installed app id.

    GNOME Shell only shows notifications from apps that have a .desktop file,
    so every Vert process uses the real id (NON_UNIQUE so they can run side by side).
    """
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio
    app = Gio.Application(application_id=config.APP_ID, flags=Gio.ApplicationFlags.NON_UNIQUE)
    app.register(None)
    return app


def sweep_private_files(max_age_s: int = 3600) -> None:
    """Remove password argument files left behind by a crashed run."""
    import time
    private = config.cache_dir() / "private"
    try:
        for f in private.iterdir():
            if time.time() - f.stat().st_mtime > max_age_s:
                f.unlink(missing_ok=True)
    except OSError:
        pass


def _notify_error(message: str) -> None:
    """Show a failure the user would otherwise never see (no terminal attached)."""
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio

        from vert.i18n import _

        app = notification_app()
        note = Gio.Notification.new(_("Vert could not convert"))
        note.set_body(message)
        app.send_notification(None, note)
    except Exception:
        pass


def _convert_headless(cfg, jobs) -> int:
    from vert.engine.runner import Runner

    runner = Runner(jobs, cfg.settings.max_jobs, lambda i, st: None)
    runner.start()
    failed = False
    for job, state in zip(jobs, runner.wait()):
        if state.status == "done":
            for out in state.outputs:
                print(f"done: {out}")
        else:
            failed = True
            print(f"failed: {job.inputs[0]}: {state.error or state.status}", file=sys.stderr)
    return 1 if failed else 0


def _preset_needs_password(preset_id: str) -> bool:
    from vert import presets
    cfg, _w = presets.load()
    preset = next((p for p in cfg.presets if p.id == preset_id), None)
    return preset is not None and needs_password(preset)


def _ask_password():
    import gi
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gio

    from vert.ui import theme
    result = {}
    app = Adw.Application(application_id=config.APP_ID,
                          flags=Gio.ApplicationFlags.NON_UNIQUE)

    def activate(application):
        from vert.ui.password_dialog import PasswordWindow
        theme.apply()
        PasswordWindow(application, lambda value: result.update(value=value)).present()

    app.connect("activate", activate)
    app.run([])
    return result.get("value")


def _convert_quiet(cfg, jobs) -> int:
    """Convert without a window; one notification when everything is finished."""
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib

    from vert.engine.runner import Runner
    from vert.ui import progress_text as text

    app = notification_app()
    runner = Runner(jobs, cfg.settings.max_jobs, lambda i, st: None)
    runner.start()
    loop = GLib.MainLoop()

    def check() -> bool:
        if not text.finished(runner.states):
            return True
        note = Gio.Notification.new("Vert")
        note.set_body(text.notification_body(runner.states))
        from vert.ui.app_actions import add_buttons
        add_buttons(note, *text.notification_targets(runner.states))
        app.send_notification("vert-done", note)
        GLib.timeout_add(500, loop.quit)
        return False

    GLib.timeout_add(200, check)
    loop.run()
    return 0 if text.all_done(runner.states) else 1


def _convert_ui(cfg, jobs) -> int:
    import gi
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gio

    from vert.ui import theme

    app = Adw.Application(application_id=config.APP_ID,
                          flags=Gio.ApplicationFlags.NON_UNIQUE)

    def activate(application):
        from vert.ui.progress_window import ProgressWindow
        theme.apply()
        ProgressWindow(application, jobs, cfg.settings).present()

    app.connect("activate", activate)
    return app.run([])


def _settings(service: bool = False) -> int:
    import gi
    gi.require_version("Adw", "1")
    from gi.repository import Adw

    from vert.ui import app_actions, theme

    app = Adw.Application(application_id=config.APP_ID)

    def activate(application):
        win = application.get_active_window()
        if win is None:
            from vert.ui.settings_window import SettingsWindow
            theme.apply()
            win = SettingsWindow(application)
        win.present()

    app.connect("activate", activate)
    app.connect("startup", lambda a: app_actions.install(a, lambda: activate(a)))
    # Started by D-Bus for a notification button: no window unless asked for.
    return app.run(["vert", "--gapplication-service"] if service else [])


def _pick(files: list[str]) -> int:
    from pathlib import Path

    from vert import pick

    paths = [Path(f).absolute() for f in files]
    presets_ = pick.candidates(paths)

    import gi
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gio

    from vert.i18n import _
    from vert.ui import theme

    app = Adw.Application(application_id=config.APP_ID,
                          flags=Gio.ApplicationFlags.NON_UNIQUE)

    def activate(application):
        if not presets_:
            note = Gio.Notification.new("Vert")
            note.set_body(_("No conversion is available for these files"))
            application.send_notification(None, note)
            return
        from vert.ui.donut import DonutWindow
        theme.apply()
        DonutWindow(application, paths, presets_).present()

    app.connect("activate", activate)
    return app.run([])


def main(argv: list[str]) -> int:
    if "--gapplication-service" in argv:
        return _settings(service=True)
    args = _parser().parse_args(argv)
    if args.version:
        print(f"vert {config.VERSION}")
        return 0
    if args.command == "clean-office":
        from pathlib import Path

        from vert.engine import metadata
        try:
            metadata.clean_office(Path(args.src), Path(args.dst))
        except Exception as exc:
            print(f"vert: {exc}", file=sys.stderr)
            return 1
        return 0
    if args.command == "convert":
        sweep_private_files()
        secret = None
        if args.password_stdin:
            secret = sys.stdin.readline().rstrip("\n") or None
        elif not args.no_ui and _preset_needs_password(args.preset):
            secret = _ask_password()
            if secret is None:
                return 1  # the user cancelled
        prepared = prepare_convert(args.preset, args.files, secret)
        if isinstance(prepared, str):
            if not args.no_ui:
                _notify_error(prepared)
            return _fail(prepared)
        cfg, jobs = prepared
        if args.no_ui:
            return _convert_headless(cfg, jobs)
        if not cfg.settings.show_progress:
            return _convert_quiet(cfg, jobs)
        return _convert_ui(cfg, jobs)
    if args.command == "pick":
        return _pick(args.files)
    return _settings()
