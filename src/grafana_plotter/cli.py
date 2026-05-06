from __future__ import annotations

from pathlib import Path

import typer

from grafana_plotter.config import load_config, resolve_time_range
from grafana_plotter.plotting import render_chart
from grafana_plotter.prometheus import PrometheusClient


app = typer.Typer(help="Render static charts from time-series datasource APIs.")


@app.command()
def render(
    config_path: Path = typer.Argument(
        ...,
        exists=True,
        dir_okay=False,
        readable=True,
        help="Path to a grafana-plotter YAML config file.",
    ),
) -> None:
    """Query the datasource and write the configured chart image."""
    config = load_config(config_path)
    start, end = resolve_time_range(config.chart.range)
    client = PrometheusClient(config.datasource)

    series = []
    for query in config.chart.queries:
        series.extend(client.query_range(query, start=start, end=end))

    output = render_chart(config.chart, series)
    typer.echo(f"Rendered {output}")


if __name__ == "__main__":
    app()
