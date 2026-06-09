from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

from src.domain.calendar.entities import CalendarEvent, CalendarOccurrence
from src.domain.calendar.errors import (
    CalendarEventNotFoundError,
    InvalidCalendarRangeError,
)
from src.domain.calendar.ports import CalendarRepository
from src.domain.experiments.ports import ExperimentRepository
from src.domain.operations.ports import ChoreRepository, EquipmentRepository
from src.domain.projects.ports import ProjectRepository


# Frequency → approximate interval in days. Matches operations.services semantics
# (daily/weekly/biweekly/monthly + custom). Used to project the next occurrence
# of a chore beyond what get_due_chores() already covers.
_FREQUENCY_DAYS: dict[str, int] = {
    "daily": 1,
    "weekly": 7,
    "biweekly": 14,
    "monthly": 30,
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _chore_interval_days(chore) -> int | None:
    if chore.frequency == "custom":
        return chore.custom_interval_days
    return _FREQUENCY_DAYS.get(chore.frequency)


def _chore_next_due(chore, now: datetime) -> datetime | None:
    """Compute when a chore is next due. None if frequency is unknown."""
    interval = _chore_interval_days(chore)
    if interval is None or interval <= 0:
        return None
    if chore.last_completed_at is None:
        return now
    return chore.last_completed_at + timedelta(days=interval)


def _in_window(when: datetime, start: datetime | None, end: datetime | None) -> bool:
    if start is not None and when < start:
        return False
    if end is not None and when > end:
        return False
    return True


def _matches_type(event_type: str, allowed: list[str] | None) -> bool:
    if not allowed:
        return True
    return event_type in allowed


def _matches_source(source: str, allowed: list[str] | None) -> bool:
    if not allowed:
        return True
    return source in allowed


def _matches_tags(tags: list[str] | tuple[str, ...], wanted: list[str] | None) -> bool:
    if not wanted:
        return True
    tag_set = {t.lower() for t in tags}
    return any(t.lower() in tag_set for t in wanted)


def _matches_owner(owner: str, attendees: list[str] | tuple[str, ...], wanted: list[str] | None) -> bool:
    if not wanted:
        return True
    people = {owner.lower()} | {a.lower() for a in attendees}
    return any(w.lower() in people for w in wanted)


class CalendarService:
    def __init__(
        self,
        repo: CalendarRepository,
        chore_repo: ChoreRepository,
        project_repo: ProjectRepository,
        experiment_repo: ExperimentRepository,
        equipment_repo: EquipmentRepository,
    ):
        self._repo = repo
        self._chore_repo = chore_repo
        self._project_repo = project_repo
        self._experiment_repo = experiment_repo
        self._equipment_repo = equipment_repo

    # ------------------------------------------------------------------
    # Native event CRUD
    # ------------------------------------------------------------------

    async def create_event(
        self,
        title: str,
        start_at: datetime,
        end_at: datetime | None = None,
        all_day: bool = False,
        event_type: str = "general",
        description: str = "",
        notes: str = "",
        tags: list[str] | None = None,
        owner: str = "",
        attendees: list[str] | None = None,
        project_id: UUID | None = None,
        experiment_id: UUID | None = None,
        milestone_id: UUID | None = None,
        location_id: UUID | None = None,
        created_by: str | None = None,
    ) -> CalendarEvent:
        if end_at is not None and end_at < start_at:
            raise InvalidCalendarRangeError(
                "end_at must not precede start_at",
            )
        event = CalendarEvent(
            title=title,
            description=description,
            notes=notes,
            start_at=start_at,
            end_at=end_at,
            all_day=all_day,
            event_type=event_type,
            tags=list(tags or []),
            owner=owner,
            attendees=list(attendees or []),
            project_id=project_id,
            experiment_id=experiment_id,
            milestone_id=milestone_id,
            location_id=location_id,
            created_by=created_by,
            updated_by=created_by,
        )
        return await self._repo.create(event)

    async def update_event(
        self,
        event_id: UUID,
        title: str | None = None,
        description: str | None = None,
        notes: str | None = None,
        start_at: datetime | None = None,
        end_at: datetime | None = ...,  # type: ignore[assignment]
        all_day: bool | None = None,
        event_type: str | None = None,
        tags: list[str] | None = None,
        owner: str | None = None,
        attendees: list[str] | None = None,
        project_id: UUID | None = ...,  # type: ignore[assignment]
        experiment_id: UUID | None = ...,  # type: ignore[assignment]
        milestone_id: UUID | None = ...,  # type: ignore[assignment]
        location_id: UUID | None = ...,  # type: ignore[assignment]
        is_cancelled: bool | None = None,
        updated_by: str | None = None,
    ) -> CalendarEvent:
        event = await self._repo.get(event_id)
        if event is None:
            raise CalendarEventNotFoundError(event_id)

        if title is not None:
            event.title = title
        if description is not None:
            event.description = description
        if notes is not None:
            event.notes = notes
        if start_at is not None:
            event.start_at = start_at
        if end_at is not ...:
            event.end_at = end_at
        if all_day is not None:
            event.all_day = all_day
        if event_type is not None:
            event.event_type = event_type
        if tags is not None:
            event.tags = list(tags)
        if owner is not None:
            event.owner = owner
        if attendees is not None:
            event.attendees = list(attendees)
        if project_id is not ...:
            event.project_id = project_id
        if experiment_id is not ...:
            event.experiment_id = experiment_id
        if milestone_id is not ...:
            event.milestone_id = milestone_id
        if location_id is not ...:
            event.location_id = location_id
        if is_cancelled is not None:
            event.is_cancelled = is_cancelled
        if event.end_at is not None and event.end_at < event.start_at:
            raise InvalidCalendarRangeError(
                "end_at must not precede start_at",
            )
        event.updated_at = _utcnow()
        if updated_by is not None:
            event.updated_by = updated_by
        return await self._repo.update(event)

    async def delete_event(self, event_id: UUID) -> None:
        event = await self._repo.get(event_id)
        if event is None:
            raise CalendarEventNotFoundError(event_id)
        await self._repo.delete(event_id)

    async def get_event(self, event_id: UUID) -> CalendarEvent | None:
        return await self._repo.get(event_id)

    async def list_tags(self) -> list[str]:
        return await self._repo.list_tags()

    # ------------------------------------------------------------------
    # Unified occurrence listing (native + derived)
    # ------------------------------------------------------------------

    async def list_occurrences(
        self,
        start: datetime | None = None,
        end: datetime | None = None,
        event_types: list[str] | None = None,
        sources: list[str] | None = None,
        tags: list[str] | None = None,
        owners: list[str] | None = None,
        include_cancelled: bool = False,
    ) -> list[CalendarOccurrence]:
        occurrences: list[CalendarOccurrence] = []

        # ---- 1. Native events ---------------------------------------------
        if _matches_source("native", sources):
            native_events = await self._repo.list(
                start=start,
                end=end,
                event_types=event_types,
                tags=tags,
                owners=owners,
                include_cancelled=include_cancelled,
            )
            for ev in native_events:
                if not _matches_type(ev.event_type, event_types):
                    continue
                if not _matches_tags(ev.tags, tags):
                    continue
                if not _matches_owner(ev.owner, ev.attendees, owners):
                    continue
                occurrences.append(
                    CalendarOccurrence(
                        id=str(ev.id),
                        title=ev.title,
                        start_at=ev.start_at,
                        end_at=ev.end_at,
                        all_day=ev.all_day,
                        event_type=ev.event_type,
                        source="native",
                        source_id=ev.id,
                        tags=tuple(ev.tags),
                        owner=ev.owner,
                        attendees=tuple(ev.attendees),
                        description=ev.description,
                        project_id=ev.project_id,
                        experiment_id=ev.experiment_id,
                        milestone_id=ev.milestone_id,
                        location_id=ev.location_id,
                        is_cancelled=ev.is_cancelled,
                    )
                )

        # ---- 2. Derived: chore next-due ------------------------------------
        if _matches_source("chore", sources) and _matches_type("chore", event_types):
            now = _utcnow()
            chores = await self._chore_repo.list(is_active=True, limit=500)
            for chore in chores:
                when = _chore_next_due(chore, now)
                if when is None:
                    continue
                if not _in_window(when, start, end):
                    continue
                if not _matches_tags([chore.category], tags):
                    continue
                assignee = ""
                if chore.rotation:
                    assignee = chore.rotation[
                        chore.current_assignee_index % len(chore.rotation)
                    ]
                if not _matches_owner(assignee, (), owners):
                    continue
                occurrences.append(
                    CalendarOccurrence(
                        id=f"chore:{chore.id}",
                        title=f"Chore: {chore.name}",
                        start_at=when,
                        end_at=None,
                        all_day=True,
                        event_type="chore",
                        source="chore",
                        source_id=chore.id,
                        tags=(chore.category,) if chore.category else (),
                        owner=assignee,
                        description=chore.description,
                    )
                )

        # ---- 3. Derived: milestone due dates -------------------------------
        if _matches_source("milestone", sources) and _matches_type("milestone", event_types):
            active_projects, _ = await self._project_repo.list(
                include_archived=False, limit=500
            )
            for project in active_projects:
                milestones = await self._project_repo.get_milestones(project.id)
                for m in milestones:
                    if m.due_date is None:
                        continue
                    if m.status == "completed":
                        continue
                    if not _in_window(m.due_date, start, end):
                        continue
                    if not _matches_tags([m.status], tags):
                        continue
                    if not _matches_owner(m.assigned_to, (), owners):
                        continue
                    occurrences.append(
                        CalendarOccurrence(
                            id=f"milestone:{m.id}",
                            title=f"{project.name}: {m.title}",
                            start_at=m.due_date,
                            end_at=None,
                            all_day=True,
                            event_type="milestone",
                            source="milestone",
                            source_id=m.id,
                            tags=(m.status,) if m.status else (),
                            owner=m.assigned_to,
                            description=m.description,
                            project_id=project.id,
                            milestone_id=m.id,
                        )
                    )

        # ---- 4. Derived: experiment dates ----------------------------------
        if _matches_source("experiment", sources) and _matches_type("experiment", event_types):
            experiments, _ = await self._experiment_repo.list(
                date_from=start,
                date_to=end,
                limit=500,
            )
            for exp in experiments:
                if not _in_window(exp.date, start, end):
                    continue
                if not _matches_tags(exp.tags or [], tags):
                    continue
                if not _matches_owner(exp.experimenter, (), owners):
                    continue
                occurrences.append(
                    CalendarOccurrence(
                        id=f"experiment:{exp.id}",
                        title=f"Experiment: {exp.title}",
                        start_at=exp.date,
                        end_at=None,
                        all_day=False,
                        event_type="experiment",
                        source="experiment",
                        source_id=exp.id,
                        tags=tuple(exp.tags or ()),
                        owner=exp.experimenter,
                        description=exp.notes,
                        experiment_id=exp.id,
                        project_id=exp.project_id,
                    )
                )

        # ---- 5. Derived: equipment certification / warranty expiries -------
        equipment_list = None
        for kind, attr, type_name in (
            ("equipment_cert", "certification_expiry", "equipment_cert"),
            ("equipment_warranty", "warranty_expiry", "equipment_warranty"),
        ):
            if not _matches_source(kind, sources):
                continue
            if not _matches_type(type_name, event_types):
                continue
            if equipment_list is None:
                equipment_list = await self._equipment_repo.list(
                    include_archived=False, limit=500
                )
            for eq in equipment_list:
                when = getattr(eq, attr)
                if when is None:
                    continue
                if not _in_window(when, start, end):
                    continue
                if not _matches_tags([eq.status], tags):
                    continue
                # Equipment has no person; owners filter passes if empty,
                # otherwise this item is filtered out.
                if owners:
                    continue
                label = "cert expires" if kind == "equipment_cert" else "warranty ends"
                occurrences.append(
                    CalendarOccurrence(
                        id=f"{kind}:{eq.id}",
                        title=f"{eq.name} ({label})",
                        start_at=when,
                        end_at=None,
                        all_day=True,
                        event_type=type_name,
                        source=kind,
                        source_id=eq.id,
                        tags=(eq.status,) if eq.status else (),
                        description=eq.notes,
                        location_id=eq.location_id,
                    )
                )

        occurrences.sort(key=lambda o: o.start_at)
        return occurrences
