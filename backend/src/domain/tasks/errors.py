from __future__ import annotations


class TaskError(Exception):
    pass


class TaskNotFoundError(TaskError):
    pass


class BoardNotFoundError(TaskError):
    pass


class CyclicParentError(TaskError):
    pass


class InvalidStatusTransitionError(TaskError):
    pass


class DuplicateColumnSemanticError(TaskError):
    pass
