"""Gráficos interativos em Plotly para a interface do MotorLab."""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from motorlab.core.operating import analyze_load
from motorlab.core.units import rpm_to_rad_s
from motorlab.machines.induction.losses import (
    LossAssumptions,
    load_curve,
    peak_efficiency,
)
from motorlab.machines.induction.params import InductionMotor, Supply
from motorlab.machines.induction.starting import StartResult
from motorlab.machines.induction.thevenin import max_torque, thevenin_torque
from motorlab.machines.induction.torque_speed import sync_omega, torque_of_speed

_BRAKING_FILL = "rgba(247, 214, 214, 0.45)"
_MOTOR_FILL = "rgba(216, 239, 216, 0.45)"
_GENERATOR_FILL = "rgba(207, 227, 247, 0.45)"


def _base_layout(fig: go.Figure, title: str) -> None:
    fig.update_layout(
        title=dict(text=title, x=0.0, xanchor="left", font=dict(size=16)),
        template="plotly_white",
        separators=".,",
        hovermode="x unified",
        margin=dict(l=65, r=35, t=75, b=60),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0.0,
        ),
    )


def plotly_torque_speed(
    motor: InductionMotor,
    supply: Supply,
    speed_rpm: float | None = None,
    load=None,
) -> go.Figure:
    """Curva torque × velocidade interativa com escala ancorada no motor."""
    ns = motor.sync_speed_rpm(supply)
    n = np.linspace(-0.6 * ns, 1.6 * ns, 1101)
    slip = 1.0 - n / ns
    torque = np.asarray(thevenin_torque(motor, supply, slip), dtype=float)

    s_max, t_max = max_torque(motor, supply)
    n_max = (1.0 - s_max) * ns
    t_min_gen = float(np.min(torque))

    y_min = -1.15 * abs(t_min_gen) if t_min_gen < 0 else -0.15 * t_max
    y_max = 1.30 * t_max

    fig = go.Figure()

    # Regiões sombreadas
    fig.add_vrect(x0=float(n.min()), x1=0.0, fillcolor=_BRAKING_FILL, line_width=0, layer="below")
    fig.add_vrect(x0=0.0, x1=float(ns), fillcolor=_MOTOR_FILL, line_width=0, layer="below")
    fig.add_vrect(
        x0=float(ns), x1=float(n.max()), fillcolor=_GENERATOR_FILL, line_width=0, layer="below"
    )
    fig.add_hline(y=0.0, line_color="#64748b", line_width=1.0, layer="below")
    fig.add_vline(x=float(ns), line_dash="dot", line_color="#94a3b8", line_width=1.0, layer="below")

    y_label = y_min * 0.88
    for x_pos, text, color in (
        (0.5 * float(n.min()), "Frenagem", "#8a2a2a"),
        (0.5 * float(ns), "Motor", "#2a6a2a"),
        (0.5 * (float(ns) + float(n.max())), "Gerador", "#2a4a8a"),
    ):
        fig.add_annotation(
            x=x_pos,
            y=y_label,
            text=text,
            showarrow=False,
            font=dict(color=color, size=12),
        )

    # Curva do motor
    fig.add_trace(
        go.Scatter(
            x=n,
            y=torque,
            mode="lines",
            name="Motor",
            line=dict(color="#1f3b73", width=2.5),
            customdata=slip * 100.0,
            hovertemplate="Motor: %{y:.1f} N·m (s = %{customdata:.2f} %)<extra></extra>",
        )
    )

    # Curva de carga (mascarada acima de 1.25 * T_máx) e cruzamentos
    t_load_at_nmax: float | None = None
    if load is not None:
        in_motor_range = (n >= 0.0) & (n <= ns)
        t_load = np.full_like(n, np.nan, dtype=float)
        w_range = rpm_to_rad_s(n[in_motor_range])
        t_raw = np.asarray(load(w_range), dtype=float)
        t_load[in_motor_range] = np.where(t_raw <= 1.25 * t_max, t_raw, np.nan)
        t_load_at_nmax = float(load(rpm_to_rad_s(n_max))) if 0.0 <= n_max <= ns else None

        fig.add_trace(
            go.Scatter(
                x=n,
                y=t_load,
                mode="lines",
                name="Carga",
                connectgaps=False,
                line=dict(color="#475569", width=2.0, dash="dash"),
                hovertemplate="Carga: %{y:.1f} N·m<extra></extra>",
            )
        )

        analysis = analyze_load(torque_of_speed(motor, supply), load, sync_omega(motor, supply))
        if analysis.operating is not None:
            c_op = analysis.operating
            fig.add_trace(
                go.Scatter(
                    x=[c_op.speed_rpm],
                    y=[c_op.torque],
                    mode="markers",
                    name="Cruzamento estável",
                    marker=dict(symbol="diamond", size=11, color="#0f766e", line=dict(width=1)),
                    hovertemplate=(
                        f"Cruzamento estável: {c_op.speed_rpm:.0f} rpm, "
                        f"{c_op.torque:.1f} N·m<extra></extra>"
                    ),
                )
            )
        unstable = [c for c in analysis.crossings if c != analysis.operating]
        if unstable:
            fig.add_trace(
                go.Scatter(
                    x=[c.speed_rpm for c in unstable],
                    y=[c.torque for c in unstable],
                    mode="markers",
                    name="Cruzamento instável",
                    marker=dict(
                        symbol="circle-open",
                        size=10,
                        color="#b91c1c",
                        line=dict(width=2),
                    ),
                    hovertemplate="Cruzamento instável: %{x:.0f} rpm, %{y:.1f} N·m<extra></extra>",
                )
            )

    # Pico T_máx e anotação centralizada
    fig.add_trace(
        go.Scatter(
            x=[n_max],
            y=[t_max],
            mode="markers",
            name="Tₘáₓ",
            marker=dict(color="#c0392b", size=9),
            hovertemplate=f"Tₘáₓ: {t_max:.1f} N·m (sₘáₓ = {s_max:.3f})<extra></extra>",
        )
    )
    near_above = t_load_at_nmax is not None and (0.98 * t_max <= t_load_at_nmax <= 1.25 * t_max)
    fig.add_annotation(
        x=float(n_max),
        y=float(t_max),
        text=f"<b>Tₘáₓ = {t_max:.1f} N·m</b><br>sₘáₓ = {s_max:.3f} ({n_max:.0f} rpm)",
        xanchor="center",
        yanchor="top" if near_above else "bottom",
        yshift=-12 if near_above else 10,
        showarrow=False,
        bgcolor="rgba(255, 255, 255, 0.88)",
        bordercolor="rgba(192, 57, 43, 0.35)",
        borderwidth=1,
        borderpad=4,
        font=dict(size=11, color="#1e293b"),
    )

    # Ponto de operação atual
    if speed_rpm is not None:
        s_op = 1.0 - speed_rpm / ns
        t_op = float(thevenin_torque(motor, supply, s_op))
        fig.add_trace(
            go.Scatter(
                x=[speed_rpm],
                y=[t_op],
                mode="markers",
                name="Ponto de operação",
                marker=dict(
                    symbol="square",
                    size=11,
                    color="#e67e22",
                    line=dict(color="#7c2d12", width=1),
                ),
                hovertemplate=(
                    f"Ponto atual: {speed_rpm:.0f} rpm | τ = {t_op:.1f} N·m | "
                    f"s = {s_op * 100:.2f} %<extra></extra>"
                ),
            )
        )

    _base_layout(fig, "Curva torque × velocidade (τ × n)")
    fig.update_xaxes(
        title_text="Velocidade do eixo n (rpm)",
        range=[float(n.min()), float(n.max())],
        hoverformat=".0f",
        automargin=True,
    )
    fig.update_yaxes(
        title_text="Torque eletromagnético τ (N·m)",
        range=[y_min, y_max],
        automargin=True,
    )
    return fig


