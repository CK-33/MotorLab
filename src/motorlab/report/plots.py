"""Gráficos do MotorLab (requisitos A4, A6, A7 e B6).

Usa a API orientada a objetos do Matplotlib (Figure), sem pyplot: nada de
estado global nem de janelas. Cada função devolve uma Figure; quem chama decide
se mostra (Streamlit, st.pyplot) ou salva (fig.savefig("curva.png")).
"""

from __future__ import annotations

import numpy as np
from matplotlib.figure import Figure

from motorlab.core.units import rad_s_to_rpm, rpm_to_rad_s
from motorlab.machines.induction.losses import (
    LossAssumptions,
    load_curve,
    peak_efficiency,
)
from motorlab.machines.induction.params import InductionMotor, Supply
from motorlab.machines.induction.starting import StartResult
from motorlab.machines.induction.thevenin import max_torque, thevenin_torque

GENERATOR_COLOR = "#cfe3f7"
MOTOR_COLOR = "#d8efd8"
BRAKING_COLOR = "#f7d6d6"


def _num(x: float, digits: int = 1) -> str:
    return f"{x:.{digits}f}".replace(".", ",")


def plot_torque_speed(
    motor: InductionMotor,
    supply: Supply,
    speed_rpm: float | None = None,
    load=None,
) -> Figure:
    """Curva torque × velocidade com as três regiões, T_max, o ponto de operação e a carga.

    Região de frenagem: velocidade negativa (s > 1). Motor: 0 a n_s. Gerador:
    acima de n_s (s < 0). O ponto de operação é marcado na velocidade informada.
    """
    ns = motor.sync_speed_rpm(supply)
    slip = np.linspace(1.6, -0.6, 1201)
    n = (1.0 - slip) * ns
    torque = thevenin_torque(motor, supply, slip)

    fig = Figure(figsize=(8, 4.8), layout="constrained")
    ax = fig.subplots()
    ax.axvspan(n.min(), 0.0, color=BRAKING_COLOR, zorder=0)
    ax.axvspan(0.0, ns, color=MOTOR_COLOR, zorder=0)
    ax.axvspan(ns, n.max(), color=GENERATOR_COLOR, zorder=0)
    ax.axhline(0.0, color="0.4", linewidth=0.8)
    ax.plot(n, torque, color="#1f3b73", linewidth=2.0, label="torque do motor")

    top = float(np.max(torque))
    bottom = float(np.min(torque))
    ax.set_ylim(bottom * 1.15, top * 1.25)
    y_text = bottom * 1.08
    ax.text(0.5 * n.min(), y_text, "frenagem", ha="center", color="#8a2a2a")
    ax.text(0.5 * ns, y_text, "motor", ha="center", color="#2a6a2a")
    ax.text(0.5 * (ns + n.max()), y_text, "gerador", ha="center", color="#2a4a8a")

    s_max, t_max = max_torque(motor, supply)
    n_max = (1.0 - s_max) * ns
    ax.plot([n_max], [t_max], "o", color="#c0392b", zorder=5, label="T_max")
    ax.annotate(
        f"T_max = {_num(t_max)} N·m\n(s_max = {_num(s_max, 3)})",
        (n_max, t_max),
        textcoords="offset points",
        xytext=(-95, -6),
        fontsize=9,
    )

    if load is not None:
        w = np.linspace(0.0, rpm_to_rad_s(ns), 400)
        ax.plot(rad_s_to_rpm(w), load(w), "--", color="#555555", label="carga")

    if speed_rpm is not None:
        s_op = 1.0 - speed_rpm / ns
        t_op = float(thevenin_torque(motor, supply, s_op))
        ax.plot(
            [speed_rpm],
            [t_op],
            "s",
            color="#e67e22",
            markersize=8,
            zorder=6,
            label="ponto de operação",
        )
        ax.annotate(
            f"{_num(speed_rpm, 0)} rpm\nτ = {_num(t_op)} N·m\ns = {_num(s_op * 100, 2)} %",
            (speed_rpm, t_op),
            textcoords="offset points",
            xytext=(18, 14),
            fontsize=9,
        )

    ax.set_xlabel("velocidade do eixo (rpm)")
    ax.set_ylabel("torque eletromagnético (N·m)")
    ax.set_title("Curva torque × velocidade")
    ax.legend(loc="upper left", fontsize=8)
    return fig


