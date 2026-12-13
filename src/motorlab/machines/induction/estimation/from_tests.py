"""Parâmetros do circuito a partir dos ensaios (Apostila, Tópico 3; requisitos B1 a B3).

Três ensaios, e o que cada um identifica de fato:

  resistência CC   → R1 (única grandeza lida quase direto);
  a vazio          → X0 ≈ X1 + Xm; e, com várias tensões, perdas no ferro e de
                     atrito e ventilação (por separação);
  rotor bloqueado  → R1 + R'2 e X1 + X'2 (a SOMA; a divisão X1/X'2 NÃO é medida).

A divisão de X é uma suposição (regra empírica por classe de projeto) e é
registrada como tal: stator_reactance_fraction não tem valor padrão.
Hipóteses: Xm >> X'2 e ramo do rotor aberto a vazio (erro cresce com o
escorregamento a vazio); sem saturação nem efeito pelicular.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from motorlab.core.provenance import Origin, ProcedureRecord, Quantity

from ..params import CircuitParameters


def _conditions(record: ProcedureRecord, **extra) -> dict:
    return {
        "método": record.method,
        "norma": record.standard,
        "edição": record.edition,
        "temperatura de referência (°C)": record.reference_temperature_c,
        "frequência de ensaio (Hz)": record.frequency,
        **extra,
    }


# --- Ensaio de resistência CC (Eqs. 3.1 e 3.2) --------------------------------


def stator_resistance_from_dc(
    r_terminal: float,
    connection: str,
    record: ProcedureRecord,
    measured_temperature_c: float,
    copper_k: float = 234.5,
) -> Quantity:
    """R1 por fase a partir da resistência entre dois bornes.

    Estrela: R_borne = 2·R1. Triângulo: R_borne = (2/3)·R1.
    Se a temperatura medida difere da de referência, corrige com
    R(T2) = R(T1)·(k + T2)/(k + T1). O k do cobre depende da norma (Apostila:
    234,5 a 235): confira o da sua norma. Resultado em corrente contínua: a
    resistência em CA é maior (efeito pelicular nos condutores).
    """
    if r_terminal <= 0:
        raise ValueError("a resistência entre bornes deve ser positiva")
    conn = connection.strip().lower()
    if conn in ("y", "estrela", "star"):
        r1 = r_terminal / 2.0
    elif conn in ("d", "delta", "triângulo", "triangulo"):
        r1 = 1.5 * r_terminal
    else:
        raise ValueError("ligação deve ser 'Y' (estrela) ou 'D' (triângulo)")

    t_ref = record.reference_temperature_c
    corrected = abs(measured_temperature_c - t_ref) > 1e-9
    if corrected:
        r1 *= (copper_k + t_ref) / (copper_k + measured_temperature_c)
    origin = Origin.INFERRED if corrected else Origin.MEASURED
    source = f"ensaio CC, ligação {connection}" + (
        f"; corrigida de {measured_temperature_c:g} °C para {t_ref:g} °C com k = {copper_k:g}"
        if corrected
        else ""
    )
    return Quantity(
        r1,
        "Ω",
        origin,
        source,
        _conditions(record, **{"temperatura medida (°C)": measured_temperature_c}),
    )


# --- Ensaio a vazio (Eqs. 3.3 e 3.4) -------------------------------------------


@dataclass(frozen=True)
class NoLoadData:
    v_line: float  # tensão de linha, V
    i_line: float  # corrente de linha, A
    p_total: float  # potência ativa trifásica de entrada, W
    record: ProcedureRecord

    def __post_init__(self) -> None:
        if min(self.v_line, self.i_line, self.p_total) <= 0:
            raise ValueError("tensão, corrente e potência do ensaio devem ser positivas")
        if self.p_total >= math.sqrt(3.0) * self.v_line * self.i_line:
            raise ValueError("a potência ativa não pode superar a aparente")


def no_load_reactance(data: NoLoadData) -> Quantity:
    """X0 = Q0/(3·I0²) ≈ X1 + Xm, com Q0 = √(S0² − P0²)."""
    s0 = math.sqrt(3.0) * data.v_line * data.i_line
    q0 = math.sqrt(s0**2 - data.p_total**2)
    x0 = q0 / (3.0 * data.i_line**2)
    return Quantity(
        x0,
        "Ω",
        Origin.INFERRED,
        "ensaio a vazio: X0 = Q0/(3·I0²) ≈ X1 + Xm (ramo do rotor tratado como aberto)",
        _conditions(data.record, **{"tensão de linha (V)": data.v_line}),
    )


@dataclass(frozen=True)
class LossSeparation:
    iron_at_rated_voltage: Quantity  # W
    friction_windage: Quantity  # W
    max_residual: float  # W: maior desvio dos pontos em relação à reta ajustada


def separate_no_load_losses(
    points: Sequence[NoLoadData], r1: float, rated_v_line: float
) -> LossSeparation:
    """Separa perdas no ferro e de atrito/ventilação (Seção 3.3.2).

    Ajusta P0 − 3·I0²·R1 contra V² por uma reta. A extrapolação para V → 0 dá o
    atrito e a ventilação; a parte que cresce com V², avaliada na tensão
    nominal, é o ferro. É um PROCEDIMENTO, não uma medida: vale se a curva for
    aproximadamente linear em V² na faixa usada. Mínimo de 3 pontos.
    """
    if len(points) < 3:
        raise ValueError("a separação de perdas exige pelo menos 3 tensões diferentes")
    v2 = np.array([(p.v_line / math.sqrt(3.0)) ** 2 for p in points])
    rot = np.array([p.p_total - 3.0 * p.i_line**2 * r1 for p in points])
    if np.ptp(v2) <= 0:
        raise ValueError("as tensões dos pontos devem ser diferentes")
    slope, intercept = np.polyfit(v2, rot, 1)
    residual = float(np.max(np.abs(rot - (slope * v2 + intercept))))
    iron = slope * (rated_v_line / math.sqrt(3.0)) ** 2
    cond = _conditions(points[0].record)
    src = "separação por extrapolação de P0 − 3·I0²·R1 contra V² (ajuste linear)"
    return LossSeparation(
        Quantity(float(iron), "W", Origin.INFERRED, "ferro: " + src, cond),
        Quantity(float(intercept), "W", Origin.INFERRED, "atrito e ventilação: " + src, cond),
        residual,
    )


# --- Ensaio de rotor bloqueado (Eqs. 3.5 e 3.6) --------------------------------


@dataclass(frozen=True)
class LockedRotorData:
    v_line: float
    i_line: float
    p_total: float
    record: ProcedureRecord  # frequency = frequência em que o ensaio foi feito

    def __post_init__(self) -> None:
        if min(self.v_line, self.i_line, self.p_total) <= 0:
            raise ValueError("tensão, corrente e potência do ensaio devem ser positivas")
        if self.p_total >= math.sqrt(3.0) * self.v_line * self.i_line:
            raise ValueError("a potência ativa não pode superar a aparente")


def locked_rotor_impedance(data: LockedRotorData, rated_frequency: float):
    """(R_RB, X_RB) por fase, com X levado à frequência nominal.

    R_RB = P/(3·I²); |Z| = Vφ/I; X = √(|Z|² − R²). Se o ensaio foi feito a
    frequência reduzida, X é multiplicado por f_nominal/f_ensaio.
    """
    v_phase = data.v_line / math.sqrt(3.0)
    r = data.p_total / (3.0 * data.i_line**2)
    z = v_phase / data.i_line
    x_test = math.sqrt(z**2 - r**2)
    ratio = rated_frequency / data.record.frequency
    note = "" if abs(ratio - 1.0) < 1e-9 else f"; X corrigida pela razão de frequências ({ratio:g})"
    cond = _conditions(data.record, **{"tensão de linha (V)": data.v_line})
    return (
        Quantity(r, "Ω", Origin.INFERRED, "rotor bloqueado: R_RB = P/(3·I²) ≈ R1 + R'2", cond),
        Quantity(
            x_test * ratio,
            "Ω",
            Origin.INFERRED,
            "rotor bloqueado: X_RB ≈ X1 + X'2" + note,
            cond,
        ),
    )


# --- Estimativa completa -------------------------------------------------------


@dataclass(frozen=True)
class ParameterEstimate:
    parameters: CircuitParameters
    quantities: dict  # nome -> Quantity (r1, x1, xm, r2, x2)

    def report_rows(self) -> list[tuple]:
        """Linhas (nome, valor, unidade, origem, fonte) para a interface (A8)."""
        return [q.row(name) for name, q in self.quantities.items()]


def estimate_from_tests(
    r1: Quantity,
    no_load: NoLoadData,
    locked_rotor: LockedRotorData,
    rated_frequency: float,
    stator_reactance_fraction: float,
) -> ParameterEstimate:
    """Monta R1, X1, Xm, R'2 e X'2 a partir dos três ensaios.

    stator_reactance_fraction = X1/(X1 + X'2): regra empírica por classe de
    projeto, SEM valor padrão (confira a tabela do Chapman na sua edição).
    """
    if not 0.0 < stator_reactance_fraction < 1.0:
        raise ValueError("stator_reactance_fraction deve estar em (0, 1)")
    x0 = no_load_reactance(no_load)
    r_rb, x_rb = locked_rotor_impedance(locked_rotor, rated_frequency)

    x1 = stator_reactance_fraction * x_rb.value
    x2 = x_rb.value - x1
    xm = x0.value - x1
    if xm <= 0:
        raise ValueError("Xm resultou não positiva: confira X0 e a divisão de reatâncias")
    r2_series = r_rb.value - r1.value
    if r2_series <= 0:
        raise ValueError("R_RB menor ou igual a R1: confira os ensaios e a temperatura")
    # R_RB = R1 + R'2·[Xm/(X'2 + Xm)]²  →  corrige o viés de ignorar Xm em paralelo.
    r2 = r2_series * ((x2 + xm) / xm) ** 2

    f = stator_reactance_fraction
    x1_src = f"suposição: X1 = {f:g}·X_RB (regra empírica por classe de projeto)"
    x2_src = f"suposição: X'2 = {1.0 - f:g}·X_RB (regra empírica por classe de projeto)"
    quantities = {
        "r1": r1,
        "x1": Quantity(x1, "Ω", Origin.ASSUMED, x1_src, {}),
        "xm": Quantity(
            xm,
            "Ω",
            Origin.INFERRED,
            "X0 − X1 (ensaio a vazio; X1 assumida)",
            x0.conditions,
        ),
        "r2": Quantity(
            r2,
            "Ω",
            Origin.INFERRED,
            "(R_RB − R1) corrigida por Xm em paralelo",
            r_rb.conditions,
        ),
        "x2": Quantity(x2, "Ω", Origin.ASSUMED, x2_src, {}),
    }
    params = CircuitParameters(r1=r1.value, x1=x1, xm=xm, r2=r2, x2=x2)
    return ParameterEstimate(params, quantities)
