"""Metodos de partida eletrica acoplados ao alimentador (M20).

Compara sobre o mesmo motor, carga e alimentador do M19:
- Partida direta (DOL)
- Estrela-triangulo (Y-Delta) com comutacao por velocidade ou tempo
- Autotransformador (tap reduzido, com corrente refletida ao primario)
- Soft-starter (rampa de tensao + limitacao opcional de corrente)
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.integrate import solve_ivp

from motorlab.dynamics.electromechanical import (
    FeederImpedance,
    LoadTorqueFn,
    MotorDynamicSpec,
)


@dataclass(frozen=True)
class DOLConfig:
    """Partida direta (Direct-On-Line)."""

    label: str = "DOL"


@dataclass(frozen=True)
class StarDeltaConfig:
    """Partida estrela-triangulo (Y-Delta) acoplada ao alimentador."""

    switch_speed_ratio: float | None = 0.80
    switch_time_s: float | None = None
    label: str = "Y-Delta"

    def __post_init__(self) -> None:
        if self.switch_speed_ratio is None and self.switch_time_s is None:
            raise ValueError("Informe switch_speed_ratio ou switch_time_s para Y-Delta.")
        if self.switch_speed_ratio is not None and not (0.3 <= self.switch_speed_ratio < 1.0):
            raise ValueError("switch_speed_ratio deve estar em [0.3, 1.0).")
        if self.switch_time_s is not None and self.switch_time_s <= 0.0:
            raise ValueError("switch_time_s deve ser > 0.")


@dataclass(frozen=True)
class AutotransformerConfig:
    """Partida compensadora por autotransformador."""

    tap: float = 0.65
    switch_speed_ratio: float | None = 0.80
    switch_time_s: float | None = None
    label: str = "Autotrafo 65%"

    def __post_init__(self) -> None:
        if not (0.2 < self.tap < 1.0):
            raise ValueError("tap deve estar em (0.2, 1.0).")
        if self.switch_speed_ratio is None and self.switch_time_s is None:
            raise ValueError("Informe switch_speed_ratio ou switch_time_s para autotransformador.")
        if self.switch_speed_ratio is not None and not (0.3 <= self.switch_speed_ratio < 1.0):
            raise ValueError("switch_speed_ratio deve estar em [0.3, 1.0).")
        if self.switch_time_s is not None and self.switch_time_s <= 0.0:
            raise ValueError("switch_time_s deve ser > 0.")


@dataclass(frozen=True)
class SoftStarterConfig:
    """Partida suave com rampa de tensao e limitacao opcional de corrente."""

    v_init_pu: float = 0.40
    ramp_time_s: float = 3.0
    current_limit_a: float | None = None
    label: str = "Soft-starter"

    def __post_init__(self) -> None:
        if not (0.1 <= self.v_init_pu <= 1.0):
            raise ValueError("v_init_pu deve estar em [0.1, 1.0].")
        if self.ramp_time_s <= 0.0:
            raise ValueError("ramp_time_s deve ser > 0.")
        if self.current_limit_a is not None and self.current_limit_a <= 0.0:
            raise ValueError("current_limit_a deve ser > 0.")


StartingConfig = DOLConfig | StarDeltaConfig | AutotransformerConfig | SoftStarterConfig


@dataclass(frozen=True)
class StartingMethodResult:
    """Resultado completo de uma simulacao de partida com metodo especifico."""

    method_label: str
    method_kind: str
    converged: bool
    stalled: bool
    start_time_s: float | None
    switch_time_actual_s: float | None
    time_s: NDArray[np.float64]
    speed_ratio: NDArray[np.float64]
    v_bus_pu: NDArray[np.float64]
    v_motor_pu: NDArray[np.float64]
    i_line_a: NDArray[np.float64]
    i_motor_a: NDArray[np.float64]
    torque_motor_nm: NDArray[np.float64]
    torque_load_nm: NDArray[np.float64]
    max_voltage_drop_pct: float
    peak_line_current_a: float
    peak_motor_current_a: float
    min_accelerating_torque_nm: float
    i2t_line_a2s: float
    rotor_energy_dissipated_j: float


def _motor_impedances(
    spec: MotorDynamicSpec, slip: float
) -> tuple[complex, complex, complex, float]:
    """Retorna ``(z_motor, z_par, y_r, s_eff)`` no circuito equivalente."""
    s_eff = float(np.clip(slip, 1e-6, 1.5))
    z1 = complex(spec.r1_ohm, spec.x1_ohm)
    y_m = 1.0 / complex(0.0, spec.xm_ohm)
    y_r = complex(spec.rotor.admittance(s_eff))
    z_par = 1.0 / (y_m + y_r)
    z_motor = z1 + z_par
    return z_motor, z_par, y_r, s_eff


def _eval_point(
    spec: MotorDynamicSpec,
    feeder: FeederImpedance,
    config: StartingConfig,
    t_s: float,
    omega: float,
    switched: bool,
) -> tuple[float, float, float, float, float, float]:
    """Avalia ponto eletrico para o metodo de partida.

    Retorna ``(v_bus_pu, v_motor_pu, i_line, i_motor, t_em, p_loss_rotor)``.
    """
    slip = (spec.omega_s - omega) / spec.omega_s
    z_m, z_par, y_r, s_eff = _motor_impedances(spec, slip)
    v_src = spec.v_phase_source_v
    z_f = feeder.z_total

    if isinstance(config, DOLConfig) or (
        isinstance(config, (StarDeltaConfig, AutotransformerConfig)) and switched
    ):
        i_line_c = v_src / (z_f + z_m)
        i_line = abs(i_line_c)
        i_motor = i_line
        v_bus_pu = 1.0 if z_f == 0j else abs(i_line_c * z_m) / v_src
        v_motor_pu = v_bus_pu
        e_gap = i_line_c * z_par
        p_ag = 3.0 * (abs(e_gap) ** 2) * y_r.real
        t_em = p_ag / spec.omega_s
        p_loss = s_eff * p_ag
        return v_bus_pu, v_motor_pu, i_line, i_motor, t_em, p_loss

    if isinstance(config, StarDeltaConfig):
        # Em Y, a impedancia equivalente vista da linha e exatamente 3 * Z_m.
        z_y = 3.0 * z_m
        i_line_c = v_src / (z_f + z_y)
        i_line = abs(i_line_c)
        i_motor = i_line
        v_bus_pu = 1.0 if z_f == 0j else abs(i_line_c * z_y) / v_src
        v_motor_pu = v_bus_pu / math.sqrt(3.0)
        # Cada enrolamento recebe 1/sqrt(3) de V_bus -> 1/3 da potencia de entreferro.
        e_gap_eq = (v_bus_pu * v_src / math.sqrt(3.0)) * (z_par / z_m)
        p_ag = 3.0 * (abs(e_gap_eq) ** 2) * y_r.real
        t_em = p_ag / spec.omega_s
        p_loss = s_eff * p_ag
        return v_bus_pu, v_motor_pu, i_line, i_motor, t_em, p_loss

    if isinstance(config, AutotransformerConfig):
        a = config.tap
        z_ref = z_m / (a * a)
        i_line_c = v_src / (z_f + z_ref)
        i_line = abs(i_line_c)
        i_motor_c = i_line_c / a
        i_motor = abs(i_motor_c)
        v_bus_pu = 1.0 if z_f == 0j else abs(i_line_c * z_ref) / v_src
        v_motor_pu = a * v_bus_pu
        e_gap = i_motor_c * z_par
        p_ag = 3.0 * (abs(e_gap) ** 2) * y_r.real
        t_em = p_ag / spec.omega_s
        p_loss = s_eff * p_ag
        return v_bus_pu, v_motor_pu, i_line, i_motor, t_em, p_loss

    # SoftStarterConfig: rampa de tensao + limitacao opcional de corrente.
    frac = min(1.0, max(0.0, t_s / config.ramp_time_s))
    alpha = config.v_init_pu + (1.0 - config.v_init_pu) * frac
    z_tot_mag = abs(z_f + z_m)
    i_unlim = alpha * v_src / z_tot_mag
    if config.current_limit_a is not None and i_unlim > config.current_limit_a:
        alpha = min(alpha, config.current_limit_a * z_tot_mag / v_src)
    i_line_c = alpha * v_src / (z_f + z_m)
    i_line = abs(i_line_c)
    i_motor = i_line
    v_bus_pu = 1.0 if z_f == 0j else abs(v_src - i_line_c * z_f) / v_src
    v_motor_pu = abs(i_line_c * z_m) / v_src
    e_gap = i_line_c * z_par
    p_ag = 3.0 * (abs(e_gap) ** 2) * y_r.real
    t_em = p_ag / spec.omega_s
    p_loss = s_eff * p_ag
    return v_bus_pu, v_motor_pu, i_line, i_motor, t_em, p_loss


def _method_kind(config: StartingConfig) -> str:
    if isinstance(config, DOLConfig):
        return "dol"
    if isinstance(config, StarDeltaConfig):
        return "star_delta"
    if isinstance(config, AutotransformerConfig):
        return "autotransformer"
    return "soft_starter"


def simulate_starting_method(
    spec: MotorDynamicSpec,
    load_torque_fn: LoadTorqueFn,
    config: StartingConfig,
    feeder: FeederImpedance | None = None,
    *,
    target_speed_ratio: float = 0.95,
    t_max_s: float = 30.0,
    n_points: int = 300,
    omega_init_rad_s: float = 0.0,
) -> StartingMethodResult:
    """Simula uma partida acoplada ao alimentador para o metodo especificado."""
    if not (0.5 < target_speed_ratio < 1.0):
        raise ValueError("target_speed_ratio deve estar em (0.5, 1.0).")
    if t_max_s <= 0.0 or n_points < 20:
        raise ValueError("t_max_s deve ser > 0 e n_points >= 20.")

    fdr = feeder or FeederImpedance()
    omega_s = spec.omega_s
    omega_target = target_speed_ratio * omega_s

    def _is_switched(t_s: float, omega: float) -> bool:
        if not isinstance(config, (StarDeltaConfig, AutotransformerConfig)):
            return False
        by_speed = (
            config.switch_speed_ratio is not None and (omega / omega_s) >= config.switch_speed_ratio
        )
        by_time = config.switch_time_s is not None and t_s >= config.switch_time_s
        return by_speed or by_time

    def _net_torque(t_s: float, omega: float, switched: bool) -> float:
        _, _, _, _, t_em, _ = _eval_point(spec, fdr, config, t_s, omega, switched)
        t_load = float(load_torque_fn(omega))
        w_ratio = max(omega, 0.0) / omega_s
        t_rot = (spec.p_rot_w / omega_s) * (w_ratio**2)
        return t_em - t_load - t_rot

    # Pre-checagem de travamento no instante inicial
    if _net_torque(0.0, omega_init_rad_s, False) <= 0.0 and not isinstance(
        config, SoftStarterConfig
    ):
        t_arr = np.linspace(0.0, min(1.0, t_max_s), 20)
        v_b, v_m, i_l, i_m, t_em, p_r = _eval_point(spec, fdr, config, 0.0, omega_init_rad_s, False)
        t_l = float(load_torque_fn(omega_init_rad_s))
        return StartingMethodResult(
            method_label=config.label,
            method_kind=_method_kind(config),
            converged=False,
            stalled=True,
            start_time_s=None,
            switch_time_actual_s=None,
            time_s=t_arr,
            speed_ratio=np.full_like(t_arr, omega_init_rad_s / omega_s),
            v_bus_pu=np.full_like(t_arr, v_b),
            v_motor_pu=np.full_like(t_arr, v_m),
            i_line_a=np.full_like(t_arr, i_l),
            i_motor_a=np.full_like(t_arr, i_m),
            torque_motor_nm=np.full_like(t_arr, t_em),
            torque_load_nm=np.full_like(t_arr, t_l),
            max_voltage_drop_pct=float(100.0 * (1.0 - v_b)),
            peak_line_current_a=float(i_l),
            peak_motor_current_a=float(i_m),
            min_accelerating_torque_nm=float(t_em - t_l),
            i2t_line_a2s=float((i_l**2) * t_arr[-1]),
            rotor_energy_dissipated_j=float(p_r * t_arr[-1]),
        )

    def _reached_target(_t: float, y: NDArray[np.float64]) -> float:
        return float(y[0] - omega_target)

    _reached_target.terminal = True  # type: ignore[attr-defined]
    _reached_target.direction = 1.0  # type: ignore[attr-defined]

    switch_time_actual: float | None = None

    if isinstance(config, (StarDeltaConfig, AutotransformerConfig)):
        # Etapa 1: tensao reduzida (Y ou autotransformador)
        def _rhs_s1(t: float, y: NDArray[np.float64]) -> list[float]:
            w = float(np.clip(y[0], 0.0, 1.05 * omega_s))
            return [_net_torque(t, w, False) / spec.j_total_kgm2]

        events_s1 = [_reached_target]
        if config.switch_speed_ratio is not None:
            w_sw = config.switch_speed_ratio * omega_s

            def _hit_switch_speed(_t: float, y: NDArray[np.float64]) -> float:
                return float(y[0] - w_sw)

            _hit_switch_speed.terminal = True  # type: ignore[attr-defined]
            _hit_switch_speed.direction = 1.0  # type: ignore[attr-defined]
            events_s1.append(_hit_switch_speed)

        t_end_s1 = (
            min(t_max_s, config.switch_time_s) if config.switch_time_s is not None else t_max_s
        )
        sol1 = solve_ivp(
            _rhs_s1,
            (0.0, t_end_s1),
            [omega_init_rad_s],
            method="RK45",
            events=events_s1,
            rtol=1e-6,
            atol=1e-8,
            max_step=max(t_max_s / 150.0, 0.02),
        )
        t_hist = list(sol1.t)
        w_hist = list(sol1.y[0])
        sw_hist = [False] * len(sol1.t)

        reached_in_s1 = len(sol1.t_events[0]) > 0
        t_sw = float(sol1.t[-1])
        w_sw_val = float(sol1.y[0][-1])
        did_switch = (not reached_in_s1) and (t_sw < t_max_s - 1e-9)

        if did_switch:
            switch_time_actual = t_sw

            def _rhs_s2(t: float, y: NDArray[np.float64]) -> list[float]:
                w = float(np.clip(y[0], 0.0, 1.05 * omega_s))
                return [_net_torque(t, w, True) / spec.j_total_kgm2]

            sol2 = solve_ivp(
                _rhs_s2,
                (t_sw, t_max_s),
                [w_sw_val],
                method="RK45",
                events=_reached_target,
                rtol=1e-6,
                atol=1e-8,
                max_step=max(t_max_s / 150.0, 0.02),
            )
            t_hist.extend(sol2.t[1:])
            w_hist.extend(sol2.y[0][1:])
            sw_hist.extend([True] * (len(sol2.t) - 1))
            converged = len(sol2.t_events[0]) > 0
            start_time = float(sol2.t_events[0][0]) if converged else None
        else:
            converged = reached_in_s1
            start_time = float(sol1.t_events[0][0]) if converged else None
    else:

        def _rhs_single(t: float, y: NDArray[np.float64]) -> list[float]:
            w = float(np.clip(y[0], 0.0, 1.05 * omega_s))
            return [_net_torque(t, w, False) / spec.j_total_kgm2]

        sol = solve_ivp(
            _rhs_single,
            (0.0, t_max_s),
            [omega_init_rad_s],
            method="RK45",
            events=_reached_target,
            rtol=1e-6,
            atol=1e-8,
            max_step=max(t_max_s / 150.0, 0.02),
        )
        t_hist = list(sol.t)
        w_hist = list(sol.y[0])
        sw_hist = [False] * len(sol.t)
        converged = len(sol.t_events[0]) > 0
        start_time = float(sol.t_events[0][0]) if converged else None

    t_arr_raw = np.asarray(t_hist, dtype=np.float64)
    w_arr_raw = np.asarray(w_hist, dtype=np.float64)
    t_end = float(t_arr_raw[-1])
    t_eval = np.linspace(0.0, t_end, n_points)
    w_eval = np.interp(t_eval, t_arr_raw, w_arr_raw)

    vb_arr = np.empty(n_points, dtype=np.float64)
    vm_arr = np.empty(n_points, dtype=np.float64)
    il_arr = np.empty(n_points, dtype=np.float64)
    im_arr = np.empty(n_points, dtype=np.float64)
    tm_arr = np.empty(n_points, dtype=np.float64)
    tl_arr = np.empty(n_points, dtype=np.float64)
    pr_arr = np.empty(n_points, dtype=np.float64)

    for k in range(n_points):
        tk = float(t_eval[k])
        wk = float(w_eval[k])
        sw_k = (
            (switch_time_actual is not None and tk >= switch_time_actual)
            if isinstance(config, (StarDeltaConfig, AutotransformerConfig))
            else _is_switched(tk, wk)
        )
        vb, vm, il, im, tm, pr = _eval_point(spec, fdr, config, tk, wk, sw_k)
        vb_arr[k] = vb
        vm_arr[k] = vm
        il_arr[k] = il
        im_arr[k] = im
        tm_arr[k] = tm
        tl_arr[k] = float(load_torque_fn(wk))
        pr_arr[k] = pr

    t_acc = tm_arr - tl_arr
    stalled = not converged and float(np.min(t_acc)) <= 0.0
    i2t_line = float(np.trapezoid(il_arr**2, t_eval))
    e_rot = float(np.trapezoid(pr_arr, t_eval))

    return StartingMethodResult(
        method_label=config.label,
        method_kind=_method_kind(config),
        converged=converged,
        stalled=stalled,
        start_time_s=start_time,
        switch_time_actual_s=switch_time_actual,
        time_s=t_eval,
        speed_ratio=w_eval / omega_s,
        v_bus_pu=vb_arr,
        v_motor_pu=vm_arr,
        i_line_a=il_arr,
        i_motor_a=im_arr,
        torque_motor_nm=tm_arr,
        torque_load_nm=tl_arr,
        max_voltage_drop_pct=float(100.0 * (1.0 - float(np.min(vb_arr)))),
        peak_line_current_a=float(np.max(il_arr)),
        peak_motor_current_a=float(np.max(im_arr)),
        min_accelerating_torque_nm=float(np.min(t_acc)),
        i2t_line_a2s=i2t_line,
        rotor_energy_dissipated_j=e_rot,
    )


def compare_starting_methods(
    spec: MotorDynamicSpec,
    load_torque_fn: LoadTorqueFn,
    configs: list[StartingConfig],
    feeder: FeederImpedance | None = None,
    *,
    target_speed_ratio: float = 0.95,
    t_max_s: float = 30.0,
    n_points: int = 300,
) -> list[StartingMethodResult]:
    """Executa bateria comparativa de metodos de partida no mesmo cenario."""
    return [
        simulate_starting_method(
            spec,
            load_torque_fn,
            cfg,
            feeder=feeder,
            target_speed_ratio=target_speed_ratio,
            t_max_s=t_max_s,
            n_points=n_points,
        )
        for cfg in configs
    ]
