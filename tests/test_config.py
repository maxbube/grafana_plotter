from datetime import UTC, datetime, timedelta

from grafana_plotter.config import TimeRangeConfig, load_config, parse_duration, resolve_time_range


def test_load_config_parses_yaml(tmp_path):
    config_path = tmp_path / "chart.yaml"
    config_path.write_text(
        """
datasource:
  type: prometheus
  url: http://localhost:9090/
  tls_verify: false
chart:
  title: Test Chart
  output: out/test.png
  range:
    from: now-1h
    to: now
  queries:
    - expr: up
      step: 30s
""",
        encoding="utf-8",
    )

    config = load_config(config_path)

    assert config.datasource.url == "http://localhost:9090"
    assert config.datasource.tls_verify is False
    assert config.chart.title == "Test Chart"
    assert config.chart.queries[0].expr == "up"


def test_resolve_time_range_supports_now_offsets():
    now = datetime(2026, 5, 6, 12, 0, tzinfo=UTC)
    time_range = TimeRangeConfig(from_="now-6h", to="now")

    start, end = resolve_time_range(time_range, now=now)

    assert start == now - timedelta(hours=6)
    assert end == now


def test_parse_duration_supports_compact_units():
    assert parse_duration("30s") == timedelta(seconds=30)
    assert parse_duration("5m") == timedelta(minutes=5)
    assert parse_duration("1h") == timedelta(hours=1)
