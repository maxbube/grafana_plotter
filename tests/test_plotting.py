from datetime import UTC, datetime

from grafana_plotter.config import ChartConfig, TimeRangeConfig
from grafana_plotter.plotting import _auto_y_max, render_chart
from grafana_plotter.series import DataPoint, TimeSeries


def test_render_chart_writes_png(tmp_path):
    output = tmp_path / "chart.png"
    chart = ChartConfig(
        title="Synthetic Chart",
        output=output,
        range=TimeRangeConfig(from_="now-5m", to="now"),
        queries=[{"expr": "up"}],
    )
    series = [
        TimeSeries(
            name="up",
            labels={"job": "test"},
            points=(
                DataPoint(datetime(2026, 5, 6, 12, 0, tzinfo=UTC), 1.0),
                DataPoint(datetime(2026, 5, 6, 12, 1, tzinfo=UTC), 2.0),
            ),
        )
    ]

    rendered = render_chart(chart, series)

    assert rendered == output
    assert output.exists()
    assert output.stat().st_size > 0


def test_render_chart_writes_stacked_percent_chart_with_stats(tmp_path):
    output = tmp_path / "cpu.png"
    chart = ChartConfig(
        title="CPU Usage",
        output=output,
        display="stacked_area",
        y_unit="percent",
        y_min=0,
        y_max=100,
        show_stats=True,
        range=TimeRangeConfig(from_="now-5m", to="now"),
        queries=[{"expr": "up"}],
    )
    series = [
        TimeSeries(
            name="system",
            labels={"mode": "system"},
            points=(
                DataPoint(datetime(2026, 5, 6, 12, 0, tzinfo=UTC), 2.0),
                DataPoint(datetime(2026, 5, 6, 12, 1, tzinfo=UTC), 3.0),
            ),
        ),
        TimeSeries(
            name="user",
            labels={"mode": "user"},
            points=(
                DataPoint(datetime(2026, 5, 6, 12, 0, tzinfo=UTC), 30.0),
                DataPoint(datetime(2026, 5, 6, 12, 1, tzinfo=UTC), 40.0),
            ),
        ),
    ]

    rendered = render_chart(chart, series)

    assert rendered == output
    assert output.exists()
    assert output.stat().st_size > 0


def test_auto_y_max_uses_highest_stacked_value_for_percent_chart(tmp_path):
    chart = ChartConfig(
        title="CPU Usage",
        output=tmp_path / "cpu.png",
        display="stacked_area",
        y_unit="percent",
        y_min=0,
        show_stats=True,
        range=TimeRangeConfig(from_="now-5m", to="now"),
        queries=[{"expr": "up"}],
    )
    timestamp = datetime(2026, 5, 6, 12, 0, tzinfo=UTC)
    series = [
        TimeSeries(
            name="system",
            labels={"mode": "system"},
            points=(DataPoint(timestamp, 10.0),),
        ),
        TimeSeries(
            name="user",
            labels={"mode": "user"},
            points=(DataPoint(timestamp, 35.0),),
        ),
    ]

    assert _auto_y_max(chart, series) == 60
