from __future__ import annotations

import pytest
from datetime import date
from uuid import uuid4

from src.domain.journal.entities import JournalEntry, JournalEntryLink
from src.domain.journal.errors import (
    DuplicateJournalLinkError,
    JournalEntryNotFoundError,
)
from src.domain.journal.services import JournalService
from tests.fakes.journal import InMemoryJournalRepository


@pytest.fixture
def journal_repo():
    return InMemoryJournalRepository()


@pytest.fixture
def service(journal_repo):
    return JournalService(journal_repo)


# ---------------------------------------------------------------------------
# Create entry
# ---------------------------------------------------------------------------


async def test_create_entry(service, journal_repo):
    author_id = uuid4()
    entry = await service.create_entry(
        author_id=author_id,
        title="Day 1 — Transfections",
        content="Ran 6 PEI transfections in 6-well plates.",
        tags=["transfection", "pei"],
    )

    assert entry.title == "Day 1 — Transfections"
    assert entry.author_id == author_id
    assert entry.status == "draft"
    assert entry.tags == ["transfection", "pei"]
    stored = await journal_repo.get(entry.id)
    assert stored is not None
    assert stored.title == "Day 1 — Transfections"


async def test_create_entry_with_date(service):
    entry = await service.create_entry(
        author_id=uuid4(),
        title="Specific Date",
        entry_date=date(2026, 3, 15),
    )
    assert entry.date == date(2026, 3, 15)


async def test_create_entry_defaults_to_today(service):
    entry = await service.create_entry(
        author_id=uuid4(),
        title="Today's Entry",
    )
    assert entry.date == date.today()


# ---------------------------------------------------------------------------
# List entries — filters
# ---------------------------------------------------------------------------


async def test_list_entries_by_author(service):
    author_a = uuid4()
    author_b = uuid4()
    await service.create_entry(author_id=author_a, title="Entry A")
    await service.create_entry(author_id=author_b, title="Entry B")

    results, _ = await service.list_entries(author_id=author_a)
    assert len(results) == 1
    assert results[0].author_id == author_a


async def test_list_entries_by_date_range(service):
    author = uuid4()
    await service.create_entry(
        author_id=author, title="Early", entry_date=date(2026, 3, 1)
    )
    await service.create_entry(
        author_id=author, title="Mid", entry_date=date(2026, 3, 10)
    )
    await service.create_entry(
        author_id=author, title="Late", entry_date=date(2026, 3, 20)
    )

    results, _ = await service.list_entries(
        date_from=date(2026, 3, 5),
        date_to=date(2026, 3, 15),
    )
    assert len(results) == 1
    assert results[0].title == "Mid"


async def test_list_entries_by_project(service):
    project_id = uuid4()
    author = uuid4()
    await service.create_entry(
        author_id=author, title="With Project", project_id=project_id
    )
    await service.create_entry(author_id=author, title="No Project")

    results, _ = await service.list_entries(project_id=project_id)
    assert len(results) == 1
    assert results[0].title == "With Project"


# ---------------------------------------------------------------------------
# Update entry
# ---------------------------------------------------------------------------


async def test_update_entry(service, journal_repo):
    entry = await service.create_entry(
        author_id=uuid4(),
        title="Original",
        content="Original content",
    )

    updated = await service.update_entry(
        entry_id=entry.id,
        title="Updated Title",
        content="Updated content",
    )

    assert updated.title == "Updated Title"
    assert updated.content == "Updated content"
    stored = await journal_repo.get(entry.id)
    assert stored.title == "Updated Title"


async def test_update_nonexistent_entry_fails(service):
    with pytest.raises(JournalEntryNotFoundError):
        await service.update_entry(entry_id=uuid4(), title="Nope")


# ---------------------------------------------------------------------------
# Archive entry
# ---------------------------------------------------------------------------


async def test_archive_entry(service, journal_repo):
    entry = await service.create_entry(
        author_id=uuid4(), title="To Archive"
    )

    archived = await service.archive_entry(entry.id)
    assert archived.is_archived is True

    stored = await journal_repo.get(entry.id)
    assert stored.is_archived is True


async def test_archive_nonexistent_entry_fails(service):
    with pytest.raises(JournalEntryNotFoundError):
        await service.archive_entry(uuid4())


# ---------------------------------------------------------------------------
# Links
# ---------------------------------------------------------------------------


