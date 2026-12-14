"""Refino 7b: mínimos quadrados ponderados sobre a estimativa 7a.

Ajusta R1 (se não for medida), X1 + X'2, Xm, R'2 e as perdas rotacionais, com a
divisão X1/X'2 e a repartição ferro/atrito mantidas como SUPOSIÇÕES. Os resíduos
são relativos e multiplicados por pesos (padrão: ponto nominal e corrente a vazio
15; cargas parciais e Cmáx/Cn 4; partida 1).

Decisões de método, todas explícitas:
- Perda robusta (soft_l1). Com parâmetros constantes, a partida de um rotor de barras
  profundas tem um erro estrutural de dezenas de por cento (efeito pelicular, v2).
  Com mínimos quadrados puros, esse erro arrastaria R1 e as perdas e pioraria o
  nominal; com perda robusta ele entra, mas não manda no ajuste.
- A perda suplementar fica na fração da potência convertida fixada pela 7a.
- Incerteza: (1) dispersão dos parâmetros entre partidas iniciais diferentes que
  chegam a custo quase igual (vale plana), e (2) sensibilidade a ±1 % de arredondamento
  nos dados do catálogo. Não são intervalos de confiança estatísticos.
O modelo interno é uma cópia em Python puro do circuito, para ser rápido; os testes
exigem que ele coincida com circuit.py, losses.py e thevenin.py.
"""

from __future__ import annotations

import dataclasses
import math
import random
from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares

from motorlab.core.provenance import Origin, Quantity
from motorlab.core.units import rpm_to_rad_s

from ..losses import LossAssumptions
from ..params import CircuitParameters, InductionMotor, Supply
from .from_catalog import (
    CatalogEstimate,
    CatalogInput,
    EstimationOptions,
    estimate_from_catalog,
    evaluate_fit,
)

PARAMETER_NAMES = ("r1", "x1", "xm", "r2", "x2")

HIGH, MEDIUM, LOW = 15.0, 4.0, 1.0


def weight_key(name: str) -> str:
    """Chave de peso de uma linha de resíduo: 'rendimento 75 % (%)' → 'rendimento 75'."""
    key = name.split(" (")[0].removesuffix(" %")
    return "Cmáx" if key == "Cmáx/Cn" else key


def default_weight(name: str) -> float:
    """Peso padrão de um dado, pelo prefixo do nome (o mesmo de evaluate_fit)."""
    if name.startswith(
        (
            "rotação nominal",
            "corrente nominal",
            "rendimento 100",
            "cos φ 100",
            "corrente a vazio",
        )
    ):
        return HIGH
    if name.startswith(("corrente de partida", "Cp/Cn")):
        return LOW
    return MEDIUM  # cargas parciais e Cmáx/Cn


# --- modelo rápido em Python puro (espelha circuit.py + losses.py + thevenin.py) ---------


def fast_point(params, v_ph, s, p_fe, p_fw, k_stray):
    """(p_in, p_out, |I_linha|, |I_estator|, p_ag) por fase de tensão v_ph, em W e A."""
    r1, x1, xm, r2, x2 = params
    y2 = s / complex(r2, s * x2)
    z_gap = 1.0 / (1.0 / complex(0.0, xm) + y2)
    i1 = v_ph / (complex(r1, x1) + z_gap)
    p_in_circuit = 3.0 * (v_ph * i1.conjugate()).real
    p_cu1 = 3.0 * abs(i1) ** 2 * r1
    p_ag = p_in_circuit - p_cu1
    p_conv = (1.0 - s) * p_ag
    p_out = p_conv - p_fw - k_stray * abs(p_conv)
    i_line = i1 + p_fe / (3.0 * v_ph)
    return p_in_circuit + p_fe, p_out, abs(i_line), abs(i1), p_ag


def fast_max_torque(params, v_ph, omega_s):
    """T_max pela Eq. 2.9 (Thévenin), em N·m."""
    r1, x1, xm, _r2, x2 = params
    z1, zm = complex(r1, x1), complex(0.0, xm)
    v_th = v_ph * zm / (z1 + zm)
    z_th = z1 * zm / (z1 + zm)
    k = math.hypot(z_th.real, z_th.imag + x2)
    return 3.0 * abs(v_th) ** 2 / (2.0 * omega_s * (z_th.real + k))


