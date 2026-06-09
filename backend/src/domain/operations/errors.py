from __future__ import annotations

from uuid import UUID


class ChoreNotFoundError(Exception):
    def __init__(self, chore_id: UUID):
        self.chore_id = chore_id
        super().__init__(f"Chore not found: {chore_id}")


class EquipmentNotFoundError(Exception):
    def __init__(self, equipment_id: UUID):
        self.equipment_id = equipment_id
        super().__init__(f"Equipment not found: {equipment_id}")
