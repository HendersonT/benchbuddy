from __future__ import annotations


class FileNotFoundError_(Exception):
    """Raised when a file cannot be found."""

    def __init__(self, message: str = "File not found") -> None:
        super().__init__(message)


class FolderNotFoundError(Exception):
    """Raised when a folder cannot be found."""

    def __init__(self, message: str = "Folder not found") -> None:
        super().__init__(message)


class FileTooLargeError(Exception):
    """Raised when an uploaded file exceeds the size limit."""

    def __init__(self, message: str = "File exceeds maximum upload size") -> None:
        super().__init__(message)
