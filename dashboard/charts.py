"""Plotly figures with a consistent, accessible style.

Colours come from a validated categorical palette (fixed slot order, checked
for colour-vision deficiency separation). Values and labels use text colours,
never the series colour, and every chart has hover tooltips.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

CURRENCY = "$"

# Palette roles (light mode).
SERIES = ["#257de0", "#f47230", "#00b894"]  # categorical slots 1-3, always in this order
TEXT_PRIMARY = "#191919"
TEXT_SECONDARY = "#666666"
GRID = "#e7e7e7"
BASELINE = "#c2c2c2"
SURFACE = "#ffffff"
FONT = "Inter, system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"


def money(value: float, decimals: int = 0) -> str:
    """Format a value as currency, abbreviating thousands and millions."""
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value >= 1_000_000:
        return f"{sign}{CURRENCY}{value / 1_000_000:.2f}M"
    if value >= 10_000:
        return f"{sign}{CURRENCY}{value / 1_000:.1f}K"
    return f"{sign}{CURRENCY}{value:,.{decimals}f}"


def _base_layout(fig: go.Figure, *, height: int = 340, legend: bool = False) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=16, t=16 if not legend else 40, b=8),
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(family=FONT, color=TEXT_SECONDARY, size=13),
        hoverlabel=dict(bgcolor=SURFACE, bordercolor=BASELINE, font=dict(family=FONT, color=TEXT_PRIMARY, size=13)),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, font=dict(color=TEXT_SECONDARY), title_text=""),
        separators=".,",
    )
    fig.update_xaxes(showgrid=False, linecolor=BASELINE, ticks="", tickfont=dict(color=TEXT_SECONDARY))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, ticks="", tickfont=dict(color=TEXT_SECONDARY))
    return fig


def revenue_trend(df: pd.DataFrame, period_label: str) -> go.Figure:
    """Single-series revenue line. ``df`` has columns ``period`` and ``revenue``."""
    fig = go.Figure(
        go.Scatter(
            x=df["period"],
            y=df["revenue"],
            mode="lines+markers" if len(df) <= 31 else "lines",
            line=dict(color=SERIES[0], width=2),
            marker=dict(size=8, color=SERIES[0], line=dict(color=SURFACE, width=2)),
            fill="tozeroy",
            fillcolor="rgba(37, 125, 224, 0.08)",
            hovertemplate=f"<b>%{{x|%d %b %Y}}</b><br>Revenue: {CURRENCY}%{{y:,.0f}}<extra></extra>",
            name="Revenue",
        )
    )
    fig.update_yaxes(tickprefix=CURRENCY, tickformat="~s", rangemode="tozero")
    fig.update_layout(hovermode="x unified" if len(df) > 31 else "closest")
    fig.update_xaxes(hoverformat=f"Week of %d %b %Y" if period_label == "week" else None)
    return _base_layout(fig)


def channel_trend(df: pd.DataFrame, all_channels: list[str]) -> go.Figure:
    """Revenue over time split by channel. ``df`` has ``period``, ``channel`` and ``revenue``.

    Colours are assigned from ``all_channels`` (every channel in the dataset), so a
    channel keeps its colour when filters remove the others.
    """
    fig = go.Figure()
    colors = {channel: SERIES[i % len(SERIES)] for i, channel in enumerate(all_channels)}
    for channel in [c for c in all_channels if c in set(df["channel"])]:
        part = df[df["channel"] == channel]
        color = colors[channel]
        fig.add_trace(
            go.Scatter(
                x=part["period"],
                y=part["revenue"],
                mode="lines",
                name=channel,
                line=dict(color=color, width=2),
                hovertemplate=f"{channel}: {CURRENCY}%{{y:,.0f}}<extra></extra>",
            )
        )
    fig.update_yaxes(tickprefix=CURRENCY, tickformat="~s", rangemode="tozero")
    fig.update_layout(hovermode="x unified")
    return _base_layout(fig, legend=True)


def revenue_bar(df: pd.DataFrame, column: str) -> go.Figure:
    """Horizontal bar of revenue per category/region, largest at the top, values labelled."""
    data = df.sort_values("revenue")
    fig = go.Figure(
        go.Bar(
            x=data["revenue"],
            y=data[column],
            orientation="h",
            marker=dict(color=SERIES[0], cornerradius=4),
            text=[f"{money(v)}  ·  {s:.0%}" for v, s in zip(data["revenue"], data["share"])],
            textposition="outside",
            textfont=dict(color=TEXT_PRIMARY, size=12),
            cliponaxis=False,
            customdata=data[["orders", "share"]],
            hovertemplate=(
                "<b>%{y}</b><br>Revenue: " + CURRENCY + "%{x:,.0f}<br>Orders: %{customdata[0]:,}"
                "<br>Share: %{customdata[1]:.1%}<extra></extra>"
            ),
        )
    )
    fig.update_traces(width=0.6)
    fig.update_xaxes(showticklabels=False, showgrid=False, showline=False, range=[0, data["revenue"].max() * 1.35])
    fig.update_yaxes(showgrid=False, tickfont=dict(color=TEXT_PRIMARY))
    return _base_layout(fig, height=max(220, 52 * len(data)))
