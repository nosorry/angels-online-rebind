"""Read, verify, back up, and patch the game client (angel.dat).

Verification has three outcomes:
  FACTORY        size + md5 match the pristine build -> safe to patch
  PATCHED_KNOWN  size matches and every binding offset still looks like a
                 `push <known DIK>` (0x6A opcode + valid DIK operand), but md5
                 differs because the file was already patched -> safe to patch
  MISMATCH       wrong size, or a structural anchor failed -> refuse
"""
import hashlib
import os
import shutil
from dataclasses import dataclass
from datetime import datetime

from rebind import dik_table

FACTORY = "FACTORY"
PATCHED_KNOWN = "PATCHED_KNOWN"
MISMATCH = "MISMATCH"


@dataclass(frozen=True)
class VerifyResult:
    status: str
    detail: str

    @property
    def patchable(self):
        return self.status in (FACTORY, PATCHED_KNOWN)


def _md5(path):
    digest = hashlib.md5()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify(path, fingerprint):
    size = os.path.getsize(path)
    if size != fingerprint.size:
        return VerifyResult(
            MISMATCH, f"Unexpected file size {size} (expected {fingerprint.size})."
        )
    with open(path, "rb") as handle:
        data = handle.read()
    wide = set(getattr(fingerprint, "wide_offsets", ()) or ())
    for off in fingerprint.offsets:
        if off in wide:
            # push imm32: opcode 0x68, then a 4-byte operand whose high 3 bytes
            # are zero (the DIK is the low byte). Extended DIKs are valid here.
            if data[off - 1] != 0x68:
                return VerifyResult(
                    MISMATCH, f"Missing wide push opcode at 0x{off - 1:X}.")
            if data[off + 1:off + 4] != b"\x00\x00\x00":
                return VerifyResult(
                    MISMATCH, f"Non-zero high bytes in wide push at 0x{off + 1:X}.")
        else:
            if data[off - 1] != 0x6A:
                return VerifyResult(
                    MISMATCH, f"Missing push opcode at 0x{off - 1:X}.")
        if not dik_table.is_known_dik(data[off]):
            return VerifyResult(
                MISMATCH, f"Unrecognised key byte 0x{data[off]:02X} at 0x{off:X}."
            )
    if _md5(path) == fingerprint.md5:
        return VerifyResult(FACTORY, "Pristine client recognised.")
    return VerifyResult(PATCHED_KNOWN, "Recognised client (already patched).")


def read_current_bindings(path, actions):
    with open(path, "rb") as handle:
        data = handle.read()
    return {action.id: data[action.offsets[0]]
            for action in actions if action.offsets}


def apply_bindings(path, changes, actions):
    by_id = {action.id: action for action in actions}
    for action_id, new_dik in changes.items():
        wide = getattr(by_id[action_id], "wide", False)
        if new_dik > 0x7F and not wide:
            raise ValueError(
                f"Refusing to write DIK 0x{new_dik:02X} for '{action_id}': the push "
                f"slot only holds single-byte codes 0x01-0x7F; an extended key would "
                f"sign-extend into a dead binding. (Only wide push-imm32 slots accept "
                f"extended keys.)")
    with open(path, "r+b") as handle:
        for action_id, new_dik in changes.items():
            # Wide (imm32) slots: write only the low operand byte; the high three
            # bytes are already 0x00 in a verified client and stay 0x00. Non-wide
            # (imm8) slots: the single operand byte. Both are one byte at `off`.
            for off in by_id[action_id].offsets:
                handle.seek(off)
                handle.write(bytes([new_dik]))


def backup(path):
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_path = f"{path}.{stamp}.bak"
    shutil.copy2(path, backup_path)
    return backup_path


def restore(backup_path, path):
    shutil.copy2(backup_path, path)


def read_tweak_state(path, tweak):
    """Classify how a tweak currently sits on disk:

      "on"      every region holds its current patched bytes
      "off"     every region holds its pristine original bytes
      "stale"   every region is recognised (patched / original / a prior patched
                form listed in Patch.stale) and at least one region carries a
                stale form - i.e. an EARLIER version of this same tweak is
                installed and can be upgraded in place
      "unknown" any region matches none of those, or two regions disagree in a
                way that is not a clean upgrade (e.g. one on, one off)

    The "stale" state is what keeps a tweak revision from locking out users who
    applied the previous version: instead of greying the toggle out as unknown,
    the tool recognises its own old patch and offers to re-apply (upgrade) it.
    """
    seen = set()
    with open(path, "rb") as handle:
        for patch in tweak.patches:
            handle.seek(patch.offset)
            current = handle.read(len(patch.original))
            if current == patch.patched:
                seen.add("on")
            elif current == patch.original:
                seen.add("off")
            elif current in patch.stale:
                seen.add("stale")
            else:
                seen.add("unknown")
    if "unknown" in seen:
        return "unknown"          # any unrecognised region is always fatal
    if seen == {"on"}:
        return "on"
    if seen == {"off"}:
        return "off"
    if "stale" in seen:
        return "stale"            # {stale}, {on,stale}, {off,stale}: upgradeable
    return "unknown"              # {on,off} with no stale: half-applied, refuse


def apply_tweak(path, tweak, enable):
    """Write the patched bytes (enable) or original bytes (disable) for every
    region of the tweak.

    Refuses with ValueError only when the state is "unknown" (a region matches
    no known form, or two regions disagree in a way that is not a clean upgrade),
    so we never clobber an unrecognised build or leave a half-applied tweak. A
    "stale" state (an earlier version of this same tweak) is accepted: enabling
    overwrites every region with the current patched form (upgrade-in-place),
    and disabling restores the pristine original bytes.
    """
    state = read_tweak_state(path, tweak)
    if state == "unknown":
        raise ValueError(
            f"Refusing to patch {tweak.id}: bytes match neither the original "
            f"nor a recognised patched form (or its regions disagree).")
    with open(path, "r+b") as handle:
        for patch in tweak.patches:
            handle.seek(patch.offset)
            handle.write(patch.patched if enable else patch.original)
