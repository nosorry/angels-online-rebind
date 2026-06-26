"""Fixed settings for WASD hold-to-move steering.

WasdConfig is a frozen dataclass the engine reads. There are no user-facing
tunables and nothing is persisted: the values below are tuned for smooth
continuous movement. Because the game keeps the character centred and scrolls
the world, a screen-fixed steer point stays a constant direction vector, so the
character walks toward it indefinitely while the mouse button is held.
"""
from dataclasses import dataclass

VK_HOME = 0x24  # Home: arm/disarm hotkey (Insert is freed for the in-game Rest/Sit bind)


@dataclass(frozen=True)
class WasdConfig:
    reach: int = 120             # px the steer point sits ahead of the character
    hv_ratio: float = 40 / 35    # horizontal:vertical ratio (isometric projection)
    tick_ms: int = 30            # cursor-steer cadence while a key is held
    toggle_vk: int = VK_HOME     # virtual-key code of the arm/disarm hotkey
    center_y_bias: int = 18      # character sits this many px below window centre
    max_hold_ms: int = 1800      # pulse the held button before this, so a single
    #                              continuous hold never reaches the client's ~2s
    #                              self-walk latch (200ms margin for tick/OS jitter)