def plot_efficiency_power_factor(
    motor: InductionMotor,
    supply: Supply,
    loss: LossAssumptions,
    rated_output: float,
) -> Figure:
    """Rendimento e fator de potência em função da carga (B6).

    As perdas de ferro, atrito e suplementares são ASSUMIDAS (ver losses.py).
    """
    fractions = np.arange(0.10, 1.2501, 0.025)
    curve = load_curve(motor, supply, loss, rated_output, fractions)
    eta = np.array([b.efficiency for b in curve]) * 100.0
    pf = np.array([b.power_factor for b in curve])
    peak_fraction, peak_eta = peak_efficiency(motor, supply, loss, rated_output)

    fig = Figure(figsize=(8, 6), layout="constrained")
    ax1, ax2 = fig.subplots(2, 1, sharex=True)
    ax1.plot(fractions * 100, eta, color="#1f3b73", linewidth=2.0)
    ax1.plot(
        [peak_fraction * 100],
        [peak_eta * 100],
        "o",
        color="#c0392b",
        label=f"máximo: {_num(peak_eta * 100)} % em {_num(peak_fraction * 100, 0)} % da carga",
    )
    ax1.set_ylabel("rendimento (%)")
    ax1.set_title("Rendimento e fator de potência × carga")
    ax1.legend(loc="lower right", fontsize=9)
    ax1.grid(alpha=0.3)
    ax2.plot(fractions * 100, pf, color="#117a65", linewidth=2.0)
    ax2.set_ylabel("fator de potência (cos φ)")
    ax2.set_xlabel("potência de saída (% da nominal)")
    ax2.set_ylim(0.0, 1.0)
    ax2.grid(alpha=0.3)
    return fig


def plot_start(result: StartResult) -> Figure:
    """Partida: torques × velocidade (esquerda) e velocidade e corrente × tempo (direita)."""
    fig = Figure(figsize=(10, 4.6), layout="constrained")
    ax1, ax2 = fig.subplots(1, 2)
    ax1.plot(
        result.speed_rpm,
        result.motor_torque,
        color="#1f3b73",
        linewidth=2.0,
        label="motor",
    )
    ax1.plot(result.speed_rpm, result.load_torque, "--", color="#555555", label="carga")
    ax1.fill_between(
        result.speed_rpm,
        result.load_torque,
        result.motor_torque,
        where=result.motor_torque >= result.load_torque,
        color="#d8efd8",
        label="torque acelerante",
    )
    ax1.set_xlabel("velocidade (rpm)")
    ax1.set_ylabel("torque (N·m)")
    ax1.set_title(f"Partida {result.method}")
    ax1.legend(fontsize=8)
    ax1.grid(alpha=0.3)

    ax2.plot(result.t, result.speed_rpm, color="#1f3b73", linewidth=2.0)
    ax2.set_xlabel("tempo (s)")
    ax2.set_ylabel("velocidade (rpm)", color="#1f3b73")
    ax2b = ax2.twinx()
    ax2b.plot(result.t, result.line_current, color="#c0392b", linewidth=1.5)
    ax2b.set_ylabel("corrente de linha (A)", color="#c0392b")
    if result.switch_time is not None:
        ax2.axvline(result.switch_time, color="0.5", linestyle=":")
        ax2.text(
            result.switch_time,
            0.02 * float(np.max(result.speed_rpm)),
            " comutação Y→Δ",
            fontsize=8,
        )
    ax2.grid(alpha=0.3)
    return fig
