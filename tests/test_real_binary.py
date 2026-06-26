import os
import shutil

import pytest

from rebind import binding_map as bm
from rebind import client_file as cf
from rebind import paths

REAL = paths.DEFAULT_PATH
pytestmark = pytest.mark.skipif(
    not os.path.exists(REAL), reason="real angel.dat not present on this machine"
)


@pytest.fixture()
def real_copy(tmp_path):
    dest = tmp_path / "angel.dat"
    shutil.copy2(REAL, dest)
    return str(dest)


def test_real_client_is_recognised(real_copy):
    assert cf.verify(real_copy, bm.FINGERPRINT).patchable


def test_every_offset_has_push_opcode_and_expected_default(real_copy):
    with open(real_copy, "rb") as handle:
        data = handle.read()
    result = cf.verify(real_copy, bm.FINGERPRINT)
    for action in bm.ACTIONS:
        anchor = 0x68 if action.wide else 0x6A
        for off in action.offsets:
            assert data[off - 1] == anchor, (
                f"{action.id} @0x{off:X} missing 0x{anchor:02X} push")
            if result.status == cf.FACTORY:
                assert data[off] == action.default_dik, (
                    f"{action.id} @0x{off:X} default mismatch"
                )
