from __future__ import annotations


class ReferenceNotFoundError(Exception):
    """Raised when a reference cannot be found."""

    def __init__(self, message: str = "Reference not found") -> None:
        super().__init__(message)


class CollectionNotFoundError(Exception):
    """Raised when a collection cannot be found."""

    def __init__(self, message: str = "Collection not found") -> None:
        super().__init__(message)
