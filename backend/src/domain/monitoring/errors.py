from __future__ import annotations


class MonitoringError(Exception):
    """Base class for monitoring domain errors."""


class InvalidWindowError(MonitoringError):
    """The requested history window is not supported."""


class InvalidMetricError(MonitoringError):
    """The requested history metric is not supported."""
