from rebind import conflict

SKILLS = {"a": "skill", "b": "skill", "c": "skill"}


def test_no_conflicts():
    assert conflict.find_conflicts({"a": 1, "b": 2}, SKILLS) == {}


def test_same_context_conflict():
    assert conflict.find_conflicts({"a": 5, "b": 5, "c": 9}, SKILLS) == {
        ("skill", 5): ["a", "b"],
    }


def test_cross_context_same_dik_not_flagged():
    # A skill on DIK 5 and a menu action on DIK 5 are different tables.
    contexts = {"a": "skill", "b": "menu"}
    assert conflict.find_conflicts({"a": 5, "b": 5}, contexts) == {}


def test_others_using_same_context():
    contexts = {"a": "skill", "b": "skill"}
    assert conflict.others_using({"a": 5, "b": 7}, contexts, "b", 5) == ["a"]


def test_others_using_excludes_self():
    assert conflict.others_using({"a": 5}, {"a": "skill"}, "a", 5) == []


def test_others_using_cross_context_is_free():
    contexts = {"a": "menu", "b": "skill"}
    assert conflict.others_using({"a": 5, "b": 7}, contexts, "b", 5) == []


def test_others_using_none_free_key():
    contexts = {"a": "skill", "b": "skill"}
    assert conflict.others_using({"a": 5, "b": 7}, contexts, "b", 9) == []
