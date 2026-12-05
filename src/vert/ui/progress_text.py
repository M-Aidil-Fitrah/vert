"""Words shown in the progress window (no GTK)."""
from vert.engine.runner import JobState
from vert.i18n import _, ngettext


def _count(states: list[JobState], status: str) -> int:
    return sum(1 for s in states if s.status == status)


def summary(states: list[JobState]) -> str:
    done, failed = _count(states, "done"), _count(states, "failed")
    if done == 0 and failed == 0:
        return _("{done} of {total} done").format(done=0, total=len(states))
    text = _("{n} done").format(n=done)
    if failed:
        text += ", " + _("{n} failed").format(n=failed)
    return text


def state_label(state: JobState) -> str:
    if state.status == "running":
        if state.progress is not None:
            return f"{round(state.progress * 100)}%"
        return _("Converting")
    return {
        "waiting": _("Waiting"),
        "done": _("Done"),
        "failed": _("Failed"),
        "cancelled": _("Cancelled"),
    }[state.status]


def human_size(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            if unit == "B":
                return f"{int(size)} B"
            text = f"{size:.1f}".rstrip("0").rstrip(".")
            return f"{text} {unit}"
        size /= 1024
    return f"{n} B"


def size_change(before, after):
    """ "12 MB → 3.1 MB (−74%)", or None when a size is unknown."""
    if before is None or after is None:
        return None
    text = f"{human_size(before)} → {human_size(after)}"
    if before > 0:
        pct = round((after - before) * 100 / before)
        sign = "−" if pct < 0 else "+"
        text += f" ({sign}{abs(pct)}%)"
    return text


def notification_targets(states: list[JobState]):
    """(folder of the first result, history ids of finished files) for the done note."""
    done = [s for s in states if s.status == "done" and s.outputs]
    folder = str(done[0].outputs[0].parent) if done else None
    return folder, [s.history_id for s in done if s.history_id]


def finished(states: list[JobState]) -> bool:
    return all(s.status not in ("waiting", "running") for s in states)


def all_done(states: list[JobState]) -> bool:
    """Everything converted and nothing needs the user's attention."""
    return all(s.status == "done" and not s.error for s in states)


def notification_body(states: list[JobState]) -> str:
    done, failed = _count(states, "done"), _count(states, "failed")
    text = ngettext("{n} file converted", "{n} files converted", done).format(n=done)
    if failed:
        text += ", " + _("{n} failed").format(n=failed)
    return text
