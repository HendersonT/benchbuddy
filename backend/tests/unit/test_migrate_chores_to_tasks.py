from __future__ import annotations

import uuid

import pytest

from scripts.migrate_chores_to_tasks import (
    BB_CHORE_NS,
    BB_COMPLETION_NS,
    _board_id,
    _chore_task_id,
    _column_id,
    _completion_task_id,
    _map_chore_to_task,
    _map_completion_to_task,
    _map_frequency,
    _normalize_name,
    _resolve_rotation,
)


# ---------------------------------------------------------------------------
# Fixtures: lightweight chore/completion stand-ins (no DB)
# ---------------------------------------------------------------------------


class _Chore:
    """Plain object mirroring a row from the ``chores`` table."""

    def __init__(self, **kw):
        self.id = kw.get("id", uuid.uuid4())
        self.name = kw.get("name", "")
        self.description = kw.get("description", "")
        self.category = kw.get("category", "")
        self.frequency = kw.get("frequency", "")
        self.custom_interval_days = kw.get("custom_interval_days")
        self.rotation = kw.get("rotation", [])
        self.current_assignee_index = kw.get("current_assignee_index", 0)
        self.is_active = kw.get("is_active", True)
        self.last_completed_at = kw.get("last_completed_at")
        self.last_completed_by = kw.get("last_completed_by")


class _Completion:
    def __init__(self, **kw):
        self.id = kw.get("id", uuid.uuid4())
        self.chore_id = kw.get("chore_id", uuid.uuid4())
        self.completed_by = kw.get("completed_by", "")
        self.completed_at = kw.get("completed_at")
        self.notes = kw.get("notes", "")


# ---------------------------------------------------------------------------
# _map_frequency
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "freq,expected",
    [
        ("daily", "daily"),
        ("weekly", "weekly"),
        ("biweekly", "biweekly"),
        ("monthly", "monthly"),
        ("custom", "custom_days"),
        ("", "none"),
        ("fortnightly", "none"),
        ("DAILY", "daily"),  # case-insensitive
    ],
)
def test_map_frequency(freq, expected):
    assert _map_frequency(freq) == expected


# ---------------------------------------------------------------------------
# Deterministic ID helpers
# ---------------------------------------------------------------------------


def test_chore_task_id_is_deterministic():
    cid = uuid.uuid4()
    assert _chore_task_id(cid) == _chore_task_id(cid)
    assert _chore_task_id(str(cid)) == _chore_task_id(cid)


def test_completion_task_id_is_deterministic():
    cid = uuid.uuid4()
    assert _completion_task_id(cid) == _completion_task_id(cid)


def test_chore_and_completion_namespaces_differ():
    same_id = uuid.uuid4()
    assert _chore_task_id(same_id) != _completion_task_id(same_id)
    assert BB_CHORE_NS != BB_COMPLETION_NS


def test_board_and_column_ids_are_deterministic():
    assert _board_id() == _board_id()
    assert _column_id("todo") == _column_id("todo")
    assert _column_id("todo") != _column_id("backlog")


# ---------------------------------------------------------------------------
# _normalize_name
# ---------------------------------------------------------------------------


def test_normalize_name_lowers_and_strips():
    assert _normalize_name("  Ada  ") == "ada"
    assert _normalize_name("GRACE") == "grace"


# ---------------------------------------------------------------------------
# _resolve_rotation
# ---------------------------------------------------------------------------


def _index():
    """A resolution index keyed by normalized name → user UUID."""
    return {
        "ada": uuid.UUID("11111111-1111-1111-1111-111111111111"),
        "grace": uuid.UUID("22222222-2222-2222-2222-222222222222"),
    }


def test_resolve_rotation_resolves_known_names_and_reports_unknown():
    idx = _index()
    resolved, unresolved, new_index, was_reset = _resolve_rotation(
        ["Ada", "Grace", "Ghost"], 0, idx
    )
    assert resolved == [idx["ada"], idx["grace"]]
    assert unresolved == ["Ghost"]
    assert new_index == 0
    assert was_reset is False


def test_resolve_rotation_clamps_index_when_rotation_shrinks():
    idx = _index()
    # index 2 points past the 2 resolved members → reset to 0 + report
    resolved, unresolved, new_index, was_reset = _resolve_rotation(
        ["Ada", "Grace", "Ghost"], 2, idx
    )
    assert resolved == [idx["ada"], idx["grace"]]
    assert unresolved == ["Ghost"]
    assert new_index == 0
    assert was_reset is True


