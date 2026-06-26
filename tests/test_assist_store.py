import json

from rebind.assist import assist_store as store
from rebind.assist.assist_config import VK_HOME


def test_load_missing_returns_default(tmp_path):
    path = str(tmp_path / "absent.json")
    assert store.load_toggle_vk(path) == VK_HOME


def test_save_then_load_roundtrip(tmp_path):
    path = str(tmp_path / "assist.json")
    store.save_toggle_vk(path, 0x47)  # VK 'G'
    assert store.load_toggle_vk(path) == 0x47


def test_load_malformed_falls_back_to_default(tmp_path):
    path = tmp_path / "assist.json"
    path.write_text("{ not valid json", encoding="utf-8")
    assert store.load_toggle_vk(str(path)) == VK_HOME


def test_load_missing_key_falls_back_to_default(tmp_path):
    path = tmp_path / "assist.json"
    path.write_text(json.dumps({"something_else": 1}), encoding="utf-8")
    assert store.load_toggle_vk(str(path)) == VK_HOME


def test_load_out_of_range_falls_back_to_default(tmp_path):
    path = tmp_path / "assist.json"
    path.write_text(json.dumps({"toggle_vk": 999}), encoding="utf-8")
    assert store.load_toggle_vk(str(path)) == VK_HOME


def test_save_preserves_other_keys(tmp_path):
    path = tmp_path / "assist.json"
    path.write_text(json.dumps({"future": "keep me"}), encoding="utf-8")
    store.save_toggle_vk(str(path), 0x47)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["toggle_vk"] == 0x47
    assert data["future"] == "keep me"


def test_default_store_path_is_assist_json():
    assert store.default_store_path().endswith("assist.json")