def plotly_efficiency_power_factor(
    motor: InductionMotor,
    supply: Supply,
    loss: LossAssumptions,
    rated_output: float,
) -> go.Figure:
    """Rendimento η e fator de potência cos φ em função da carga."""
    fractions = np.arange(0.10, 1.2501, 0.025)
    curve = load_curve(motor, supply, loss, rated_output, fractions)
    pct_load = fractions * 100.0
    eta = np.array([b.efficiency for b in curve]) * 100.0
    pf = np.array([b.power_factor for b in curve])
    peak_fraction, peak_eta = peak_efficiency(motor, supply, loss, rated_output)

    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.08,
    )
    fig.add_trace(
        go.Scatter(
            x=pct_load,
            y=eta,
            mode="lines",
            name="Rendimento η",
            line=dict(color="#1f3b73", width=2.5),
            hovertemplate="Rendimento η: %{y:.1f} %<extra></extra>",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=[peak_fraction * 100.0],
            y=[peak_eta * 100.0],
            mode="markers",
            name=f"Máximo η: {peak_eta * 100.0:.1f} % em {peak_fraction * 100.0:.0f} %",
            marker=dict(color="#c0392b", size=9),
            hovertemplate=(
                f"Máximo η: {peak_eta * 100.0:.1f} % em {peak_fraction * 100.0:.0f} % da carga"
                "<extra></extra>"
            ),
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=pct_load,
            y=pf,
            mode="lines",
            name="Fator de potência (cos φ)",
            line=dict(color="#117a65", width=2.5),
            hovertemplate="cos φ: %{y:.3f}<extra></extra>",
        ),
        row=2,
        col=1,
    )

    _base_layout(fig, "Rendimento (η) e fator de potência (cos φ) × carga")
    fig.update_layout(height=540)
    fig.update_yaxes(title_text="Rendimento η (%)", automargin=True, row=1, col=1)
    fig.update_yaxes(
        title_text="Fator de potência (cos φ)", range=[0.0, 1.05], automargin=True, row=2, col=1
    )
    fig.update_xaxes(
        title_text="Potência de saída (% da nominal)",
        hoverformat=".1f",
        automargin=True,
        row=2,
        col=1,
    )
    fig.update_xaxes(hoverformat=".1f", row=1, col=1)
    return fig


