from __future__ import annotations

import os
from datetime import UTC, datetime
from typing import Any

import httpx

from grafana_plotter.config import DatasourceConfig, QueryConfig
from grafana_plotter.series import DataPoint, TimeSeries


class PrometheusError(RuntimeError):
    """Raised when a Prometheus-compatible API request fails."""


class PrometheusClient:
    def __init__(self, config: DatasourceConfig) -> None:
        self._config = config

    def query_range(
        self,
        query: QueryConfig,
        *,
        start: datetime,
        end: datetime,
    ) -> list[TimeSeries]:
        payload = self._request(
            "/api/v1/query_range",
            params={
                "query": query.expr,
                "start": _to_unix_timestamp(start),
                "end": _to_unix_timestamp(end),
                "step": query.step,
            },
        )
        return parse_query_range_response(payload, legend=query.legend)

    def _request(self, path: str, *, params: dict[str, Any]) -> dict[str, Any]:
        url = f"{self._config.url}{path}"
        try:
            with httpx.Client(
                timeout=self._config.timeout_seconds,
                headers=self._headers(),
                auth=self._auth(),
                verify=self._config.tls_verify,
            ) as client:
                response = client.get(url, params=params)
                response.raise_for_status()
        except httpx.ConnectError as exc:
            raise PrometheusError(
                f"Prometheus request failed while connecting to {url}. "
                "Check datasource.url and make sure the PMM hostname is resolvable. "
                f"Original error: {exc}"
            ) from exc
        except httpx.HTTPError as exc:
            raise PrometheusError(f"Prometheus request failed: {exc}") from exc

        payload = response.json()
        if payload.get("status") != "success":
            message = payload.get("error") or payload.get("errorType") or "unknown error"
            raise PrometheusError(f"Prometheus API returned an error: {message}")

        return payload

    def _headers(self) -> dict[str, str]:
        token = self._config.bearer_token
        if not token and self._config.bearer_token_env:
            token = os.environ.get(self._config.bearer_token_env)
            if token is None:
                raise PrometheusError(
                    f"Environment variable {self._config.bearer_token_env!r} is not set. "
                    "Set it to your PMM API key or use datasource.bearer_token for a direct token."
                )

        if token:
            return {"Authorization": f"Bearer {token}"}
        return {}

    def _auth(self) -> tuple[str, str] | None:
        password = self._config.password
        if not password and self._config.password_env:
            password = os.environ.get(self._config.password_env)

        if self._config.username and password:
            return (self._config.username, password)
        return None


def parse_query_range_response(
    payload: dict[str, Any],
    *,
    legend: str | None = None,
) -> list[TimeSeries]:
    data = payload.get("data", {})
    result_type = data.get("resultType")
    if result_type != "matrix":
        raise PrometheusError(f"expected matrix resultType, got {result_type!r}")

    series: list[TimeSeries] = []
    for result in data.get("result", []):
        metric = _string_map(result.get("metric", {}))
        points = tuple(
            DataPoint(
                timestamp=datetime.fromtimestamp(float(timestamp), tz=UTC),
                value=float(value),
            )
            for timestamp, value in result.get("values", [])
        )
        series.append(
            TimeSeries(
                name=_series_name(metric, legend=legend),
                points=points,
                labels=metric,
            )
        )

    return series


def _series_name(labels: dict[str, str], *, legend: str | None) -> str:
    if legend:
        name = legend
        for key, value in labels.items():
            name = name.replace(f"{{{{{key}}}}}", value)
        return name

    if "__name__" in labels:
        return labels["__name__"]

    if labels:
        return ", ".join(f'{key}="{value}"' for key, value in sorted(labels.items()))

    return "series"


def _string_map(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        return {}
    return {str(key): str(item) for key, item in value.items()}


def _to_unix_timestamp(value: datetime) -> float:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.timestamp()
