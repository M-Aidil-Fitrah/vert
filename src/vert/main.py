"""Command line entry point."""
import argparse
import sys

from vert import config


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="vert")
    parser.add_argument("--version", action="store_true", help="print version and exit")
    sub = parser.add_subparsers(dest="command")

    pick = sub.add_parser("pick", help="show the format ring for files")
    pick.add_argument("files", nargs="+")

    convert = sub.add_parser("convert", help="convert files with a preset")
    convert.add_argument("--preset", required=True)
    convert.add_argument("--no-ui", action="store_true", help="run without windows")
    convert.add_argument("files", nargs="+")
    return parser


def _fail(message: str) -> int:
    print(f"vert: {message}", file=sys.stderr)
    return 2


def prepare_convert(preset_id: str, files: list[str]):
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
    try:
        return cfg, engine.plan_jobs(preset, paths, status, date.today())
    except ValueError as exc:  # PresetError included
        return str(exc)


def _notify_error(message: str) -> None:
    """Show a failure the user would otherwise never see (no terminal attached)."""
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio

        from vert.i18n import _

        app = Gio.Application(application_id=config.APP_ID + ".Error",
                              flags=Gio.ApplicationFlags.NON_UNIQUE)
        app.register(None)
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


def _convert_ui(cfg, jobs) -> int:
    import gi
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gio

    from vert.ui import theme

    app = Adw.Application(application_id=config.APP_ID + ".Converter",
                          flags=Gio.ApplicationFlags.NON_UNIQUE)

    def activate(application):
        from vert.ui.progress_window import ProgressWindow
        theme.apply()
        ProgressWindow(application, jobs, cfg.settings).present()

    app.connect("activate", activate)
    return app.run([])


def _settings() -> int:
    import gi
    gi.require_version("Adw", "1")
    from gi.repository import Adw

    from vert.ui import theme

    app = Adw.Application(application_id=config.APP_ID)

    def activate(application):
        win = application.get_active_window()
        if win is None:
            from vert.ui.settings_window import SettingsWindow
            theme.apply()
            win = SettingsWindow(application)
        win.present()

    app.connect("activate", activate)
    return app.run([])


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

    app = Adw.Application(application_id=config.APP_ID + ".Picker",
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
    args = _parser().parse_args(argv)
    if args.version:
        print(f"vert {config.VERSION}")
        return 0
    if args.command == "convert":
        prepared = prepare_convert(args.preset, args.files)
        if isinstance(prepared, str):
            if not args.no_ui:
                _notify_error(prepared)
            return _fail(prepared)
        cfg, jobs = prepared
        if args.no_ui:
            return _convert_headless(cfg, jobs)
        return _convert_ui(cfg, jobs)
    if args.command == "pick":
        return _pick(args.files)
    return _settings()
