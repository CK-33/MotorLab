"""Formatação numérica (ponto decimal) e tipografia matemática para a GUI."""

from __future__ import annotations

import math
import re
from typing import Any

from motorlab.machines.induction.losses import PowerBalance
from motorlab.machines.induction.params import InductionMotor, Supply
from motorlab.ui.model import comparison_table, thevenin_summary

_DECIMAL_COMMA_RE = re.compile(r"(?<=\d),(?=\d)")

UNICODE_PARAMETER_LABELS: dict[str, str] = {
    "r1": "R₁ (resistência do estator)",
    "x1": "X₁ (dispersão do estator)",
    "xm": "Xₘ (magnetização)",
    "r2": "R'₂ (resistência do rotor, referida)",
    "x2": "X'₂ (dispersão do rotor, referida)",
}

UNICODE_PARAMETER_SHORT: dict[str, str] = {
    "r1": "R₁",
    "x1": "X₁",
    "xm": "Xₘ",
    "r2": "R'₂",
    "x2": "X'₂",
}

_THEVENIN_KEY_MAP: dict[str, tuple[str, int]] = {
    "|VTh| (V)": ("|Vₜₕ| (V)", 2),
    "RTh (Ω)": ("Rₜₕ (Ω)", 3),
    "XTh (Ω)": ("Xₜₕ (Ω)", 3),
    "s_max": ("sₘáₓ", 3),
    "n em s_max (rpm)": ("n em sₘáₓ (rpm)", 0),
    "T_max (N·m)": ("Tₘáₓ (N·m)", 1),
    "Torque de partida (N·m)": ("Torque de partida (N·m)", 1),
    "Corrente de partida (A)": ("Corrente de partida (A)", 1),
}


def dot_decimals(text: str) -> str:
    """Converte vírgula decimal entre dígitos em ponto (ex.: 3,14 -> 3.14)."""
    return _DECIMAL_COMMA_RE.sub(".", text)


def fmt_dot(x: float | None, digits: int = 1, suffix: str = "") -> str:
    """Formata número com ponto decimal; NaN/None vira travessão."""
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return "—"
    return f"{float(x):.{digits}f}{suffix}"


def _latex_identifiers(text: str) -> str:
    """Substitui identificadores crus de código por notação LaTeX em Markdown."""
    replacements = (
        (r"\|VTh\|", r"$|V_{\\text{Th}}|$"),
        (r"\bVTh\b", r"$V_{\\text{Th}}$"),
        (r"\bRTh\b", r"$R_{\\text{Th}}$"),
        (r"\bXTh\b", r"$X_{\\text{Th}}$"),
        (r"\b[Nn]_s\b", r"$n_s$"),
        (r"\bT_max\b", r"$T_{\\text{máx}}$"),
        (r"\bs_max\b", r"$s_{\\text{máx}}$"),
        (r"R'2", r"$R'_2$"),
        (r"X'2", r"$X'_2$"),
        (r"\bR1\b", r"$R_1$"),
        (r"\bX1\b", r"$X_1$"),
        (r"\bXm\b", r"$X_m$"),
        (r"\bs\s*=", r"$s$ ="),
        (r"cos\s*φ", r"$\\cos\\varphi$"),
    )
    out = text
    for pattern, repl in replacements:
        out = re.sub(pattern, repl, out)
    return out


def format_banner_text(text: str) -> str:
    """Padroniza textos de veredito para banners Streamlit (ponto decimal + LaTeX)."""
    return _latex_identifiers(dot_decimals(text))


def format_report_markdown(md_text: str) -> str:
    """Padroniza o relatório Markdown com ponto decimal e notação LaTeX."""
    return _latex_identifiers(dot_decimals(md_text))


def unicode_thevenin_metrics(motor: InductionMotor, supply: Supply) -> list[tuple[str, str]]:
    """Devolve lista (label_unicode, valor_formatado) para os KPIs de Thévenin."""
    raw = thevenin_summary(motor, supply)
    items: list[tuple[str, str]] = []
    for old_key, val in raw.items():
        label, digits = _THEVENIN_KEY_MAP.get(old_key, (old_key, 3 if abs(val) < 10 else 1))
        items.append((label, fmt_dot(float(val), digits)))
    return items


def dot_parameter_table(quantities: dict[str, Any]) -> list[dict[str, str]]:
    """Linhas da tabela de parâmetros com Unicode e 3 casas decimais com ponto."""
    rows: list[dict[str, str]] = []
    for name, q in quantities.items():
        rows.append(
            {
                "Parâmetro": UNICODE_PARAMETER_LABELS.get(name, name),
                "Valor": fmt_dot(q.value, 3),
                "Unidade": q.unit,
                "Origem": q.origin.value,
                "Fonte": dot_decimals(str(q.source)),
            }
        )
    return rows


def dot_losses_table(balance: PowerBalance) -> list[dict[str, str]]:
    """Linhas da tabela de perdas padronizadas com ponto decimal."""
    rows: list[dict[str, str]] = []
    for name, watts, pct, origin in balance.breakdown():
        rows.append(
            {
                "Perda": name,
                "Potência (W)": fmt_dot(float(watts), 1),
                "% da entrada": fmt_dot(float(pct), 2),
                "Origem": origin,
            }
        )
    return rows


def dot_comparison_table(
    motor: InductionMotor, supply: Supply, soft_k: float
) -> list[dict[str, str]]:
    """Tabela comparativa de partida padronizada com ponto decimal e casas fixas."""
    raw_rows = comparison_table(motor, supply, soft_k)
    rows: list[dict[str, str]] = []
    for r in raw_rows:
        rows.append(
            {
                "Método": dot_decimals(str(r["Método"])),
                "Corrente de linha (A)": fmt_dot(float(r["Corrente de linha (A)"]), 1),
                "Torque (N·m)": fmt_dot(float(r["Torque (N·m)"]), 1),
                "Corrente (rel. à direta)": fmt_dot(float(r["Corrente (rel. à direta)"]), 3),
                "Torque (rel. à direta)": fmt_dot(float(r["Torque (rel. à direta)"]), 3),
            }
        )
    return rows


def dot_loss_quantities_table(loss_quantities: dict[str, Any]) -> list[dict[str, str]]:
    """Linhas da tabela de perdas estimadas/assumidas com ponto decimal."""
    rows: list[dict[str, str]] = []
    for name, q in loss_quantities.items():
        rows.append(
            {
                "Perda": name.capitalize(),
                "Valor": fmt_dot(q.value, 1),
                "Unidade": q.unit,
                "Origem": q.origin.value,
                "Fonte": dot_decimals(str(q.source)),
            }
        )
    return rows


def dot_fit_table(fit_rows: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Tabela Comparação Catálogo × Modelo (Resíduos) formatada com ponto decimal."""
    rows: list[dict[str, str]] = []
    for r in fit_rows:
        item = {
            "Grandeza": str(r["name"]),
            "Catálogo": fmt_dot(float(r["catalog"]), 3),
            "Modelo": fmt_dot(float(r["model"]), 3),
            "Erro (%)": fmt_dot(float(r["error_pct"]), 2),
        }
        if "weight" in r:
            item["Peso"] = fmt_dot(float(r["weight"]), 1)
        rows.append(item)
    return rows
