"""Diagrama SVG do circuito equivalente por fase com proveniência."""

from __future__ import annotations

import html
from typing import Any

from motorlab.machines.induction.params import Supply

_ORIGIN_STYLE: dict[str, tuple[str, str]] = {
    "medida": ("#15803d", "#dcfce7"),
    "inferida": ("#1d4ed8", "#dbeafe"),
    "assumida": ("#b45309", "#fef3c7"),
    "calculada": ("#475569", "#f1f5f9"),
}


def _badge(cx: float, cy: float, origin: str) -> str:
    stroke, fill = _ORIGIN_STYLE.get(origin, _ORIGIN_STYLE["calculada"])
    safe = html.escape(origin)
    return (
        f'<rect x="{cx - 32:.1f}" y="{cy - 9:.1f}" width="64" height="18" rx="9" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
        f'<text x="{cx:.1f}" y="{cy + 4:.1f}" text-anchor="middle" '
        f'font-size="10.5" font-weight="600" fill="{stroke}">{safe}</text>'
    )


def _resistor_h(x: float, y: float, color: str) -> str:
    # Comprimento total: 64 px (x -> x+64)
    pts = [
        (x, y),
        (x + 8, y),
        (x + 13, y - 9),
        (x + 21, y + 9),
        (x + 29, y - 9),
        (x + 37, y + 9),
        (x + 45, y - 9),
        (x + 53, y + 9),
        (x + 56, y),
        (x + 64, y),
    ]
    d = " ".join(f"{'M' if i == 0 else 'L'}{px:.1f},{py:.1f}" for i, (px, py) in enumerate(pts))
    return (
        f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.4" stroke-linejoin="round"/>'
    )


def _inductor_h(x: float, y: float, color: str) -> str:
    # 4 arcos de 14 px cada + terminais de 4 px = 64 px (x -> x+64)
    arcs = " ".join(f"A 7 8 0 0 1 {x + 4 + (i + 1) * 14:.1f} {y:.1f}" for i in range(4))
    d = f"M{x:.1f},{y:.1f} L{x + 4:.1f},{y:.1f} {arcs} L{x + 64:.1f},{y:.1f}"
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.4" stroke-linecap="round"/>'


def _inductor_v(x: float, y: float, color: str) -> str:
    # 4 arcos verticais de 14 px + terminais de 4 px = 64 px (y -> y+64)
    arcs = " ".join(f"A 8 7 0 0 1 {x:.1f} {y + 4 + (i + 1) * 14:.1f}" for i in range(4))
    d = f"M{x:.1f},{y:.1f} L{x:.1f},{y + 4:.1f} {arcs} L{x:.1f},{y + 64:.1f}"
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.4" stroke-linecap="round"/>'


def _resistor_v(x: float, y: float, color: str) -> str:
    # Resistor vertical de 64 px (y -> y+64) com seta diagonal (variável com s)
    pts = [
        (x, y),
        (x, y + 8),
        (x - 9, y + 13),
        (x + 9, y + 21),
        (x - 9, y + 29),
        (x + 9, y + 37),
        (x - 9, y + 45),
        (x + 9, y + 53),
        (x, y + 56),
        (x, y + 64),
    ]
    d = " ".join(f"{'M' if i == 0 else 'L'}{px:.1f},{py:.1f}" for i, (px, py) in enumerate(pts))
    arrow = (
        f'<line x1="{x - 16:.1f}" y1="{y + 50:.1f}" x2="{x + 17:.1f}" y2="{y + 14:.1f}" '
        f'stroke="{color}" stroke-width="1.8"/>'
        f'<polygon points="{x + 19:.1f},{y + 12:.1f} {x + 11:.1f},{y + 15:.1f} '
        f'{x + 16:.1f},{y + 20:.1f}" fill="{color}"/>'
    )
    return (
        f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.4" '
        f'stroke-linejoin="round"/>{arrow}'
    )


