"""Métodos de partida do motor de indução (Apostila, Seções 6.1 a 6.3).

Cada método é descrito por dois fatores aplicados ao circuito equivalente de
tensão plena. Como o circuito é linear, valem exatamente:
    corrente de linha  = (v / z)  · corrente com tensão plena
    torque             = (v² / z) · torque com tensão plena
onde v é a razão de tensão aplicada e z a razão de impedância do enrolamento.

    direta           v = 1,   z = 1
    soft-starter     v = k,   z = 1      (corrente ∝ k, torque ∝ k²)
    estrela–triângulo v = 1,  z = 3      (corrente e torque caem a 1/3)

Na estrela–triângulo, o enrolamento ligado em estrela vê tensão 1/√3 e sua
impedância equivalente, vista da linha, é 3× a do triângulo (Eq. 6.1).
O inversor de frequência NÃO é modelado aqui (a partida passa a ser uma
configuração do conversor, Seção 6.2.4).
O transitório de comutação Y→Δ (pico de corrente) exige o modelo dinâmico dq.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from motorlab.core.mechanics import simulate_acceleration
from motorlab.core.operating import analyze_load
from motorlab.core.units import rad_s_to_rpm, rpm_to_rad_s

from .circuit import solve_point
from .params import InductionMotor, Supply
from .torque_speed import sync_omega, torque_of_speed


def _num(x: float, digits: int = 1) -> str:
    return f"{x:.{digits}f}".replace(".", ",")


@dataclass(frozen=True)
class StartingMethod:
    name: str
    voltage_factor: float = 1.0  # v inicial
    impedance_factor: float = 1.0  # z
    ramp_time: float = 0.0  # s; só soft-starter: rampa linear de v até 1
    switch_speed_rpm: float | None = None  # só Y-Δ: rpm da comutação para triângulo

    def factors(self, t: float, omega: float) -> tuple[float, float]:
        """(v, z) no instante t e na velocidade omega (rad/s)."""
        if self.switch_speed_rpm is not None:  # estrela até a comutação
            if omega >= rpm_to_rad_s(self.switch_speed_rpm):
                return 1.0, 1.0
            return self.voltage_factor, self.impedance_factor
        if self.ramp_time > 0:
            frac = min(t / self.ramp_time, 1.0)
            return self.voltage_factor + (1.0 - self.voltage_factor) * frac, 1.0
        return self.voltage_factor, self.impedance_factor

    def final_factors(self) -> tuple[float, float]:
        """(v, z) depois de a rampa terminar ou da comutação."""
        if self.switch_speed_rpm is not None or self.ramp_time > 0:
            return 1.0, 1.0
        return self.voltage_factor, self.impedance_factor


def direct_on_line() -> StartingMethod:
    return StartingMethod("direta")


def soft_starter(k: float, ramp_time: float = 0.0) -> StartingMethod:
    """Soft-starter: tensão inicial k (0 < k <= 1); com ramp_time > 0 sobe até 1."""
    if not 0.0 < k <= 1.0:
        raise ValueError("k deve estar em (0, 1]")
    if ramp_time < 0:
        raise ValueError("ramp_time não pode ser negativo")
    label = f"soft-starter (k = {_num(k, 2)}" + (
        f", rampa {_num(ramp_time)} s)" if ramp_time else ")"
    )
    return StartingMethod(label, voltage_factor=k, ramp_time=ramp_time)


def star_delta(switch_speed_rpm: float | None = None) -> StartingMethod:
    """Estrela–triângulo: 1/3 da corrente e do torque até a comutação."""
    return StartingMethod(
        "estrela–triângulo",
        voltage_factor=1.0,
        impedance_factor=3.0,
        switch_speed_rpm=switch_speed_rpm,
    )


@dataclass(frozen=True)
class StartSummary:
    """Corrente e torque com o rotor parado (condição de partida)."""

    method: str
    line_current: float  # A
    torque: float  # N·m
    current_ratio: float  # em relação à partida direta
    torque_ratio: float


def starting_summary(motor: InductionMotor, supply: Supply, method: StartingMethod) -> StartSummary:
    """Corrente de linha e torque no instante da partida (Tabela 6.1)."""
    i_full = float(solve_point(motor, supply, 1.0).i1_abs)
    t_full = float(torque_of_speed(motor, supply)(0.0))
    v, z = method.factors(0.0, 0.0)
    return StartSummary(
        method=method.name,
        line_current=v / z * i_full,
        torque=v * v / z * t_full,
        current_ratio=v / z,
        torque_ratio=v * v / z,
    )


@dataclass(frozen=True)
class StartResult:
    method: str
    t: np.ndarray
    speed_rpm: np.ndarray
    motor_torque: np.ndarray  # N·m, já com o método aplicado
    load_torque: np.ndarray
    line_current: np.ndarray  # A
    rotor_energy: float  # J dissipados no rotor até o fim da simulação
    reached: bool
    target_rpm: float
    time_to_target: float  # s (NaN se não atingiu)
    switch_time: float | None  # s da comutação Y→Δ, se houve

    @property
    def peak_current(self) -> float:
        return float(np.max(self.line_current))

    def verdict(self) -> str:
        if not np.isfinite(self.target_rpm):
            return f"Partida {self.method}: o motor NÃO parte (torque insuficiente no repouso)."
        if not self.reached:
            final = float(self.speed_rpm[-1])
            return (
                f"Partida {self.method}: o motor NÃO chega a {_num(self.target_rpm, 0)} rpm; "
                f"fica em {_num(final, 0)} rpm."
            )
        return (
            f"Partida {self.method}: leva {_num(self.time_to_target, 2)} s até "
            f"{_num(self.target_rpm, 0)} rpm, com corrente de linha de até "
            f"{_num(self.peak_current)} A e {_num(self.rotor_energy / 1e3)} kJ dissipados no rotor."
        )


def simulate_start(
    motor: InductionMotor,
    supply: Supply,
    load,
    inertia: float,
    method: StartingMethod,
    target_rpm: float | None = None,
    t_max: float = 60.0,
    dt: float = 1e-3,
) -> StartResult:
    """Simula a partida com o método dado, em regime quase estático (Eq. 6.2).

    target_rpm omitido: 98 % da velocidade de operação com o método já em regime
    (depois da rampa ou da comutação).
    """
    omega_s = sync_omega(motor, supply)
    omegas = np.linspace(-0.05 * omega_s, 1.05 * omega_s, 4001)
    full = torque_of_speed(motor, supply)
    tau_tab = np.asarray(full(omegas), dtype=float)
    i_tab = np.array([float(solve_point(motor, supply, 1.0 - w / omega_s).i1_abs) for w in omegas])

    def full_torque(w):
        return np.interp(w, omegas, tau_tab)

    if target_rpm is None:
        v_f, z_f = method.final_factors()
        analysis = analyze_load(lambda w: v_f * v_f / z_f * full(w), load, omega_s)
        if analysis.operating is None:
            target_rpm = float("nan")
        else:
            target_rpm = 0.98 * analysis.operating.speed_rpm
    target_omega = rpm_to_rad_s(target_rpm) if np.isfinite(target_rpm) else float("inf")

    def motor_torque(w, t):
        v, z = method.factors(t, w)
        return v * v / z * float(full_torque(w))

    acc = simulate_acceleration(motor_torque, load, inertia, target_omega, t_max=t_max, dt=dt)

    v_arr = np.empty_like(acc.t)
    z_arr = np.empty_like(acc.t)
    for k, (ti, wi) in enumerate(zip(acc.t, acc.omega, strict=True)):
        v_arr[k], z_arr[k] = method.factors(float(ti), float(wi))
    current = v_arr / z_arr * np.interp(acc.omega, omegas, i_tab)

    slip = 1.0 - acc.omega / omega_s
    p_rotor = slip * acc.motor_torque * omega_s  # Prcl = s·Pag, Pag = τ·ωs
    energy = float(np.sum(0.5 * (p_rotor[1:] + p_rotor[:-1]) * np.diff(acc.t)))

    switch_time = None
    if method.switch_speed_rpm is not None:
        crossed = np.where(acc.omega >= rpm_to_rad_s(method.switch_speed_rpm))[0]
        if len(crossed):
            switch_time = float(acc.t[crossed[0]])

    return StartResult(
        method=method.name,
        t=acc.t,
        speed_rpm=rad_s_to_rpm(acc.omega),
        motor_torque=acc.motor_torque,
        load_torque=acc.load_torque,
        line_current=current,
        rotor_energy=energy,
        reached=acc.reached,
        target_rpm=float(target_rpm),
        time_to_target=acc.time_to(target_omega) if acc.reached else float("nan"),
        switch_time=switch_time,
    )


__all__ = [
    "StartResult",
    "StartSummary",
    "StartingMethod",
    "direct_on_line",
    "simulate_start",
    "soft_starter",
    "star_delta",
    "starting_summary",
]