def test_resolve_rotation_keeps_valid_index():
    idx = _index()
    resolved, unresolved, new_index, was_reset = _resolve_rotation(
        ["Ada", "Grace"], 1, idx
    )
    assert resolved == [idx["ada"], idx["grace"]]
    assert unresolved == []
    assert new_index == 1
    assert was_reset is False


def test_resolve_rotation_empty_rotation():
    resolved, unresolved, new_index, was_reset = _resolve_rotation([], 0, _index())
    assert resolved == []
    assert unresolved == []
    assert new_index == 0
    assert was_reset is False


# ---------------------------------------------------------------------------
# _map_chore_to_task
# ---------------------------------------------------------------------------


def test_map_chore_to_task_active_with_category():
    idx = _index()
    chore = _Chore(
        name="Clean hood",
        description="Wipe with ethanol",
        category="cleaning",
        frequency="weekly",
        rotation=["Ada", "Grace"],
        current_assignee_index=1,
        is_active=True,
    )
    resolved = [idx["ada"], idx["grace"]]
    values, assignee = _map_chore_to_task(chore, resolved, 1)

    assert values["id"] == _chore_task_id(chore.id)
    assert values["title"] == "Clean hood"
    assert values["description"] == "Wipe with ethanol"
    assert values["tags"] == ["chore", "cleaning"]
    assert values["status"] == "todo"
    assert values["is_archived"] is False
    assert values["recurrence_kind"] == "weekly"
    assert values["rotation_user_ids"] == [str(idx["ada"]), str(idx["grace"])]
    assert values["current_rotation_index"] == 1
    assert values["spawned_from_task_id"] is None
    # current assignee = rotation[current_rotation_index]
    assert assignee == idx["grace"]


def test_map_chore_to_task_inactive_goes_to_backlog_archived():
    chore = _Chore(
        name="Defrost freezer",
        category="",
        frequency="custom",
        custom_interval_days=10,
        rotation=[],
        is_active=False,
    )
    values, assignee = _map_chore_to_task(chore, [], 0)
    assert values["tags"] == ["chore"]  # empty category → just ["chore"]
    assert values["status"] == "backlog"
    assert values["is_archived"] is True
    assert values["recurrence_kind"] == "custom_days"
    assert values["recurrence_interval_days"] == 10
    assert assignee is None  # empty rotation → no assignee


def test_map_chore_to_task_preserves_last_completed():
    import datetime as dt

    when = dt.datetime(2026, 5, 1, 12, 0, tzinfo=dt.timezone.utc)
    chore = _Chore(
        name="X",
        frequency="daily",
        last_completed_at=when,
        last_completed_by="grace",
    )
    values, _ = _map_chore_to_task(chore, [], 0)
    assert values["last_completed_at"] == when
    assert values["last_completed_by"] == "grace"


# ---------------------------------------------------------------------------
# _map_completion_to_task
# ---------------------------------------------------------------------------


def test_map_completion_resolvable_by_returns_assignee():
    import datetime as dt

    idx = _index()
    when = dt.datetime(2026, 5, 2, 9, 0, tzinfo=dt.timezone.utc)
    chore = _Chore(name="Clean hood", category="cleaning")
    comp = _Completion(
        chore_id=chore.id, completed_by="Ada", completed_at=when, notes="ok"
    )
    values, assignee = _map_completion_to_task(comp, chore, idx)

    assert values["id"] == _completion_task_id(comp.id)
    assert values["title"] == "Clean hood"
    assert values["status"] == "done"
    assert values["completed_at"] == when
    assert values["last_completed_at"] == when
    assert values["last_completed_by"] == "Ada"
    assert values["spawned_from_task_id"] == _chore_task_id(chore.id)
    assert values["tags"] == ["chore", "cleaning"]
    assert values["recurrence_kind"] == "none"
    assert assignee == idx["ada"]
    assert "ok" in values["description"]


def test_map_completion_unresolvable_by_keeps_name_in_description():
    idx = _index()
    chore = _Chore(name="Clean hood", category="cleaning")
    comp = _Completion(chore_id=chore.id, completed_by="Unknown Person", notes="")
    values, assignee = _map_completion_to_task(comp, chore, idx)

    assert assignee is None
    assert "Unknown Person" in values["description"]
    assert values["last_completed_by"] == "Unknown Person"
