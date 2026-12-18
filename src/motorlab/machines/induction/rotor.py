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
