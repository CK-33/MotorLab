"""Graficos Plotly dark da v2.0 (estilo Taipy) para v1, v2 (7c) e pontos cegos."""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
from numpy.typing import NDArray

from motorlab.validation.catalog_curves import CatalogCurves

PRIMARY_COLOR = "#E6EAF2"
V1_COLOR = "#8B95A7"
V2_COLOR = "#FF5C35"
CAT_COLOR = "#2DD4BF"
GRID_COLOR = "#262C3A"
CARD_BG = "rgba(22, 25, 34, 0.72)"
PAPER_BG = "rgba(0, 0, 0, 0)"


def plotly_double_cage_blind_overlay(
    speed_ratio: NDArray[np.float64],
    v1_torque_pu: NDArray[np.float64] | None,
    v2_torque_pu: NDArray[np.float64],
    curves: CatalogCurves | None = None,
    title: str = "Comparacao cega: conjugado vs rotacao (pu)",
) -> go.Figure:
    """Constroi figura Plotly dark com curvas v1, v2 (7c) e pontos de catalogo."""
    fig = go.Figure()

    if v1_torque_pu is not None:
        fig.add_trace(
            go.Scatter(
                x=speed_ratio,
                y=v1_torque_pu,
                mode="lines",
                name="Gaiola simples (v1)",
                line={"color": V1_COLOR, "width": 2, "dash": "dash"},
                hovertemplate="n/ns = %{x:.3f}<br>C/Cn (v1) = %{y:.3f} pu<extra></extra>",
            )
        )

    fig.add_trace(
        go.Scatter(
            x=speed_ratio,
            y=v2_torque_pu,
            mode="lines",
            name="Dupla gaiola (v2 — 7c)",
            line={"color": V2_COLOR, "width": 2.6},
            hovertemplate="n/ns = %{x:.3f}<br>C/Cn (v2) = %{y:.3f} pu<extra></extra>",
        )
    )

    if curves is not None and curves.has_torque_curve:
        s_pts, c_pts = curves.torque_arrays()
        n_pts = 1.0 - s_pts
        err_y = curves.uncertainty.torque_pu if curves.uncertainty else 0.0
        err_x = (
            (curves.uncertainty.speed_pct / 100.0) * np.maximum(n_pts, 0.05)
            if curves.uncertainty
            else 0.0
        )
        fig.add_trace(
            go.Scatter(
                x=n_pts,
                y=c_pts,
                mode="markers",
                name="Catalogo (teste cego)",
                marker={"color": CAT_COLOR, "size": 9, "symbol": "diamond"},
                error_y={"type": "constant", "value": err_y, "visible": err_y > 0},
                error_x=(
                    {"type": "data", "array": err_x, "visible": True}
                    if curves.uncertainty
                    else None
                ),
                hovertemplate=("n/ns = %{x:.2f}<br>Catalogo = %{y:.2f} pu<extra></extra>"),
            )
        )

    if curves is not None and curves.c_min_pu is not None:
        fig.add_hline(
            y=curves.c_min_pu,
            line_dash="dot",
            line_color=CAT_COLOR,
            annotation_text=f"Cmin catalogo ({curves.c_min_pu:.2f} pu)",
            annotation_position="bottom right",
            annotation_font_color=CAT_COLOR,
        )

    if curves is not None and curves.peak_speed_ratio_range is not None:
        lo, hi = curves.peak_speed_ratio_range
        fig.add_vrect(
            x0=lo,
            x1=hi,
            fillcolor="#94A3B8",
            opacity=0.14,
            line_width=0,
            annotation_text="Faixa pico",
            annotation_position="top left",
            annotation_font_color="#CBD5E1",
        )

    fig.update_layout(
        title={"text": title, "font": {"color": PRIMARY_COLOR, "size": 15}},
        xaxis_title="Rotacao relativa (n / n_s)",
        yaxis_title="Conjugado relativo (C / C_n, pu)",
        template="plotly_dark",
        paper_bgcolor=PAPER_BG,
        plot_bgcolor=CARD_BG,
        font={"color": "#CBD5E1"},
        hovermode="x unified",
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "x": 0},
        margin={"l": 50, "r": 20, "t": 72, "b": 48},
        xaxis={"gridcolor": GRID_COLOR, "zerolinecolor": GRID_COLOR},
        yaxis={"gridcolor": GRID_COLOR, "zerolinecolor": GRID_COLOR},
    )
    return fig


def plotly_kpi_gauge(
    title: str,
    value: float,
    min_val: float = 0.0,
    max_val: float = 100.0,
    suffix: str = "",
    accent: str = V2_COLOR,
) -> go.Figure:
    """Gauge circular minimalista dark (estilo card Taipy) para KPIs."""
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=value,
            number={"suffix": suffix, "font": {"color": "#F8FAFC", "size": 26}},
            title={"text": title, "font": {"color": "#94A3B8", "size": 12}},
            gauge={
                "axis": {"range": [min_val, max_val], "tickcolor": "#475569"},
                "bar": {"color": accent, "thickness": 0.28},
                "bgcolor": "#1F2533",
                "borderwidth": 0,
            },
        )
    )
    fig.update_layout(
        paper_bgcolor=PAPER_BG,
        plot_bgcolor=PAPER_BG,
        margin={"l": 18, "r": 18, "t": 40, "b": 16},
        height=185,
    )
    return fig
