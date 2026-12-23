"""Estimador 7d (M17): P_rot(P_n, p), carga parcial e ancora opcional de vale."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Literal

import numpy as np
from scipy.optimize import least_squares

from motorlab.machines.induction.estimation.diagnostics_v3 import (
    MultimodalPeakReport,
    ProtMode,
    RotationalLossEstimate,
    UniquenessDiagnostic,
    assess_uniqueness,
    detect_torque_peaks,
    estimate_rotational_loss_w,
)
from motorlab.machines.induction.estimation.double_cage_7c import (
    DoubleCageFitConfig,
    DoubleCageFitResult,
    DoubleCageTrainingTargets,
    _eval_nodal,
    estimate_double_cage_7c,
)
from motorlab.machines.induction.rotor import DoubleCage
from motorlab.validation.catalog_curves import BlindSplit

CalibrationMode = Literal["plate_only", "calibrated_with_cmin"]


@dataclass(frozen=True)
class PartialLoadSpec:
    """Ponto de carga parcial de catalogo (ex.: 50% ou 75% de P_n)."""

    load_fraction: float
    efficiency: float
    power_factor: float
    current_a: float | None = None
    slip: float | None = None

    def __post_init__(self) -> None:
        if not (0.0 < self.load_fraction <= 1.25):
            raise ValueError("load_fraction deve estar em (0, 1.25].")
        if not (0.0 < self.efficiency <= 1.0):
            raise ValueError("efficiency deve estar em (0, 1].")
        if not (0.0 < self.power_factor <= 1.0):
            raise ValueError("power_factor deve estar em (0, 1].")


@dataclass(frozen=True)
class ValleyAnchor:
    """Ancora opcional de conjugado minimo (C_min / s_min) para calibracao."""

    c_min_pu: float
    s_min: float | None = None
    weight: float = 1.0

    def __post_init__(self) -> None:
        if self.c_min_pu <= 0.0:
            raise ValueError("c_min_pu deve ser > 0.")
        if self.s_min is not None and not (0.0 < self.s_min <= 1.0):
            raise ValueError("s_min deve estar em (0, 1].")
        if self.weight <= 0.0:
            raise ValueError("weight deve ser > 0.")


@dataclass(frozen=True)
class DoubleCage7dConfig:
    """Configuracao do estimador 7d."""

    p_rot_mode: ProtMode = "auto"
    p_rot_explicit_w: float | None = None
    n_starts: int = 8
    seed: int = 42
    max_nfev: int = 350
    refine_max_nfev: int = 250
    run_sensitivity: bool = False


@dataclass(frozen=True)
class DoubleCage7dResult:
    """Resultado completo do estimador 7d com diagnosticos do M16."""

    r1_ohm: float
    x1_ohm: float
    xm_ohm: float
    rotor: DoubleCage
    cost: float
    calibration_mode: CalibrationMode
    p_rot_estimate: RotationalLossEstimate
    base_fit: DoubleCageFitResult
    peak_report: MultimodalPeakReport
    uniqueness: UniquenessDiagnostic
    errors: dict[str, float]
    c_min_pred: float | None
    s_min_pred: float | None


def build_partial_load_points(
    targets: DoubleCageTrainingTargets,
    specs: tuple[PartialLoadSpec, ...],
) -> tuple[tuple[float, float, float, float], ...]:
    """Converte specs de catalogo em tuplas (slip, I_a, cos_phi, eta)."""
    out: list[tuple[float, float, float, float]] = []
    s_n = targets.slip_rated
    for sp in specs:
        slip_est = sp.slip if sp.slip is not None else sp.load_fraction * s_n
        p_out = sp.load_fraction * targets.rated_power_w
        if sp.current_a is not None:
            i_a = sp.current_a
        else:
            denom = math.sqrt(3.0) * targets.v_line_v * sp.efficiency * sp.power_factor
            i_a = p_out / denom
        out.append((float(slip_est), float(i_a), sp.power_factor, sp.efficiency))
    return tuple(out)


def _evaluate_errors(
    r1: float,
    x1: float,
    xm: float,
    rotor: DoubleCage,
    t: DoubleCageTrainingTargets,
    s_grid: np.ndarray,
) -> tuple[dict[str, float], MultimodalPeakReport]:
    v_phase = t.v_phase_v
    omega_s = t.omega_s
    t_nom = t.rated_torque_nm
    _, _, t_arr, _ = _eval_nodal(r1, x1, xm, rotor, v_phase, omega_s, s_grid, t.p_rot_w)
    t_pu = t_arr / t_nom
    i_n_a, pf_a, _, eta_a = _eval_nodal(
        r1, x1, xm, rotor, v_phase, omega_s, t.slip_rated, t.p_rot_w
    )
    i0_a, _, _, _ = _eval_nodal(r1, x1, xm, rotor, v_phase, omega_s, 1e-6, t.p_rot_w)
    i_st_a, _, t_st_a, _ = _eval_nodal(r1, x1, xm, rotor, v_phase, omega_s, 1.0, t.p_rot_w)
    ip_pred = float(i_st_a[0]) / t.rated_current_a
    cp_pred = float(t_st_a[0]) / t_nom
    cmax_pred = float(np.max(t_pu))
    errs = {
        "ip_err_pct": 100.0 * (ip_pred - t.ip_in) / t.ip_in,
        "cp_err_pct": 100.0 * (cp_pred - t.cp_cn) / t.cp_cn,
        "cmax_err_pct": 100.0 * (cmax_pred - t.cmax_cn) / t.cmax_cn,
        "in_err_pct": 100.0 * (float(i_n_a[0]) - t.rated_current_a) / t.rated_current_a,
        "i0_err_pct": 100.0 * (float(i0_a[0]) - t.i0_a) / t.i0_a,
        "pf_err_pct": (100.0 * (float(pf_a[0]) - t.power_factor_rated) / t.power_factor_rated),
        "eta_err_pct": (100.0 * (float(eta_a[0]) - t.efficiency_rated) / t.efficiency_rated),
    }
    peak_rep = detect_torque_peaks(s_grid, t_pu)
    return errs, peak_rep


def estimate_double_cage_7d(
    targets: DoubleCageTrainingTargets,
    blind_split: BlindSplit,
    config: DoubleCage7dConfig | None = None,
    *,
    partial_loads: tuple[PartialLoadSpec, ...] = (),
    valley_anchor: ValleyAnchor | None = None,
) -> DoubleCage7dResult:
    """Executa estimador 7d reutilizando 7c e diagnosticos M16."""
    cfg = config or DoubleCage7dConfig()
    p_rot_est = estimate_rotational_loss_w(
        targets.rated_power_w,
        targets.poles,
        mode=cfg.p_rot_mode,
        explicit_w=cfg.p_rot_explicit_w,
    )
    pl_points = (
        build_partial_load_points(targets, partial_loads)
        if partial_loads
        else targets.partial_load_points
    )
    t_eff = replace(targets, p_rot_w=p_rot_est.watts, partial_load_points=pl_points)
    fit_cfg = DoubleCageFitConfig(
        n_starts=cfg.n_starts,
        seed=cfg.seed,
        max_nfev=cfg.max_nfev,
        run_sensitivity=cfg.run_sensitivity,
    )
    base_fit = estimate_double_cage_7c(t_eff, blind_split, fit_cfg)

    r1 = base_fit.r1_ohm
    x1 = base_fit.x1_ohm
    xm = base_fit.xm_ohm
    rotor = base_fit.rotor
    cost = float(base_fit.cost)
    cal_mode: CalibrationMode = "plate_only"

    s_grid = np.linspace(1e-3, 1.0, 500)
    if valley_anchor is not None:
        cal_mode = "calibrated_with_cmin"
        # Parametrizacao com folgas positivas em torno do ponto base 7c
        x0 = np.array(
            [
                r1,
                x1,
                xm,
                rotor.r_i_ohm,
                max(rotor.r_o_ohm - rotor.r_i_ohm, 1e-3),
                max(rotor.x_o_ohm, 0.01),
                max(rotor.x_i_ohm - rotor.x_o_ohm, 1e-3),
            ],
            dtype=np.float64,
        )
        lb = np.array([1e-4, 1e-4, 1e-2, 1e-4, 1e-4, 0.01, 1e-4])
        ub = np.maximum(x0 * 12.0, lb * 100.0)
        v_phase = t_eff.v_phase_v
        omega_s = t_eff.omega_s
        t_nom = t_eff.rated_torque_nm

        def _res(x: np.ndarray) -> np.ndarray:
            r1_, x1_, xm_, ri_, dro_, xo_, dxi_ = x
            rot_ = DoubleCage(r_o_ohm=ri_ + dro_, x_o_ohm=xo_, r_i_ohm=ri_, x_i_ohm=xo_ + dxi_)
            i_n, pf_n, _, eta_n = _eval_nodal(
                r1_, x1_, xm_, rot_, v_phase, omega_s, t_eff.slip_rated, t_eff.p_rot_w
            )
            i0, _, _, _ = _eval_nodal(r1_, x1_, xm_, rot_, v_phase, omega_s, 1e-6, t_eff.p_rot_w)
            i_st, _, t_st, _ = _eval_nodal(
                r1_, x1_, xm_, rot_, v_phase, omega_s, 1.0, t_eff.p_rot_w
            )
            _, _, t_arr, _ = _eval_nodal(
                r1_, x1_, xm_, rot_, v_phase, omega_s, s_grid, t_eff.p_rot_w
            )
            t_pu = t_arr / t_nom
            cmax_p = float(np.max(t_pu))
            smax_p = float(s_grid[int(np.argmax(t_pu))])
            mask_v = s_grid >= smax_p
            if np.count_nonzero(mask_v) >= 2:
                idx_v = int(np.argmin(t_pu[mask_v]))
                cmin_p = float(t_pu[mask_v][idx_v])
                smin_p = float(s_grid[mask_v][idx_v])
            else:
                cmin_p = float(t_pu[-1])
                smin_p = 1.0

            res_list = [
                (float(i_n[0]) - t_eff.rated_current_a) / t_eff.rated_current_a,
                (float(pf_n[0]) - t_eff.power_factor_rated) / t_eff.power_factor_rated,
                (float(eta_n[0]) - t_eff.efficiency_rated) / t_eff.efficiency_rated,
                (float(i0[0]) - t_eff.i0_a) / t_eff.i0_a,
                (float(i_st[0]) / t_eff.rated_current_a - t_eff.ip_in) / t_eff.ip_in,
                (float(t_st[0]) / t_nom - t_eff.cp_cn) / t_eff.cp_cn,
                (cmax_p - t_eff.cmax_cn) / t_eff.cmax_cn,
                valley_anchor.weight * (cmin_p - valley_anchor.c_min_pu) / valley_anchor.c_min_pu,
            ]
            if valley_anchor.s_min is not None:
                res_list.append(valley_anchor.weight * (smin_p - valley_anchor.s_min))
            return np.asarray(res_list, dtype=np.float64)

        sol = least_squares(
            _res,
            x0,
            bounds=(lb, ub),
            method="trf",
            loss="soft_l1",
            max_nfev=cfg.refine_max_nfev,
        )
        r1, x1, xm, ri, dro, xo, dxi = (float(v) for v in sol.x)
        rotor = DoubleCage(r_o_ohm=ri + dro, x_o_ohm=xo, r_i_ohm=ri, x_i_ohm=xo + dxi)
        cost = float(sol.cost)

    s_diag = np.linspace(1e-3, 1.0, 1000)
    errs, peak_rep = _evaluate_errors(r1, x1, xm, rotor, t_eff, s_diag)
    uniq = assess_uniqueness(base_fit.n_starts_accepted, base_fit.n_starts_run)
    return DoubleCage7dResult(
        r1_ohm=r1,
        x1_ohm=x1,
        xm_ohm=xm,
        rotor=rotor,
        cost=cost,
        calibration_mode=cal_mode,
        p_rot_estimate=p_rot_est,
        base_fit=base_fit,
        peak_report=peak_rep,
        uniqueness=uniq,
        errors=errs,
        c_min_pred=peak_rep.valley_torque_pu,
        s_min_pred=peak_rep.valley_slip,
    )
