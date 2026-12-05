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
