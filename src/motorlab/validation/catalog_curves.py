"""Curvas de catálogo, incertezas de leitura visual e split cego treino/teste (M12).

Mantém separação estrutural entre:
- Treino: escalares nominais, corrente a vazio (I_0), cargas parciais e
  escalares de partida (I_p/I_n, C_p/C_n, C_máx/C_n).
- Teste cego: pontos da curva conjugado/corrente x rotação, conjugado mínimo
  (C_mín) e faixa de velocidade do pico (s_máx).

Os valores do WEG W22 11407291 provêm de leitura visual aproximada com
incerteza explícita declarada (±0,05 pu torque, ±0,2 pu corrente, ±3% vel.).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

__all__ = [
    "DEFAULT_ACCEPTANCE_V2",
    "DEFAULT_TRAIN_KEYS",
    "FORBIDDEN_TEST_KEYS",
    "MD1_CURVES",
    "REFERENCE_CATALOG_CURVES",
    "WEG_11407291_CURVES",
    "WEG_11407736_CURVES",
    "AcceptanceThresholdsV2",
    "BlindSplit",
    "CatalogCurves",
    "CurrentSpeedPoint",
    "CurveUncertainty",
    "TorqueSpeedPoint",
]

DEFAULT_TRAIN_KEYS: frozenset[str] = frozenset(
    {
        "rated_power_w",
        "rated_voltage_v",
        "freq_hz",
        "poles",
        "rated_speed_rpm",
        "rated_current_a",
        "power_factor_rated",
        "efficiency_rated",
        "i0_a",
        "partial_load_points",
        "ip_in",
        "cp_cn",
        "cmax_cn",
    }
)

FORBIDDEN_TEST_KEYS: frozenset[str] = frozenset(
    {
        "torque_points",
        "current_points",
        "c_min_pu",
        "peak_speed_ratio_range",
        "peak_slip_range",
        "peak_slip_center",
    }
)


def _check_finite(name: str, value: float) -> None:
    if not np.isfinite(value):
        raise ValueError(f"{name} deve ser finito; recebido {value!r}.")


@dataclass(frozen=True)
class CurveUncertainty:
    """Incerteza declarada de leitura visual dos pontos de catálogo."""

    torque_pu: float
    current_pu: float
    speed_pct: float

    def __post_init__(self) -> None:
        for name, val in (
            ("torque_pu", self.torque_pu),
            ("current_pu", self.current_pu),
            ("speed_pct", self.speed_pct),
        ):
            _check_finite(name, val)
            if val < 0.0:
                raise ValueError(f"{name} não pode ser negativo; recebido {val!r}.")


@dataclass(frozen=True)
class TorqueSpeedPoint:
    """Ponto da curva conjugado relativo (T/T_n) vs. velocidade relativa (n/n_s)."""

    speed_ratio: float
    torque_pu: float

    def __post_init__(self) -> None:
        _check_finite("speed_ratio", self.speed_ratio)
        _check_finite("torque_pu", self.torque_pu)
        if not (0.0 <= self.speed_ratio <= 1.0):
            raise ValueError(f"speed_ratio deve estar em [0, 1]; recebido {self.speed_ratio!r}.")

    @property
    def slip(self) -> float:
        """Escorregamento correspondente s = 1 - n/n_s."""
        return 1.0 - self.speed_ratio


@dataclass(frozen=True)
class CurrentSpeedPoint:
    """Ponto da curva corrente relativa (I/I_n) vs. velocidade relativa (n/n_s)."""

    speed_ratio: float
    current_pu: float

    def __post_init__(self) -> None:
        _check_finite("speed_ratio", self.speed_ratio)
        _check_finite("current_pu", self.current_pu)
        if not (0.0 <= self.speed_ratio <= 1.0):
            raise ValueError(f"speed_ratio deve estar em [0, 1]; recebido {self.speed_ratio!r}.")
        if self.current_pu <= 0.0:
            raise ValueError(
                f"current_pu deve ser estritamente positivo; recebido {self.current_pu!r}."
            )

    @property
    def slip(self) -> float:
        """Escorregamento correspondente s = 1 - n/n_s."""
        return 1.0 - self.speed_ratio


@dataclass(frozen=True)
class CatalogCurves:
    """Conjunto imutável de curvas de catálogo para validação cega."""

    motor_id: str
    label: str
    torque_points: tuple[TorqueSpeedPoint, ...] = ()
    current_points: tuple[CurrentSpeedPoint, ...] = ()
    c_min_pu: float | None = None
    peak_speed_ratio_range: tuple[float, float] | None = None
    uncertainty: CurveUncertainty | None = None
    source_note: str = ""

    def __post_init__(self) -> None:
        if not self.motor_id.strip():
            raise ValueError("motor_id não pode ser vazio.")
        if self.c_min_pu is not None:
            _check_finite("c_min_pu", self.c_min_pu)
            if self.c_min_pu < 0.0:
                raise ValueError(f"c_min_pu deve ser não negativo; recebido {self.c_min_pu!r}.")
        if self.peak_speed_ratio_range is not None:
            lo, hi = self.peak_speed_ratio_range
            _check_finite("peak_speed_ratio_range[0]", lo)
            _check_finite("peak_speed_ratio_range[1]", hi)
            if not (0.0 <= lo <= hi <= 1.0):
                raise ValueError(
                    "peak_speed_ratio_range deve satisfazer 0 <= lo <= hi <= 1; "
                    f"recebido {self.peak_speed_ratio_range!r}."
                )

    @property
    def has_torque_curve(self) -> bool:
        """Indica se há pontos de conjugado x velocidade registrados."""
        return len(self.torque_points) > 0

    @property
    def has_current_curve(self) -> bool:
        """Indica se há pontos de corrente x velocidade registrados."""
        return len(self.current_points) > 0

    @property
    def peak_slip_range(self) -> tuple[float, float] | None:
        """Faixa correspondente de escorregamento do pico (s_min, s_max)."""
        if self.peak_speed_ratio_range is None:
            return None
        lo, hi = self.peak_speed_ratio_range
        return (1.0 - hi, 1.0 - lo)

    @property
    def peak_slip_center(self) -> float | None:
        """Centro da faixa de escorregamento do pico."""
        s_range = self.peak_slip_range
        if s_range is None:
            return None
        return 0.5 * (s_range[0] + s_range[1])

    @property
    def is_underdetermined_for_double_cage(self) -> bool:
        """Sinaliza se faltam pontos de curva para validar dupla gaiola sem subdeterminação.

        Exige ao menos 4 pontos na curva de conjugado (cobrindo partida/vale/pico)
        para não tratar motores apenas com escalares como validados por curva.
        """
        return len(self.torque_points) < 4

    def torque_arrays(self) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        """Retorna (slips, torque_pu) em float64 ordenados por escorregamento crescente."""
        if not self.torque_points:
            return np.array([], dtype=np.float64), np.array([], dtype=np.float64)
        ordered = sorted(self.torque_points, key=lambda pt: pt.slip)
        slips = np.array([pt.slip for pt in ordered], dtype=np.float64)
        torques = np.array([pt.torque_pu for pt in ordered], dtype=np.float64)
        return slips, torques

    def current_arrays(self) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        """Retorna (slips, current_pu) em float64 ordenados por escorregamento crescente."""
        if not self.current_points:
            return np.array([], dtype=np.float64), np.array([], dtype=np.float64)
        ordered = sorted(self.current_points, key=lambda pt: pt.slip)
        slips = np.array([pt.slip for pt in ordered], dtype=np.float64)
        currents = np.array([pt.current_pu for pt in ordered], dtype=np.float64)
        return slips, currents


@dataclass(frozen=True)
class BlindSplit:
    """Separação explícita entre dados de treino e conjunto de teste cego."""

    test_curves: CatalogCurves
    train_keys: frozenset[str] = DEFAULT_TRAIN_KEYS

    def __post_init__(self) -> None:
        overlap = self.train_keys & FORBIDDEN_TEST_KEYS
        if overlap:
            raise ValueError(
                f"Vazamento treino/teste na definição de BlindSplit: {sorted(overlap)}."
            )

    def assert_no_leakage(self, used_keys: Iterable[str]) -> None:
        """Lança ValueError se alguma chave de teste cego for usada no ajuste."""
        leaked = frozenset(used_keys) & FORBIDDEN_TEST_KEYS
        if leaked:
            raise ValueError(
                f"Vazamento de dados cegos detectado para {self.test_curves.motor_id}: "
                f"{sorted(leaked)} não podem entrar no ajuste."
            )


@dataclass(frozen=True)
class AcceptanceThresholdsV2:
    """Critérios quantitativos de aceite da v2.0 (formalizados em ADR 011)."""

    ip_in_rel_tol: float = 0.10
    cp_cn_rel_tol: float = 0.10
    cmax_cn_rel_tol: float = 0.05
    s_max_speed_pp_tol: float = 5.0
    curve_torque_pu_tol: float = 0.20
    c_min_pu_tol: float = 0.20
    nominal_degradation_pp_tol: float = 1.0


DEFAULT_ACCEPTANCE_V2 = AcceptanceThresholdsV2()

WEG_11407291_CURVES = CatalogCurves(
    motor_id="11407291",
    label="WEG W22 IR3 Premium 7,5 kW (4P, 380 V, 60 Hz)",
    torque_points=(
        TorqueSpeedPoint(speed_ratio=0.00, torque_pu=2.60),
        TorqueSpeedPoint(speed_ratio=0.21, torque_pu=2.10),
        TorqueSpeedPoint(speed_ratio=0.41, torque_pu=2.15),
        TorqueSpeedPoint(speed_ratio=0.61, torque_pu=2.85),
        TorqueSpeedPoint(speed_ratio=0.81, torque_pu=3.30),
    ),
    current_points=(
        CurrentSpeedPoint(speed_ratio=0.00, current_pu=9.40),
        CurrentSpeedPoint(speed_ratio=0.21, current_pu=9.40),
        CurrentSpeedPoint(speed_ratio=0.41, current_pu=9.35),
        CurrentSpeedPoint(speed_ratio=0.61, current_pu=8.80),
        CurrentSpeedPoint(speed_ratio=0.81, current_pu=5.95),
    ),
    c_min_pu=2.05,
    peak_speed_ratio_range=(0.72, 0.78),
    uncertainty=CurveUncertainty(torque_pu=0.05, current_pu=0.20, speed_pct=3.0),
    source_note=(
        "Leitura visual aproximada da curva de catálogo oficial WEG W22 IR3 7,5 kW "
        "(código 11407291). Pico em 0,72–0,78 da síncrona; C_mín/C_n = 2,05."
    ),
)

WEG_11407736_CURVES = CatalogCurves(
    motor_id="11407736",
    label="WEG W22 5,5 kW (sem curva completa)",
    torque_points=(),
    current_points=(),
    c_min_pu=None,
    peak_speed_ratio_range=None,
    uncertainty=None,
    source_note=(
        "Sem curva completa de catálogo; explicitamente marcado como subdeterminado "
        "para validação de dupla gaiola."
    ),
)

MD1_CURVES = CatalogCurves(
    motor_id="MD-1",
    label="MD-1 (Stephen J. Chapman — motor didático)",
    torque_points=(),
    current_points=(),
    c_min_pu=None,
    peak_speed_ratio_range=None,
    uncertainty=None,
    source_note=(
        "Motor didático de referência para invariantes físicos e regressão da v1; "
        "não possui curva de barras profundas de catálogo."
    ),
)

REFERENCE_CATALOG_CURVES: dict[str, CatalogCurves] = {
    WEG_11407291_CURVES.motor_id: WEG_11407291_CURVES,
    WEG_11407736_CURVES.motor_id: WEG_11407736_CURVES,
    MD1_CURVES.motor_id: MD1_CURVES,
}
