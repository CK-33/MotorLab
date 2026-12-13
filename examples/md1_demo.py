"""Demonstração: o motor didático MD-1 acionando um ventilador.

Gera, em examples/output/, o relatório em Markdown e três gráficos PNG.
Uso (na raiz do repositório):  python examples/md1_demo.py
"""

from pathlib import Path

from motorlab.core.loads import QuadraticTorque
from motorlab.core.units import rpm_to_rad_s
from motorlab.machines.induction.starting import direct_on_line, simulate_start
from motorlab.report.plots import (
    plot_efficiency_power_factor,
    plot_start,
    plot_torque_speed,
)
from motorlab.report.report import Limits, build_report
from motorlab.validation.references import MD1, MD1_SUPPLY
from motorlab.validation.references_md1_losses import MD1_LOSSES, MD1_RATED_OUTPUT_W

OUT = Path(__file__).parent / "output"
OUT.mkdir(exist_ok=True)

# Ventilador de 44 N·m a 1750 rpm (≈ 8 kW): cabe na potência de referência do MD-1 (8,5 kW).
# O ventilador de 60 N·m da Apostila (Seção 6.3.2) pede ≈ 10,5 kW e aparece como sobrecarga.
fan = QuadraticTorque(torque_rated=44.0, omega_rated=rpm_to_rad_s(1750))
limits = Limits(rated_output=MD1_RATED_OUTPUT_W, max_start_time=3.0, max_start_current=100.0)

report = build_report(
    MD1,
    MD1_SUPPLY,
    MD1_LOSSES,
    fan,
    inertia=0.5,
    method=direct_on_line(),
    limits=limits,
    title="MD-1 acionando um ventilador",
)
(OUT / "relatorio_md1.md").write_text(report.to_markdown(), encoding="utf-8")

op_rpm = report.operating.speed_rpm
plot_torque_speed(MD1, MD1_SUPPLY, speed_rpm=op_rpm, load=fan).savefig(
    OUT / "torque_velocidade.png", dpi=150
)
plot_efficiency_power_factor(MD1, MD1_SUPPLY, MD1_LOSSES, MD1_RATED_OUTPUT_W).savefig(
    OUT / "rendimento_fp.png", dpi=150
)
start = simulate_start(MD1, MD1_SUPPLY, fan, 0.5, direct_on_line())
plot_start(start).savefig(OUT / "partida.png", dpi=150)
print(report.to_markdown())
print(f"Arquivos gerados em {OUT}")
