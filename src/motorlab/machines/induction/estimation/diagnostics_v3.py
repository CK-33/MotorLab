"""Diagnostico multimodal de picos, unicidade e perdas rotacionais (M16)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike

UniquenessStatus = Literal["UNICO", "PARCIAL", "INSTAVEL"]
ProtMode = Literal["zero", "auto", "explicit"]


@dataclass(frozen=True)
class TorquePeak:
    """Maximo local (ou de contorno) na curva conjugado x escorregamento."""

    slip: float
    speed_ratio: float
    torque_pu: float
    is_global: bool
    is_boundary: bool


@dataclass(frozen=True)
class MultimodalPeakReport:
    """Resumo de todos os picos relevantes e vale intermediario."""

    peaks: tuple[TorquePeak, ...]
    global_peak: TorquePeak
    secondary_peaks: tuple[TorquePeak, ...]
    is_bimodal: bool
    slip_spread: float
    valley_slip: float | None
    valley_torque_pu: float | None


@dataclass(frozen=True)
class UniquenessDiagnostic:
    """Diagnostico de unicidade do multi-start (n_acc / n_run)."""

    n_accepted: int
    n_run: int
    acceptance_ratio: float
    status: UniquenessStatus
    note: str


@dataclass(frozen=True)
class RotationalLossEstimate:
    """Estimativa explicita de perdas rotacionais P_rot(P_n, p)."""

    watts: float
    fraction_of_rated: float
    mode: ProtMode
    source: str


def detect_torque_peaks(
    s_grid: ArrayLike,
    torque_pu: ArrayLike,
    *,
    min_rel_height: float = 0.80,
    min_prominence: float = 0.005,
    bimodal_slip_gap: float = 0.12,
) -> MultimodalPeakReport:
    """Detecta todos os maximos locais relevantes sem depender de argmax unico.

    Tambem identifica curvas bimodais tipicas de dupla gaiola com topo achatado,
    onde pequenas variacoes levam o pico global a saltar entre baixo e alto
    escorregamento.
    """
    s = np.asarray(s_grid, dtype=np.float64).ravel()
    t = np.asarray(torque_pu, dtype=np.float64).ravel()
    if s.size != t.size or s.size < 3:
        raise ValueError("s_grid e torque_pu devem ter mesmo tamanho >= 3.")
    if not np.all(np.isfinite(s)) or not np.all(np.isfinite(t)):
        raise ValueError("s_grid e torque_pu devem conter apenas valores finitos.")

    # Garante ordenacao crescente em escorregamento
    order = np.argsort(s)
    s = s[order]
    t = t[order]

    g_idx = int(np.argmax(t))
    t_max = float(t[g_idx])
    height_floor = min_rel_height * t_max

    cand_indices: list[tuple[int, bool]] = []
    # Contorno inferior / superior somente se for extremo local estrito
    if t[0] > t[1] and t[0] >= height_floor:
        cand_indices.append((0, True))
    for i in range(1, s.size - 1):
        if (
            t[i] >= t[i - 1]
            and t[i] >= t[i + 1]
            and t[i] >= height_floor
            and (t[i] > t[i - 1] or t[i] > t[i + 1])
        ):
            # Prominencia simples contra o minimo das duas caudas
            left_min = float(np.min(t[:i]))
            right_min = float(np.min(t[i + 1 :]))
            prom = float(t[i]) - max(left_min, right_min)
            if prom >= min_prominence or i == g_idx:
                cand_indices.append((i, False))
    if t[-1] > t[-2] and t[-1] >= height_floor:
        cand_indices.append((s.size - 1, True))

    if not any(i == g_idx for i, _ in cand_indices):
        cand_indices.append((g_idx, g_idx in (0, s.size - 1)))

    # Deduplica indices muito proximos (mantendo o maior torque)
    cand_indices.sort(key=lambda pair: pair[0])
    merged: list[tuple[int, bool]] = []
    for idx, is_bnd in cand_indices:
        if not merged:
            merged.append((idx, is_bnd))
            continue
        prev_idx, prev_bnd = merged[-1]
        if abs(s[idx] - s[prev_idx]) < 0.025:
            if t[idx] > t[prev_idx]:
                merged[-1] = (idx, is_bnd)
        else:
            merged.append((idx, is_bnd))

    peaks = tuple(
        TorquePeak(
            slip=float(s[i]),
            speed_ratio=float(1.0 - s[i]),
            torque_pu=float(t[i]),
            is_global=(i == g_idx),
            is_boundary=is_bnd,
        )
        for i, is_bnd in merged
    )
    global_peak = next(p for p in peaks if p.is_global)
    secondary = tuple(p for p in peaks if not p.is_global)

    slips = [p.slip for p in peaks]
    slip_spread = float(max(slips) - min(slips)) if len(slips) >= 2 else 0.0
    is_bimodal = len(peaks) >= 2 and slip_spread >= bimodal_slip_gap

    # Vale de aceleracao (pull-up) entre os dois picos extremos ou entre s_max e s=1
    valley_slip: float | None = None
    valley_torque: float | None = None
    if len(peaks) >= 2:
        s_lo = min(p.slip for p in peaks)
        s_hi = max(p.slip for p in peaks)
        mask = (s >= s_lo) & (s <= s_hi)
        if np.any(mask):
            idx_v = int(np.argmin(t[mask]))
            valley_slip = float(s[mask][idx_v])
            valley_torque = float(t[mask][idx_v])
    else:
        mask = s >= global_peak.slip
        if np.count_nonzero(mask) >= 2:
            idx_v = int(np.argmin(t[mask]))
            valley_slip = float(s[mask][idx_v])
            valley_torque = float(t[mask][idx_v])

    return MultimodalPeakReport(
        peaks=peaks,
        global_peak=global_peak,
        secondary_peaks=secondary,
        is_bimodal=is_bimodal,
        slip_spread=slip_spread,
        valley_slip=valley_slip,
        valley_torque_pu=valley_torque,
    )


def assess_uniqueness(n_accepted: int, n_run: int) -> UniquenessDiagnostic:
    """Classifica a estabilidade/unicidade do multi-start com base em n_acc / n_run."""
    if n_run <= 0:
        raise ValueError("n_run deve ser > 0.")
    if n_accepted < 0 or n_accepted > n_run:
        raise ValueError("n_accepted deve estar entre 0 e n_run.")

    ratio = n_accepted / n_run
    if ratio >= 0.75:
        status: UniquenessStatus = "UNICO"
        note = "Bacia de atracao consistente entre inicializacoes."
    elif ratio >= 0.375:
        status = "PARCIAL"
        note = "Multiplas solucoes proximas; revisar s_max e vale."
    else:
        status = "INSTAVEL"
        note = "Poucas partidas aceitas: risco de minimo local isolado ou salto bimodal de s_max."
    return UniquenessDiagnostic(
        n_accepted=n_accepted,
        n_run=n_run,
        acceptance_ratio=ratio,
        status=status,
        note=note,
    )


def estimate_rotational_loss_w(
    rated_power_w: float,
    poles: int,
    *,
    mode: ProtMode = "auto",
    explicit_w: float | None = None,
) -> RotationalLossEstimate:
    """Estima P_rot(P_n, p) para atrito e ventilacao (correlacao explicita).

    Modo ``auto`` usa correlacao empirica decrescente com a potencia nominal
    e ajustada pela rotacao sincrona (fator ``(4 / poles) ** 0.55``):
    motores pequenos e de 2 polos apresentam fracao proporcionalmente maior.
    """
    if rated_power_w <= 0:
        raise ValueError("rated_power_w deve ser > 0.")
    if poles < 2 or poles % 2 != 0:
        raise ValueError("poles deve ser um numero par >= 2.")

    if mode == "zero":
        return RotationalLossEstimate(
            watts=0.0,
            fraction_of_rated=0.0,
            mode="zero",
            source="assumida: P_rot = 0 (compatibilidade v2)",
        )

    if mode == "explicit":
        if explicit_w is None or explicit_w < 0:
            raise ValueError("explicit_w deve ser >= 0 quando mode='explicit'.")
        return RotationalLossEstimate(
            watts=float(explicit_w),
            fraction_of_rated=float(explicit_w / rated_power_w),
            mode="explicit",
            source="informada pelo usuario / ensaio",
        )

    p_kw = rated_power_w / 1000.0
    # Fracao base calibrada qualitativamente na literatura IEC/WEG (4P):
    # ~3.2% em 0.37 kW, ~1.5% em 7.5 kW, ~0.85% em 37 kW, ~0.65% em 75 kW.
    frac_4p = 0.025 * (p_kw**-0.32)
    speed_factor = (4.0 / float(poles)) ** 0.55
    frac = float(np.clip(frac_4p * speed_factor, 0.004, 0.08))
    watts = float(frac * rated_power_w)
    return RotationalLossEstimate(
        watts=watts,
        fraction_of_rated=frac,
        mode="auto",
        source=("correlacao empirica assumida P_rot(P_n, p) [nao substitui ensaio IEEE Std 112]"),
    )


def rotational_loss_eta_impact_pct(
    rated_power_w: float,
    efficiency_rated: float,
    p_rot_w: float,
) -> float:
    """Impacto aproximado (em %) de incluir P_rot no rendimento nominal."""
    if rated_power_w <= 0 or efficiency_rated <= 0 or p_rot_w < 0:
        raise ValueError("Parametros invalidos para calculo de impacto em eta.")
    p_in_w = rated_power_w / efficiency_rated
    delta_eta = p_rot_w / p_in_w
    return float(100.0 * delta_eta / efficiency_rated)
