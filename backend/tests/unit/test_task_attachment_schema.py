from __future__ import annotations

"""Unit tests for TaskAttachmentRef schema validation.

F-09-03: entity_type must be a member of KNOWN_ENTITY_TYPES (from the wiki
module). Any other value should raise a ValidationError so routes return 422
rather than silently creating mystery rows in task_attachments.
"""

import pytest
from uuid import uuid4

from pydantic import ValidationError

from src.api.schemas import TaskAttachmentRef
from src.domain.wiki.entities import KNOWN_ENTITY_TYPES


# ---------------------------------------------------------------------------
# Rejection cases — unknown entity types must fail validation
# ---------------------------------------------------------------------------


def test_unknown_entity_type_raises():
    with pytest.raises(ValidationError):
        TaskAttachmentRef(entity_type="totallymadeup", entity_id=uuid4())


def test_empty_entity_type_raises():
    with pytest.raises(ValidationError):
        TaskAttachmentRef(entity_type="", entity_id=uuid4())


def test_mixed_case_entity_type_raises():
    with pytest.raises(ValidationError):
        TaskAttachmentRef(entity_type="Plasmid", entity_id=uuid4())


def test_whitespace_entity_type_raises():
    with pytest.raises(ValidationError):
        TaskAttachmentRef(entity_type=" task", entity_id=uuid4())


# ---------------------------------------------------------------------------
# Acceptance cases — every member of KNOWN_ENTITY_TYPES must be accepted
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("entity_type", KNOWN_ENTITY_TYPES)
def test_known_entity_type_accepted(entity_type: str):
    ref = TaskAttachmentRef(entity_type=entity_type, entity_id=uuid4())
    assert ref.entity_type == entity_type
