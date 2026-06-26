from rebind import paths


def test_default_path_is_the_known_install():
    assert paths.default_angel_dat().endswith("angel.dat")


def test_game_running_true():
    assert paths.is_game_running({"explorer.exe", "angel.dat"}) is True


def test_game_running_false():
    assert paths.is_game_running({"explorer.exe", "chrome.exe"}) is False


def test_game_running_case_insensitive():
    assert paths.is_game_running({"ANGEL.DAT"}) is True


def test_game_running_detects_launcher():
    assert paths.is_game_running({"START.EXE"}) is True
