"""Abstração de rotor baseada em admitância referida ao estator ``Y_r(s)``.

A formulação por admitância elimina a singularidade estrutural ``R2'/s`` em
``s = 0`` presente na impedância clássica e prepara a arquitetura da v2 para
modelos dependentes da frequência rotórica (barra profunda e dupla gaiola em M11+).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol, overload, runtime_checkable

import numpy as np
from numpy.typing import ArrayLike, NDArray


@runtime_checkable
class RotorModel(Protocol):
    """Protocolo estrutural para qualquer modelo físico de rotor em regime permanente.

    Um modelo compatível precisa apenas expor a admitância complexa referida
    ao estator ``Y_r(s)`` [S] em função do escorregamento ``s`` (adimensional),
    mantendo finitude em ``s = 0`` (``Y_r(0) = 0`` para rotores passivos).
    """

    @overload
    def admittance(self, s: float) -> complex: ...

    @overload
    def admittance(self, s: NDArray[np.float64]) -> NDArray[np.complex128]: ...

    def admittance(self, s: float | ArrayLike) -> complex | NDArray[np.complex128]:
        """Retorna a admitância complexa do rotor ``Y_r(s)`` [S]."""
        ...


@dataclass(frozen=True)
class SingleCage:
    """Rotor de gaiola simples com parâmetros constantes referidos ao estator.

    A admitância equivalente é:

    .. math::

        Y_r(s) = \frac{s}{R_2' + j s X_2'}
               = \frac{s R_2'}{(R_2')^2 + (s X_2')^2}
                 - j \frac{s^2 X_2'}{(R_2')^2 + (s X_2')^2}

    Parâmetros
    ----------
    r2_ohm : float
        Resistência do rotor referida ao estator ``R_2'`` [ohm], estritamente > 0.
    x2_ohm : float
        Reatância de dispersão do rotor na frequência fundamental ``X_2'`` [ohm], >= 0.
    """

    r2_ohm: float
    x2_ohm: float

    def __post_init__(self) -> None:
        r2 = float(self.r2_ohm)
        x2 = float(self.x2_ohm)
        if not math.isfinite(r2) or r2 <= 0.0:
            raise ValueError(
                f"r2_ohm deve ser finito e estritamente positivo; recebido {self.r2_ohm!r}."
            )
        if not math.isfinite(x2) or x2 < 0.0:
            raise ValueError(f"x2_ohm deve ser finito e não negativo; recebido {self.x2_ohm!r}.")
        object.__setattr__(self, "r2_ohm", r2)
        object.__setattr__(self, "x2_ohm", x2)

    @overload
    def admittance(self, s: float) -> complex: ...

    @overload
    def admittance(self, s: NDArray[np.float64]) -> NDArray[np.complex128]: ...

    def admittance(self, s: float | ArrayLike) -> complex | NDArray[np.complex128]:
        """Calcula ``Y_r(s) = s / (R2' + j * s * X2')`` [S] sem singularidade em ``s = 0``."""
        if np.ndim(s) == 0:
            s_val = float(s)
            if not math.isfinite(s_val):
                raise ValueError(f"Escorregamento s deve ser finito; recebido {s!r}.")
            if s_val == 0.0:
                return 0.0 + 0.0j
            denom = complex(self.r2_ohm, s_val * self.x2_ohm)
            return complex(s_val / denom)

        s_arr = np.asarray(s, dtype=np.float64)
        if not np.all(np.isfinite(s_arr)):
            raise ValueError("Todos os valores de escorregamento s devem ser finitos.")
        denom_arr = self.r2_ohm + 1j * s_arr * self.x2_ohm
        result = s_arr / denom_arr
        # Normaliza -0.0 em s == 0 para 0.0 + 0.0j canônico.
        result = np.where(s_arr == 0.0, 0.0 + 0.0j, result)
        return np.asarray(result, dtype=np.complex128)

    @overload
    def admittance_derivative(self, s: float) -> complex: ...

    @overload
    def admittance_derivative(self, s: NDArray[np.float64]) -> NDArray[np.complex128]: ...

    def admittance_derivative(self, s: float | ArrayLike) -> complex | NDArray[np.complex128]:
        """Derivada analítica ``dY_r/ds = R2' / (R2' + j * s * X2')^2`` [S].

        Útil para auditoria numérica da diferença central e análise de sensibilidade.
        Em ``s = 0``, assume o valor real finito ``1 / R2'``.
        """
        if np.ndim(s) == 0:
            s_val = float(s)
            if not math.isfinite(s_val):
                raise ValueError(f"Escorregamento s deve ser finito; recebido {s!r}.")
            denom = complex(self.r2_ohm, s_val * self.x2_ohm)
            return complex(self.r2_ohm / (denom * denom))

        s_arr = np.asarray(s, dtype=np.float64)
        if not np.all(np.isfinite(s_arr)):
            raise ValueError("Todos os valores de escorregamento s devem ser finitos.")
        denom_arr = self.r2_ohm + 1j * s_arr * self.x2_ohm
        return np.asarray(self.r2_ohm / (denom_arr * denom_arr), dtype=np.complex128)

    def effective_parameters(
        self, s: float | ArrayLike
    ) -> tuple[float, float] | tuple[NDArray[np.float64], NDArray[np.float64]]:
        """Retorna parâmetros efetivos ``(R2_eff(s), X2_eff(s))`` [ohm].

        Para gaiola simples são constantes; em modelos de dupla gaiola ou efeito
        pelicular (M11+), variam com ``s``.
        """
        if np.ndim(s) == 0:
            return (self.r2_ohm, self.x2_ohm)
        s_arr = np.asarray(s, dtype=np.float64)
        return (
            np.full(s_arr.shape, self.r2_ohm, dtype=np.float64),
            np.full(s_arr.shape, self.x2_ohm, dtype=np.float64),
        )

    def impedance(self, s: float | ArrayLike) -> complex | NDArray[np.complex128]:
        """Calcula a impedância clássica ``Z_r'(s) = R2'/s + j X2'`` [ohm] para compatibilidade.

        Atenção: levanta ``ValueError`` para escalar ``s = 0`` (limite bilateral indefinido)
        e retorna ``inf`` na parte real para entradas vetoriais contendo ``s = 0``.
        Prefira sempre ``admittance(s)`` nos solvers numéricos.
        """
        if np.ndim(s) == 0:
            s_val = float(s)
            if not math.isfinite(s_val):
                raise ValueError(f"Escorregamento s deve ser finito; recebido {s!r}.")
            if s_val == 0.0:
                raise ValueError("A impedância Z_r'(s) é singular em s = 0; utilize admittance(s).")
            return complex(self.r2_ohm / s_val, self.x2_ohm)

        s_arr = np.asarray(s, dtype=np.float64)
        if not np.all(np.isfinite(s_arr)):
            raise ValueError("Todos os valores de escorregamento s devem ser finitos.")
        with np.errstate(divide="ignore", invalid="ignore"):
            r_part = self.r2_ohm / s_arr
        return np.asarray(r_part + 1j * self.x2_ohm, dtype=np.complex128)


def _coerce_slip(s: ArrayLike) -> tuple[bool, NDArray[np.float64]]:
    """Normaliza o escorregamento para float64 preservando informação escalar."""
    is_scalar = np.ndim(s) == 0
    arr = np.asarray(s, dtype=np.float64)
    # Normaliza -0.0 para +0.0 para evitar zeros negativos em complex128.
    arr = np.where(arr == 0.0, 0.0, arr)
    return is_scalar, arr


@dataclass(frozen=True)
class DoubleCage:
    """Rotor de dupla gaiola equivalente (ramos externo e interno em paralelo).

    Formulação por fase (todos os parâmetros referidos ao estator):
        Y_o(s) = s / (R_o + j * s * X_o)   (gaiola externa: alta R, baixa X)
        Y_i(s) = s / (R_i + j * s * X_i)   (gaiola interna: baixa R, alta X)
        Y_r(s) = Y_o(s) + Y_i(s)

    Quebra estrita de simetria de permutação (ADR 010):
        R_o > R_i > 0   e   X_i > X_o >= 0

    Essa ordenação garante separação das constantes de tempo:
        tau_i = X_i / R_i > X_o / R_o = tau_o

    Elimina singularidade em s = 0 e permite calcular exatamente as perdas
    no cobre por gaiola: P_rcl = m * (|I_o|^2 * R_o + |I_i|^2 * R_i) = s * P_ag.
    """

    r_o_ohm: float
    x_o_ohm: float
    r_i_ohm: float
    x_i_ohm: float

    def __post_init__(self) -> None:
        for name, value in (
            ("r_o_ohm", self.r_o_ohm),
            ("x_o_ohm", self.x_o_ohm),
            ("r_i_ohm", self.r_i_ohm),
            ("x_i_ohm", self.x_i_ohm),
        ):
            if not np.isfinite(value):
                raise ValueError(f"{name} deve ser finito; recebido {value!r}.")

        if self.r_i_ohm <= 0.0:
            raise ValueError(f"r_i_ohm deve ser estritamente positivo; recebido {self.r_i_ohm!r}.")
        if self.r_o_ohm <= self.r_i_ohm:
            raise ValueError(
                "Quebra de simetria violada: exige-se r_o_ohm > r_i_ohm > 0 "
                f"(recebido r_o_ohm={self.r_o_ohm!r}, r_i_ohm={self.r_i_ohm!r})."
            )
        if self.x_o_ohm < 0.0:
            raise ValueError(f"x_o_ohm deve ser não negativo; recebido {self.x_o_ohm!r}.")
        if self.x_i_ohm <= self.x_o_ohm:
            raise ValueError(
                "Quebra de simetria violada: exige-se x_i_ohm > x_o_ohm >= 0 "
                f"(recebido x_i_ohm={self.x_i_ohm!r}, x_o_ohm={self.x_o_ohm!r})."
            )

    def branch_admittances(
        self, s: ArrayLike
    ) -> tuple[complex, complex] | tuple[NDArray[np.complex128], NDArray[np.complex128]]:
        """Retorna as admitâncias individuais (Y_o(s), Y_i(s)) em siemens."""
        is_scalar, s_arr = _coerce_slip(s)
        y_o = np.asarray(s_arr / (self.r_o_ohm + 1j * s_arr * self.x_o_ohm), dtype=np.complex128)
        y_i = np.asarray(s_arr / (self.r_i_ohm + 1j * s_arr * self.x_i_ohm), dtype=np.complex128)
        if is_scalar:
            return complex(y_o.item()), complex(y_i.item())
        return y_o, y_i

    def admittance(self, s: ArrayLike) -> complex | NDArray[np.complex128]:
        """Calcula a admitância total Y_r(s) = Y_o(s) + Y_i(s) em siemens."""
        is_scalar, _ = _coerce_slip(s)
        y_o, y_i = self.branch_admittances(s)
        y_r = np.asarray(y_o + y_i, dtype=np.complex128)
        if is_scalar:
            return complex(y_r.item())
        return y_r

    def admittance_derivative(self, s: ArrayLike) -> complex | NDArray[np.complex128]:
        """Calcula a derivada analítica dY_r/ds = dY_o/ds + dY_i/ds."""
        is_scalar, s_arr = _coerce_slip(s)
        denom_o = self.r_o_ohm + 1j * s_arr * self.x_o_ohm
        denom_i = self.r_i_ohm + 1j * s_arr * self.x_i_ohm
        dy_ds = np.asarray(
            self.r_o_ohm / (denom_o * denom_o) + self.r_i_ohm / (denom_i * denom_i),
            dtype=np.complex128,
        )
        if is_scalar:
            return complex(dy_ds.item())
        return dy_ds

    def effective_parameters(
        self, s: ArrayLike
    ) -> tuple[float, float] | tuple[NDArray[np.float64], NDArray[np.float64]]:
        """Calcula (R_eff(s), X_eff(s)) tais que s / Y_r(s) = R_eff(s) + j * s * X_eff(s).

        A formulação algébrica fechada evita divisão por s e é exata em s = 0:
            R_eff(0) = (R_o * R_i) / (R_o + R_i)
            X_eff(0) = (R_i^2 * X_o + R_o^2 * X_i) / (R_o + R_i)^2
        """
        is_scalar, s_arr = _coerce_slip(s)
        s2 = s_arr * s_arr
        r_sum = self.r_o_ohm + self.r_i_ohm
        x_sum = self.x_o_ohm + self.x_i_ohm
        denom = r_sum * r_sum + s2 * (x_sum * x_sum)

        r_eff = (
            self.r_o_ohm * self.r_i_ohm * r_sum
            + s2 * (self.r_o_ohm * self.x_i_ohm**2 + self.r_i_ohm * self.x_o_ohm**2)
        ) / denom
        x_eff = (
            self.x_o_ohm * self.r_i_ohm**2
            + self.x_i_ohm * self.r_o_ohm**2
            + s2 * self.x_o_ohm * self.x_i_ohm * x_sum
        ) / denom

        if is_scalar:
            return float(np.asarray(r_eff).item()), float(np.asarray(x_eff).item())
        return np.asarray(r_eff, dtype=np.float64), np.asarray(x_eff, dtype=np.float64)

    def impedance(self, s: ArrayLike) -> complex | NDArray[np.complex128]:
        """Retorna a impedância equivalente referida Z_r(s) = 1 / Y_r(s).

        Lança ValueError para escorregamento escalar nulo (s = 0).
        """
        is_scalar, s_arr = _coerce_slip(s)
        if is_scalar:
            s_val = float(s_arr.item())
            if s_val == 0.0:
                raise ValueError("Impedância do rotor indefinida em s = 0; use admittance(0.0).")
            y_val = complex(self.admittance(s_val))
            return complex(1.0 / y_val)
        with np.errstate(divide="ignore", invalid="ignore"):
            y_r = np.asarray(self.admittance(s_arr), dtype=np.complex128)
            z_r = np.asarray(1.0 / y_r, dtype=np.complex128)
        return z_r

    def branch_currents(
        self, v_gap: ArrayLike, s: ArrayLike
    ) -> tuple[complex, complex] | tuple[NDArray[np.complex128], NDArray[np.complex128]]:
        """Calcula as correntes fasoriais por fase (I_o, I_i) a partir de V_gap."""
        is_scalar = np.ndim(v_gap) == 0 and np.ndim(s) == 0
        v_arr = np.asarray(v_gap, dtype=np.complex128)
        y_o, y_i = self.branch_admittances(s)
        i_o = np.asarray(v_arr * y_o, dtype=np.complex128)
        i_i = np.asarray(v_arr * y_i, dtype=np.complex128)
        if is_scalar:
            return complex(i_o.item()), complex(i_i.item())
        return i_o, i_i

    def branch_copper_losses(
        self, v_gap: ArrayLike, s: ArrayLike, phases: int = 3
    ) -> tuple[float, float] | tuple[NDArray[np.float64], NDArray[np.float64]]:
        """Calcula as perdas no cobre por gaiola (P_rcl_o, P_rcl_i) em watts.

        Identidade exata: P_rcl_o + P_rcl_i = s * P_ag.
        """
        if phases <= 0:
            raise ValueError(f"phases deve ser positivo; recebido {phases!r}.")
        is_scalar = np.ndim(v_gap) == 0 and np.ndim(s) == 0
        i_o, i_i = self.branch_currents(v_gap, s)
        p_o = np.asarray(phases * (np.abs(i_o) ** 2) * self.r_o_ohm, dtype=np.float64)
        p_i = np.asarray(phases * (np.abs(i_i) ** 2) * self.r_i_ohm, dtype=np.float64)
        if is_scalar:
            return float(p_o.item()), float(p_i.item())
        return p_o, p_i
