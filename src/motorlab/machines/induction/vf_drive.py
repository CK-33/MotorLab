"""Acionamento escalar V/f e enfraquecimento de campo (M24).

Modela operacao multifrequencia de motores de inducao trifasicos:
- Abaixo de f_n: regiao de conjugado constante com boost opcional em baixa f.
- Acima de f_n: enfraquecimento de campo (V fixo em V_n, fluxo cai como 1/f).

Escala todas as reatancias exatamente por alpha = f / f_n.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class VFDriveConfig:
    """Parametros de lei escalar V/f com boost e teto de tensao."""

    v_rated_line_v: float
    f_rated_hz: float
    v_boost_pct: float = 4.0
    f_min_hz: float = 5.0
    f_max_hz: float = 120.0

    def __post_init__(self) -> None:
        if self.v_rated_line_v <= 0.0 or self.f_rated_hz <= 0.0:
            raise ValueError("v_rated_line_v e f_rated_hz devem ser > 0.")
        if not (0.0 <= self.v_boost_pct <= 25.0):
            raise ValueError("v_boost_pct deve estar em [0, 25].")
        if self.f_min_hz <= 0.0 or self.f_max_hz <= self.f_min_hz:
            raise ValueError("Faixa de frequencia invalida.")

    def line_voltage_v(self, freq_hz: float) -> float:
        """Retorna tensao de linha RMS (V) para a frequencia comandada."""
        if freq_hz <= 0.0:
            raise ValueError("freq_hz deve ser > 0.")
        if freq_hz >= self.f_rated_hz:
            return self.v_rated_line_v
        b = self.v_boost_pct / 100.0
        ratio = b + (1.0 - b) * (freq_hz / self.f_rated_hz)
        return min(self.v_rated_line_v, self.v_rated_line_v * ratio)

    def flux_pu(self, freq_hz: float) -> float:
        """Fluxo magnetizante relativo aproximado (V/V_n) / (f/f_n)."""
        v_pu = self.line_voltage_v(freq_hz) / self.v_rated_line_v
        f_pu = freq_hz / self.f_rated_hz
        return v_pu / f_pu

    def region(self, freq_hz: float) -> str:
        if freq_hz <= self.f_rated_hz * (1.0 + 1e-9):
            return "torque_constante"
        return "enfraquecimento_campo"


@dataclass(frozen=True)
class VFMotorParams:
    """Parametros de gaiola simples referenciados a frequencia nominal."""

    poles: int
    f_rated_hz: float
    r1_ohm: float
    x1_rated_ohm: float
    xm_rated_ohm: float
    r2_ohm: float
    x2_rated_ohm: float

    def __post_init__(self) -> None:
        if self.poles < 2 or self.poles % 2 != 0:
            raise ValueError("poles deve ser par >= 2.")
        if (
            self.f_rated_hz <= 0.0
            or self.r1_ohm <= 0.0
            or self.r2_ohm <= 0.0
            or self.xm_rated_ohm <= 0.0
        ):
            raise ValueError("Parametros do motor devem ser > 0.")


@dataclass(frozen=True)
class VFPoint:
    """Ponto de operacao eletrico e mecanico em frequencia arbitraria."""

    freq_hz: float
    v_line_v: float
    flux_pu: float
    region: str
    slip: float
    speed_rpm: float
    current_a: float
    torque_nm: float
    power_mech_w: float
    power_factor: float


def evaluate_vf_point(
    drive: VFDriveConfig,
    motor: VFMotorParams,
    freq_hz: float,
    slip: float,
) -> VFPoint:
    """Avalia o circuito equivalente exato em ``freq_hz`` e ``slip``."""
    s_eff = float(np.clip(slip, 1e-6, 1.5))
    alpha = freq_hz / motor.f_rated_hz
    v_line = drive.line_voltage_v(freq_hz)
    v_ph = v_line / math.sqrt(3.0)
    omega_s = 4.0 * math.pi * freq_hz / motor.poles

    z1 = complex(motor.r1_ohm, alpha * motor.x1_rated_ohm)
    zm = complex(0.0, alpha * motor.xm_rated_ohm)
    z2 = complex(motor.r2_ohm / s_eff, alpha * motor.x2_rated_ohm)

    z_par = (zm * z2) / (zm + z2)
    z_in = z1 + z_par
    i1_c = v_ph / z_in
    i1 = abs(i1_c)
    e_gap = i1_c * z_par
    p_ag = 3.0 * (abs(e_gap) ** 2) * (1.0 / z2).real
    t_em = p_ag / omega_s
    omega_r = (1.0 - s_eff) * omega_s
    p_mech = t_em * omega_r
    pf = float(z_in.real / abs(z_in))
    speed_rpm = omega_r * 60.0 / (2.0 * math.pi)

    return VFPoint(
        freq_hz=freq_hz,
        v_line_v=v_line,
        flux_pu=drive.flux_pu(freq_hz),
        region=drive.region(freq_hz),
        slip=s_eff,
        speed_rpm=speed_rpm,
        current_a=i1,
        torque_nm=t_em,
        power_mech_w=p_mech,
        power_factor=pf,
    )


def find_breakdown_torque(
    drive: VFDriveConfig,
    motor: VFMotorParams,
    freq_hz: float,
    *,
    n_slip: int = 300,
) -> VFPoint:
    """Encontra o ponto de conjugado maximo (tombamento) na frequencia dada."""
    slips = np.geomspace(1e-3, 1.0, n_slip)
    best: VFPoint | None = None
    for s in slips:
        pt = evaluate_vf_point(drive, motor, freq_hz, float(s))
        if best is None or pt.torque_nm > best.torque_nm:
            best = pt
    assert best is not None
    return best


@dataclass(frozen=True)
class VFEnvelopePoint:
    """Resumo de envelope para uma frequencia do acionamento V/f."""

    freq_hz: float
    v_line_v: float
    flux_pu: float
    region: str
    t_max_nm: float
    t_at_slip_hz_nm: float
    p_at_slip_hz_w: float
    i_at_slip_hz_a: float
    speed_rpm: float


def sweep_vf_envelope(
    drive: VFDriveConfig,
    motor: VFMotorParams,
    freqs_hz: list[float],
    *,
    slip_freq_hz: float = 1.8,
) -> list[VFEnvelopePoint]:
    """Varre o envelope V/f (torque constante + enfraquecimento de campo)."""
    if slip_freq_hz <= 0.0:
        raise ValueError("slip_freq_hz deve ser > 0.")
    out: list[VFEnvelopePoint] = []
    for f in freqs_hz:
        bd = find_breakdown_torque(drive, motor, f)
        s_op = min(0.95, slip_freq_hz / f)
        op = evaluate_vf_point(drive, motor, f, s_op)
        out.append(
            VFEnvelopePoint(
                freq_hz=f,
                v_line_v=op.v_line_v,
                flux_pu=op.flux_pu,
                region=op.region,
                t_max_nm=bd.torque_nm,
                t_at_slip_hz_nm=op.torque_nm,
                p_at_slip_hz_w=op.power_mech_w,
                i_at_slip_hz_a=op.current_a,
                speed_rpm=op.speed_rpm,
            )
        )
    return out
