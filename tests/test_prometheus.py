from datetime import UTC, datetime

import httpx
import pytest

from grafana_plotter.config import DatasourceConfig
from grafana_plotter.prometheus import (
    PrometheusClient,
    PrometheusError,
    parse_query_range_response,
)


def test_parse_query_range_response_normalizes_matrix_results():
    payload = {
        "status": "success",
        "data": {
            "resultType": "matrix",
            "result": [
                {
                    "metric": {"job": "node", "instance": "localhost:9100"},
                    "values": [["1778076000", "1.5"], ["1778076060", "2.5"]],
                }
            ],
        },
    }

    series = parse_query_range_response(payload, legend="{{job}} {{instance}}")

    assert len(series) == 1
    assert series[0].name == "node localhost:9100"
    assert series[0].labels == {"job": "node", "instance": "localhost:9100"}
    assert series[0].points[0].timestamp == datetime.fromtimestamp(1778076000, tz=UTC)
    assert series[0].points[0].value == 1.5


def test_prometheus_client_passes_tls_verify_to_httpx(monkeypatch):
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"status": "success", "data": {"resultType": "matrix", "result": []}}

    class FakeClient:
        def __init__(self, **kwargs):
            captured.update(kwargs)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return None

        def get(self, url, params):
            return FakeResponse()

    monkeypatch.setattr("grafana_plotter.prometheus.httpx.Client", FakeClient)

    client = PrometheusClient(
        DatasourceConfig(url="https://prometheus.example.com", tls_verify=False)
    )

    client._request("/api/v1/query_range", params={})

    assert captured["verify"] is False


def test_prometheus_client_sends_bearer_token_header(monkeypatch):
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"status": "success", "data": {"resultType": "matrix", "result": []}}

    class FakeClient:
        def __init__(self, **kwargs):
            captured.update(kwargs)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return None

        def get(self, url, params):
            captured["url"] = url
            return FakeResponse()

    monkeypatch.setenv("PMM_API_KEY", "test-api-key")
    monkeypatch.setattr("grafana_plotter.prometheus.httpx.Client", FakeClient)

    client = PrometheusClient(
        DatasourceConfig(
            url="https://pmm.example.com/prometheus",
            bearer_token_env="PMM_API_KEY",
        )
    )

    client._request("/api/v1/query_range", params={})

    assert captured["headers"] == {"Authorization": "Bearer test-api-key"}
    assert captured["url"] == "https://pmm.example.com/prometheus/api/v1/query_range"


def test_prometheus_client_sends_direct_bearer_token_header(monkeypatch):
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"status": "success", "data": {"resultType": "matrix", "result": []}}

    class FakeClient:
        def __init__(self, **kwargs):
            captured.update(kwargs)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return None

        def get(self, url, params):
            return FakeResponse()

    monkeypatch.setattr("grafana_plotter.prometheus.httpx.Client", FakeClient)

    client = PrometheusClient(
        DatasourceConfig(
            url="https://localhost:8443/prometheus",
            bearer_token="direct-api-key",
        )
    )

    client._request("/api/v1/query_range", params={})

    assert captured["headers"] == {"Authorization": "Bearer direct-api-key"}


def test_prometheus_client_fails_when_bearer_token_env_is_missing(monkeypatch):
    monkeypatch.delenv("PMM_API_KEY", raising=False)
    client = PrometheusClient(
        DatasourceConfig(
            url="https://localhost:8443/prometheus",
            bearer_token_env="PMM_API_KEY",
        )
    )

    with pytest.raises(PrometheusError, match="Environment variable 'PMM_API_KEY' is not set"):
        client._headers()


def test_prometheus_client_explains_connection_failures(monkeypatch):
    class FakeClient:
        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return None

        def get(self, url, params):
            raise httpx.ConnectError("[Errno 8] nodename nor servname provided")

    monkeypatch.setattr("grafana_plotter.prometheus.httpx.Client", FakeClient)
    client = PrometheusClient(DatasourceConfig(url="https://pmm.example.com/prometheus"))

    with pytest.raises(PrometheusError, match="Check datasource.url"):
        client._request("/api/v1/query_range", params={})
