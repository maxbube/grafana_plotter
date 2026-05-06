from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator


_DURATION_RE = re.compile(r"^(?P<value>\d+)(?P<unit>ms|s|m|h|d|w)$")
_NOW_RE = re.compile(r"^now(?P<sign>[+-])(?P<duration>\d+(?:ms|s|m|h|d|w))$")


class DatasourceConfig(BaseModel):
    type: Literal["prometheus"] = "prometheus"
    url: str
    bearer_token: str | None = None
    bearer_token_env: str | None = None
    username: str | None = None
    password: str | None = None
    password_env: str | None = None
    timeout_seconds: float = Field(default=30.0, gt=0)
    tls_verify: bool = True

    @field_validator("url")
    @classmethod
    def normalize_url(cls, value: str) -> str:
        value = value.strip().rstrip("/")
        if not value:
            raise ValueError("datasource.url is required")
        if not value.startswith(("http://", "https://")):
            raise ValueError("datasource.url must start with http:// or https://")
        return value


class TimeRangeConfig(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    from_: str | int | float = Field(alias="from")
    to: str | int | float = "now"


class QueryConfig(BaseModel):
    expr: str = Field(min_length=1)
    legend: str | None = None
    step: str = "60s"

    @field_validator("step")
    @classmethod
    def validate_step(cls, value: str) -> str:
        parse_duration(value)
        return value


class ChartConfig(BaseModel):
    title: str = "Grafana Plotter Chart"
    output: Path
    width: int = Field(default=1200, gt=0)
    height: int = Field(default=700, gt=0)
    timezone: str = "UTC"
    range: TimeRangeConfig
    queries: list[QueryConfig] = Field(min_length=1)
    y_label: str | None = None
    display: Literal["line", "area", "stacked_area"] = "line"
    y_unit: Literal["number", "percent"] = "number"
    y_min: float | None = None
    y_max: float | None = None
    show_stats: bool = False


class PlotterConfig(BaseModel):
    datasource: DatasourceConfig
    chart: ChartConfig


def load_config(path: str | Path) -> PlotterConfig:
    config_path = Path(path)
    with config_path.open("r", encoding="utf-8") as config_file:
        raw_config = yaml.safe_load(config_file)

    if not isinstance(raw_config, dict):
        raise ValueError(f"{config_path} must contain a YAML mapping")

    return PlotterConfig.model_validate(raw_config)


def parse_duration(value: str) -> timedelta:
    match = _DURATION_RE.fullmatch(value.strip())
    if not match:
        raise ValueError(f"invalid duration {value!r}; expected examples: 30s, 5m, 1h")

    amount = int(match.group("value"))
    unit = match.group("unit")
    if unit == "ms":
        return timedelta(milliseconds=amount)
    if unit == "s":
        return timedelta(seconds=amount)
    if unit == "m":
        return timedelta(minutes=amount)
    if unit == "h":
        return timedelta(hours=amount)
    if unit == "d":
        return timedelta(days=amount)
    if unit == "w":
        return timedelta(weeks=amount)
    raise ValueError(f"unsupported duration unit {unit!r}")


def resolve_time_range(
    time_range: TimeRangeConfig,
    *,
    now: datetime | None = None,
) -> tuple[datetime, datetime]:
    reference = now or datetime.now(UTC)
    start = resolve_time_expression(time_range.from_, now=reference)
    end = resolve_time_expression(time_range.to, now=reference)

    if start >= end:
        raise ValueError("chart.range.from must be earlier than chart.range.to")

    return start, end


def resolve_time_expression(value: str | int | float, *, now: datetime) -> datetime:
    if isinstance(value, int | float):
        return datetime.fromtimestamp(value, tz=UTC)

    text = value.strip()
    if text == "now":
        return _ensure_utc(now)

    now_match = _NOW_RE.fullmatch(text)
    if now_match:
        delta = parse_duration(now_match.group("duration"))
        if now_match.group("sign") == "-":
            return _ensure_utc(now) - delta
        return _ensure_utc(now) + delta

    try:
        return datetime.fromtimestamp(float(text), tz=UTC)
    except ValueError:
        pass

    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"invalid time expression {value!r}") from exc

    return _ensure_utc(parsed)


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)
