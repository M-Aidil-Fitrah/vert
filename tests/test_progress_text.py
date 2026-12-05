from vert.engine.runner import JobState
from vert.ui import progress_text as pt


def _s(status, progress=None):
    return JobState(status=status, progress=progress)


def test_summary_counts_done_and_failed():
    states = [_s("done"), _s("done"), _s("failed"), _s("running")]
    assert pt.summary(states) == "2 done, 1 failed"


def test_summary_only_done():
    assert pt.summary([_s("done")]) == "1 done"


def test_summary_nothing_yet():
    assert pt.summary([_s("waiting"), _s("running")]) == "0 of 2 done"


def test_state_label():
    assert pt.state_label(_s("running", 0.62)) == "62%"
    assert pt.state_label(_s("running")) == "Converting"
    assert pt.state_label(_s("waiting")) == "Waiting"
    assert pt.state_label(_s("done")) == "Done"
    assert pt.state_label(_s("failed")) == "Failed"
    assert pt.state_label(_s("cancelled")) == "Cancelled"


def test_finished_and_all_done():
    assert not pt.finished([_s("done"), _s("running")])
    assert pt.finished([_s("done"), _s("failed")])
    assert pt.all_done([_s("done"), _s("done")])
    assert not pt.all_done([_s("done"), _s("cancelled")])


def test_notification_body():
    assert pt.notification_body([_s("done")] * 5 + [_s("failed")]) == \
        "5 files converted, 1 failed"
    assert pt.notification_body([_s("done")]) == "1 file converted"


def test_all_done_requires_no_errors():
    st = _s("done")
    st.error = "Converted, but the original could not be handled: no trash"
    assert not pt.all_done([_s("done"), st])
