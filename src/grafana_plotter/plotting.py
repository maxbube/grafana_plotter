from __future__ import annotations

from math import ceil
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

from grafana_plotter.config import ChartConfig
from grafana_plotter.series import TimeSeries


_BACKGROUND = "#ffffff"
_PLOT_BACKGROUND = "#ffffff"
_GRID_COLOR = "#e6e6e6"
_TEXT_COLOR = "#1f2933"
_MUTED_TEXT_COLOR = "#4b5563"
_SPINE_COLOR = "#dddddd"
_COLORS = (
    "#e24d42",
    "#1f78c1",
    "#ba43a9",
    "#f2cc0c",
    "#e5a037",
    "#508642",
    "#705da0",
    "#cca300",
)


def render_chart(chart: ChartConfig, series: list[TimeSeries]) -> Path:
    output = chart.output
    output.parent.mkdir(parents=True, exist_ok=True)

    timezone = _load_timezone(chart.timezone)
    dpi = 100
    fig_width = chart.width / dpi
    fig_height = chart.height / dpi

    fig, axis = plt.subplots(figsize=(fig_width, fig_height), dpi=dpi)
    try:
        _style_figure(fig, axis)

        active_series = [item for item in series if not item.is_empty]
        plotted = bool(active_series)
        if chart.display == "stacked_area":
            _plot_stacked_area(axis, active_series, timezone)
        else:
            _plot_lines(axis, active_series, timezone, fill=chart.display == "area")

        axis.set_title(chart.title, color=_TEXT_COLOR, fontsize=11, loc="left", pad=10)
        if chart.y_label:
            axis.set_ylabel(chart.y_label, color=_MUTED_TEXT_COLOR, labelpad=10)
        axis.grid(True, color=_GRID_COLOR, linewidth=0.8)
        axis.xaxis.set_major_formatter(mdates.DateFormatter("%m/%d %H:%M", tz=timezone))
        axis.margins(x=0, y=0.02)
        _style_y_axis(axis, chart, active_series)

        if plotted:
            _style_legend(axis, chart)
            if chart.show_stats:
                _add_stats_table(axis, active_series, chart)
        else:
            axis.text(
                0.5,
                0.5,
                "No data returned",
                transform=axis.transAxes,
                ha="center",
                va="center",
                color=_MUTED_TEXT_COLOR,
                fontsize=14,
            )

        fig.autofmt_xdate(rotation=0, ha="center")
        fig.tight_layout(pad=1.0)
        fig.savefig(output, bbox_inches="tight", facecolor=fig.get_facecolor())
    finally:
        plt.close(fig)

    return output


def _load_timezone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"unknown timezone {name!r}") from exc


def _plot_lines(axis, series: list[TimeSeries], timezone: ZoneInfo, *, fill: bool) -> None:
    for index, item in enumerate(series):
        timestamps = [point.timestamp.astimezone(timezone) for point in item.points]
        values = [point.value for point in item.points]
        color = _COLORS[index % len(_COLORS)]
        axis.plot(
            timestamps,
            values,
            color=color,
            label=item.name,
            linewidth=1.2,
            solid_capstyle="round",
            solid_joinstyle="round",
        )
        if fill:
            axis.fill_between(timestamps, values, color=color, alpha=0.25)


def _plot_stacked_area(axis, series: list[TimeSeries], timezone: ZoneInfo) -> None:
    if not series:
        return

    timestamps = sorted({point.timestamp for item in series for point in item.points})
    localized_timestamps = [timestamp.astimezone(timezone) for timestamp in timestamps]
    values_by_series = []
    for item in series:
        values_by_timestamp = {point.timestamp: point.value for point in item.points}
        values_by_series.append([values_by_timestamp.get(timestamp, 0.0) for timestamp in timestamps])

    colors = [_COLORS[index % len(_COLORS)] for index, _ in enumerate(series)]
    axis.stackplot(
        localized_timestamps,
        values_by_series,
        labels=[item.name for item in series],
        colors=colors,
        alpha=0.42,
        linewidth=0.7,
        edgecolor=colors,
    )


