from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class DataPoint:
    """One timestamped numeric sample."""

    timestamp: datetime
    value: float


@dataclass(frozen=True)
class TimeSeries:
    """Datasource-agnostic series consumed by renderers."""

    name: str
    points: tuple[DataPoint, ...]
    labels: dict[str, str]

    @property
    def is_empty(self) -> bool:
        return not self.points
