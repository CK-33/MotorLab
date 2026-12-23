"""Transitorio eletromagnetico dq de 5a ordem em referencial estacionario (M22).

Modela a dinamica subciclo (assimetria CC de inrush, pico de conjugado
eletromagnetico e comutacao Y-Delta com tempo morto e fluxo residual do rotor)
usando fluxos concatenados [psi_ds, psi_qs, psi_dr, psi_qr, omega_r].
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.integrate import solve_ivp

from motorlab.dynamics.electromechanical import (
    LoadTorqueFn,
    MotorDynamicSpec,
    constant_load,
)


@dataclass(frozen=True)
class DQMotorParams:
    """Parametros de circuito equivalente em indutancias (H) para modelo dq."""

    v_line_rms_v: float
    freq_hz: float
    poles: int
    r1_ohm: float
    r2_ohm: float
    l1_sigma_h: float
    l2_sigma_h: float
    lm_h: float
    j_total_kgm2: float
    p_rot_w: float = 0.0

    def __post_init__(self) -> None:
        if self.v_line_rms_v <= 0.0 or self.freq_hz <= 0.0:
            raise ValueError("v_line_rms_v e freq_hz devem ser > 0.")
        if self.poles < 2 or self.poles % 2 != 0:
            raise ValueError("poles deve ser par >= 2.")
        if (
            self.r1_ohm <= 0.0
            or self.r2_ohm <= 0.0
            or self.lm_h <= 0.0
            or self.l1_sigma_h < 0.0
            or self.l2_sigma_h < 0.0
            or self.j_total_kgm2 <= 0.0
        ):
            raise ValueError("Parametros eletricos e inercia devem ser positivos.")

    @property
    def pole_pairs(self) -> int:
        return self.poles // 2

    @property
    def omega_e(self) -> float:
        return 2.0 * math.pi * self.freq_hz

    @property
    def omega_s(self) -> float:
        return self.omega_e / self.pole_pairs

    @property
    def v_phase_peak_v(self) -> float:
        return self.v_line_rms_v * math.sqrt(2.0 / 3.0)

    @property
    def ls_h(self) -> float:
        return self.l1_sigma_h + self.lm_h

    @property
    def lr_h(self) -> float:
        return self.l2_sigma_h + self.lm_h

    @property
    def det_h2(self) -> float:
        return self.ls_h * self.lr_h - self.lm_h**2

    @property
    def rotor_time_constant_s(self) -> float:
        return self.lr_h / self.r2_ohm

    @classmethod
    def from_dynamic_spec(
        cls,
        spec: MotorDynamicSpec,
        *,
        r2_ohm: float,
        x2_ohm: float,
    ) -> DQMotorParams:
        """Converte MotorDynamicSpec (M19) em parametros dq em Henry."""
        w_e = 2.0 * math.pi * spec.freq_hz
        return cls(
            v_line_rms_v=spec.v_line_source_v,
            freq_hz=spec.freq_hz,
            poles=spec.poles,
            r1_ohm=spec.r1_ohm,
            r2_ohm=r2_ohm,
            l1_sigma_h=spec.x1_ohm / w_e,
            l2_sigma_h=x2_ohm / w_e,
            lm_h=spec.xm_ohm / w_e,
            j_total_kgm2=spec.j_total_kgm2,
            p_rot_w=spec.p_rot_w,
        )


@dataclass(frozen=True)
class DQTransientResult:
    """Series temporais subciclo e picos transitorios do modelo dq."""

    time_s: NDArray[np.float64]
    ia_a: NDArray[np.float64]
    ib_a: NDArray[np.float64]
    ic_a: NDArray[np.float64]
    i_mag_a: NDArray[np.float64]
    torque_em_nm: NDArray[np.float64]
    omega_r_rad_s: NDArray[np.float64]
    speed_ratio: NDArray[np.float64]
    peak_phase_current_a: float
    peak_torque_nm: float
    i2t_phase_a_a2s: float
    reclosing_peak_current_a: float | None = None


def _currents_and_torque(
    p: DQMotorParams,
    psi_ds: float,
    psi_qs: float,
    psi_dr: float,
    psi_qr: float,
) -> tuple[float, float, float, float, float]:
    det = p.det_h2
    i_ds = (p.lr_h * psi_ds - p.lm_h * psi_dr) / det
    i_qs = (p.lr_h * psi_qs - p.lm_h * psi_qr) / det
    i_dr = (p.ls_h * psi_dr - p.lm_h * psi_ds) / det
    i_qr = (p.ls_h * psi_qr - p.lm_h * psi_qs) / det
    t_em = 1.5 * p.pole_pairs * (psi_ds * i_qs - psi_qs * i_ds)
    return i_ds, i_qs, i_dr, i_qr, t_em


def _clarke_inv(
    i_ds: NDArray[np.float64], i_qs: NDArray[np.float64]
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    half_sqrt3 = math.sqrt(3.0) * 0.5
    ia = i_ds
    ib = -0.5 * i_ds + half_sqrt3 * i_qs
    ic = -0.5 * i_ds - half_sqrt3 * i_qs
    return ia, ib, ic


def _integrate_powered_stage(
    p: DQMotorParams,
    load_fn: LoadTorqueFn,
    y0: list[float],
    t_span: tuple[float, float],
    *,
    voltage_scale: float,
    phase_rad: float,
    max_step_s: float,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    w_e = p.omega_e
    v_pk = p.v_phase_peak_v * voltage_scale
    pp = p.pole_pairs
    w_s = p.omega_s

    def _rhs(t: float, y: NDArray[np.float64]) -> list[float]:
        psi_ds, psi_qs, psi_dr, psi_qr, w_r = (
            float(y[0]),
            float(y[1]),
            float(y[2]),
            float(y[3]),
            float(y[4]),
        )
        angle = w_e * t + phase_rad
        v_ds = v_pk * math.cos(angle)
        v_qs = v_pk * math.sin(angle)
        i_ds, i_qs, i_dr, i_qr, t_em = _currents_and_torque(p, psi_ds, psi_qs, psi_dr, psi_qr)
        w_er = pp * w_r
        d_psi_ds = v_ds - p.r1_ohm * i_ds
        d_psi_qs = v_qs - p.r1_ohm * i_qs
        d_psi_dr = -p.r2_ohm * i_dr - w_er * psi_qr
        d_psi_qr = -p.r2_ohm * i_qr + w_er * psi_dr

        t_load = float(load_fn(w_r))
        w_ratio = max(w_r, 0.0) / w_s
        t_rot = (p.p_rot_w / w_s) * (w_ratio**2)
        d_w_r = (t_em - t_load - t_rot) / p.j_total_kgm2
        return [d_psi_ds, d_psi_qs, d_psi_dr, d_psi_qr, d_w_r]

    sol = solve_ivp(
        _rhs,
        t_span,
        y0,
        method="RK45",
        rtol=1e-6,
        atol=1e-8,
        max_step=max_step_s,
    )
    return sol.t, sol.y


def _assemble_result(
    p: DQMotorParams,
    t_arr: NDArray[np.float64],
    i_ds_arr: NDArray[np.float64],
    i_qs_arr: NDArray[np.float64],
    t_em_arr: NDArray[np.float64],
    w_r_arr: NDArray[np.float64],
    *,
    reclosing_peak_current_a: float | None = None,
) -> DQTransientResult:
    ia, ib, ic = _clarke_inv(i_ds_arr, i_qs_arr)
    i_mag = np.hypot(i_ds_arr, i_qs_arr)
    peak_i = float(max(np.max(np.abs(ia)), np.max(np.abs(ib)), np.max(np.abs(ic))))
    peak_t = float(np.max(np.abs(t_em_arr)))
    i2t_a = float(np.trapezoid(ia**2, t_arr))
    return DQTransientResult(
        time_s=t_arr,
        ia_a=ia,
        ib_a=ib,
        ic_a=ic,
        i_mag_a=i_mag,
        torque_em_nm=t_em_arr,
        omega_r_rad_s=w_r_arr,
        speed_ratio=w_r_arr / p.omega_s,
        peak_phase_current_a=peak_i,
        peak_torque_nm=peak_t,
        i2t_phase_a_a2s=i2t_a,
        reclosing_peak_current_a=reclosing_peak_current_a,
    )


def simulate_dq_start(
    params: DQMotorParams,
    load_torque_fn: LoadTorqueFn | None = None,
    *,
    t_end_s: float = 0.6,
    voltage_scale: float = 1.0,
    initial_phase_rad: float = 0.0,
    omega_init_rad_s: float = 0.0,
    max_step_s: float = 0.0005,
) -> DQTransientResult:
    """Simula partida direta (ou tensao reduzida fixa) em referencial dq."""
    if t_end_s <= 0.0 or voltage_scale <= 0.0 or max_step_s <= 0.0:
        raise ValueError("t_end_s, voltage_scale e max_step_s devem ser > 0.")

    load_fn = load_torque_fn or constant_load(0.0)
    t_arr, y_arr = _integrate_powered_stage(
        params,
        load_fn,
        [0.0, 0.0, 0.0, 0.0, omega_init_rad_s],
        (0.0, t_end_s),
        voltage_scale=voltage_scale,
        phase_rad=initial_phase_rad,
        max_step_s=max_step_s,
    )

    n = len(t_arr)
    i_ds_arr = np.empty(n, dtype=np.float64)
    i_qs_arr = np.empty(n, dtype=np.float64)
    t_em_arr = np.empty(n, dtype=np.float64)
    for k in range(n):
        i_ds, i_qs, _, _, t_em = _currents_and_torque(
            params,
            float(y_arr[0, k]),
            float(y_arr[1, k]),
            float(y_arr[2, k]),
            float(y_arr[3, k]),
        )
        i_ds_arr[k] = i_ds
        i_qs_arr[k] = i_qs
        t_em_arr[k] = t_em

    return _assemble_result(params, t_arr, i_ds_arr, i_qs_arr, t_em_arr, y_arr[4, :])


def simulate_star_delta_transient(
    params: DQMotorParams,
    load_torque_fn: LoadTorqueFn | None = None,
    *,
    switch_time_s: float = 0.25,
    dead_time_s: float = 0.05,
    t_end_s: float = 0.50,
    initial_phase_rad: float = 0.0,
    omega_init_rad_s: float = 0.0,
    max_step_s: float = 0.0005,
) -> DQTransientResult:
    """Simula transitorio de comutacao Y-Delta com tempo morto e fluxo residual."""
    if switch_time_s <= 0.0 or dead_time_s < 0.0:
        raise ValueError("switch_time_s deve ser > 0 e dead_time_s >= 0.")
    if t_end_s <= switch_time_s + dead_time_s:
        raise ValueError("t_end_s deve ser > switch_time_s + dead_time_s.")

    load_fn = load_torque_fn or constant_load(0.0)
    inv_sqrt3 = 1.0 / math.sqrt(3.0)

    # Estagio 1: estrela (tensao equivalente reduzida por 1/sqrt(3))
    t1, y1 = _integrate_powered_stage(
        params,
        load_fn,
        [0.0, 0.0, 0.0, 0.0, omega_init_rad_s],
        (0.0, switch_time_s),
        voltage_scale=inv_sqrt3,
        phase_rad=initial_phase_rad,
        max_step_s=max_step_s,
    )

    t_parts: list[NDArray[np.float64]] = [t1]
    ids_parts: list[NDArray[np.float64]] = []
    iqs_parts: list[NDArray[np.float64]] = []
    tem_parts: list[NDArray[np.float64]] = []
    wr_parts: list[NDArray[np.float64]] = [y1[4, :]]

    ids1 = np.empty(len(t1), dtype=np.float64)
    iqs1 = np.empty(len(t1), dtype=np.float64)
    tem1 = np.empty(len(t1), dtype=np.float64)
    for k in range(len(t1)):
        i_ds, i_qs, _, _, t_em = _currents_and_torque(
            params,
            float(y1[0, k]),
            float(y1[1, k]),
            float(y1[2, k]),
            float(y1[3, k]),
        )
        ids1[k] = i_ds
        iqs1[k] = i_qs
        tem1[k] = t_em
    ids_parts.append(ids1)
    iqs_parts.append(iqs1)
    tem_parts.append(tem1)

    state_after_y = [float(y1[i, -1]) for i in range(5)]
    t_reclose = switch_time_s + dead_time_s

    # Estagio 2: tempo morto com estator aberto (decaimento livre do fluxo do rotor)
    if dead_time_s > 0.0:
        pp = params.pole_pairs
        w_s = params.omega_s
        inv_tau_r = params.r2_ohm / params.lr_h

        def _rhs_open(_t: float, y: NDArray[np.float64]) -> list[float]:
            psi_dr, psi_qr, w_r = float(y[0]), float(y[1]), float(y[2])
            w_er = pp * w_r
            d_psi_dr = -inv_tau_r * psi_dr - w_er * psi_qr
            d_psi_qr = -inv_tau_r * psi_qr + w_er * psi_dr
            t_load = float(load_fn(w_r))
            w_ratio = max(w_r, 0.0) / w_s
            t_rot = (params.p_rot_w / w_s) * (w_ratio**2)
            d_w_r = (-t_load - t_rot) / params.j_total_kgm2
            return [d_psi_dr, d_psi_qr, d_w_r]

        sol_open = solve_ivp(
            _rhs_open,
            (switch_time_s, t_reclose),
            [state_after_y[2], state_after_y[3], state_after_y[4]],
            method="RK45",
            rtol=1e-6,
            atol=1e-8,
            max_step=max_step_s,
        )
        t2 = sol_open.t[1:]
        n2 = len(t2)
        t_parts.append(t2)
        ids_parts.append(np.zeros(n2, dtype=np.float64))
        iqs_parts.append(np.zeros(n2, dtype=np.float64))
        tem_parts.append(np.zeros(n2, dtype=np.float64))
        wr_parts.append(sol_open.y[2, 1:])

        psi_dr_end = float(sol_open.y[0, -1])
        psi_qr_end = float(sol_open.y[1, -1])
        w_r_end = float(sol_open.y[2, -1])
        k_m = params.lm_h / params.lr_h
        state_reclose = [
            k_m * psi_dr_end,
            k_m * psi_qr_end,
            psi_dr_end,
            psi_qr_end,
            w_r_end,
        ]
    else:
        state_reclose = state_after_y

    # Estagio 3: religamento em triangulo (tensao plena)
    t3, y3 = _integrate_powered_stage(
        params,
        load_fn,
        state_reclose,
        (t_reclose, t_end_s),
        voltage_scale=1.0,
        phase_rad=initial_phase_rad,
        max_step_s=max_step_s,
    )
    t3_s = t3[1:]
    n3 = len(t3_s)
    ids3 = np.empty(n3, dtype=np.float64)
    iqs3 = np.empty(n3, dtype=np.float64)
    tem3 = np.empty(n3, dtype=np.float64)
    for k in range(n3):
        i_ds, i_qs, _, _, t_em = _currents_and_torque(
            params,
            float(y3[0, k + 1]),
            float(y3[1, k + 1]),
            float(y3[2, k + 1]),
            float(y3[3, k + 1]),
        )
        ids3[k] = i_ds
        iqs3[k] = i_qs
        tem3[k] = t_em

    ia3, ib3, ic3 = _clarke_inv(ids3, iqs3)
    reclosing_peak = float(max(np.max(np.abs(ia3)), np.max(np.abs(ib3)), np.max(np.abs(ic3))))

    t_parts.append(t3_s)
    ids_parts.append(ids3)
    iqs_parts.append(iqs3)
    tem_parts.append(tem3)
    wr_parts.append(y3[4, 1:])

    return _assemble_result(
        params,
        np.concatenate(t_parts),
        np.concatenate(ids_parts),
        np.concatenate(iqs_parts),
        np.concatenate(tem_parts),
        np.concatenate(wr_parts),
        reclosing_peak_current_a=reclosing_peak,
    )
