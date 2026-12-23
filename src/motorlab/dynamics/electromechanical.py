"""Dinamica eletromecanica acoplada a rede em regime fasorial (M19).

Resolve passo a passo no tempo::

    J * d(omega)/dt = T_e(s(t), V_t(t)) - T_L(omega(t)) - T_rot(omega(t))

com realimentacao exata da queda de tensao na impedancia serie do alimentador
(rede + transformador + cabo) e diagnostico de travamento no vale C_min.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.integrate import solve_ivp

from motorlab.machines.induction.rotor import RotorModel

LoadTorqueFn = Callable[[float], float]


@dataclass(frozen=True)
class FeederImpedance:
    """Impedancia serie por fase (ohm) decomposta por trecho."""

    r_grid_ohm: float = 0.0
    x_grid_ohm: float = 0.0
    r_xfmr_ohm: float = 0.0
    x_xfmr_ohm: float = 0.0
    r_cable_ohm: float = 0.0
    x_cable_ohm: float = 0.0

    def __post_init__(self) -> None:
        for name in (
            "r_grid_ohm",
            "x_grid_ohm",
            "r_xfmr_ohm",
            "x_xfmr_ohm",
            "r_cable_ohm",
            "x_cable_ohm",
        ):
            val = getattr(self, name)
            if not math.isfinite(val) or val < 0.0:
                raise ValueError(f"{name} deve ser finito e >= 0.")

    @property
    def z_grid(self) -> complex:
        return complex(self.r_grid_ohm, self.x_grid_ohm)

    @property
    def z_xfmr(self) -> complex:
        return complex(self.r_xfmr_ohm, self.x_xfmr_ohm)

    @property
    def z_cable(self) -> complex:
        return complex(self.r_cable_ohm, self.x_cable_ohm)

    @property
    def z_total(self) -> complex:
        return self.z_grid + self.z_xfmr + self.z_cable


@dataclass(frozen=True)
class MotorDynamicSpec:
    """Parametros eletricos e mecanicos para simulacao dinamica de partida."""

    v_line_source_v: float
    freq_hz: float
    poles: int
    r1_ohm: float
    x1_ohm: float
    xm_ohm: float
    rotor: RotorModel
    j_total_kgm2: float
    p_rot_w: float = 0.0

    def __post_init__(self) -> None:
        if self.v_line_source_v <= 0.0:
            raise ValueError("v_line_source_v deve ser > 0.")
        if self.freq_hz <= 0.0:
            raise ValueError("freq_hz deve ser > 0.")
        if self.poles < 2 or self.poles % 2 != 0:
            raise ValueError("poles deve ser par >= 2.")
        if self.j_total_kgm2 <= 0.0:
            raise ValueError("j_total_kgm2 deve ser > 0.")
        if self.xm_ohm <= 0.0:
            raise ValueError("xm_ohm deve ser > 0.")
        if self.p_rot_w < 0.0:
            raise ValueError("p_rot_w deve ser >= 0.")

    @property
    def v_phase_source_v(self) -> float:
        return self.v_line_source_v / math.sqrt(3.0)

    @property
    def omega_s(self) -> float:
        return 4.0 * math.pi * self.freq_hz / self.poles


@dataclass(frozen=True)
class DynamicStartResult:
    """Series temporais e indicadores de engenharia de uma partida acoplada."""

    converged: bool
    stalled: bool
    start_time_s: float | None
    time_s: NDArray[np.float64]
    omega_rad_s: NDArray[np.float64]
    slip: NDArray[np.float64]
    speed_ratio: NDArray[np.float64]
    v_terminal_pu: NDArray[np.float64]
    current_a: NDArray[np.float64]
    torque_motor_nm: NDArray[np.float64]
    torque_load_nm: NDArray[np.float64]
    dv_grid_pct: NDArray[np.float64]
    dv_xfmr_pct: NDArray[np.float64]
    dv_cable_pct: NDArray[np.float64]
    max_voltage_drop_pct: float
    peak_current_a: float
    min_accelerating_torque_nm: float
    i2t_integral_a2s: float
    rotor_energy_dissipated_j: float


def constant_load(torque_nm: float) -> LoadTorqueFn:
    """Carga de conjugado constante (ex.: talha, britador, esteira)."""
    val = float(torque_nm)
    return lambda _omega: val


def quadratic_load(
    rated_torque_nm: float,
    omega_rated_rad_s: float,
    *,
    base_fraction: float = 0.10,
) -> LoadTorqueFn:
    """Carga quadratica tipica de bomba centrifuga ou ventilador."""
    if omega_rated_rad_s <= 0.0:
        raise ValueError("omega_rated_rad_s deve ser > 0.")

    def _fn(omega: float) -> float:
        w_ratio = max(omega, 0.0) / omega_rated_rad_s
        return rated_torque_nm * (base_fraction + (1.0 - base_fraction) * (w_ratio**2))

    return _fn


def _electrical_point(
    spec: MotorDynamicSpec,
    feeder: FeederImpedance,
    slip: float,
) -> tuple[float, float, float, float, float, float, float]:
    """Calcula ponto eletrico acoplado ao alimentador para um escorregamento.

    Retorna ``(v_t_pu, i_mag, t_em_nm, p_rot_loss_w, dv_grid, dv_xfmr, dv_cab)``.
    """
    s_eff = float(np.clip(slip, 1e-6, 1.5))
    z1 = complex(spec.r1_ohm, spec.x1_ohm)
    y_m = 1.0 / complex(0.0, spec.xm_ohm)
    y_r = complex(spec.rotor.admittance(s_eff))
    z_par = 1.0 / (y_m + y_r)
    z_motor = z1 + z_par

    v_src = spec.v_phase_source_v
    if feeder.z_total == 0j:
        i_phase = v_src / z_motor
        v_t_pu = 1.0
    else:
        z_tot = feeder.z_total + z_motor
        i_phase = v_src / z_tot
        v_term = i_phase * z_motor
        v_t_pu = abs(v_term) / v_src

    # Tensao no entreferro e potencia dissipada no rotor (3 fases)
    e_gap = i_phase * z_par
    p_ag = 3.0 * (abs(e_gap) ** 2) * y_r.real
    t_em = p_ag / spec.omega_s
    p_loss_rotor = s_eff * p_ag

    # Queda de tensao escalar decomposta por trecho (aprox. projetada em |V_src|)
    i_mag = abs(i_phase)
    dv_g = 100.0 * abs(i_phase * feeder.z_grid) / v_src
    dv_x = 100.0 * abs(i_phase * feeder.z_xfmr) / v_src
    dv_c = 100.0 * abs(i_phase * feeder.z_cable) / v_src
    return v_t_pu, i_mag, t_em, p_loss_rotor, dv_g, dv_x, dv_c


def simulate_electromechanical_start(
    spec: MotorDynamicSpec,
    load_torque_fn: LoadTorqueFn,
    feeder: FeederImpedance | None = None,
    *,
    target_speed_ratio: float = 0.95,
    t_max_s: float = 30.0,
    n_points: int = 300,
    omega_init_rad_s: float = 0.0,
) -> DynamicStartResult:
    """Integra a partida eletromecanica acoplada a queda de tensao do alimentador."""
    if not (0.5 < target_speed_ratio < 1.0):
        raise ValueError("target_speed_ratio deve estar em (0.5, 1.0).")
    if t_max_s <= 0.0 or n_points < 20:
        raise ValueError("t_max_s deve ser > 0 e n_points >= 20.")

    fdr = feeder or FeederImpedance()
    omega_s = spec.omega_s
    omega_target = target_speed_ratio * omega_s

    def _net_torque(omega: float) -> float:
        s = (omega_s - omega) / omega_s
        _, _, t_em, _, _, _, _ = _electrical_point(spec, fdr, s)
        t_load = float(load_torque_fn(omega))
        w_ratio = max(omega, 0.0) / omega_s
        t_rot = (spec.p_rot_w / omega_s) * (w_ratio**2)
        return t_em - t_load - t_rot

    # Pre-checagem de travamento no rotor bloqueado
    if _net_torque(omega_init_rad_s) <= 0.0:
        t_arr = np.linspace(0.0, min(1.0, t_max_s), 20)
        w_arr = np.full_like(t_arr, omega_init_rad_s)
        s_arr = (omega_s - w_arr) / omega_s
        v_pu, i_mag, t_em, p_r, dv_g, dv_x, dv_c = _electrical_point(spec, fdr, float(s_arr[0]))
        t_l = float(load_torque_fn(omega_init_rad_s))
        i2t = float((i_mag**2) * t_arr[-1])
        return DynamicStartResult(
            converged=False,
            stalled=True,
            start_time_s=None,
            time_s=t_arr,
            omega_rad_s=w_arr,
            slip=s_arr,
            speed_ratio=w_arr / omega_s,
            v_terminal_pu=np.full_like(t_arr, v_pu),
            current_a=np.full_like(t_arr, i_mag),
            torque_motor_nm=np.full_like(t_arr, t_em),
            torque_load_nm=np.full_like(t_arr, t_l),
            dv_grid_pct=np.full_like(t_arr, dv_g),
            dv_xfmr_pct=np.full_like(t_arr, dv_x),
            dv_cable_pct=np.full_like(t_arr, dv_c),
            max_voltage_drop_pct=float(100.0 * (1.0 - v_pu)),
            peak_current_a=float(i_mag),
            min_accelerating_torque_nm=float(t_em - t_l),
            i2t_integral_a2s=i2t,
            rotor_energy_dissipated_j=float(p_r * t_arr[-1]),
        )

    def _rhs(_t: float, y: NDArray[np.float64]) -> list[float]:
        w = float(np.clip(y[0], 0.0, 1.05 * omega_s))
        return [_net_torque(w) / spec.j_total_kgm2]

    def _reached_target(_t: float, y: NDArray[np.float64]) -> float:
        return float(y[0] - omega_target)

    _reached_target.terminal = True  # type: ignore[attr-defined]
    _reached_target.direction = 1.0  # type: ignore[attr-defined]

    sol = solve_ivp(
        _rhs,
        (0.0, t_max_s),
        [omega_init_rad_s],
        method="RK45",
        events=_reached_target,
        rtol=1e-6,
        atol=1e-8,
        max_step=max(t_max_s / 150.0, 0.02),
    )

    t_end = float(sol.t[-1])
    t_eval = np.linspace(0.0, t_end, n_points)
    w_eval = np.interp(t_eval, sol.t, sol.y[0])
    s_eval = (omega_s - w_eval) / omega_s
    n_eval = w_eval / omega_s

    v_arr = np.empty(n_points, dtype=np.float64)
    i_arr = np.empty(n_points, dtype=np.float64)
    tm_arr = np.empty(n_points, dtype=np.float64)
    tl_arr = np.empty(n_points, dtype=np.float64)
    pr_arr = np.empty(n_points, dtype=np.float64)
    dvg_arr = np.empty(n_points, dtype=np.float64)
    dvx_arr = np.empty(n_points, dtype=np.float64)
    dvc_arr = np.empty(n_points, dtype=np.float64)

    for k in range(n_points):
        v_pu, i_mag, t_em, p_r, dv_g, dv_x, dv_c = _electrical_point(spec, fdr, float(s_eval[k]))
        v_arr[k] = v_pu
        i_arr[k] = i_mag
        tm_arr[k] = t_em
        tl_arr[k] = float(load_torque_fn(float(w_eval[k])))
        pr_arr[k] = p_r
        dvg_arr[k] = dv_g
        dvx_arr[k] = dv_x
        dvc_arr[k] = dv_c

    converged = len(sol.t_events[0]) > 0
    start_time = float(sol.t_events[0][0]) if converged else None
    t_acc = tm_arr - tl_arr
    stalled = not converged and float(np.min(t_acc)) <= 0.0
    i2t = float(np.trapezoid(i_arr**2, t_eval))
    e_rot = float(np.trapezoid(pr_arr, t_eval))

    return DynamicStartResult(
        converged=converged,
        stalled=stalled,
        start_time_s=start_time,
        time_s=t_eval,
        omega_rad_s=w_eval,
        slip=s_eval,
        speed_ratio=n_eval,
        v_terminal_pu=v_arr,
        current_a=i_arr,
        torque_motor_nm=tm_arr,
        torque_load_nm=tl_arr,
        dv_grid_pct=dvg_arr,
        dv_xfmr_pct=dvx_arr,
        dv_cable_pct=dvc_arr,
        max_voltage_drop_pct=float(100.0 * (1.0 - float(np.min(v_arr)))),
        peak_current_a=float(np.max(i_arr)),
        min_accelerating_torque_nm=float(np.min(t_acc)),
        i2t_integral_a2s=i2t,
        rotor_energy_dissipated_j=e_rot,
    )
