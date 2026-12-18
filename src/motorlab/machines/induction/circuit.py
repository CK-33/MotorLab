"""Solver do circuito equivalente T de motor de indução via admitância ``Y_r(s)``.

Todas as grandezas elétricas, potências e conjugados são avaliados sem divisão
por ``s``, garantindo comportamento contínuo em ``s = 0`` (síncrono), ``s < 0``
(gerador), ``0 < s <= 1`` (motor) e ``s > 1`` (frenagem por contracorrente).
Inclui a interface v1 (``slip_from_speed``, ``speed_from_slip``, ``rotor_frequency``,
``CircuitPoint``, ``solve_point``) delegando ao solver nodal baseado em ``Y_r(s)``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

from .params import InductionMotor, Supply
from .rotor import RotorModel, SingleCage
from .thevenin import TheveninEquivalent, compute_thevenin

# --- Velocidades e escorregamento (v1, Tópico 1) -------------------------------


def slip_from_speed(speed_rpm, sync_rpm):
    """s = (ns − n)/ns (Eq. 1.5). Aceita rpm negativo (s > 1: contracorrente)."""
    return (sync_rpm - speed_rpm) / sync_rpm


def speed_from_slip(slip, sync_rpm):
    """n = (1 − s)·ns."""
    return (1.0 - slip) * sync_rpm


def rotor_frequency(slip, frequency):
    """f_r = s·f (Eq. 1.6): frequência elétrica das correntes do rotor."""
    return slip * frequency


# --- Solver v2 baseado em admitância Y_r(s) (M10) ----------------------------


@dataclass(frozen=True)
class InductionCircuitParams:
    """Parâmetros completos do circuito equivalente por fase (estator + rotor)."""

    v_phase_v: float
    freq_hz: float
    poles: int
    r1_ohm: float
    x1_ohm: float
    xm_ohm: float
    rotor: RotorModel
    rc_ohm: float | None = None
    p_rot_w: float = 0.0
    phases: int = 3

    def __post_init__(self) -> None:
        v_ph = float(self.v_phase_v)
        f1 = float(self.freq_hz)
        r1 = float(self.r1_ohm)
        x1 = float(self.x1_ohm)
        xm = float(self.xm_ohm)
        p_rot = float(self.p_rot_w)

        if not math.isfinite(v_ph) or v_ph < 0.0:
            raise ValueError(f"v_phase_v deve ser finito e >= 0; recebido {self.v_phase_v!r}.")
        if not math.isfinite(f1) or f1 <= 0.0:
            raise ValueError(f"freq_hz deve ser finito e > 0; recebido {self.freq_hz!r}.")
        if (
            not isinstance(self.poles, int)
            or isinstance(self.poles, bool)
            or (self.poles < 2 or self.poles % 2 != 0)
        ):
            raise ValueError(f"poles deve ser inteiro par >= 2; recebido {self.poles!r}.")
        if not isinstance(self.phases, int) or isinstance(self.phases, bool) or self.phases < 1:
            raise ValueError(f"phases deve ser inteiro >= 1; recebido {self.phases!r}.")
        if not math.isfinite(r1) or r1 < 0.0:
            raise ValueError(f"r1_ohm deve ser finito e >= 0; recebido {self.r1_ohm!r}.")
        if not math.isfinite(x1) or x1 < 0.0:
            raise ValueError(f"x1_ohm deve ser finito e >= 0; recebido {self.x1_ohm!r}.")
        if math.isnan(xm) or xm <= 0.0:
            raise ValueError(f"xm_ohm deve ser > 0 (ou inf); recebido {self.xm_ohm!r}.")
        if self.rc_ohm is not None:
            rc = float(self.rc_ohm)
            if math.isnan(rc) or rc <= 0.0:
                raise ValueError(f"rc_ohm deve ser > 0 (ou None/inf); recebido {self.rc_ohm!r}.")
            object.__setattr__(self, "rc_ohm", rc)
        if not math.isfinite(p_rot) or p_rot < 0.0:
            raise ValueError(f"p_rot_w deve ser finito e >= 0; recebido {self.p_rot_w!r}.")
        if not isinstance(self.rotor, RotorModel):
            raise TypeError("rotor deve implementar o protocolo RotorModel (método admittance(s)).")

        object.__setattr__(self, "v_phase_v", v_ph)
        object.__setattr__(self, "freq_hz", f1)
        object.__setattr__(self, "r1_ohm", r1)
        object.__setattr__(self, "x1_ohm", x1)
        object.__setattr__(self, "xm_ohm", xm)
        object.__setattr__(self, "p_rot_w", p_rot)

    @property
    def omega_e(self) -> float:
        """Frequência angular elétrica do estator ``2*pi*f_1`` [rad/s]."""
        return 2.0 * math.pi * self.freq_hz

    @property
    def omega_s(self) -> float:
        """Velocidade angular mecânica síncrona ``4*pi*f_1/p`` [rad/s]."""
        return 4.0 * math.pi * self.freq_hz / self.poles

    @property
    def n_sync_rpm(self) -> float:
        """Velocidade síncrona ``120*f_1/p`` [rpm]."""
        return 120.0 * self.freq_hz / self.poles

    @property
    def thevenin(self) -> TheveninEquivalent:
        """Equivalente de Thévenin visto do entreferro."""
        return compute_thevenin(
            r1_ohm=self.r1_ohm,
            x1_ohm=self.x1_ohm,
            xm_ohm=self.xm_ohm,
            v_phase_v=self.v_phase_v,
            rc_ohm=self.rc_ohm,
        )


@dataclass(frozen=True)
class OperatingPoint:
    """Resultado completo em um escorregamento ``s`` (regime permanente)."""

    slip: float
    speed_rpm: float
    omega_m: float
    y_r: complex
    y_m: complex
    y_in: complex
    z_in: complex
    e_1: complex
    i_1: complex
    i_m: complex
    i_2: complex
    p_in: float
    q_in: float
    s_in: float
    power_factor: float
    p_cu1: float
    p_core: float
    p_ag: float
    p_cu2: float
    p_conv: float
    p_out: float
    torque_em: float
    torque_shaft: float | None
    efficiency: float | None


def solve_operating_point(params: InductionCircuitParams, slip: float) -> OperatingPoint:
    """Resolve o circuito equivalente em um único escorregamento ``s`` usando ``Y_r(s)``."""
    s = float(slip)
    if not math.isfinite(s):
        raise ValueError(f"Escorregamento s deve ser finito; recebido {slip!r}.")

    th = params.thevenin
    y_r = complex(params.rotor.admittance(s))
    y_m = th.y_m
    z_1 = th.z_1
    v_ph = complex(params.v_phase_v, 0.0)

    y_parallel = y_m + y_r
    denom = 1.0 + z_1 * y_parallel
    if denom == 0.0:
        raise ValueError(f"Singularidade de rede em s = {s}: 1 + Z_1 (Y_m + Y_r) = 0.")

    # Forma livre de singularidade em s = 0 e também válida se Y_m == 0 e Y_r == 0.
    y_in = y_parallel / denom
    z_in = complex(math.inf, 0.0) if y_in == 0.0 else 1.0 / y_in
    e_1 = v_ph / denom
    i_1 = v_ph * y_in
    i_m = e_1 * y_m
    i_2 = e_1 * y_r

    m = params.phases
    s_complex = m * v_ph * i_1.conjugate()
    p_in = float(s_complex.real)
    q_in = float(s_complex.imag)
    s_in = abs(s_complex)
    power_factor = (p_in / s_in) if s_in > 0.0 else 1.0

    e1_sq = e_1.real * e_1.real + e_1.imag * e_1.imag
    i1_sq = i_1.real * i_1.real + i_1.imag * i_1.imag
    p_cu1 = m * i1_sq * params.r1_ohm
    p_core = m * e1_sq * y_m.real
    p_ag = m * e1_sq * y_r.real
    p_cu2 = s * p_ag
    p_conv = (1.0 - s) * p_ag
    p_out = p_conv - params.p_rot_w

    omega_s = params.omega_s
    omega_m = (1.0 - s) * omega_s
    speed_rpm = (1.0 - s) * params.n_sync_rpm
    torque_em = p_ag / omega_s

    if abs(omega_m) > 1e-12:
        torque_shaft: float | None = p_out / omega_m
    elif params.p_rot_w == 0.0:
        torque_shaft = torque_em
    else:
        torque_shaft = None

    efficiency: float | None = (
        p_out / p_in if 0.0 < s < 1.0 and p_in > 0.0 and p_out >= 0.0 else None
    )

    return OperatingPoint(
        slip=s,
        speed_rpm=speed_rpm,
        omega_m=omega_m,
        y_r=y_r,
        y_m=y_m,
        y_in=y_in,
        z_in=z_in,
        e_1=e_1,
        i_1=i_1,
        i_m=i_m,
        i_2=i_2,
        p_in=p_in,
        q_in=q_in,
        s_in=s_in,
        power_factor=power_factor,
        p_cu1=p_cu1,
        p_core=p_core,
        p_ag=p_ag,
        p_cu2=p_cu2,
        p_conv=p_conv,
        p_out=p_out,
        torque_em=torque_em,
        torque_shaft=torque_shaft,
        efficiency=efficiency,
    )


def solve_sweep(
    params: InductionCircuitParams, slips: ArrayLike
) -> dict[str, NDArray[np.float64] | NDArray[np.complex128]]:
    """Avaliação vetorizada do circuito equivalente sobre um vetor de escorregamentos."""
    s_arr = np.asarray(slips, dtype=np.float64)
    if not np.all(np.isfinite(s_arr)):
        raise ValueError("Todos os valores de escorregamento em slips devem ser finitos.")

    th = params.thevenin
    y_r = np.asarray(params.rotor.admittance(s_arr), dtype=np.complex128)
    y_m = th.y_m
    z_1 = th.z_1
    v_ph = params.v_phase_v

    y_parallel = y_m + y_r
    denom = 1.0 + z_1 * y_parallel
    y_in = y_parallel / denom
    e_1 = v_ph / denom
    i_1 = v_ph * y_in
    i_m = e_1 * y_m
    i_2 = e_1 * y_r

    m = params.phases
    s_complex = m * v_ph * np.conj(i_1)
    p_in = np.real(s_complex)
    q_in = np.imag(s_complex)
    s_in = np.abs(s_complex)
    power_factor = np.where(s_in > 0.0, p_in / np.where(s_in > 0.0, s_in, 1.0), 1.0)

    e1_sq = np.real(e_1) ** 2 + np.imag(e_1) ** 2
    i1_sq = np.real(i_1) ** 2 + np.imag(i_1) ** 2
    p_cu1 = m * i1_sq * params.r1_ohm
    p_core = m * e1_sq * y_m.real
    p_ag = m * e1_sq * np.real(y_r)
    p_cu2 = s_arr * p_ag
    p_conv = (1.0 - s_arr) * p_ag
    p_out = p_conv - params.p_rot_w

    omega_s = params.omega_s
    omega_m = (1.0 - s_arr) * omega_s
    speed_rpm = (1.0 - s_arr) * params.n_sync_rpm
    torque_em = p_ag / omega_s

    eff_mask = (s_arr > 0.0) & (s_arr < 1.0) & (p_in > 0.0) & (p_out >= 0.0)
    efficiency = np.where(eff_mask, p_out / np.where(eff_mask, p_in, 1.0), np.nan)

    return {
        "slip": s_arr,
        "speed_rpm": speed_rpm,
        "omega_m": omega_m,
        "y_r": y_r,
        "y_in": y_in,
        "e_1": e_1,
        "i_1": i_1,
        "i_m": i_m,
        "i_2": i_2,
        "p_in": p_in,
        "q_in": q_in,
        "s_in": s_in,
        "power_factor": power_factor,
        "p_cu1": p_cu1,
        "p_core": p_core,
        "p_ag": p_ag,
        "p_cu2": p_cu2,
        "p_conv": p_conv,
        "p_out": p_out,
        "torque_em": torque_em,
        "efficiency": efficiency,
    }


def solve_equivalent_circuit_v1(
    v_phase_v: float,
    freq_hz: float,
    poles: int,
    r1_ohm: float,
    x1_ohm: float,
    r2_ohm: float,
    x2_ohm: float,
    xm_ohm: float,
    slip: float,
    rc_ohm: float | None = None,
    p_rot_w: float = 0.0,
) -> OperatingPoint:
    """Adaptador retrocompatível com a interface escalar de parâmetros constantes da v1.

    Internamente instancia ``SingleCage(r2_ohm, x2_ohm)`` e delega ao solver
    v2 baseado em admitância ``Y_r(s)``.
    """
    params = InductionCircuitParams(
        v_phase_v=v_phase_v,
        freq_hz=freq_hz,
        poles=poles,
        r1_ohm=r1_ohm,
        x1_ohm=x1_ohm,
        xm_ohm=xm_ohm,
        rotor=SingleCage(r2_ohm=r2_ohm, x2_ohm=x2_ohm),
        rc_ohm=rc_ohm,
        p_rot_w=p_rot_w,
    )
    return solve_operating_point(params, slip)


def verify_power_balance(params: InductionCircuitParams, op: OperatingPoint) -> dict[str, float]:
    """Calcula resíduos de Kirchhoff e balanço de potências para auditoria."""
    v_ph = complex(params.v_phase_v, 0.0)
    z_1 = complex(params.r1_ohm, params.x1_ohm)
    return {
        "kcl_abs_error_a": abs(op.i_1 - (op.i_m + op.i_2)),
        "kvl_abs_error_v": abs(v_ph - (z_1 * op.i_1 + op.e_1)),
        "stator_power_residual_w": op.p_in - (op.p_cu1 + op.p_core + op.p_ag),
        "rotor_power_residual_w": op.p_ag - (op.p_cu2 + op.p_conv),
        "shaft_power_residual_w": op.p_conv - (op.p_out + params.p_rot_w),
    }


# --- Interface v1 baseada em InductionMotor / Supply -------------------------


@dataclass(frozen=True)
class CircuitPoint:
    """Resultado do circuito em um escorregamento (por fase, exceto potências).

    Potências são TRIFÁSICAS, em W. Convenção de motor: potência elétrica
    absorvida é positiva; torque positivo no sentido do campo girante.
    Torque aqui é o ELETROMAGNÉTICO (Pag/ωs), não o de eixo.
    """

    slip: object
    speed_rpm: object
    v_phase: float  # tensão de fase aplicada (V, eficaz)
    i1: object  # corrente do estator, fasor complexo (A, eficaz)
    i2: object  # corrente do rotor referida, fasor complexo (A, eficaz)
    p_in: object  # potência ativa de entrada (W)
    p_cu1: object  # perda joule no estator (W)
    p_ag: object  # potência no entreferro (W)
    p_rcl: object  # perda joule no rotor, = s·Pag (W)
    p_conv: object  # potência mecânica convertida, = (1−s)·Pag (W)
    torque: object  # torque eletromagnético (N·m)

    @property
    def i1_abs(self):
        return np.abs(self.i1)

    @property
    def power_factor(self):
        """cos φ = P/S. Fica negativo quando a máquina devolve potência à rede."""
        return self.p_in / (3.0 * np.abs(self.i1) * self.v_phase)


def solve_point(motor: InductionMotor, supply: Supply, slip) -> CircuitPoint:
    """Resolve o circuito equivalente (Figura 2.1) via solver ``Y_r(s)`` para o escorregamento."""
    p = motor.params
    params = InductionCircuitParams(
        v_phase_v=supply.phase_voltage,
        freq_hz=supply.frequency,
        poles=motor.poles,
        r1_ohm=p.r1,
        x1_ohm=p.x1,
        xm_ohm=p.xm,
        rotor=SingleCage(r2_ohm=p.r2, x2_ohm=p.x2),
    )
    if np.ndim(slip) == 0:
        op = solve_operating_point(params, float(slip))
        return CircuitPoint(
            slip=op.slip,
            speed_rpm=op.speed_rpm,
            v_phase=params.v_phase_v,
            i1=op.i_1,
            i2=op.i_2,
            p_in=op.p_in,
            p_cu1=op.p_cu1,
            p_ag=op.p_ag,
            p_rcl=op.p_cu2,
            p_conv=op.p_conv,
            torque=op.torque_em,
        )

    sw = solve_sweep(params, slip)
    return CircuitPoint(
        slip=sw["slip"],
        speed_rpm=sw["speed_rpm"],
        v_phase=params.v_phase_v,
        i1=sw["i_1"],
        i2=sw["i_2"],
        p_in=sw["p_in"],
        p_cu1=sw["p_cu1"],
        p_ag=sw["p_ag"],
        p_rcl=sw["p_cu2"],
        p_conv=sw["p_conv"],
        torque=sw["torque_em"],
    )