def _style_figure(fig, axis) -> None:
    fig.patch.set_facecolor(_BACKGROUND)
    axis.set_facecolor(_PLOT_BACKGROUND)
    axis.tick_params(colors=_MUTED_TEXT_COLOR, labelsize=8)

    axis.spines["top"].set_visible(False)
    axis.spines["right"].set_visible(False)
    axis.spines["left"].set_color(_SPINE_COLOR)
    axis.spines["bottom"].set_color(_SPINE_COLOR)


def _style_y_axis(axis, chart: ChartConfig, series: list[TimeSeries]) -> None:
    y_max = chart.y_max
    if y_max is None and series:
        y_max = _auto_y_max(chart, series)

    if chart.y_min is not None or y_max is not None:
        axis.set_ylim(bottom=chart.y_min, top=y_max)
    if chart.y_unit == "percent":
        axis.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:.2f}%"))


def _auto_y_max(chart: ChartConfig, series: list[TimeSeries]) -> float | None:
    highest_value = _highest_stacked_value(series) if chart.display == "stacked_area" else _highest_value(series)
    if highest_value <= 0:
        return None

    padded_value = highest_value * 1.12
    if chart.y_unit == "percent":
        return min(100.0, _round_up(padded_value))
    return _round_up(padded_value)


def _highest_value(series: list[TimeSeries]) -> float:
    return max((point.value for item in series for point in item.points), default=0.0)


def _highest_stacked_value(series: list[TimeSeries]) -> float:
    totals_by_timestamp: dict[object, float] = {}
    for item in series:
        for point in item.points:
            totals_by_timestamp[point.timestamp] = totals_by_timestamp.get(point.timestamp, 0.0) + point.value
    return max(totals_by_timestamp.values(), default=0.0)


def _round_up(value: float) -> float:
    if value <= 10:
        increment = 1
    elif value <= 50:
        increment = 5
    elif value <= 100:
        increment = 10
    else:
        increment = 25
    return ceil(value / increment) * increment


def _style_legend(axis, chart: ChartConfig) -> None:
    if chart.show_stats:
        return

    legend = axis.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.18),
        ncol=3,
        frameon=True,
        fancybox=True,
        shadow=False,
    )
    legend.get_frame().set_facecolor(_PLOT_BACKGROUND)
    legend.get_frame().set_edgecolor(_SPINE_COLOR)
    legend.get_frame().set_alpha(0.95)
    for text in legend.get_texts():
        text.set_color(_TEXT_COLOR)


def _add_stats_table(axis, series: list[TimeSeries], chart: ChartConfig) -> None:
    table_rows = [
        [
            item.name,
            _format_value(mean(point.value for point in item.points), chart),
            _format_value(max(point.value for point in item.points), chart),
            _format_value(min(point.value for point in item.points), chart),
        ]
        for item in series
        if item.points
    ]
    if not table_rows:
        return

    table = axis.table(
        cellText=table_rows,
        colLabels=["Name", "Mean", "Max", "Min"],
        loc="bottom",
        cellLoc="right",
        colLoc="right",
        bbox=[0, -0.48, 1, 0.34],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(8)

    for (row, column), cell in table.get_celld().items():
        cell.set_edgecolor(_GRID_COLOR)
        cell.set_linewidth(0.6)
        cell.set_facecolor(_PLOT_BACKGROUND)
        cell.visible_edges = "horizontal"
        cell.get_text().set_color(_MUTED_TEXT_COLOR)
        if row == 0:
            cell.get_text().set_color("#2563eb")
            cell.get_text().set_weight("bold")
        if column == 0:
            cell.get_text().set_ha("left")

    for index, _ in enumerate(table_rows, start=1):
        table[(index, 0)].get_text().set_color(_COLORS[(index - 1) % len(_COLORS)])


def _format_value(value: float, chart: ChartConfig) -> str:
    if chart.y_unit == "percent":
        return f"{value:.2f}%"
    return f"{value:.2f}"