async def test_add_link(service, journal_repo):
    entry = await service.create_entry(
        author_id=uuid4(), title="Linked Entry"
    )
    exp_id = uuid4()

    link = await service.add_link(
        entry_id=entry.id,
        entity_type="experiment",
        entity_id=exp_id,
        label="PEI Transfection #3",
    )

    assert link.journal_entry_id == entry.id
    assert link.entity_type == "experiment"
    assert link.entity_id == exp_id
    assert link.label == "PEI Transfection #3"

    links = await journal_repo.get_links(entry.id)
    assert len(links) == 1


async def test_remove_link(service, journal_repo):
    entry = await service.create_entry(
        author_id=uuid4(), title="Remove Link"
    )
    link = await service.add_link(
        entry_id=entry.id,
        entity_type="protocol",
        entity_id=uuid4(),
    )

    await service.remove_link(link.id)

    links = await journal_repo.get_links(entry.id)
    assert len(links) == 0


async def test_duplicate_link_raises(service):
    entry = await service.create_entry(
        author_id=uuid4(), title="Dup Link"
    )
    exp_id = uuid4()

    await service.add_link(
        entry_id=entry.id,
        entity_type="experiment",
        entity_id=exp_id,
    )

    with pytest.raises(DuplicateJournalLinkError):
        await service.add_link(
            entry_id=entry.id,
            entity_type="experiment",
            entity_id=exp_id,
        )


async def test_add_link_to_nonexistent_entry_fails(service):
    with pytest.raises(JournalEntryNotFoundError):
        await service.add_link(
            entry_id=uuid4(),
            entity_type="experiment",
            entity_id=uuid4(),
        )


# ---------------------------------------------------------------------------
# Daily activity
# ---------------------------------------------------------------------------


async def test_get_daily_activity(service, journal_repo):
    # Seed fake data
    journal_repo._chore_completions = [
        {
            "id": str(uuid4()),
            "chore_id": str(uuid4()),
            "chore_name": "Clean biosafety cabinet",
            "completed_by": "ada",
            "completed_at": "2026-03-15T10:00:00+00:00",
            "notes": "",
        },
    ]
    journal_repo._experiments = [
        {
            "id": str(uuid4()),
            "title": "PEI Transfection",
            "experimenter": "ada",
            "status": "in_progress",
            "date": "2026-03-15T10:00:00+00:00",
            "notes": "",
        },
    ]

    activity = await service.get_daily_activity("ada", date(2026, 3, 15))

    assert len(activity.chore_completions) == 1
    assert activity.chore_completions[0]["chore_name"] == "Clean biosafety cabinet"
    assert len(activity.experiments) == 1
    assert activity.experiments[0]["title"] == "PEI Transfection"


async def test_get_daily_activity_empty(service):
    activity = await service.get_daily_activity("nobody", date(2026, 1, 1))
    assert activity.chore_completions == []
    assert activity.experiments == []


# ---------------------------------------------------------------------------
# F-15-01 — created_by / updated_by audit-field population
# ---------------------------------------------------------------------------


async def test_create_entry_populates_audit_fields(service):
    """F-15-01: created_by + updated_by must be set on every new entry."""
    entry = await service.create_entry(
        author_id=uuid4(),
        title="Audited",
        created_by="user-1",
        updated_by="user-1",
    )
    assert entry.created_by == "user-1"
    assert entry.updated_by == "user-1"


async def test_create_entry_updated_by_defaults_to_created_by(service):
    """F-15-01: updated_by falls back to created_by when not passed separately."""
    entry = await service.create_entry(
        author_id=uuid4(),
        title="Audited",
        created_by="user-2",
    )
    assert entry.created_by == "user-2"
    assert entry.updated_by == "user-2"


async def test_update_entry_populates_updated_by(service):
    """F-15-01: updated_by rewritten on each update; created_by preserved."""
    entry = await service.create_entry(
        author_id=uuid4(),
        title="Original",
        created_by="alice",
        updated_by="alice",
    )
    updated = await service.update_entry(
        entry_id=entry.id,
        title="Updated",
        updated_by="bob",
    )
    assert updated.created_by == "alice"  # unchanged
    assert updated.updated_by == "bob"


async def test_archive_entry_populates_updated_by(service):
    """F-15-01: archiving an entry rewrites updated_by; created_by preserved."""
    entry = await service.create_entry(
        author_id=uuid4(),
        title="ToArchive",
        created_by="alice",
        updated_by="alice",
    )
    archived = await service.archive_entry(entry.id, updated_by="bob")
    assert archived.is_archived is True
    assert archived.created_by == "alice"  # unchanged
    assert archived.updated_by == "bob"