def circuit_svg(quantities: dict[str, Any], supply: Supply) -> str:
    """Gera diagrama SVG limpo do circuito equivalente por fase (ligação Y)."""
    r1 = quantities["r1"]
    x1 = quantities["x1"]
    xm = quantities["xm"]
    r2 = quantities["r2"]
    x2 = quantities["x2"]

    c_r1 = _ORIGIN_STYLE.get(r1.origin.value, _ORIGIN_STYLE["calculada"])[0]
    c_x1 = _ORIGIN_STYLE.get(x1.origin.value, _ORIGIN_STYLE["calculada"])[0]
    c_xm = _ORIGIN_STYLE.get(xm.origin.value, _ORIGIN_STYLE["calculada"])[0]
    c_x2 = _ORIGIN_STYLE.get(x2.origin.value, _ORIGIN_STYLE["calculada"])[0]
    c_r2 = _ORIGIN_STYLE.get(r2.origin.value, _ORIGIN_STYLE["calculada"])[0]

    v_phase = supply.phase_voltage

    box_style = (
        "background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;"
        "padding:12px 16px;margin-bottom:12px;"
    )
    return f"""
<div style="{box_style}">
<svg viewBox="0 0 860 305" width="100%" xmlns="http://www.w3.org/2000/svg"
     style="font-family:system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;">
  <!-- Barramento superior e inferior -->
  <line x1="95" y1="88" x2="175" y2="88" stroke="#1e293b" stroke-width="2.2"/>
  <line x1="239" y1="88" x2="295" y2="88" stroke="#1e293b" stroke-width="2.2"/>
  <line x1="359" y1="88" x2="525" y2="88" stroke="#1e293b" stroke-width="2.2"/>
  <line x1="589" y1="88" x2="690" y2="88" stroke="#1e293b" stroke-width="2.2"/>
  <line x1="690" y1="88" x2="690" y2="128" stroke="#1e293b" stroke-width="2.2"/>
  <line x1="690" y1="192" x2="690" y2="232" stroke="#1e293b" stroke-width="2.2"/>
  <line x1="95" y1="232" x2="690" y2="232" stroke="#1e293b" stroke-width="2.2"/>

  <!-- Ramo de magnetização -->
  <line x1="442" y1="88" x2="442" y2="128" stroke="#1e293b" stroke-width="2.2"/>
  <line x1="442" y1="192" x2="442" y2="232" stroke="#1e293b" stroke-width="2.2"/>
  <circle cx="442" cy="88" r="3.5" fill="#1e293b"/>
  <circle cx="442" cy="232" r="3.5" fill="#1e293b"/>

  <!-- Terminais de fase -->
  <circle cx="95" cy="88" r="4.5" fill="#ffffff" stroke="#1e293b" stroke-width="2.2"/>
  <circle cx="95" cy="232" r="4.5" fill="#ffffff" stroke="#1e293b" stroke-width="2.2"/>
  <text x="50" y="152" text-anchor="middle" font-size="14" font-weight="700"
        fill="#0f172a">Vφ</text>
  <text x="50" y="170" text-anchor="middle" font-size="12" fill="#475569">{v_phase:.2f} V</text>
  <text x="80" y="92" text-anchor="end" font-size="12" fill="#475569">+</text>
  <text x="80" y="236" text-anchor="end" font-size="12" fill="#475569">−</text>

  <!-- Seta de corrente I1 -->
  <line x1="115" y1="74" x2="152" y2="74" stroke="#0f172a" stroke-width="1.8"/>
  <polygon points="156,74 148,70 148,78" fill="#0f172a"/>
  <text x="134" y="67" text-anchor="middle" font-size="12.5" font-weight="600"
        fill="#0f172a">I₁</text>

  <!-- R1 -->
  {_resistor_h(175, 88, c_r1)}
  <text x="207" y="42" text-anchor="middle" font-size="13" font-weight="700"
        fill="#0f172a">R₁ = {r1.value:.3f} Ω</text>
  {_badge(207, 60, r1.origin.value)}

  <!-- jX1 -->
  {_inductor_h(295, 88, c_x1)}
  <text x="327" y="42" text-anchor="middle" font-size="13" font-weight="700"
        fill="#0f172a">jX₁ = j{x1.value:.3f} Ω</text>
  {_badge(327, 60, x1.origin.value)}

  <!-- jXm -->
  {_inductor_v(442, 128, c_xm)}
  <text x="462" y="154" text-anchor="start" font-size="13" font-weight="700"
        fill="#0f172a">jXₘ = j{xm.value:.3f} Ω</text>
  {_badge(494, 174, xm.origin.value)}

  <!-- jX'2 -->
  {_inductor_h(525, 88, c_x2)}
  <text x="557" y="42" text-anchor="middle" font-size="13" font-weight="700"
        fill="#0f172a">jX'₂ = j{x2.value:.3f} Ω</text>
  {_badge(557, 60, x2.origin.value)}

  <!-- R'2 / s -->
  {_resistor_v(690, 128, c_r2)}
  <text x="716" y="154" text-anchor="start" font-size="13" font-weight="700"
        fill="#0f172a">R'₂/s = {r2.value:.3f}/s Ω</text>
  {_badge(748, 174, r2.origin.value)}

  <!-- Legenda de proveniência -->
  <text x="95" y="278" font-size="11.5" font-weight="600" fill="#475569">Proveniência:</text>
  {_badge(210, 274, "medida")}
  {_badge(286, 274, "inferida")}
  {_badge(362, 274, "assumida")}
  <text x="415" y="278" font-size="11.5" fill="#64748b">
    Circuito equivalente por fase (ligação estrela equivalente, frequência nominal)
  </text>
</svg>
</div>
"""
