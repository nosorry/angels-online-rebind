"""Detect duplicate key assignments within a single registration context.

The client has two independent DIK-keyed tables (skill bar 0x4fc, menu 0x4f8),
so the same DIK in different contexts is NOT a conflict. Callers pass the live
{action_id: dik} map plus a {action_id: context} map.
"""


def find_conflicts(bindings, contexts):
    """Return {(context, dik): [action_id, ...]} for keys bound 2+ times in one context."""
    groups = {}
    for action_id, dik in bindings.items():
        key = (contexts.get(action_id, ""), dik)
        groups.setdefault(key, []).append(action_id)
    return {key: ids for key, ids in groups.items() if len(ids) > 1}


def others_using(bindings, contexts, action_id, new_dik):
    """Action ids (other than action_id) bound to new_dik in the SAME context."""
    target_context = contexts.get(action_id, "")
    return [
        other_id
        for other_id, dik in bindings.items()
        if dik == new_dik
        and other_id != action_id
        and contexts.get(other_id, "") == target_context
    ]