def fast_slip_for_output(params, v_ph, p_out_target, p_fe, p_fw, k_stray):
    """Menor escorregamento que entrega p_out_target no eixo (ramo crescente), ou None."""

    def f(s):
        return fast_point(params, v_ph, s, p_fe, p_fw, k_stray)[1]

    if p_out_target < f(0.0):
        return None
    hi = 1e-4
    while f(hi) < p_out_target:
        hi *= 1.5
        if hi > 0.9:
            return None
    lo = 0.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if f(mid) < p_out_target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# --- problema de ajuste -----------------------------------------------------------------------


class _Problem:
    def __init__(self, data: CatalogInput, weights: dict, k_stray: float):
        self.data = data
        self.v = data.v_line / math.sqrt(3.0)
        sync = 120.0 * data.frequency / data.poles
        self.omega_s = rpm_to_rad_s(sync)
        self.s_cat = (sync - data.rated_speed_rpm) / sync
        self.t_n = data.rated_power / rpm_to_rad_s(data.rated_speed_rpm)
        self.k = k_stray
        self.items = self._items(weights)  # (nome, peso, valor de catálogo)

    def _items(self, weights):
        d = self.data
        items = [
            ("rotação nominal", self.s_cat),
            ("corrente nominal", d.rated_current),
            ("rendimento 100", d.efficiency_100),
        ]
        if d.power_factor_100 is not None:
            items.append(("cos φ 100", d.power_factor_100))
        for pct in sorted(d.efficiency_partial, reverse=True):
            items.append((f"rendimento {pct}", d.efficiency_partial[pct]))
        for pct in sorted(d.power_factor_partial, reverse=True):
            items.append((f"cos φ {pct}", d.power_factor_partial[pct]))
        items.append(("corrente a vazio", d.no_load_current))
        items.append(("corrente de partida", d.start_current))
        items.append(("Cp/Cn", d.start_torque_ratio))
        if d.max_torque_ratio is not None:
            items.append(("Cmáx", d.max_torque_ratio))
        return [(n, weights.get(n, default_weight(n)), v) for n, v in items]

    def predictions(self, params, p_fe, p_fw) -> dict | None:
        d, v = self.data, self.v
        out = {}

        def at(frac):
            s = fast_slip_for_output(params, v, frac * d.rated_power, p_fe, p_fw, self.k)
            if s is None:
                return None
            p_in, p_out, i_line, _i1, _ = fast_point(params, v, s, p_fe, p_fw, self.k)
            return s, i_line, p_out / p_in, p_in / (3.0 * v * i_line)

        nominal = at(1.0)
        if nominal is None:
            return None
        out["rotação nominal"] = nominal[0]
        out["corrente nominal"] = nominal[1]
        out["rendimento 100"] = nominal[2]
        out["cos φ 100"] = nominal[3]
        for pct in d.efficiency_partial:
            a = at(pct / 100.0)
            out[f"rendimento {pct}"] = a[2] if a else None
        for pct in d.power_factor_partial:
            a = at(pct / 100.0)
            out[f"cos φ {pct}"] = a[3] if a else None
        no_load = at(0.0)
        out["corrente a vazio"] = no_load[1] if no_load else None
        start = fast_point(params, v, 1.0, p_fe, p_fw, self.k)
        out["corrente de partida"] = start[3]
        out["Cp/Cn"] = start[4] / self.omega_s / self.t_n
        out["Cmáx"] = fast_max_torque(params, v, self.omega_s) / self.t_n
        return out

    def residuals(self, params, p_fe, p_fw) -> np.ndarray:
        pred = self.predictions(params, p_fe, p_fw)
        if pred is None:
            return np.full(len(self.items), 10.0)
        res = []
        for name, weight, cat in self.items:
            value = pred.get(name)
            res.append(10.0 if value is None else weight * (value / cat - 1.0))
        return np.array(res)


