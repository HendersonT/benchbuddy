from __future__ import annotations

from uuid import UUID


class ChecklistNotFoundError(Exception):
    def __init__(self, checklist_id: UUID):
        self.checklist_id = checklist_id
        super().__init__(f"Onboarding checklist not found: {checklist_id}")


class AssignmentNotFoundError(Exception):
    def __init__(self, assignment_id: UUID):
        self.assignment_id = assignment_id
        super().__init__(f"Onboarding assignment not found: {assignment_id}")


class ItemNotFoundError(Exception):
    def __init__(self, item_id: UUID):
        self.item_id = item_id
        super().__init__(f"Checklist item not found: {item_id}")


class ItemAlreadyCompletedError(Exception):
    def __init__(self, item_id: UUID):
        self.item_id = item_id
        super().__init__(f"Checklist item already completed: {item_id}")


class SelfVerificationError(Exception):
    def __init__(self, item_id: UUID):
        self.item_id = item_id
        super().__init__(f"Cannot verify own item: {item_id}")
