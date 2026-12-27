"""Conteúdo da janela "Como funcionamos?": cada equação do software, de onde vem e o que a protege.

Este arquivo é CONTEÚDO CIENTÍFICO, não interface. A interface só o exibe. Cada seção
declara (a) as equações em LaTeX, (b) onde elas estão no código (`code`), (c) quais
testes as protegem (`tests`), (d) as hipóteses e (e) as limitações. Um teste
(tests/test_explicacoes.py) confere que todo objeto de código e todo teste citado
existem, para a explicação não se descolar do software.

Alterações aqui devem passar por nota de decisão (docs/decisoes): são afirmações
físicas que o software faz sobre si mesmo.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Equation:
    label: str
    latex: str
    note: str = ""


@dataclass(frozen=True)
class Section:
    id: str
    title: str
    intro: str
    equations: tuple = ()
    code: tuple = ()  # "pacote.modulo:Objeto" ou "pacote.modulo:Classe.metodo"
    tests: tuple = ()  # "arquivo.py::nome_do_teste"
    assumptions: tuple = ()
    limitations: tuple = ()
    source: str = ""


SECTIONS = (
    Section(
        id="convencoes",
        title="1. Convenções e grandezas básicas",
        intro=(
            "O MotorLab trabalha em **regime permanente senoidal**, com tensões equilibradas. "
            "Todas as grandezas de circuito são **por fase**, em ligação **estrela equivalente**, "
            "com fasores em **valor eficaz**. O rotor é **referido ao estator** (R'₂, X'₂). "
            "Internamente tudo está em unidades SI; rpm, kW e cv só existem na entrada e na saída. "
            "Potência elétrica absorvida é positiva; torque positivo é o que empurra o eixo no "
            "sentido do campo girante; rpm negativo é permitido (eixo girando contra o campo)."
        ),
        equations=(
            Equation(
                "Tensão de fase",
                r"V_\varphi = \dfrac{V_L}{\sqrt{3}}",
                "V_L é a tensão de linha.",
            ),
            Equation(
                "Velocidade síncrona",
                r"n_s = \dfrac{120\,f}{P}",
                "f em Hz, P número de polos, n_s em rpm.",
            ),
            Equation(
                "Conversão de velocidade",
                r"\omega = \dfrac{2\pi\, n}{60}",
                "Vale para ω_s e ω_m; o código usa rad/s em todas as contas.",
            ),
        ),
        code=(
            "motorlab.machines.induction.params:Supply.phase_voltage",
            "motorlab.machines.induction.params:InductionMotor.sync_speed_rpm",
            "motorlab.core.units:rpm_to_rad_s",
        ),
        tests=("test_induction_properties.py::test_sync_speed_table_1_1",),
        assumptions=(
            "Enrolamentos simétricos; correntes senoidais equilibradas de sequência positiva.",
        ),
        limitations=(
            "Sem harmônicos espaciais, sem desequilíbrio de tensão, sem alimentação por inversor.",
        ),
        source="Apostila, Tópico 1 (Eqs. 1.1 a 1.4); Chapman, campo magnético girante.",
    ),
    Section(
        id="escorregamento",
        title="2. Escorregamento, frequência do rotor e região de operação",
        intro=(
            "O rotor só recebe energia por indução, e indução exige movimento relativo entre o "
            "campo e o rotor. O escorregamento mede esse atraso. A **região** depende só do "
            "sinal e do tamanho de s: s < 0 gerador (eixo acima da síncrona); s = 0 síncrona, "
            "sem torque; 0 < s < 1 motor; s = 1 rotor parado (partida); s > 1 frenagem por "
            "contracorrente (eixo contra o campo)."
        ),
        equations=(
            Equation(
                "Escorregamento", r"s = \dfrac{n_s - n}{n_s} = 1 - \dfrac{\omega_m}{\omega_s}"
            ),
            Equation("Velocidade do eixo", r"n = (1 - s)\, n_s"),
            Equation(
                "Frequência das correntes do rotor",
                r"f_r = s\, f",
                "60 Hz na partida; poucos hertz em regime.",
            ),
        ),
        code=(
            "motorlab.machines.induction.circuit:slip_from_speed",
            "motorlab.machines.induction.circuit:speed_from_slip",
            "motorlab.machines.induction.circuit:rotor_frequency",
            "motorlab.machines.induction.regions:classify_slip",
        ),
        tests=(
            "test_induction_properties.py::test_slip_example_section_1_6",
            "test_induction_operating_point.py::test_region_sequence_over_a_speed_sweep",
        ),
        limitations=(
            (
                "Logo abaixo de s = 0 o torque já é negativo, mas a potência de entrada ainda "
                "pode ser positiva (a conversão não cobre o cobre do estator): o veredito mostra "
                "'gerador no limite'."
            ),
        ),
        source="Apostila, Tópico 1 (Eqs. 1.5 e 1.6).",
    ),
    Section(
        id="circuito",
        title="3. Circuito equivalente por fase",
        intro=(
            "O motor é tratado como um transformador cujo secundário (o rotor) se move. O ramo "
            "do rotor é a impedância R'₂/s + jX'₂, em paralelo com a reatância de magnetização, "
            "tudo em série com R₁ + jX₁ do estator. A resistência R'₂/s contém, de uma vez, a "
            "perda no rotor e a potência mecânica. **No código**, para evitar a divisão por zero "
            "em s = 0, usa-se a **admitância** do ramo do rotor, que é finita em todo s."
        ),
        equations=(
            Equation(
                "Admitância do ramo do rotor",
                r"Y_2 = \dfrac{s}{R'_2 + j\, s\, X'_2}",
                "Equivale a 1/(R'₂/s + jX'₂); vale 0 em s = 0 (ramo aberto).",
            ),
            Equation("Paralelo com a magnetização", r"Z_{gap} = \dfrac{1}{\dfrac{1}{jX_m} + Y_2}"),
            Equation("Impedância de entrada", r"Z_{in} = R_1 + jX_1 + Z_{gap}"),
            Equation("Corrente do estator", r"\dot I_1 = \dfrac{\dot V_\varphi}{Z_{in}}"),
            Equation("Corrente do rotor (referida)", r"\dot I'_2 = \dot I_1 Z_{gap}\, Y_2"),
            Equation(
                "Potência ativa do circuito",
                r"P_{in,c} = 3\,\mathrm{Re}\!\left(\dot V_\varphi\, \dot I_1^{*}\right)",
            ),
            Equation("Cobre do estator", r"P_{cu1} = 3\,|I_1|^2 R_1"),
            Equation("Potência no entreferro", r"P_{ag} = P_{in,c} - P_{cu1}"),
            Equation(
                "Perda no rotor",
                r"P_{rcl} = s\, P_{ag} = 3\,|I'_2|^2 R'_2",
                "A segunda igualdade é conferida em teste, com a corrente do rotor.",
            ),
            Equation("Potência mecânica convertida", r"P_{conv} = (1 - s)\, P_{ag}"),
            Equation(
                "Torque eletromagnético",
                r"\tau = \dfrac{P_{ag}}{\omega_s} = \dfrac{P_{conv}}{\omega_m}",
            ),
        ),
        code=("motorlab.machines.induction.circuit:solve_point",),
        tests=(
            "test_md1_reference.py::test_table_2_1",
            "test_induction_properties.py::test_rotor_loss_is_slip_times_air_gap_power",
        ),
        assumptions=(
            "Parâmetros constantes (independentes de s, da corrente e da temperatura).",
            (
                "Sem resistência de perdas no ferro dentro do circuito: o ferro entra como "
                "potência fixa nos terminais (seção 5)."
            ),
        ),
        limitations=(
            (
                "Efeito pelicular nas barras do rotor e saturação não são representados: a "
                "partida de rotores de barras profundas sai subestimada (ver seção 11)."
            ),
        ),
        source="Apostila, Tópico 2 (Eqs. 2.1 a 2.3, Fig. 2.1); Chapman, circuito equivalente.",
    ),
    Section(
        id="thevenin",
        title="4. Equivalente de Thévenin, torque × escorregamento e torque máximo",
        intro=(
            "Vistos do ramo do rotor, o estator e a magnetização formam uma fonte V_Th em série "
            "com Z_Th. Isso dá o torque em forma fechada. V_Th e Z_Th são **equivalentes "
            "matemáticos**: não existem como pontos físicos da máquina. O código calcula o "
            "torque por **duas rotas independentes** (resolvendo o circuito e por Thévenin), e "
            "um teste exige que coincidam em todo s."
        ),
        equations=(
            Equation(
                "Tensão equivalente",
                r"\dot V_{Th} = \dot V_\varphi\, \dfrac{jX_m}{R_1 + j(X_1 + X_m)}",
            ),
            Equation(
                "Impedância equivalente",
                r"Z_{Th} = R_{Th} + jX_{Th} = \dfrac{jX_m\,(R_1 + jX_1)}{R_1 + j(X_1 + X_m)}",
            ),
            Equation(
                "Torque × escorregamento (Eq. 2.7)",
                (
                    r"\tau(s) = \dfrac{3\,|V_{Th}|^2\,(R'_2/s)}"
                    r"{\omega_s\left[(R_{Th} + R'_2/s)^2 + (X_{Th} + X'_2)^2\right]}"
                ),
            ),
            Equation(
                "Forma usada no código (multiplicada por s²)",
                (
                    r"\tau(s) = \dfrac{3\,|V_{Th}|^2\, R'_2\, s}"
                    r"{\omega_s\left[(s\,R_{Th} + R'_2)^2 + s^2 (X_{Th} + X'_2)^2\right]}"
                ),
                "Mesma função, mas finita em s = 0.",
            ),
            Equation(
                "Escorregamento do torque máximo",
                r"s_{max} = \dfrac{R'_2}{\sqrt{R_{Th}^2 + (X_{Th} + X'_2)^2}}",
                "Vem da transferência máxima de potência para a carga R'₂/s.",
            ),
            Equation(
                "Torque máximo",
                (
                    r"T_{max} = \dfrac{3\,|V_{Th}|^2}"
                    r"{2\,\omega_s\left[R_{Th} + \sqrt{R_{Th}^2 + (X_{Th} + X'_2)^2}\right]}"
                ),
            ),
            Equation(
                "Resistência do rotor que maximiza o torque de partida",
                r"R'_2 = \sqrt{R_{Th}^2 + (X_{Th} + X'_2)^2}",
            ),
        ),
        code=(
            "motorlab.machines.induction.thevenin:thevenin_equivalent",
            "motorlab.machines.induction.thevenin:thevenin_torque",
            "motorlab.machines.induction.thevenin:max_torque",
        ),
        tests=(
            "test_md1_reference.py::test_max_torque_point",
            "test_induction_properties.py::test_circuit_and_thevenin_torque_agree_for_all_slips",
            "test_induction_properties.py::test_max_torque_independent_of_rotor_resistance",
            "test_induction_properties.py::test_max_torque_scales_with_voltage_squared",
            "test_induction_properties.py::test_starting_torque_peaks_when_r2_equals_source_impedance",
        ),
        assumptions=("Mesmas do circuito equivalente (seção 3).",),
        limitations=(
            (
                "T_max não depende de R'₂, e s_max é proporcional a R'₂: isso só vale com "
                "R'₂ constante."
            ),
        ),
        source="Apostila, Seção 2.4 (Eqs. 2.4 a 2.9, 2.5.1).",
    ),
    Section(
        id="perdas",
        title="5. Perdas, rendimento e fator de potência",
        intro=(
            "O circuito calcula o cobre do estator e do rotor. Três perdas **não** saem do "
            "circuito e são **assumidas**: ferro (potência fixa, como um resistor nos terminais), "
            "atrito e ventilação (potência fixa) e suplementares (fração da potência convertida). "
            "O rendimento só é definido na região motora; fora dela o software mostra um traço."
        ),
        equations=(
            Equation(
                "Corrente de linha",
                r"\dot I_{L} = \dot I_1 + \dfrac{P_{fe}}{3 V_\varphi}",
                "A parte do ferro é real (em fase com a tensão).",
            ),
            Equation("Potência de entrada", r"P_{ent} = P_{in,c} + P_{fe}"),
            Equation("Perda suplementar", r"P_{sup} = k_{sup}\,|P_{conv}|"),
            Equation("Potência no eixo", r"P_{sai} = P_{conv} - P_{fw} - P_{sup}"),
            Equation(
                "Balanço de potência",
                r"P_{ent} = P_{cu1} + P_{fe} + P_{rcl} + P_{fw} + P_{sup} + P_{sai}",
                "Conferido em teste em qualquer escorregamento (também gerador e frenagem).",
            ),
            Equation(
                "Rendimento",
                r"\eta = \dfrac{P_{sai}}{P_{ent}}",
                "Definido se P_ent > 0 e P_sai > 0.",
            ),
            Equation("Fator de potência", r"\cos\varphi = \dfrac{P_{ent}}{3\, V_\varphi\, |I_L|}"),
            Equation(
                "Torque de eixo",
                r"\tau_{eixo} = \dfrac{P_{sai}}{\omega_m}",
                (
                    "O eletromagnético é P_ag/ω_s; o de eixo é menor pelas perdas mecânicas "
                    "e suplementares."
                ),
            ),
            Equation(
                "Rendimento máximo (conceito)",
                r"\eta(P) = \dfrac{P}{P + P_f + k\,P^2} \;\Rightarrow\; k\,P^2 = P_f",
                "Perdas variáveis iguais às fixas. O software acha o máximo numericamente.",
            ),
        ),
        code=(
            "motorlab.machines.induction.losses:balance_at_slip",
            "motorlab.machines.induction.losses:slip_for_output_power",
            "motorlab.machines.induction.losses:peak_efficiency",
        ),
        tests=(
            "test_induction_losses.py::test_figure_4_1_power_flow",
            "test_induction_losses.py::test_table_4_1_partial_load",
            "test_induction_losses.py::test_power_is_conserved_everywhere",
            "test_induction_losses.py::test_efficiency_peaks_at_partial_load",
        ),
        assumptions=(
            "P_fe, P_fw e k_sup são ASSUMIDAS e aparecem rotuladas como tal na interface.",
            "O ferro é fixo (não varia com a tensão nem com a carga).",
        ),
        limitations=(
            (
                "Perdas rotacionais sairiam como diferença de números grandes se calculadas por "
                "balanço: são sensíveis e nunca devem ser lidas como medidas."
            ),
        ),
        source="Apostila, Tópico 4 (Eqs. 4.1 a 4.7); IEEE Std 112; IEC 60034-2-1.",
    ),
    Section(
        id="carga",
        title="6. Carga, ponto de operação, estabilidade e alcançabilidade",
        intro=(
            "O ponto de operação é onde o torque do motor iguala o da carga. Três perguntas, "
            "nesta ordem: o motor **parte**? onde as curvas **se cruzam**? cada cruzamento é "
            "**estável** e **alcançável**? Estabilidade é local e depende da **diferença** das "
            "inclinações, não só do sinal da inclinação do motor. Alcançabilidade exige torque "
            "acelerante positivo em todo o caminho desde o repouso: um cruzamento estável pode "
            "ser inalcançável."
        ),
        equations=(
            Equation("Torque constante", r"\tau_L = \tau_0"),
            Equation(
                "Quadrática (ventilador, bomba)",
                r"\tau_L = \tau_n \left(\dfrac{\omega}{\omega_n}\right)^2",
            ),
            Equation(
                "Bomba com altura estática",
                (
                    r"\tau_L = \tau_{est} + (\tau_n - \tau_{est})"
                    r"\left(\dfrac{\omega}{\omega_n}\right)^2"
                ),
            ),
            Equation(
                "Potência constante",
                r"\tau_L = \dfrac{P}{\max(\omega,\ \omega_{min})}",
                "Limitada abaixo de ω_min, onde a forma 1/ω deixaria de valer.",
            ),
            Equation("Ponto de operação", r"\tau_m(\omega_0) = \tau_L(\omega_0)"),
            Equation(
                "Critério de estabilidade local (Eq. 6.5)",
                (
                    r"\left.\dfrac{d\tau_m}{d\omega}\right|_{\omega_0} < "
                    r"\left.\dfrac{d\tau_L}{d\omega}\right|_{\omega_0}"
                ),
            ),
            Equation(
                "Condição de partida e alcançabilidade",
                r"\tau_m(\omega) > \tau_L(\omega)\quad \forall\, \omega \in [0,\ \omega_0)",
                "Só o primeiro cruzamento (na ordem crescente de velocidade) é alcançável.",
            ),
        ),
        code=(
            "motorlab.core.loads:ConstantTorque",
            "motorlab.core.loads:QuadraticTorque",
            "motorlab.core.loads:StaticHeadPump",
            "motorlab.core.loads:ConstantPower",
            "motorlab.core.operating:analyze_load",
        ),
        tests=(
            "test_load_analysis.py::test_load_profiles_shapes",
            "test_load_analysis.py::test_constant_load_above_starting_torque_does_not_start",
            "test_load_analysis.py::test_fan_starts_and_settles_where_the_apostila_says",
            "test_load_analysis.py::test_stable_crossing_on_the_rising_branch_of_the_motor_curve",
        ),
        assumptions=("As inclinações são obtidas por diferença central numérica.",),
        limitations=("Atrito estático de partida (torque de desprendimento) não está modelado.",),
        source="Apostila, Seções 6.4 e 6.5.",
    ),
    Section(
        id="partida",
        title="7. Partida, dinâmica e energia no rotor",
        intro=(
            "A velocidade evolui pela equação do movimento, integrada numericamente (Runge-Kutta "
            "de 4ª ordem). O torque do motor é o de **regime permanente** (aproximação quase "
            "estática): o pico assimétrico de corrente e o transitório de comutação "
            "estrela→triângulo não aparecem. Cada método de partida é descrito por dois fatores "
            "sobre o circuito de tensão plena: a razão de tensão v e a razão de impedância z. "
            "Como o circuito é linear, a corrente e o torque escalam exatamente."
        ),
        equations=(
            Equation(
                "Equação do movimento",
                r"J\,\dfrac{d\omega}{dt} = \tau_m(\omega, t) - \tau_L(\omega)",
                "J é a inércia total referida ao eixo do motor.",
            ),
            Equation(
                "Tempo de aceleração",
                r"t_{a\to b} = J \int_{\omega_a}^{\omega_b} \dfrac{d\omega}{\tau_m - \tau_L}",
                (
                    "Diverge perto do ponto de operação; por isso o alvo é uma fração da "
                    "velocidade final."
                ),
            ),
            Equation("Corrente de linha do método", r"I = \dfrac{v}{z}\; I_{plena}"),
            Equation("Torque do método", r"\tau = \dfrac{v^2}{z}\; \tau_{plena}"),
            Equation("Partida direta", r"v = 1,\; z = 1"),
            Equation(
                "Soft-starter com tensão k",
                r"v = k,\; z = 1 \;\Rightarrow\; I \propto k,\; \tau \propto k^2",
            ),
            Equation(
                "Soft-starter com rampa",
                r"k(t) = k_0 + (1 - k_0)\,\min\!\left(\dfrac{t}{T},\ 1\right)",
            ),
            Equation(
                "Estrela–triângulo",
                (
                    r"v = 1,\; z = 3 \;\Rightarrow\; "
                    r"I = \dfrac{I_\Delta}{3},\; \tau = \dfrac{\tau_\Delta}{3}"
                ),
                "No triângulo, volta a v = 1 e z = 1 na velocidade de comutação.",
            ),
            Equation("Energia dissipada no rotor", r"E_{rotor} = \int s\,\tau_m\,\omega_s\; dt"),
            Equation(
                "Energia no rotor sem carga",
                r"E_{rotor} = \tfrac{1}{2}\, J\, \omega_s^2\,\left(1 - s_f^2\right)",
                "Independe da forma da curva de torque; com s_f → 0 vale ½Jω_s².",
            ),
        ),
        code=(
            "motorlab.core.mechanics:simulate_acceleration",
            "motorlab.machines.induction.starting:StartingMethod.factors",
            "motorlab.machines.induction.starting:starting_summary",
            "motorlab.machines.induction.starting:simulate_start",
        ),
        tests=(
            "test_starting.py::test_table_6_1",
            "test_starting.py::test_fan_acceleration_times",
            "test_starting.py::test_acceleration_time_is_proportional_to_inertia",
            "test_starting.py::test_rotor_energy_without_load_is_half_j_omega_squared",
            "test_starting.py::test_same_torque_as_star_delta_but_more_line_current_with_soft_starter",
        ),
        assumptions=(
            "Inércia constante; eixo rígido; tensão da rede constante durante a partida.",
        ),
        limitations=(
            "Sem transitórios eletromagnéticos (modelo dq, versão futura).",
            "O inversor de frequência não é modelado como método de partida.",
        ),
        source="Apostila, Tópicos 6 e 7 (Eqs. 6.1 a 6.3, 7.1).",
    ),
    Section(
        id="ensaios",
        title="8. Parâmetros a partir de ensaios",
        intro=(
            "Os parâmetros do circuito não são lidos em nenhum instrumento: são **inferidos** de "
            "ensaios nos terminais, com hipóteses. R₁ é o único quase direto. O ensaio de rotor "
            "bloqueado entrega a **soma** X₁ + X'₂; a **divisão** não é medida e vem de uma "
            "regra empírica por classe de projeto (assumida e rotulada)."
        ),
        equations=(
            Equation(
                "R₁ a partir da resistência entre bornes",
                (
                    r"R_1 = \dfrac{R_{borne}}{2}\ (\mathrm{Y}),\qquad "
                    r"R_1 = \dfrac{3}{2}\,R_{borne}\ (\Delta)"
                ),
            ),
            Equation(
                "Correção de temperatura",
                r"R(T_2) = R(T_1)\,\dfrac{k + T_2}{k + T_1}",
                "k do cobre ≈ 234,5 a 235 °C, conforme a norma; o k usado fica registrado.",
            ),
            Equation(
                "Reatância a vazio",
                (
                    r"S_0 = \sqrt{3}\, V_L I_0,\quad "
                    r"Q_0 = \sqrt{S_0^2 - P_0^2},\quad "
                    r"X_0 = \dfrac{Q_0}{3 I_0^2} \approx X_1 + X_m"
                ),
            ),
            Equation(
                "Perdas rotacionais a vazio",
                r"P_0 - 3 I_0^2 R_1 = P_{fe} + P_{fw}",
                (
                    "Separadas por regressão linear contra V²: o intercepto é P_fw; "
                    "a inclinação × V_n² é P_fe."
                ),
            ),
            Equation(
                "Rotor bloqueado",
                (
                    r"R_{RB} = \dfrac{P}{3 I^2},\quad "
                    r"|Z| = \dfrac{V_\varphi}{I},\quad "
                    r"X_{RB} = \sqrt{|Z|^2 - R_{RB}^2}"
                ),
            ),
            Equation(
                "Frequência reduzida",
                r"X_{nominal} = X_{ensaio}\,\dfrac{f_{nominal}}{f_{ensaio}}",
                "R não muda.",
            ),
            Equation(
                "Divisão das dispersões (assumida)",
                r"X_1 = \alpha\, X_{RB},\qquad X'_2 = (1 - \alpha)\, X_{RB}",
                (
                    "α = 0,5 (A, D, rotor bobinado), 0,4 (B), 0,3 (C): regra do Chapman; "
                    "conferir na edição adotada."
                ),
            ),
            Equation("Magnetização", r"X_m = X_0 - X_1"),
            Equation(
                "Resistência do rotor",
                r"R'_2 = (R_{RB} - R_1)\left(\dfrac{X'_2 + X_m}{X_m}\right)^2",
                "Corrige o viés de ignorar X_m em paralelo (cerca de −7,6 % no MD-1).",
            ),
        ),
        code=(
            "motorlab.machines.induction.estimation.from_tests:stator_resistance_from_dc",
            "motorlab.machines.induction.estimation.from_tests:no_load_reactance",
            "motorlab.machines.induction.estimation.from_tests:separate_no_load_losses",
            "motorlab.machines.induction.estimation.from_tests:locked_rotor_impedance",
            "motorlab.machines.induction.estimation.from_tests:estimate_from_tests",
            "motorlab.core.provenance:Origin",
            "motorlab.core.provenance:ProcedureRecord",
        ),
        tests=(
            "test_bench_tests.py::test_dc_resistance_star_and_delta",
            "test_bench_tests.py::test_locked_rotor_matches_the_apostila_example",
            "test_bench_tests.py::test_no_load_reactance_matches_the_apostila_example",
            "test_bench_tests.py::test_loss_separation_recovers_iron_and_friction_windage",
            "test_bench_tests.py::test_r2_correction_removes_the_bias_of_ignoring_xm",
            "test_bench_tests.py::test_xm_error_grows_with_no_load_slip",
        ),
        assumptions=(
            "X_m ≫ X'₂; ramo do rotor aberto a vazio; sem saturação nem efeito pelicular.",
        ),
        limitations=(
            (
                "O erro em X_m cresce com o escorregamento a vazio (ramo do rotor tratado "
                "como aberto)."
            ),
            "A separação de perdas é um procedimento, não uma medida: exige curva ≈ linear em V².",
        ),
        source="Apostila, Tópico 3 (Eqs. 3.1 a 3.6); IEEE Std 112.",
    ),
    Section(
        id="estimador",
        title="9. Estimador a partir de placa e catálogo (7a, fórmulas fechadas)",
        intro=(
            "Sem ensaios, o software estima os parâmetros dos dados de placa e de catálogo. São "
            "cinco incógnitas e mais de uma solução possível, então cada escolha é explícita e "
            "registrada: a origem de R₁, o método das perdas suplementares, a divisão X₁/X'₂ e "
            "a repartição ferro/atrito. O ponto nominal (escorregamento, corrente, rendimento) é "
            "reproduzido **por construção**; os demais dados do catálogo viram **resíduos**, "
            "mostrados sem retoque."
        ),
        equations=(
            Equation(
                "Escorregamento nominal e potência de entrada",
                r"s_n = \dfrac{n_s - n_n}{n_s},\qquad P_{ent} = \dfrac{P_n}{\eta}",
            ),
            Equation(
                "Fasor da corrente de linha",
                (
                    r"I_{at} = \dfrac{P_{ent}}{\sqrt{3}\,V_L},\quad "
                    r"I_{re} = \sqrt{I_n^2 - I_{at}^2},\quad "
                    r"\dot I_L = I_{at} - j I_{re}"
                ),
                "Usa o rendimento e o módulo da corrente; o cos φ do catálogo vira resíduo.",
            ),
            Equation(
                "R₁ por parcela assumida das perdas",
                r"R_1 = \dfrac{\text{parcela}\,(P_{ent} - P_n)}{3\, I_n^2}",
            ),
            Equation(
                "R₁ pela partida",
                (
                    r"Z_{LR} = \dfrac{V_\varphi}{I_p},\quad "
                    r"R_{LR} = Z_{LR}\cos\varphi_p,\quad "
                    r"R'_{2,p} = \dfrac{\tau_p\,\omega_s}{3 I_p^2},\quad "
                    r"R_1 = R_{LR} - R'_{2,p}"
                ),
                "τ_p = (Cp/Cn)·P_n/ω_n. Tende a superestimar R₁ em rotor de barras profundas.",
            ),
            Equation(
                "Reatância de rotor bloqueado",
                r"X_{LR} = \sqrt{Z_{LR}^2 - R_{LR}^2},\qquad X_1 = \alpha\, X_{LR}",
            ),
            Equation(
                "Balanço para as perdas rotacionais",
                (
                    r"P_{rot} = \dfrac{P_{ent} - P_{cu1} - \dfrac{P_n + P_{sup}}{1 - s_n}}"
                    r"{\varphi + \dfrac{1 - \varphi}{1 - s_n}},\quad "
                    r"P_{fe} = \varphi P_{rot},\quad P_{fw} = (1-\varphi)P_{rot}"
                ),
                (
                    "φ = parcela de ferro (padrão assumido: 0,6). Diferença de números grandes: "
                    "sensível a R₁ e a P_sup."
                ),
            ),
            Equation(
                "Suplementares atribuídas, IEC 60034-2-1",
                (
                    r"P_{sup} = P_{ent}\left[0{,}025 - 0{,}005\,\log_{10}\!"
                    r"\left(\dfrac{P_n}{1\,\mathrm{kW}}\right)\right]"
                ),
                (
                    "Para 1 kW < P_n < 10 000 kW; 2,5 % até 1 kW. Sobre a potência de ENTRADA. "
                    "Conferir na edição."
                ),
            ),
            Equation(
                "Suplementares assumidas, IEEE Std 112",
                (
                    r"P_{sup} = 1{,}8\,\%\ P_n\ (\le 90\,\mathrm{kW}),\ "
                    r"1{,}5\,\%\ (\le 375\,\mathrm{kW}),\ "
                    r"1{,}2\,\%\ (\le 1850\,\mathrm{kW}),\ 0{,}9\,\%\ \text{acima}"
                ),
                "Sobre a potência de SAÍDA. Conferir na edição.",
            ),
            Equation(
                "Corrente a vazio → X₀",
                (
                    r"\left|\dfrac{V_\varphi}{R_1 + jX_0} + \dfrac{P_{fe}}{3 V_\varphi}\right|"
                    r" = I_0,\qquad X_m = X_0 - X_1"
                ),
                "Resolvida por bisseção.",
            ),
            Equation(
                "Divisão do ramo do rotor no ponto nominal",
                (
                    r"\dot V_{gap} = \dot V_\varphi - \dot I_1 (R_1 + jX_1),\quad "
                    r"\dot I'_2 = \dot I_1 - \dfrac{\dot V_{gap}}{jX_m},\quad "
                    r"Z_2 = \dfrac{\dot V_{gap}}{\dot I'_2} = \dfrac{R'_2}{s_n} + jX'_2"
                ),
                "Portanto R'₂ = s_n·Re(Z₂) e X'₂ = Im(Z₂).",
            ),
        ),
        code=(
            "motorlab.machines.induction.estimation.from_catalog:estimate_from_catalog",
            "motorlab.machines.induction.estimation.from_catalog:evaluate_fit",
            "motorlab.machines.induction.estimation.assumptions:stray_loss_iec_assigned",
            "motorlab.machines.induction.estimation.assumptions:stray_loss_ieee112_assumed",
            "motorlab.machines.induction.estimation.assumptions:x1_fraction_for_class",
        ),
        tests=(
            "test_from_catalog.py::test_round_trip_recovers_the_md1_parameters",
            "test_from_catalog.py::test_nominal_point_is_reproduced_by_construction",
            "test_from_catalog.py::test_stray_loss_bands_of_the_two_standards",
            (
                "test_from_catalog.py::"
                "test_real_motor_7_5_kw_reproduces_nominal_and_no_load_but_not_the_start"
            ),
            (
                "test_from_catalog.py::"
                "test_start_route_overestimates_r1_on_a_deep_bar_motor_and_fits_partial_load_worse"
            ),
        ),
        assumptions=(
            (
                "Divisão X₁/X'₂ por classe de projeto; repartição ferro/atrito; método das perdas "
                "suplementares; origem de R₁ (medida, parcela assumida ou partida): todas "
                "rotuladas como assumidas ou inferidas."
            ),
        ),
        limitations=(
            (
                "Perdas rotacionais obtidas por diferença: informadas, nunca apresentadas "
                "como medidas."
            ),
            (
                "Com parâmetros constantes, a partida de motores categoria N não é reproduzida "
                "(ver seção 11)."
            ),
        ),
        source=(
            "Apostila, Tópicos 2 a 4; Chapman (divisão de reatâncias); IEEE Std 112; IEC 60034-2-1."
        ),
    ),
    Section(
        id="refino",
        title="10. Refino por mínimos quadrados (7b) e incerteza",
        intro=(
            "A estimativa fechada é refinada ajustando R₁ (se não for medida), X₁ + X'₂, X_m, "
            "R'₂ e as perdas rotacionais a todos os dados do catálogo, com **pesos**: ponto "
            "nominal e corrente a vazio pesam 15; cargas parciais e Cmáx/Cn, 4; partida, 1. A "
            "divisão X₁/X'₂, a repartição ferro/atrito e a fração de suplementares ficam como "
            "suposições. A **perda robusta** impede que o erro estrutural da partida (dezenas de "
            "por cento) arraste o ajuste da região nominal."
        ),
        equations=(
            Equation(
                "Resíduo ponderado",
                r"r_i = w_i\left(\dfrac{m_i}{c_i} - 1\right)",
                "m_i = valor do modelo, c_i = valor do catálogo, w_i = peso.",
            ),
            Equation(
                "Função de custo robusta (soft-L1)",
                (
                    r"\min_\theta \sum_i \rho(r_i),\qquad "
                    r"\rho(r) = 2 f^2\left(\sqrt{1 + (r/f)^2} - 1\right),\quad f = 0{,}1"
                ),
                "Quadrática para resíduos pequenos, linear para grandes.",
            ),
            Equation(
                "Custo reportado",
                r"C = \sum_i r_i^2",
                "Soma simples dos quadrados, para comparar 7a e 7b.",
            ),
            Equation(
                "Partidas aleatórias",
                r"\theta^{(k)} = \theta_0\, e^{u},\quad u \sim \mathcal{U}(-0{,}25,\ 0{,}25)",
                "A dispersão entre soluções de custo quase igual mede o quão plano é o mínimo.",
            ),
            Equation(
                "Sensibilidade ao catálogo",
                r"c_i \to c_i\,(1 + \epsilon),\quad \epsilon \sim \mathcal{U}(-0{,}01,\ 0{,}01)",
                "O desvio relativo de cada parâmetro nesse teste é a incerteza informada.",
            ),
        ),
        code=(
            "motorlab.machines.induction.estimation.refine:refine_from_catalog",
            "motorlab.machines.induction.estimation.refine:fast_point",
        ),
        tests=(
            "test_refine.py::test_fast_model_matches_the_library_at_random_points",
            "test_refine.py::test_refinement_improves_the_cost_and_keeps_the_nominal_region",
            (
                "test_refine.py::"
                "test_uncertainty_says_r1_is_poorly_determined_and_xm_well_determined"
            ),
            "test_refine.py::test_zero_weights_make_the_start_informational_only",
        ),
        assumptions=("Limites dos parâmetros: de 0,2 a 5 vezes o valor da estimativa inicial.",),
        limitations=(
            (
                "Não são intervalos de confiança estatísticos: são dispersão entre partidas e "
                "sensibilidade a ±1 %."
            ),
            (
                "R₁ é mal determinada pelos dados (varia ~12 % com ±1 % no catálogo); "
                "X_m, bem determinada (~0,6 %)."
            ),
        ),
        source="Método de mínimos quadrados não lineares (scipy.optimize.least_squares).",
    ),
    Section(
        id="dupla_gaiola",
        title="Dupla gaiola e efeito pelicular",
        intro=(
            "O modelo de gaiola simples (R'₂ constante) costuma errar a partida em motores reais "
            "de barra profunda ou dupla gaiola (como WEG W22) devido ao **efeito pelicular**: "
            "em alta frequência rotórica na partida (s -> 1, f_r ≈ f₁), a corrente se concentra "
            "na gaiola externa (maior resistência R_o, menor dispersão X_o); em regime nominal "
            "(s << 1, f_r ≈ 1–3 Hz), distribui-se para a gaiola interna (menor resistência R_i, "
            "maior dispersão X_i). O estimador **7d** modela esses dois ramos em paralelo."
        ),
        equations=(
            Equation("Frequência rotórica", r"f_r = s \cdot f_1"),
            Equation(
                "Gaiola externa (partida)",
                r"Z_o(s) = \dfrac{R_o}{s} + j X_o",
                "Ramo de maior resistência e menor reatância de dispersão.",
            ),
            Equation(
                "Gaiola interna (regime)",
                r"Z_i(s) = \dfrac{R_i}{s} + j X_i",
                "Ramo de menor resistência e maior reatância de dispersão.",
            ),
            Equation(
                "Equivalente em paralelo",
                (
                    r"Z_{2,\text{eq}}(s) = "
                    r"\left( \dfrac{1}{Z_o(s)} + \dfrac{1}{Z_i(s)} \right)^{-1}"
                    r" = \dfrac{Z_o(s)\, Z_i(s)}{Z_o(s) + Z_i(s)}"
                ),
            ),
        ),
        code=(
            "motorlab.machines.induction.estimation.double_cage_7d:estimate_double_cage_7d",
            "motorlab.machines.induction.rotor:DoubleCage",
        ),
        tests=(
            "tests/test_double_cage_7d.py",
            "tests/test_rotor_double_cage.py",
        ),
        assumptions=(
            "Regime permanente senoidal equilibrado na frequência fundamental.",
            "Dois ramos rotóricos em paralelo representando o efeito pelicular.",
        ),
        limitations=(
            (
                "Subdeterminação: sem pontos de vale (C_mín/s_mín) ou curva completa de catálogo, "
                "o ajuste 7d é exploratório."
            ),
            (
                "Não misture métricas de dois modelos diferentes (gaiola simples e dupla gaiola) "
                "em um mesmo resultado híbrido."
            ),
        ),
        source="Estimador 7d (double_cage_7d.py) — modelo de dupla gaiola em paralelo.",
    ),
    Section(
        id="limites",
        title="11. O que o modelo não faz (e o que isso significa)",
        intro=(
            "A v1 usa **parâmetros constantes**. Num motor de barras profundas (categoria N, "
            "projeto B), a resistência efetiva do rotor é maior na partida do que em operação: o "
            "**efeito pelicular**. O modelo ajustado à operação nominal então subestima a "
            "partida. No WEG W22 de 7,5 kW, o modelo prevê Cp/Cn cerca de 67 % abaixo do catálogo "
            "e a corrente de partida cerca de 28 % abaixo, enquanto o ponto nominal e o torque "
            "máximo ficam a poucos por cento. **Esse erro é mostrado, não corrigido.** A versão "
            "2 tratará a impedância do rotor como função do escorregamento."
        ),
        equations=(
            Equation(
                "Efeito pelicular (profundidade de penetração)",
                r"\delta = \sqrt{\dfrac{\rho}{\pi\, f_r\, \mu_0}}",
                (
                    "f_r = s·f: alta na partida, baixa em regime. Fator de correção de uma barra "
                    "retangular com ξ = h/δ: K_r = ξ (sinh 2ξ + sin 2ξ)/(cosh 2ξ − cos 2ξ). "
                    "Não implementado na v1."
                ),
            ),
        ),
        code=("motorlab.validation.references_weg:WEG_11407291",),
        tests=(
            (
                "test_catalog_reference.py::"
                "test_constant_parameter_model_cannot_reach_the_catalog_start_torque"
            ),
        ),
        limitations=(
            (
                "Sem efeito pelicular, saturação, variação com a temperatura, harmônicos "
                "e transitórios."
            ),
            "Sem operação V/f nem inversor de frequência.",
            "Dados de catálogo são valores médios sujeitos às tolerâncias da norma do fabricante.",
        ),
        source="Apostila, Tópico 5; folha de dados oficial WEG 11407291.",
    ),
    Section(
        id="auditoria",
        title="12. Como auditar este software",
        intro=(
            "Cada equação acima tem um objeto de código e testes citados. Para conferir:\n\n"
            "```\npytest -q            # roda todos os testes de referência e de propriedade\n"
            "ruff check .         # estilo\n```\n\n"
            "**Fontes de referência:** (1) o motor didático MD-1 da apostila, com números "
            "conferidos numericamente antes de virar teste; (2) a folha de dados oficial da WEG "
            "(código 11407291); (3) um motor de 5,5 kW (código 11407736) com dados de distribuidor "
            "e faixas onde as revisões divergem. **Origem das grandezas:** *medida* (lida de "
            "instrumento), *inferida* (obtida de medidas por um modelo), *assumida* (regra "
            "empírica ou valor padrão) e *calculada* (fórmula sobre outras grandezas). Quando "
            "falta um critério, o relatório diz *não verificado* em vez de aprovar."
        ),
        code=(
            "motorlab.validation.references:MD1",
            "motorlab.core.provenance:Quantity",
            "motorlab.report.report:build_report",
        ),
        tests=("test_report.py::test_report_does_not_invent_criteria",),
        limitations=(
            (
                "Nenhum valor de norma está embutido sem rótulo de 'assumida' e fonte; "
                "confira a edição vigente."
            ),
        ),
    ),
)
