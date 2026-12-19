"""Estimador 7c para rotor de dupla gaiola equivalente (M13).

Ajusta (R_1, X_1, X_m, R_o, X_o, R_i, X_i) usando EXCLUSIVAMENTE os
escalares de treino (nominal, I_0, partida e cargas parciais opcionais),
com validação anti-vazamento contra BlindSplit (M12).

Decisões formalizadas na ADR 012:
- Perda robusta: scipy.optimize.least_squares(..., loss="soft_l1", f_scale=1.0).
- Prior suave em X_1 / X_eff(0) ≈ 1,0 com peso lambda = 0,05.
- Reparametrização por folgas estritamente positivas garantindo sempre
  R_o = R_i + dR_o > R_i > 0 e X_i = X_o + dX_i > X_o >= x_o_min (0,01 ohm).
- Bandas de incerteza: multi-start determinístico (seed fixa) + sensibilidade
  de ±1% nos escalares de treino.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import least_squares

from motorlab.machines.induction.rotor import DoubleCage
from motorlab.validation.catalog_curves import BlindSplit

__all__ = [
    "DoubleCageFitConfig",
    "DoubleCageFitResult",
    "DoubleCageTrainingTargets",
    "estimate_double_cage_7c",
]


@dataclass(frozen=True)
class DoubleCageTrainingTargets:
    """Alvos escalares de treino permitidos para o estimador 7c."""

    v_line_v: float
    freq_hz: float
    poles: int
    rated_power_w: float
    rated_speed_rpm: float
    rated_current_a: float
    power_factor_rated: float
    efficiency_rated: float
    i0_a: float
    ip_in: float
    cp_cn: float
    cmax_cn: float
    p_rot_w: float = 0.0
    r1_fixed_ohm: float | None = None
    partial_load_points: tuple[tuple[float, float, float, float], ...] = ()
    """Tuplas opcionais (slip, current_a, power_factor, efficiency)."""

    def __post_init__(self) -> None:
        if self.poles <= 0 or self.poles % 2 != 0:
            raise ValueError(f"poles deve ser par e positivo; recebido {self.poles!r}.")
        for name, val in (
            ("v_line_v", self.v_line_v),
            ("freq_hz", self.freq_hz),
            ("rated_power_w", self.rated_power_w),
            ("rated_speed_rpm", self.rated_speed_rpm),
            ("rated_current_a", self.rated_current_a),
            ("power_factor_rated", self.power_factor_rated),
            ("efficiency_rated", self.efficiency_rated),
            ("i0_a", self.i0_a),
            ("ip_in", self.ip_in),
            ("cp_cn", self.cp_cn),
            ("cmax_cn", self.cmax_cn),
        ):
            if not np.isfinite(val) or val <= 0.0:
                raise ValueError(f"{name} deve ser finito e positivo; recebido {val!r}.")
        if not (0.0 < self.power_factor_rated <= 1.0):
            raise ValueError("power_factor_rated deve estar em (0, 1].")
        if not (0.0 < self.efficiency_rated <= 1.0):
            raise ValueError("efficiency_rated deve estar em (0, 1].")
        if self.p_rot_w < 0.0 or not np.isfinite(self.p_rot_w):
            raise ValueError("p_rot_w deve ser finito e não negativo.")
        if self.r1_fixed_ohm is not None and (
            not np.isfinite(self.r1_fixed_ohm) or self.r1_fixed_ohm <= 0.0
        ):
            raise ValueError("r1_fixed_ohm deve ser finito e positivo.")

    @property
    def v_phase_v(self) -> float:
        """Tensão de fase assumindo ligação estrela equivalente (V)."""
        return self.v_line_v / math.sqrt(3.0)

    @property
    def n_sync_rpm(self) -> float:
        """Velocidade síncrona em rpm."""
        return 120.0 * self.freq_hz / self.poles

    @property
    def omega_s(self) -> float:
        """Velocidade angular síncrona em rad/s."""
        return 2.0 * math.pi * self.n_sync_rpm / 60.0

    @property
    def slip_rated(self) -> float:
        """Escorregamento nominal s_n = (n_s - n_n) / n_s."""
        s_n = (self.n_sync_rpm - self.rated_speed_rpm) / self.n_sync_rpm
        if s_n <= 0.0 or s_n >= 1.0:
            raise ValueError(
                f"Escorregamento nominal inválido ({s_n:.4f}) para "
                f"n_n={self.rated_speed_rpm}, n_s={self.n_sync_rpm}."
            )
        return s_n

    @property
    def rated_torque_nm(self) -> float:
        """Conjugado nominal no eixo T_n = P_n / omega_n (N.m)."""
        omega_n = self.omega_s * (1.0 - self.slip_rated)
        return self.rated_power_w / omega_n

    @property
    def used_train_keys(self) -> frozenset[str]:
        """Chaves de treino consumidas por este conjunto de alvos."""
        keys = {
            "rated_power_w",
            "rated_voltage_v",
            "freq_hz",
            "poles",
            "rated_speed_rpm",
            "rated_current_a",
            "power_factor_rated",
            "efficiency_rated",
            "i0_a",
            "ip_in",
            "cp_cn",
            "cmax_cn",
        }
        if self.partial_load_points:
            keys.add("partial_load_points")
        return frozenset(keys)


@dataclass(frozen=True)
class DoubleCageFitConfig:
    """Configuração do otimizador 7c (ADR 012)."""

    loss: str = "soft_l1"
    f_scale: float = 1.0
    x_ratio_prior_weight: float = 0.05
    x_ratio_prior_target: float = 1.0
    x_o_min_ohm: float = 0.01
    n_starts: int = 8
    seed: int = 42
    max_nfev: int = 300
    sensitivity_rel: float = 0.01
    accepted_cost_ratio: float = 1.15
    run_sensitivity: bool = True

    def __post_init__(self) -> None:
        if self.loss not in {"linear", "soft_l1", "huber", "cauchy", "arctan"}:
            raise ValueError(f"loss não suportada: {self.loss!r}.")
        if self.f_scale <= 0.0 or not np.isfinite(self.f_scale):
            raise ValueError("f_scale deve ser finito e positivo.")
        if self.x_ratio_prior_weight < 0.0 or not np.isfinite(self.x_ratio_prior_weight):
            raise ValueError("x_ratio_prior_weight deve ser finito e não negativo.")
        if self.x_o_min_ohm <= 0.0 or not np.isfinite(self.x_o_min_ohm):
            raise ValueError("x_o_min_ohm deve ser finito e positivo.")
        if self.n_starts < 1:
            raise ValueError("n_starts deve ser >= 1.")
        if self.accepted_cost_ratio < 1.0:
            raise ValueError("accepted_cost_ratio deve ser >= 1.0.")


@dataclass(frozen=True)
class DoubleCageFitResult:
    """Resultado do ajuste 7c com métricas, resíduos e bandas de incerteza."""

    rotor: DoubleCage
    r1_ohm: float
    x1_ohm: float
    xm_ohm: float
    p_rot_w: float
    cost: float
    residuals: dict[str, float]
    predicted_scalars: dict[str, float]
    n_starts_run: int
    n_starts_accepted: int
    param_envelope: dict[str, tuple[float, float]]
    success: bool
    message: str
    used_train_keys: frozenset[str]


def _eval_nodal(
    r1: float,
    x1: float,
    xm: float,
    rotor: DoubleCage,
    v_phase: float,
    omega_s: float,
    s: float | NDArray[np.float64],
    p_rot_w: float,
) -> tuple[
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
]:
    """Avalia (|I_1|, cos_phi, T_em, eta) usando a formulação nodal Y_r(s)."""
    s_arr = np.atleast_1d(np.asarray(s, dtype=np.float64))
    y_r = np.asarray(rotor.admittance(s_arr), dtype=np.complex128)
    y_gap = (1.0 / (1j * xm)) + y_r
    z_gap = 1.0 / y_gap
    z_in = (r1 + 1j * x1) + z_gap
    i1 = v_phase / z_in
    v_gap = i1 * z_gap

    i1_mag = np.abs(i1)
    p_in = 3.0 * np.real(v_phase * np.conj(i1))
    cos_phi = p_in / (3.0 * v_phase * i1_mag)
    p_ag = 3.0 * (np.abs(v_gap) ** 2) * np.real(y_r)
    t_em = p_ag / omega_s
    p_out = (1.0 - s_arr) * p_ag - p_rot_w
    with np.errstate(divide="ignore", invalid="ignore"):
        eta = np.where(p_in > 0.0, p_out / p_in, 0.0)
    return i1_mag, cos_phi, t_em, eta


def _compute_breakdown_torque_fast(
    r1: float,
    x1: float,
    xm: float,
    rotor: DoubleCage,
    v_phase: float,
    omega_s: float,
) -> float:
    """Estimativa rápida e precisa de C_máx em grade híbrida log-linear."""
    s_grid = np.concatenate([np.geomspace(1e-3, 0.1, 40), np.linspace(0.105, 1.0, 90)])
    _, _, t_em, _ = _eval_nodal(r1, x1, xm, rotor, v_phase, omega_s, s_grid, 0.0)
    return float(np.max(t_em))


def _unpack_params(
    theta: NDArray[np.float64],
    r1_fixed_ohm: float | None,
) -> tuple[float, float, float, DoubleCage]:
    """Desempacota variáveis com folgas positivas em (R_1, X_1, X_m, DoubleCage)."""
    if r1_fixed_ohm is None:
        r1, x1, xm, r_i, dr_o, x_o, dx_i = (float(v) for v in theta)
    else:
        x1, xm, r_i, dr_o, x_o, dx_i = (float(v) for v in theta)
        r1 = float(r1_fixed_ohm)
    rotor = DoubleCage(
        r_o_ohm=r_i + dr_o,
        x_o_ohm=x_o,
        r_i_ohm=r_i,
        x_i_ohm=x_o + dx_i,
    )
    return r1, x1, xm, rotor


def _build_initial_guesses(
    targets: DoubleCageTrainingTargets,
    config: DoubleCageFitConfig,
) -> tuple[list[NDArray[np.float64]], NDArray[np.float64], NDArray[np.float64]]:
    """Constrói bounds e pontos iniciais determinísticos em escala de impedância base."""
    z_base = targets.v_phase_v / targets.rated_current_a
    x_o_min = config.x_o_min_ohm

    lb_base = [
        0.05 * z_base,  # x1
        0.40 * z_base,  # xm
        0.005 * z_base,  # r_i
        0.01 * z_base,  # dr_o = r_o - r_i > 0
        x_o_min,  # x_o >= x_o_min
        0.01 * z_base,  # dx_i = x_i - x_o > 0
    ]
    ub_base = [
        0.45 * z_base,  # x1
        12.0 * z_base,  # xm
        0.25 * z_base,  # r_i
        0.80 * z_base,  # dr_o
        0.35 * z_base,  # x_o
        0.60 * z_base,  # dx_i
    ]
    if targets.r1_fixed_ohm is None:
        lb = np.array([0.005 * z_base, *lb_base], dtype=np.float64)
        ub = np.array([0.30 * z_base, *ub_base], dtype=np.float64)
    else:
        lb = np.array(lb_base, dtype=np.float64)
        ub = np.array(ub_base, dtype=np.float64)

    # Estimativa física inicial a partir da impedância nominal e de partida
    xm_nom = float(np.clip(targets.v_phase_v / targets.i0_a, lb[-5], ub[-5]))
    x_start = 1.0 / targets.ip_in * z_base
    x1_nom = float(np.clip(0.35 * x_start, lb[-6], ub[-6]))
    r1_nom = float(np.clip(0.03 * z_base, lb[0], ub[0]))
    r_i_nom = float(np.clip(targets.slip_rated * z_base, lb[-4], ub[-4]))
    dr_o_nom = float(np.clip(0.09 * z_base, lb[-3], ub[-3]))
    x_o_nom = float(np.clip(max(x_o_min * 2.0, 0.03 * z_base), lb[-2], ub[-2]))
    dx_i_nom = float(np.clip(0.09 * z_base, lb[-1], ub[-1]))

    nominal_x0 = [x1_nom, xm_nom, r_i_nom, dr_o_nom, x_o_nom, dx_i_nom]
    if targets.r1_fixed_ohm is None:
        nominal_x0 = [r1_nom, *nominal_x0]

    guesses: list[NDArray[np.float64]] = [np.array(nominal_x0, dtype=np.float64)]
    rng = np.random.default_rng(config.seed)
    while len(guesses) < config.n_starts:
        # Amostragem log-uniforme determinística dentro de frações plausíveis
        scale = rng.uniform(0.55, 1.65, size=lb.shape)
        cand = np.clip(guesses[0] * scale, lb * 1.01, ub * 0.99)
        guesses.append(cand)
    return guesses, lb, ub


def _evaluate_residuals(
    theta: NDArray[np.float64],
    targets: DoubleCageTrainingTargets,
    config: DoubleCageFitConfig,
) -> tuple[NDArray[np.float64], dict[str, float], dict[str, float]]:
    """Calcula vetor de resíduos normalizados + prior suave em X_1 / X_eff(0)."""
    r1, x1, xm, rotor = _unpack_params(theta, targets.r1_fixed_ohm)
    v_ph = targets.v_phase_v
    omega_s = targets.omega_s
    t_n = targets.rated_torque_nm

    i1_n, pf_n, t_em_n, eta_n = _eval_nodal(
        r1, x1, xm, rotor, v_ph, omega_s, targets.slip_rated, targets.p_rot_w
    )
    i0_pred, _, _, _ = _eval_nodal(r1, x1, xm, rotor, v_ph, omega_s, 0.0, 0.0)
    ip_pred, _, tp_pred, _ = _eval_nodal(r1, x1, xm, rotor, v_ph, omega_s, 1.0, 0.0)
    t_max_pred = _compute_breakdown_torque_fast(r1, x1, xm, rotor, v_ph, omega_s)

    p_shaft_n = t_em_n[0] * omega_s * (1.0 - targets.slip_rated) - targets.p_rot_w
    ip_in_pred = float(ip_pred[0] / targets.rated_current_a)
    cp_cn_pred = float(tp_pred[0] / t_n)
    cmax_cn_pred = float(t_max_pred / t_n)

    res_map: dict[str, float] = {
        "rated_current_a": float(i1_n[0] / targets.rated_current_a - 1.0),
        "power_factor_rated": float(pf_n[0] / targets.power_factor_rated - 1.0),
        "rated_power_w": float(p_shaft_n / targets.rated_power_w - 1.0),
        "efficiency_rated": float(eta_n[0] / targets.efficiency_rated - 1.0),
        "i0_a": float(i0_pred[0] / targets.i0_a - 1.0),
        "ip_in": float(ip_in_pred / targets.ip_in - 1.0),
        "cp_cn": float(cp_cn_pred / targets.cp_cn - 1.0),
        "cmax_cn": float(cmax_cn_pred / targets.cmax_cn - 1.0),
    }

    pred_map: dict[str, float] = {
        "rated_current_a": float(i1_n[0]),
        "power_factor_rated": float(pf_n[0]),
        "rated_power_w": float(p_shaft_n),
        "efficiency_rated": float(eta_n[0]),
        "i0_a": float(i0_pred[0]),
        "ip_in": ip_in_pred,
        "cp_cn": cp_cn_pred,
        "cmax_cn": cmax_cn_pred,
    }

    for idx, (s_k, i_k, pf_k, eta_k) in enumerate(targets.partial_load_points):
        ik_p, pfk_p, _, etak_p = _eval_nodal(r1, x1, xm, rotor, v_ph, omega_s, s_k, targets.p_rot_w)
        res_map[f"partial_{idx}_i"] = float(ik_p[0] / i_k - 1.0)
        res_map[f"partial_{idx}_pf"] = float(pfk_p[0] / pf_k - 1.0)
        res_map[f"partial_{idx}_eta"] = float(etak_p[0] / eta_k - 1.0)

    # Prior suave quadrático em X_1 / X_eff(0) ≈ target
    if config.x_ratio_prior_weight > 0.0:
        _, x_eff_0 = rotor.effective_parameters(0.0)
        w = math.sqrt(config.x_ratio_prior_weight)
        res_map["prior_x1_xeff0"] = float(w * (x1 / x_eff_0 - config.x_ratio_prior_target))

    vec = np.array(list(res_map.values()), dtype=np.float64)
    return vec, res_map, pred_map


def _solve_single_run(
    targets: DoubleCageTrainingTargets,
    config: DoubleCageFitConfig,
    n_starts: int,
) -> tuple[float, NDArray[np.float64], list[tuple[float, NDArray[np.float64]]], bool, str]:
    """Executa multi-start determinístico retornando melhor solução e aceitas."""
    sub_cfg = replace(config, n_starts=n_starts)
    guesses, lb, ub = _build_initial_guesses(targets, sub_cfg)

    def _fun(theta: NDArray[np.float64]) -> NDArray[np.float64]:
        vec, _, _ = _evaluate_residuals(theta, targets, config)
        return vec

    candidates: list[tuple[float, NDArray[np.float64]]] = []
    best_msg = ""
    best_ok = False
    for x0 in guesses:
        sol = least_squares(
            _fun,
            x0,
            bounds=(lb, ub),
            method="trf",
            loss=config.loss,
            f_scale=config.f_scale,
            max_nfev=config.max_nfev,
            x_scale="jac",
        )
        candidates.append((float(sol.cost), np.asarray(sol.x, dtype=np.float64)))
        if len(candidates) == 1 or float(sol.cost) < min(c[0] for c in candidates[:-1]):
            best_ok = bool(sol.success)
            best_msg = str(sol.message)

    candidates.sort(key=lambda item: item[0])
    best_cost, best_theta = candidates[0]
    return best_cost, best_theta, candidates, best_ok, best_msg


def _record_params(
    bucket: dict[str, list[float]],
    r1: float,
    x1: float,
    xm: float,
    rotor: DoubleCage,
) -> None:
    bucket["r1_ohm"].append(r1)
    bucket["x1_ohm"].append(x1)
    bucket["xm_ohm"].append(xm)
    bucket["r_o_ohm"].append(rotor.r_o_ohm)
    bucket["x_o_ohm"].append(rotor.x_o_ohm)
    bucket["r_i_ohm"].append(rotor.r_i_ohm)
    bucket["x_i_ohm"].append(rotor.x_i_ohm)


def estimate_double_cage_7c(
    targets: DoubleCageTrainingTargets,
    blind_split: BlindSplit,
    config: DoubleCageFitConfig | None = None,
) -> DoubleCageFitResult:
    """Executa o estimador 7c respeitando estritamente o split cego (M12)."""
    cfg = DoubleCageFitConfig() if config is None else config
    blind_split.assert_no_leakage(targets.used_train_keys)

    best_cost, best_theta, candidates, best_ok, best_msg = _solve_single_run(
        targets, cfg, cfg.n_starts
    )

    # Envelope de incerteza: soluções aceitas do multi-start
    cost_cutoff = max(best_cost * cfg.accepted_cost_ratio, best_cost + 1e-8)
    accepted = [item for item in candidates if item[0] <= cost_cutoff]

    envelope_vals: dict[str, list[float]] = {
        k: [] for k in ("r1_ohm", "x1_ohm", "xm_ohm", "r_o_ohm", "x_o_ohm", "r_i_ohm", "x_i_ohm")
    }
    for _, theta in accepted:
        r1_c, x1_c, xm_c, rotor_c = _unpack_params(theta, targets.r1_fixed_ohm)
        _record_params(envelope_vals, r1_c, x1_c, xm_c, rotor_c)

    # Sensibilidade ±1% nos escalares-chave de partida e corrente a vazio
    if cfg.run_sensitivity and cfg.sensitivity_rel > 0.0:
        eps = cfg.sensitivity_rel
        perturbed_targets = [
            replace(targets, ip_in=targets.ip_in * (1.0 + eps)),
            replace(targets, ip_in=targets.ip_in * (1.0 - eps)),
            replace(targets, cp_cn=targets.cp_cn * (1.0 + eps)),
            replace(targets, cp_cn=targets.cp_cn * (1.0 - eps)),
            replace(targets, cmax_cn=targets.cmax_cn * (1.0 + eps)),
            replace(targets, cmax_cn=targets.cmax_cn * (1.0 - eps)),
            replace(targets, i0_a=targets.i0_a * (1.0 + eps)),
            replace(targets, i0_a=targets.i0_a * (1.0 - eps)),
        ]
        for pt in perturbed_targets:
            _, p_theta, _, _, _ = _solve_single_run(pt, cfg, n_starts=1)
            r1_p, x1_p, xm_p, rotor_p = _unpack_params(p_theta, targets.r1_fixed_ohm)
            _record_params(envelope_vals, r1_p, x1_p, xm_p, rotor_p)

    r1_b, x1_b, xm_b, rotor_b = _unpack_params(best_theta, targets.r1_fixed_ohm)
    _, res_map, pred_map = _evaluate_residuals(best_theta, targets, cfg)
    envelope = {k: (float(min(vs)), float(max(vs))) for k, vs in envelope_vals.items()}

    return DoubleCageFitResult(
        rotor=rotor_b,
        r1_ohm=r1_b,
        x1_ohm=x1_b,
        xm_ohm=xm_b,
        p_rot_w=targets.p_rot_w,
        cost=best_cost,
        residuals=res_map,
        predicted_scalars=pred_map,
        n_starts_run=len(candidates),
        n_starts_accepted=len(accepted),
        param_envelope=envelope,
        success=best_ok,
        message=best_msg,
        used_train_keys=targets.used_train_keys,
    )
