"""Camada pura de apresentacao para integracao da v2.0 na UI Streamlit (M15).

Este modulo nao importa ``streamlit`` para manter a camada ``core <- machines <- app``
testavel rapidamente sem servidor web. Fornece:
- opcoes de selecao de rotor (gaiola simples v1 vs dupla gaiola v2);
- snapshot auditado dos vereditos reais 5/10 do M14 (commit ``7029729``);
- formatacao de tabela treino/teste cego (``BlindSplit``);
- formatacao do envelope de sensibilidade (+-1 %) e razao ``R_o / R_i``;
- avisos cientificos explicitos de subdeterminacao (ex.: ``WEG_11407736``);
- folha de estilo CSS enxuta para cartoes de veredito e avisos.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from motorlab.validation.catalog_curves import (
    DEFAULT_TRAIN_KEYS,
    FORBIDDEN_TEST_KEYS,
    BlindSplit,
    CatalogCurves,
)

if TYPE_CHECKING:
    from motorlab.machines.induction.estimation.double_cage_7c import (
        DoubleCageFitResult,
    )

ROTOR_SINGLE_LABEL = "Gaiola simples (v1)"
ROTOR_DOUBLE_LABEL = "Dupla gaiola (v2 — 7c)"
ROTOR_MODEL_OPTIONS: tuple[str, str] = (ROTOR_SINGLE_LABEL, ROTOR_DOUBLE_LABEL)


@dataclass(frozen=True)
class VerdictBadge:
    """Resumo imutavel de um criterio auditado da ADR 011."""

    criterion: str
    measured: str
    threshold: str
    status: str  # "APROVADO" ou "INSUFICIENTE"


@dataclass(frozen=True)
class V2ValidationSnapshot:
    """Snapshot fiel dos vereditos reais 5/10 do M14 (WEG 11407291, 7029729)."""

    motor_id: str
    commit_ref: str
    verdicts: tuple[VerdictBadge, ...]
    note: str

    @property
    def n_passed(self) -> int:
        return sum(1 for v in self.verdicts if v.status == "APROVADO")

    @property
    def n_failed(self) -> int:
        return sum(1 for v in self.verdicts if v.status == "INSUFICIENTE")

    @property
    def total(self) -> int:
        return len(self.verdicts)

    @property
    def score_label(self) -> str:
        return f"{self.n_passed}/{self.total}"


DEFAULT_M14_SNAPSHOT = V2ValidationSnapshot(
    motor_id="WEG_11407291",
    commit_ref="7029729",
    verdicts=(
        VerdictBadge("Ip/In", "-6,6% (v1: -28,5%)", "<= 10%", "APROVADO"),
        VerdictBadge("Cp/Cn", "+0,4% (v1: -67,2%)", "<= 10%", "APROVADO"),
        VerdictBadge("Cmax/Cn", "+3,3% (v1: +0,6%)", "<= 5%", "APROVADO"),
        VerdictBadge(
            "s_max",
            "s=0,170; 8,00 p.p. (v1: 14,30 p.p.)",
            "<= 5,0 p.p.",
            "INSUFICIENTE",
        ),
        VerdictBadge(
            "Curva cega (torque)",
            "erro max 1,04 pu (v1: 1,75 pu)",
            "<= 0,20 pu",
            "INSUFICIENTE",
        ),
        VerdictBadge(
            "Cmin/Cn (cego)",
            "2,61; +0,56 pu (v1: 0,85)",
            "<= 0,20 pu",
            "INSUFICIENTE",
        ),
        VerdictBadge(
            "Nominal I_n",
            "1,41% vs v1 0,71% (degr. 0,70 p.p.)",
            "<= 1,0 p.p.",
            "APROVADO",
        ),
        VerdictBadge(
            "Vazio I_0",
            "1,30% vs v1 0,07% (degr. 1,23 p.p.)",
            "<= 1,0 p.p.",
            "INSUFICIENTE",
        ),
        VerdictBadge(
            "Nominal cos phi",
            "2,96% vs v1 0,27% (degr. 2,69 p.p.)",
            "<= 1,0 p.p.",
            "INSUFICIENTE",
        ),
        VerdictBadge(
            "Nominal eta",
            "0,08% vs v1 3,56% (degr. 0,00 p.p.)",
            "<= 1,0 p.p.",
            "APROVADO",
        ),
    ),
    note=(
        "Resultado real da validacao cega M14 sem flexibilizar limiares (ADR 011). "
        "O estimador 7c corrige partida e rendimento, mas sem pontos de vale ou "
        "curvatura no treino nao escava Cmin/Cn. Refinamento adiado para v3."
    ),
)

_TRAIN_LABELS: dict[str, str] = {
    "rated_voltage_v": "Tensao nominal de linha (V)",
    "freq_hz": "Frequencia (Hz)",
    "poles": "Numero de polos",
    "rated_power_w": "Potencia nominal (W)",
    "rated_speed_rpm": "Rotacao nominal (rpm)",
    "rated_current_a": "Corrente nominal I_n (A)",
    "power_factor_rated": "Fator de potencia nominal",
    "efficiency_rated": "Rendimento nominal",
    "i0_a": "Corrente a vazio I_0 (A)",
    "ip_in": "Razao de partida Ip/In",
    "cp_cn": "Conjugado de partida Cp/Cn",
    "cmax_cn": "Conjugado maximo Cmax/Cn",
    "partial_load_points": "Pontos de carga parcial (opcional)",
}

_TEST_LABELS: dict[str, str] = {
    "torque_points": "Pontos da curva torque x rotacao",
    "current_points": "Pontos da curva corrente x rotacao",
    "c_min_pu": "Conjugado minimo Cmin/Cn",
    "peak_speed_ratio_range": "Faixa de rotacao de pico (n/n_s)",
    "peak_slip_range": "Faixa de escorregamento de pico (s_max)",
    "peak_slip_center": "Centro de escorregamento de pico (s_max)",
}


def underdetermination_warning(curves: CatalogCurves | None) -> str | None:
    """Retorna aviso cientifico quando o motor nao permite validar dupla gaiola."""
    if curves is None:
        return (
            "Catalogo sem metadados de curva vinculados: a validacao fora da amostra "
            "para dupla gaiola fica indisponivel."
        )
    if curves.is_underdetermined_for_double_cage:
        return (
            f"Motor {curves.motor_id} ({curves.label}): subdeterminado para validar "
            "dupla gaiola (ausencia de curva completa de catalogo para teste cego). "
            "Trate os parametros de 7c apenas como ajuste exploratorio."
        )
    return None


def build_blind_split_table(blind_split: BlindSplit) -> list[dict[str, str]]:
    """Constroi linhas separando explicitamente variaveis de treino e teste cego."""
    blind_split.assert_no_leakage(blind_split.train_keys)
    rows: list[dict[str, str]] = []
    for key in sorted(blind_split.train_keys):
        rows.append(
            {
                "Chave": key,
                "Descricao": _TRAIN_LABELS.get(key, key),
                "Uso": "Treino (ajuste)",
            }
        )
    for key in sorted(FORBIDDEN_TEST_KEYS):
        if key in DEFAULT_TRAIN_KEYS:
            raise AssertionError(f"Vazamento de chave de teste no treino: {key}")
        rows.append(
            {
                "Chave": key,
                "Descricao": _TEST_LABELS.get(key, key),
                "Uso": "Teste cego (validacao)",
            }
        )
    return rows


def build_envelope_rows(fit: DoubleCageFitResult) -> list[dict[str, str]]:
    """Formata parametros 7c, faixa de sensibilidade (+-1 %) e razao R_o / R_i."""
    values: dict[str, float] = {
        "r1_ohm": fit.r1_ohm,
        "x1_ohm": fit.x1_ohm,
        "xm_ohm": fit.xm_ohm,
        "r_o_ohm": fit.rotor.r_o_ohm,
        "x_o_ohm": fit.rotor.x_o_ohm,
        "r_i_ohm": fit.rotor.r_i_ohm,
        "x_i_ohm": fit.rotor.x_i_ohm,
    }
    labels: dict[str, str] = {
        "r1_ohm": "R1 (estator)",
        "x1_ohm": "X1 (estator)",
        "xm_ohm": "Xm (magnetizacao)",
        "r_o_ohm": "Ro (gaiola externa)",
        "x_o_ohm": "Xo (gaiola externa)",
        "r_i_ohm": "Ri (gaiola interna)",
        "x_i_ohm": "Xi (gaiola interna)",
    }
    rows: list[dict[str, str]] = []
    for key, val in values.items():
        low, high = fit.param_envelope.get(key, (val, val))
        rows.append(
            {
                "Parametro": labels[key],
                "Estimado (ohm)": f"{val:.4f}",
                "Faixa min (ohm)": f"{low:.4f}",
                "Faixa max (ohm)": f"{high:.4f}",
            }
        )
    ratio = fit.rotor.r_o_ohm / fit.rotor.r_i_ohm
    rows.append(
        {
            "Parametro": "Razao Ro / Ri",
            "Estimado (ohm)": f"{ratio:.3f}",
            "Faixa min (ohm)": "-",
            "Faixa max (ohm)": "-",
        }
    )
    return rows


def v2_status_css() -> str:
    """Retorna CSS compacto para cartoes de veredito e badges do Streamlit."""
    return """
<style>
.ml-v2-card {
  background: #F4F7FB;
  border: 1px solid #CBD5E1;
  border-left: 4px solid #1E3A5F;
  border-radius: 6px;
  padding: 0.75rem 1rem;
  margin-bottom: 0.65rem;
}
.ml-v2-badge-ok {
  display: inline-block;
  background: #CCFBF1;
  color: #0F766E;
  font-weight: 700;
  font-size: 0.75rem;
  padding: 0.15rem 0.45rem;
  border-radius: 999px;
}
.ml-v2-badge-ng {
  display: inline-block;
  background: #FEF3C7;
  color: #B45309;
  font-weight: 700;
  font-size: 0.75rem;
  padding: 0.15rem 0.45rem;
  border-radius: 999px;
}
.ml-v2-badge-sub {
  display: inline-block;
  background: #E2E8F0;
  color: #334155;
  font-weight: 700;
  font-size: 0.75rem;
  padding: 0.15rem 0.45rem;
  border-radius: 999px;
}
</style>
""".strip()
