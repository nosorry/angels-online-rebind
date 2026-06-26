"""Pure geometry: held WASD directions -> a screen steer point (or None).

No Win32, no Tk - just arithmetic on a window rect plus the held-direction set,
so it is fully unit-testable. The engine decodes VK W/A/S/D into these direction
constants before calling resolve_target. The returned point is where the cursor
is parked while the left button is held, so the character walks toward it; the
point is clamped inside the client area so steering never lands on window
chrome or off-screen.
"""

UP = "up"
DOWN = "down"
LEFT = "left"
RIGHT = "right"

_CLAMP_MARGIN = 8  # keep the steer point at least this far inside the client edges


def _clamp(value, low, high):
    return max(low, min(high, value))


def resolve_target(client_rect, held, cfg):
    """Map held directions to an absolute screen (x, y), or None if none/cancelled.

    client_rect is (left, top, width, height) in screen coordinates. held is a
    set drawn from {UP, DOWN, LEFT, RIGHT}. Opposing keys cancel; an empty or
    fully-cancelled set yields None (no movement). The result is clamped to stay
    inside the client area.
    """
    left, top, width, height = client_rect
    cx = left + width // 2
    cy = top + height // 2 + cfg.center_y_bias
    v = cfg.reach
    h = round(cfg.reach * cfg.hv_ratio)
    dx = (h if RIGHT in held else 0) - (h if LEFT in held else 0)
    dy = (v if DOWN in held else 0) - (v if UP in held else 0)
    if dx == 0 and dy == 0:
        return None
    x = _clamp(cx + dx, left + _CLAMP_MARGIN, left + width - _CLAMP_MARGIN)
    y = _clamp(cy + dy, top + _CLAMP_MARGIN, top + height - _CLAMP_MARGIN)
    return (x, y)