@dataclass(frozen=True)
class RefinementOptions:
    weights: dict | None = None  # sobrescreve pesos por prefixo do nome (0 = só informativo)
    loss_scale: float = 0.1  # f_scale da perda soft_l1, em unidades de resíduo ponderado
    n_starts: int = 6  # partidas iniciais (a primeira é a estimativa 7a)
    start_spread: float = 0.25  # amplitude multiplicativa das partidas aleatórias
    sensitivity_runs: int = 8
    sensitivity_rel: float = 0.01  # ±1 % de arredondamento do catálogo
    seed: int = 0


@dataclass(frozen=True)
class WeightedRow:
    name: str
    catalog: float
    model: float
    weight: float

    @property
    def error(self) -> float:
        return self.model / self.catalog - 1.0


@dataclass(frozen=True)
class RefinedEstimate:
    parameters: CircuitParameters
    loss: LossAssumptions
    quantities: dict
    fit: tuple
    cost_initial: float  # Σ (peso·erro relativo)² da estimativa 7a
    cost_final: float
    converged: bool
    spread: dict  # amplitude relativa entre soluções de custo quase igual
    sensitivity: dict  # desvio relativo sob ±1 % nos dados
    notes: tuple

    def report_rows(self) -> list[tuple]:
        return [q.row(name) for name, q in self.quantities.items()]


def _perturb(data: CatalogInput, rel: float, rng: random.Random) -> CatalogInput:
    def f(x):
        return x * (1.0 + rng.uniform(-rel, rel))

    def fd(d):
        return {k: min(f(v), 0.999) if v < 1.0 else f(v) for k, v in d.items()}

    return dataclasses.replace(
        data,
        rated_current=f(data.rated_current),
        efficiency_100=min(f(data.efficiency_100), 0.999),
        no_load_current=f(data.no_load_current),
        start_current=f(data.start_current),
        start_torque_ratio=f(data.start_torque_ratio),
        max_torque_ratio=None if data.max_torque_ratio is None else f(data.max_torque_ratio),
        power_factor_100=None
        if data.power_factor_100 is None
        else min(f(data.power_factor_100), 0.999),
        efficiency_partial=fd(data.efficiency_partial),
        power_factor_partial=fd(data.power_factor_partial),
    )


