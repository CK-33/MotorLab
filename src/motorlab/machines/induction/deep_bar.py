"""Modelo continuo de rotor por efeito pelicular / barra profunda (M18)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import overload

import numpy as np
from numpy.typing import ArrayLike, NDArray


def _skin_factors_scalar(xi: float) -> tuple[float, float]:
    """Fatores analiticos k_r(xi) e k_x(xi) com serie de Taylor para xi pequeno."""
    xi_abs = abs(xi)
    if xi_abs < 0.05:
        xi4 = xi_abs**4
        kr = 1.0 + (4.0 / 45.0) * xi4
        kx = 1.0 - (2.0 / 63.0) * xi4
        return kr, kx
    # Para xi grande, sinh/cosh saturam em exp(2*xi)/2 evitando overflow
    if xi_abs > 20.0:
        return xi_abs, 1.5 / xi_abs
    two_xi = 2.0 * xi_abs
    denom = math.cosh(two_xi) - math.cos(two_xi)
    kr = xi_abs * (math.sinh(two_xi) + math.sin(two_xi)) / denom
    kx = 1.5 * (math.sinh(two_xi) - math.sin(two_xi)) / (xi_abs * denom)
    return kr, kx


@dataclass(frozen=True)
class DeepBarContinuous:
    """Rotor equivalente de barra retangular com efeito pelicular continuo.

    Possui apenas 3 parametros fisicos (menor grau de liberdade que a dupla
    gaiola discreta de 4 parametros): ``r2_dc_ohm``, ``x2_slot_ohm`` e
    ``xi_ref`` (altura adimensional da barra a rotor bloqueado, ``s = 1``).
    """

    r2_dc_ohm: float
    x2_slot_ohm: float
    xi_ref: float
    x2_end_ohm: float = 0.0

    def __post_init__(self) -> None:
        if self.r2_dc_ohm <= 0.0 or not math.isfinite(self.r2_dc_ohm):
            raise ValueError("r2_dc_ohm deve ser finito e positivo.")
        if self.x2_slot_ohm < 0.0 or not math.isfinite(self.x2_slot_ohm):
            raise ValueError("x2_slot_ohm deve ser finito e >= 0.")
        if self.xi_ref < 0.0 or not math.isfinite(self.xi_ref):
            raise ValueError("xi_ref deve ser finito e >= 0.")
        if self.x2_end_ohm < 0.0 or not math.isfinite(self.x2_end_ohm):
            raise ValueError("x2_end_ohm deve ser finito e >= 0.")

    def _effective_scalar(self, s: float) -> tuple[float, float]:
        xi = self.xi_ref * math.sqrt(abs(s))
        kr, kx = _skin_factors_scalar(xi)
        r_eff = self.r2_dc_ohm * kr
        x_eff = self.x2_slot_ohm * kx + self.x2_end_ohm
        return r_eff, x_eff

    @overload
    def effective_parameters(self, s: float) -> tuple[float, float]: ...

    @overload
    def effective_parameters(
        self, s: NDArray[np.float64]
    ) -> tuple[NDArray[np.float64], NDArray[np.float64]]: ...

    def effective_parameters(
        self, s: float | ArrayLike
    ) -> tuple[float, float] | tuple[NDArray[np.float64], NDArray[np.float64]]:
        """Retorna ``(R_2(s), X_2(s))`` efetivos para escalar ou array."""
        if np.ndim(s) == 0:
            return self._effective_scalar(float(s))
        s_arr = np.asarray(s, dtype=np.float64)
        r_out = np.empty_like(s_arr)
        x_out = np.empty_like(s_arr)
        for idx in np.ndindex(s_arr.shape):
            r_out[idx], x_out[idx] = self._effective_scalar(float(s_arr[idx]))
        return r_out, x_out

    @overload
    def impedance(self, s: float) -> complex: ...

    @overload
    def impedance(self, s: NDArray[np.float64]) -> NDArray[np.complex128]: ...

    def impedance(self, s: float | ArrayLike) -> complex | NDArray[np.complex128]:
        """Impedancia equivalente do rotor ``R_2(s)/s + j*X_2(s)``."""
        if np.ndim(s) == 0:
            s_val = float(s)
            if s_val == 0.0:
                return complex(float("inf"), self.x2_slot_ohm + self.x2_end_ohm)
            r_eff, x_eff = self._effective_scalar(s_val)
            return complex(r_eff / s_val, x_eff)
        s_arr = np.asarray(s, dtype=np.float64)
        r_arr, x_arr = self.effective_parameters(s_arr)
        with np.errstate(divide="ignore", invalid="ignore"):
            z = r_arr / s_arr + 1j * x_arr
        return np.asarray(z, dtype=np.complex128)

    @overload
    def admittance(self, s: float) -> complex: ...

    @overload
    def admittance(self, s: NDArray[np.float64]) -> NDArray[np.complex128]: ...

    def admittance(self, s: float | ArrayLike) -> complex | NDArray[np.complex128]:
        """Admitancia equivalente ``Y_2(s) = 1 / Z_2(s)`` (Protocolo RotorModel)."""
        if np.ndim(s) == 0:
            s_val = float(s)
            if s_val == 0.0:
                return 0j
            return 1.0 / self.impedance(s_val)
        s_arr = np.asarray(s, dtype=np.float64)
        z_arr = self.impedance(s_arr)
        y_arr = np.zeros_like(z_arr, dtype=np.complex128)
        nz = s_arr != 0.0
        y_arr[nz] = 1.0 / z_arr[nz]
        return y_arr
