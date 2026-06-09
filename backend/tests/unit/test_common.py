from __future__ import annotations

from src.domain.common.entities import BaseEntity


def test_base_entity_has_uuid_id():
    entity = BaseEntity()
    assert entity.id is not None


def test_base_entity_has_timestamps():
    entity = BaseEntity()
    assert entity.created_at is not None
    assert entity.updated_at is not None


def test_two_entities_have_different_ids():
    e1 = BaseEntity()
    e2 = BaseEntity()
    assert e1.id != e2.id