def refine_from_catalog(
    data: CatalogInput,
    options: EstimationOptions,
    refinement: RefinementOptions | None = None,
    initial: CatalogEstimate | None = None,
) -> RefinedEstimate:
    ref = refinement or RefinementOptions()
    initial = initial or estimate_from_catalog(data, options)
    weights = ref.weights or {}
    phi = options.iron_share_of_rotational
    f = options.x1_fraction
    fixed_r1 = options.r1
    k = initial.loss.stray_fraction
    p0 = initial.parameters
    prot0 = initial.loss.iron + initial.loss.friction_windage

    def unpack(theta, r1_fixed):
        if r1_fixed is None:
            r1, xlr, xm, r2, prot = theta
        else:
            r1 = r1_fixed
            xlr, xm, r2, prot = theta
        p5 = (float(r1), float(f * xlr), float(xm), float(r2), float((1.0 - f) * xlr))
        return p5, float(phi * prot), float((1.0 - phi) * prot)

    theta0 = np.array(
        ([] if fixed_r1 is not None else [p0.r1]) + [p0.x1 + p0.x2, p0.xm, p0.r2, prot0]
    )

    def solve(problem, start):
        sol = least_squares(
            lambda th: problem.residuals(*unpack(th, fixed_r1)),
            start,
            bounds=(0.2 * theta0, 5.0 * theta0),
            x_scale="jac",
            loss="soft_l1",
            f_scale=ref.loss_scale,
        )
        return sol.x, sol.success

    def wcost(problem, theta):
        return float(np.sum(problem.residuals(*unpack(theta, fixed_r1)) ** 2))

    problem = _Problem(data, weights, k)
    cost_initial = wcost(problem, theta0)

    rng = random.Random(ref.seed)
    solutions, converged = [], False
    starts = [theta0] + [
        theta0 * np.exp([rng.uniform(-ref.start_spread, ref.start_spread) for _ in theta0])
        for _ in range(max(ref.n_starts - 1, 0))
    ]
    for start in starts:
        theta, ok = solve(problem, np.clip(start, 0.2 * theta0 * 1.0001, 5.0 * theta0 * 0.9999))
        solutions.append((wcost(problem, theta), theta))
        converged = converged or ok
    best_cost, best = min(solutions, key=lambda c: c[0])
    near = [th for c, th in solutions if c <= 1.05 * best_cost + 1e-12]

    def params_of(theta):
        p, _, _ = unpack(theta, fixed_r1)
        return dict(zip(PARAMETER_NAMES, p, strict=True))

    near_params = [params_of(th) for th in near]
    spread = {}
    for name in PARAMETER_NAMES:
        vals = [p[name] for p in near_params]
        mean = sum(vals) / len(vals)
        spread[name] = float((max(vals) - min(vals)) / mean) if mean else 0.0

    sens_params = []
    for _ in range(ref.sensitivity_runs):
        pert = _perturb(data, ref.sensitivity_rel, rng)
        pr = _Problem(pert, weights, k)
        th, _ = solve(pr, best)
        sens_params.append(params_of(th))
    sensitivity = {}
    for name in PARAMETER_NAMES:
        vals = np.array([p[name] for p in sens_params]) if sens_params else np.array([0.0])
        sensitivity[name] = float(vals.std() / vals.mean()) if vals.mean() else 0.0

    p5, p_fe, p_fw = unpack(best, fixed_r1)
    params = CircuitParameters(*p5)
    loss = LossAssumptions(iron=p_fe, friction_windage=p_fw, stray_fraction=k)

    motor = InductionMotor(params, data.poles)
    supply = Supply(data.v_line, data.frequency)
    rows = tuple(
        WeightedRow(
            r.name,
            r.catalog,
            r.model,
            weights.get(r.name.split(" (")[0], default_weight(r.name)),
        )
        for r in evaluate_fit(motor, supply, loss, data)
    )

    cond = {"tensão de linha (V)": data.v_line, "frequência (Hz)": data.frequency}
    fit_src = "ajuste por mínimos quadrados ponderados (7b)"
    r1_q = (
        initial.quantities["r1"]
        if fixed_r1 is not None
        else Quantity(params.r1, "Ω", Origin.INFERRED, fit_src, cond)
    )
    quantities = {
        "r1": r1_q,
        "x1": Quantity(
            params.x1,
            "Ω",
            Origin.ASSUMED,
            f"soma X1 + X'2 inferida ({fit_src}); divisão assumida: X1 = {f:g}·soma",
            cond,
        ),
        "xm": Quantity(params.xm, "Ω", Origin.INFERRED, fit_src, cond),
        "r2": Quantity(params.r2, "Ω", Origin.INFERRED, fit_src, cond),
        "x2": Quantity(
            params.x2,
            "Ω",
            Origin.ASSUMED,
            f"soma X1 + X'2 inferida ({fit_src}); divisão assumida: X'2 = {1 - f:g}·soma",
            cond,
        ),
        "ferro": Quantity(
            p_fe,
            "W",
            Origin.ASSUMED,
            f"perdas rotacionais ajustadas; repartição assumida ({phi:g} ferro)",
            cond,
        ),
        "atrito e ventilação": Quantity(
            p_fw,
            "W",
            Origin.ASSUMED,
            f"perdas rotacionais ajustadas; repartição assumida ({1 - phi:g} atrito)",
            cond,
        ),
        "suplementares": initial.quantities["suplementares"],
    }
    notes = [
        f"custo ponderado: {cost_initial:.4f} (7a) → {best_cost:.4f} (7b)",
        f"{len(near)} de {len(solutions)} partidas iniciais chegaram a custo quase igual",
    ]
    if any(r.weight > 0 and abs(r.error) > 0.2 for r in rows):
        notes.append(
            "há dados com erro > 20 % (esperado na partida de rotor de barras profundas; v2)"
        )
    return RefinedEstimate(
        params,
        loss,
        quantities,
        rows,
        cost_initial,
        best_cost,
        converged,
        spread,
        sensitivity,
        tuple(notes),
    )
