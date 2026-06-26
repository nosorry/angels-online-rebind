from rebind.assist import wasd_geometry as geo
from rebind.assist.assist_config import WasdConfig

RECT = (100, 200, 800, 600)  # left, top, w, h -> centre x=500, y=500


def _cfg(**kw):
    return WasdConfig(**kw)


def test_no_keys_returns_none():
    assert geo.resolve_target(RECT, set(), _cfg()) is None


def test_up_moves_above_centre():
    cfg = _cfg()
    x, y = geo.resolve_target(RECT, {geo.UP}, cfg)
    assert x == 500
    assert y == 500 + cfg.center_y_bias - cfg.reach


def test_down_moves_below_centre():
    cfg = _cfg()
    x, y = geo.resolve_target(RECT, {geo.DOWN}, cfg)
    assert x == 500
    assert y == 500 + cfg.center_y_bias + cfg.reach


def test_left_moves_left_of_centre():
    cfg = _cfg()
    h = round(cfg.reach * cfg.hv_ratio)
    x, y = geo.resolve_target(RECT, {geo.LEFT}, cfg)
    assert x == 500 - h
    assert y == 500 + cfg.center_y_bias


def test_right_moves_right_of_centre():
    cfg = _cfg()
    h = round(cfg.reach * cfg.hv_ratio)
    x, y = geo.resolve_target(RECT, {geo.RIGHT}, cfg)
    assert x == 500 + h
    assert y == 500 + cfg.center_y_bias


def test_diagonal_sums_offsets():
    cfg = _cfg()
    h = round(cfg.reach * cfg.hv_ratio)
    x, y = geo.resolve_target(RECT, {geo.UP, geo.RIGHT}, cfg)
    assert x == 500 + h
    assert y == 500 + cfg.center_y_bias - cfg.reach


def test_opposing_horizontal_cancels():
    assert geo.resolve_target(RECT, {geo.LEFT, geo.RIGHT}, _cfg()) is None


def test_opposing_vertical_cancels():
    assert geo.resolve_target(RECT, {geo.UP, geo.DOWN}, _cfg()) is None


def test_all_four_cancel():
    held = {geo.UP, geo.DOWN, geo.LEFT, geo.RIGHT}
    assert geo.resolve_target(RECT, held, _cfg()) is None


def test_three_keys_leaves_one_axis():
    cfg = _cfg()  # UP + DOWN cancel; LEFT remains
    h = round(cfg.reach * cfg.hv_ratio)
    x, y = geo.resolve_target(RECT, {geo.UP, geo.DOWN, geo.LEFT}, cfg)
    assert x == 500 - h
    assert y == 500 + cfg.center_y_bias


def test_reach_scales_vertical_offset():
    cfg = _cfg(reach=70)
    x, y = geo.resolve_target(RECT, {geo.DOWN}, cfg)
    assert y == 500 + cfg.center_y_bias + 70


def test_diagonal_down_left():
    cfg = _cfg()
    h = round(cfg.reach * cfg.hv_ratio)
    x, y = geo.resolve_target(RECT, {geo.DOWN, geo.LEFT}, cfg)
    assert x == 500 - h
    assert y == 500 + cfg.center_y_bias + cfg.reach


def test_diagonal_down_right():
    cfg = _cfg()
    h = round(cfg.reach * cfg.hv_ratio)
    x, y = geo.resolve_target(RECT, {geo.DOWN, geo.RIGHT}, cfg)
    assert x == 500 + h
    assert y == 500 + cfg.center_y_bias + cfg.reach


def test_diagonal_up_left():
    cfg = _cfg()
    h = round(cfg.reach * cfg.hv_ratio)
    x, y = geo.resolve_target(RECT, {geo.UP, geo.LEFT}, cfg)
    assert x == 500 - h
    assert y == 500 + cfg.center_y_bias - cfg.reach


def test_center_y_bias_applied():
    cfg = _cfg(center_y_bias=0)
    x, y = geo.resolve_target(RECT, {geo.DOWN}, cfg)
    assert y == 500 + cfg.reach  # bias is zero, so only reach is added


def test_steer_point_clamped_inside_small_window():
    # reach (120) is far larger than this window, so an unclamped steer point
    # would land outside the client area and click window chrome / nothing.
    cfg = _cfg()
    rect = (0, 0, 40, 40)
    x, y = geo.resolve_target(rect, {geo.DOWN, geo.RIGHT}, cfg)
    assert 0 <= x <= 40
    assert 0 <= y <= 40


def test_clamp_keeps_a_normal_point_untouched():
    # A point well inside a large window must not be altered by clamping.
    cfg = _cfg()
    x, y = geo.resolve_target(RECT, {geo.DOWN}, cfg)
    assert x == 500
    assert y == 500 + cfg.center_y_bias + cfg.reach