def _downsample_indices(n_pts: int, max_pts: int = 1200) -> np.ndarray:
    if n_pts <= max_pts:
        return np.arange(n_pts)
    return np.unique(np.linspace(0, n_pts - 1, max_pts, dtype=int))


def plotly_start_torques(result: StartResult) -> go.Figure:
    """Partida: torques do motor, da carga e torque acelerante × velocidade."""
    idx = _downsample_indices(len(result.speed_rpm))
    speed = result.speed_rpm[idx]
    t_mot = result.motor_torque[idx]
    t_load = result.load_torque[idx]
    t_acc_top = np.where(t_mot >= t_load, t_mot, t_load)

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=speed,
            y=t_load,
            mode="lines",
            name="Carga",
            line=dict(color="#475569", width=2.0, dash="dash"),
            hovertemplate="Carga: %{y:.1f} N·m<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=speed,
            y=t_acc_top,
            mode="lines",
            name="Torque acelerante",
            line=dict(width=0),
            fill="tonexty",
            fillcolor="rgba(216, 239, 216, 0.55)",
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=speed,
            y=t_mot,
            mode="lines",
            name="Motor",
            line=dict(color="#1f3b73", width=2.5),
            customdata=t_mot - t_load,
            hovertemplate="Motor: %{y:.1f} N·m (Δτ = %{customdata:.1f} N·m)<extra></extra>",
        )
    )

    _base_layout(fig, f"Torques na partida ({result.method.replace(',', '.')})")
    fig.update_xaxes(title_text="Velocidade do eixo n (rpm)", hoverformat=".0f", automargin=True)
    fig.update_yaxes(title_text="Torque τ (N·m)", automargin=True)
    return fig


def plotly_start_time(result: StartResult) -> go.Figure:
    """Partida: velocidade n(t) e corrente de linha I₁(t) ao longo do tempo."""
    idx = _downsample_indices(len(result.t))
    t = result.t[idx]
    speed = result.speed_rpm[idx]
    current = result.line_current[idx]

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Scatter(
            x=t,
            y=speed,
            mode="lines",
            name="Velocidade (rpm)",
            line=dict(color="#1f3b73", width=2.5),
            hovertemplate="Velocidade: %{y:.0f} rpm<extra></extra>",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=t,
            y=current,
            mode="lines",
            name="Corrente I₁ (A)",
            line=dict(color="#c0392b", width=2.0),
            hovertemplate="Corrente I₁: %{y:.1f} A<extra></extra>",
        ),
        secondary_y=True,
    )

    if result.switch_time is not None:
        fig.add_vline(
            x=float(result.switch_time),
            line_dash="dot",
            line_color="#64748b",
            annotation_text="Comutação Y→Δ",
            annotation_position="top right",
        )

    _base_layout(fig, "Velocidade n(t) e corrente I₁(t)")
    fig.update_xaxes(title_text="Tempo t (s)", hoverformat=".2f", automargin=True)
    fig.update_yaxes(
        title_text="Velocidade n (rpm)",
        title_font=dict(color="#1f3b73"),
        automargin=True,
        secondary_y=False,
    )
    fig.update_yaxes(
        title_text="Corrente de linha I₁ (A)",
        title_font=dict(color="#c0392b"),
        automargin=True,
        secondary_y=True,
    )
    return fig
