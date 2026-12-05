"""Pure geometry for the donut menu (no GTK)."""
import math

R_OUT = 134
R_IN = 64
GAP = 0.035
MAX_SEGMENTS = 8
EDGE = 12

OPEN_MS = 160
HOVER_MS = 110
OPEN_FROM_SCALE = 0.86


def segment_at(cx: float, cy: float, x: float, y: float, n: int) -> int:
    """Index of the ring segment under (x, y); -1 for the hub or outside."""
    if n <= 0:
        return -1
    dx, dy = x - cx, y - cy
    distance = math.hypot(dx, dy)
    if not (R_IN <= distance <= R_OUT):
        return -1
    angle = math.atan2(dx, -dy) % (2 * math.pi)  # 0 = top, clockwise
    return min(int(angle / (2 * math.pi / n)), n - 1)


def clamp_center(x: float, y: float, w: float, h: float) -> tuple[float, float]:
    margin = R_OUT + EDGE
    cx = min(max(x, margin), max(w - margin, margin))
    cy = min(max(y, margin), max(h - margin, margin))
    return cx, cy


def layout(items: list) -> list:
    if len(items) <= MAX_SEGMENTS:
        return list(items)
    return list(items[:MAX_SEGMENTS - 1]) + ["more"]


def next_index(current: int, n: int, step: int) -> int:
    if n <= 0:
        return -1
    if current < 0:
        return 0 if step > 0 else n - 1
    return (current + step) % n


def ease_out(t: float) -> float:
    """Cubic ease-out, clamped to [0, 1]."""
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


def open_scale(t: float) -> float:
    return OPEN_FROM_SCALE + (1.0 - OPEN_FROM_SCALE) * ease_out(t)


def mix(a: tuple, b: tuple, t: float) -> tuple:
    return tuple(x + (y - x) * t for x, y in zip(a, b))
