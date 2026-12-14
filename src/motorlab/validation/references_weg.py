"""Motores reais de catálogo para validação do estimador (módulo 7).

WEG_11407291: W22 IR3 Premium 7,5 kW (10 cv), 4 polos, 132S/M. FONTE PRIMÁRIA: folha
  de dados oficial da WEG S/A (PDF obtido pelo usuário direto do fabricante, rev. 0).
WEG_11407736: W22 IR3 Premium 5,5 kW (7,5 cv), 4 polos, L112M. Fonte SECUNDÁRIA:
  página de um distribuidor que reproduz a folha de dados; existe uma segunda
  revisão (outro distribuidor), tratada como faixa (Band).

Cuidados ao usar:
- A folha da WEG diz que os valores são MÉDIOS de ensaio, sujeitos às tolerâncias
  da NBR 17094-1. As tolerâncias não estão codificadas aqui: use Band quando
  quiser largura.
- Faixas não devem ser combinadas livremente: corrente e cos φ de uma mesma
  revisão fecham o balanço de potência; misturar revisões erra ~1 %.
- Pontos da curva torque × rotação são LEITURA VISUAL do gráfico da folha
  (incerteza de ~0,05 pu em torque e ~3 % em velocidade).
- Perdas (ferro, atrito, suplementares) NÃO vêm no catálogo: são assumidas.
- Registre, ao usar: fabricante, modelo, código, tensão, frequência, ligação e a
  data em que o catálogo foi consultado.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Band:
    """Faixa de um dado de catálogo (low = high quando as fontes concordam)."""

    low: float
    high: float

    def __post_init__(self) -> None:
        if self.low > self.high:
            raise ValueError("low não pode ser maior que high")

    @property
    def mid(self) -> float:
        return 0.5 * (self.low + self.high)

    def contains(self, x: float, rel_tol: float = 0.0) -> bool:
        return self.low * (1 - rel_tol) <= x <= self.high * (1 + rel_tol)


@dataclass(frozen=True)
class CatalogMotor:
    manufacturer: str
    model: str
    code: str
    frame: str
    design_category: str  # categoria de conjugado (IEC): N ≈ NEMA B
    efficiency_class: str
    poles: int
    frequency_hz: float
    voltage_v: float  # tensão de linha à qual os dados de corrente se referem
    rated_power_w: float
    rated_speed_rpm: float
    rated_torque_nm: float
    rated_current_a: Band  # corrente de linha nominal
    no_load_current_a: float  # corrente a vazio, na tensão acima
    start_current_ratio: float  # Ip/In
    start_torque_ratio: Band  # Cp/Cn
    max_torque_ratio: Band  # Cmáx/Cn
    efficiency: dict = field(default_factory=dict)  # % da carga -> Band (fração)
    power_factor: dict = field(default_factory=dict)  # % da carga -> Band
    inertia_kgm2: float = 0.0
    locked_rotor_time_hot_s: float = 0.0
    source: str = ""
    start_current_a: float | None = None  # corrente de partida na tensão acima
    min_torque_ratio: float | None = None  # Cmín/Cn
    test_standard: str = ""
    # (rotação / síncrona, torque / nominal), lidos do gráfico da folha de dados
    torque_curve_points: tuple = ()
    peak_speed_fraction: Band | None = None  # rotação do pico / síncrona (leitura visual)

    @property
    def sync_speed_rpm(self) -> float:
        return 120.0 * self.frequency_hz / self.poles

    @property
    def rated_slip(self) -> float:
        return (self.sync_speed_rpm - self.rated_speed_rpm) / self.sync_speed_rpm


WEG_11407736 = CatalogMotor(
    manufacturer="WEG",
    model="W22 IR3 Premium 7,5 cv 4P L112M 3F 220/380 V 60 Hz IC411 - TFVE - B3D",
    code="11407736",
    frame="L112M",
    design_category="N",
    efficiency_class="IR3 Premium",
    poles=4,
    frequency_hz=60.0,
    voltage_v=380.0,
    rated_power_w=5500.0,
    rated_speed_rpm=1750.0,
    rated_torque_nm=30.01,  # 3,06 kgf·m
    rated_current_a=Band(11.8, 11.9),
    no_load_current_a=6.72,
    start_current_ratio=7.3,
    start_torque_ratio=Band(2.5, 2.8),
    max_torque_ratio=Band(3.2, 3.3),
    efficiency={
        50: Band(0.890, 0.897),
        75: Band(0.895, 0.903),
        100: Band(0.910, 0.910),
    },
    power_factor={50: Band(0.58, 0.58), 75: Band(0.70, 0.70), 100: Band(0.77, 0.78)},
    inertia_kgm2=0.0206,
    locked_rotor_time_hot_s=15.0,
    source=(
        "Distribuidor Eletrotrafo (conjunto principal, conferido); revisão alternativa "
        "do distribuidor Dismotor não conferida; página WEG inacessível por automação"
    ),
    start_current_a=87.1,
)

WEG_11407291 = CatalogMotor(
    manufacturer="WEG",
    model="W22 IR3 Premium 10 cv 4P 132S/M 3F 220/380/440 V IC411 - TFVE - B3D",
    code="11407291",
    frame="132S/M",
    design_category="N",
    efficiency_class="IR3 Premium",
    poles=4,
    frequency_hz=60.0,
    voltage_v=380.0,
    rated_power_w=7500.0,
    rated_speed_rpm=1775.0,
    rated_torque_nm=40.40,  # 4,12 kgf·m
    rated_current_a=Band(15.2, 15.2),
    no_load_current_a=7.53,
    start_current_ratio=9.4,
    start_torque_ratio=Band(2.60, 2.60),
    max_torque_ratio=Band(3.50, 3.50),
    efficiency={
        50: Band(0.900, 0.900),
        75: Band(0.910, 0.910),
        100: Band(0.917, 0.917),
    },
    power_factor={50: Band(0.62, 0.62), 75: Band(0.75, 0.75), 100: Band(0.82, 0.82)},
    inertia_kgm2=0.0563,
    locked_rotor_time_hot_s=8.0,
    source="Folha de dados oficial WEG S/A (PDF direto do fabricante), revisão 0, 2026/12/13",
    start_current_a=142.0,
    min_torque_ratio=2.05,
    test_standard="IEC 60034-2 / ABNT NBR 17094-3 (tolerância: ABNT NBR 17094-1)",
    torque_curve_points=(
        (0.0, 2.60),
        (0.21, 2.10),
        (0.41, 2.15),
        (0.61, 2.85),
        (0.81, 3.30),
    ),
    peak_speed_fraction=Band(0.72, 0.78),
)
