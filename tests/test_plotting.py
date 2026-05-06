from datetime import UTC, datetime

from grafana_plotter.config import ChartConfig, TimeRangeConfig
from grafana_plotter.plotting import render_chart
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
