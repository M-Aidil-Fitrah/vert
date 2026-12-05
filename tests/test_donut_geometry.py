import math

from vert.ui import donut_geometry as g


def _point(cx, cy, index, n, radius):
    a = (index + 0.5) / n * 2 * math.pi
    return cx + radius * math.sin(a), cy - radius * math.cos(a)


def test_segment_centers_map_to_their_index():
    mid = (g.R_OUT + g.R_IN) / 2
    for i in range(6):
        x, y = _point(400, 300, i, 6, mid)
        assert g.segment_at(400, 300, x, y, 6) == i


def test_hub_and_outside_are_none():
    assert g.segment_at(400, 300, 400, 300, 6) == -1
    assert g.segment_at(400, 300, 400 + g.R_OUT + 5, 300, 6) == -1


def test_zero_segments_is_none():
    assert g.segment_at(0, 0, 0, -90, 0) == -1


def test_clamp_center_keeps_ring_on_screen():
    m = g.R_OUT + g.EDGE
    assert g.clamp_center(5, 5, 1920, 1048) == (m, m)
    assert g.clamp_center(1919, 1047, 1920, 1048) == (1920 - m, 1048 - m)
    assert g.clamp_center(800, 500, 1920, 1048) == (800, 500)


def test_layout_adds_more_after_seven():
    items = list(range(10))
    out = g.layout(items)
    assert len(out) == g.MAX_SEGMENTS and out[-1] == "more" and out[:7] == items[:7]


def test_layout_keeps_short_lists():
    assert g.layout([1, 2, 3]) == [1, 2, 3]
    assert g.layout(list(range(8))) == list(range(8))


def test_next_index_wraps():
    assert g.next_index(-1, 6, 1) == 0
    assert g.next_index(5, 6, 1) == 0
    assert g.next_index(0, 6, -1) == 5


def test_ease_out_endpoints_and_monotonic():
    assert g.ease_out(0) == 0 and g.ease_out(1) == 1
    values = [g.ease_out(i / 10) for i in range(11)]
    assert values == sorted(values)
    assert g.ease_out(-1) == 0 and g.ease_out(2) == 1


def test_open_scale_starts_small_and_ends_full():
    assert g.open_scale(0) == g.OPEN_FROM_SCALE
    assert g.open_scale(1) == 1.0


def test_mix_colors():
    assert g.mix((0, 0, 0), (1, 1, 1), 0.25) == (0.25, 0.25, 0.25)


def test_ring_is_slightly_larger_than_v1_spike():
    # Owner asked for "a little" bigger than the 122/58 spike: about 10%.
    assert g.R_OUT == 134 and g.R_IN == 64
