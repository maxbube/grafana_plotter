from __future__ import annotations

from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt

from grafana_plotter.config import ChartConfig
from grafana_plotter.series import TimeSeries


_BACKGROUND = "#f8fafc"
_PLOT_BACKGROUND = "#ffffff"
_GRID_COLOR = "#e2e8f0"
_TEXT_COLOR = "#0f172a"
_MUTED_TEXT_COLOR = "#64748b"
_SPINE_COLOR = "#cbd5e1"
_COLORS = (
    "#2563eb",
    "#16a34a",
    "#dc2626",
    "#9333ea",
    "#ea580c",
    "#0891b2",
    "#be123c",
    "#4f46e5",
)


def render_chart(chart: ChartConfig, series: list[TimeSeries]) -> Path:
    output = chart.output
    output.parent.mkdir(parents=True, exist_ok=True)

    timezone = _load_timezone(chart.timezone)
    dpi = 120
    fig_width = chart.width / dpi
    fig_height = chart.height / dpi

    fig, axis = plt.subplots(figsize=(fig_width, fig_height), dpi=dpi)
    try:
        _style_figure(fig, axis)

        plotted = False
        for index, item in enumerate(series):
            if item.is_empty:
                continue
            timestamps = [point.timestamp.astimezone(timezone) for point in item.points]
            values = [point.value for point in item.points]
            axis.plot(
                timestamps,
                values,
                color=_COLORS[index % len(_COLORS)],
                label=item.name,
                linewidth=2.2,
                solid_capstyle="round",
                solid_joinstyle="round",
            )
            plotted = True

        axis.set_title(chart.title, color=_TEXT_COLOR, fontsize=16, fontweight="bold", pad=18)
        if chart.y_label:
            axis.set_ylabel(chart.y_label, color=_MUTED_TEXT_COLOR, labelpad=10)
        axis.set_xlabel(f"Time ({chart.timezone})", color=_MUTED_TEXT_COLOR, labelpad=12)
        axis.grid(True, color=_GRID_COLOR, linewidth=0.8)
        axis.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d %H:%M", tz=timezone))
        axis.margins(x=0.02, y=0.08)

        if plotted:
            _style_legend(axis)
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

        fig.autofmt_xdate(rotation=30, ha="right")
        fig.tight_layout(pad=2.0)
        fig.savefig(output, bbox_inches="tight", facecolor=fig.get_facecolor())
    finally:
        plt.close(fig)

    return output


def _load_timezone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"unknown timezone {name!r}") from exc


def _style_figure(fig, axis) -> None:
    fig.patch.set_facecolor(_BACKGROUND)
    axis.set_facecolor(_PLOT_BACKGROUND)
    axis.tick_params(colors=_MUTED_TEXT_COLOR, labelsize=9)

    axis.spines["top"].set_visible(False)
    axis.spines["right"].set_visible(False)
    axis.spines["left"].set_color(_SPINE_COLOR)
    axis.spines["bottom"].set_color(_SPINE_COLOR)


def _style_legend(axis) -> None:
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
