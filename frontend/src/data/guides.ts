export interface GuideEquation {
  label: string;
  latex: string;
  note?: string;
}

export interface PageGuideConfig {
  howToUse: string[];
  sectionIds: string[];
  extraNotes?: { title: string; body: string; equations?: GuideEquation[] }[];
}

export const PAGE_GUIDES: Record<string, PageGuideConfig> = {
  motor: {
    howToUse: [
      "1. Escolha primeiro um preset no topo (WEG W22 ou uma máquina personalizada criada pelo botão 'Nova máquina').",
      "2. Selecione apenas UMA fonte de parâmetros: 'Digitar valores' (se você já tem R₁, X₁, Xₘ, R'₂ e X'₂), 'Calcular a partir de ensaios' (dados de laboratório IEEE Std 112) ou 'Estimar a partir de placa / catálogo'.",
      "3. Na aba de catálogo, ao clicar em 'Estimar e aplicar parâmetros', os dois modelos (Gaiola simples e Dupla gaiola 7d) são avaliados e exibidos lado a lado. Escolha explicitamente UM único modelo ativo para usar na simulação — nunca misture métricas de modelos diferentes.",
      "4. Na tabela de comparação com a placa, use as cores da coluna Erro (%): regra geral de catálogo ≤ 5% (verde), 5–10% (âmbar), > 10% (vermelho); para rendimento (η) e rotação nominal (n), a tolerância é mais rígida: ≤ 1% (verde), 1–2% (âmbar), > 2% (vermelho).",
      "5. Nunca misture dados de placa de dois motores diferentes e observe sempre o selo ao lado de cada parâmetro: Medida, Calculada, Inferida ou Assumida.",
    ],
    sectionIds: ["convencoes", "ensaios", "estimador", "refino", "dupla_gaiola"],
  },
  simulacao: {
    howToUse: [
      "1. Use o slider de velocidade (ou os botões rápidos Partida, Nominal, Tₘáₓ e Síncrona) para explorar o comportamento do motor em qualquer rotação.",
      "2. Leia o banner de resumo para ver imediatamente se a máquina atua como Motor, Gerador ou em Frenagem por contracorrente.",
      "3. Escolha o perfil da carga (constante, quadrática, bomba com altura estática ou potência constante) para visualizar o cruzamento estável no gráfico Torque × Velocidade.",
      "4. Use o botão 'Relatório / Imprimir' no topo para gerar uma versão pronta para salvar em PDF ou baixar em Markdown.",
    ],
    sectionIds: ["escorregamento", "circuito", "thevenin", "perdas", "carga"],
  },
  partida: {
    howToUse: [
      "1. Defina o tipo de carga, o torque nominal, a inércia total do eixo (J) e os dados do alimentador (reatância do transformador).",
      "2. Preencha os limites térmicos do motor (corrente nominal, corrente de rotor bloqueado e tempo máximo suportado a quente).",
      "3. Clique em 'Comparar partidas e verificar limites' para avaliar simultaneamente Partida Direta, Estrela–Triângulo, Autotransformador e Soft-starter.",
      "4. Quando um método aparecer como REPROVADO, confira na coluna 'Motivo' qual limite foi ultrapassado (energia I²t ou energia térmica no rotor).",
    ],
    sectionIds: ["partida", "limites"],
  },
  lab: {
    howToUse: [
      "1. Transitório dq (5ª ordem) — Partida direta (DOL): o pico inicial de corrente na forma de onda iₐ(t) ultrapassa bastante o Ip fasorial porque a rede alternada impõe uma componente contínua (DC) assimétrica necessária para preservar a continuidade do fluxo magnético no instante t = 0. Quanto mais próximo de zero estiver o ângulo da tensão no fechamento da chave, maior a assimetria DC e maior o pico nos primeiros ciclos.",
      "2. Transitório dq (5ª ordem) — Estrela–Triângulo (Y–Δ): o patamar plano em 0 A representa o tempo morto de 50 ms em que os contatores estão abertos (motor desconectado da rede). Durante esse intervalo, o fluxo magnético do rotor continua girando e decaindo exponencialmente, gerando uma tensão residual interna. No instante do religamento em triângulo, se essa tensão residual estiver defasada em relação à rede, o pico de corrente e de conjugado pode superar até mesmo o da partida direta.",
      "3. Acionamento V/f (inversor) — Região abaixo da frequência nominal (f ≤ fₙ): acompanhe o gráfico de Tensão de linha (V) subindo linearmente junto com a frequência enquanto o gráfico de Torque máximo (N·m) permanece aproximadamente constante (fluxo nominal mantido).",
      "4. Acionamento V/f (inversor) — Boost de tensão em baixa frequência: use o controle 'Boost de tensão (%)' para elevar a tensão aplicada em rotações baixas e compensar a queda ôhmica no estator (R₁·I₁), recuperando torque de partida quando a reatância X₁ é pequena.",
      "5. Acionamento V/f (inversor) — Região acima da frequência nominal (f > fₙ): como a tensão fica travada no limite da rede (V = Vₙ), o aumento de frequência provoca enfraquecimento de campo (Φ ∝ V/f cai) e redução acentuada do torque máximo disponível no eixo.",
      "6. Saturação magnética Xₘ(Iₘ): compare a curva pontilhada linear (sem saturação) com a curva sólida saturada (núcleo real). Abaixo da corrente de joelho I_sat, as duas curvas quase coincidem; acima de I_sat, o aço silício entra em saturação, Xₘ cai rapidamente e a corrente a vazio I₀ cresce de forma desproporcional mesmo com pequenos aumentos de tensão.",
    ],
    sectionIds: ["circuito", "limites"],
    extraNotes: [
      {
        title: "Modelo transitório dq de 5ª ordem",
        body: "O modelo fasorial de regime permanente assume corrente puramente senoidal, fluxo estacionário e velocidade constante durante cada ciclo — por isso não captura a assimetria DC da partida direta nem a tensão residual defasada no religamento Y–Δ. O modelo dq integra simultaneamente as 5 equações diferenciais no referencial estacionário (fluxos de estator, fluxos de rotor e velocidade mecânica):",
        equations: [
          {
            label: "Equações de tensão no estator e no rotor (referencial estacionário dq)",
            latex:
              "v_{ds} = R_1 i_{ds} + \\frac{d\\lambda_{ds}}{dt}, \\quad v_{qs} = R_1 i_{qs} + \\frac{d\\lambda_{qs}}{dt}",
          },
          {
            label: "Tensão no rotor em gaiola (curto-circuitado)",
            latex:
              "0 = R'_2 i_{dr} + \\frac{d\\lambda_{dr}}{dt} + \\omega_r \\lambda_{qr}, \\quad 0 = R'_2 i_{qr} + \\frac{d\\lambda_{qr}}{dt} - \\omega_r \\lambda_{dr}",
          },
          {
            label: "Relações fluxo–corrente",
            latex:
              "\\lambda_{ds} = L_s i_{ds} + L_m i_{dr}, \\quad \\lambda_{dr} = L'_r i_{dr} + L_m i_{ds}",
            note: "Equações análogas valem para o eixo q, com L_s = L_1 + L_m e L'_r = L'_2 + L_m.",
          },
          {
            label: "Conjugado eletromagnético e equação mecânica",
            latex:
              "T_{em} = \\frac{3}{2} \\frac{p}{2} (\\lambda_{ds} i_{qs} - \\lambda_{qs} i_{ds}), \\quad J \\frac{d\\omega_m}{dt} = T_{em} - T_{carga} - T_{rot}",
          },
        ],
      },
      {
        title: "Controle escalar V/f (inversor de frequência)",
        body: "Na região de torque constante (f ≤ fₙ), o inversor aplica uma lei linear com boost percentual b para compensar a queda ôhmica R₁·I₁ em baixa frequência. Acima da frequência nominal (f > fₙ), a tensão é travada em Vₙ, reduzindo o fluxo magnético proporcionalmente a V/f (enfraquecimento de campo) e escalando todas as reatâncias por α = f/fₙ:",
        equations: [
          {
            label: "Lei de tensão de linha com boost e teto nominal",
            latex:
              "V(f) = \\begin{cases} V_n \\left[ b + (1 - b)\\frac{f}{f_n} \\right], & f < f_n \\\\ V_n, & f \\ge f_n \\end{cases}",
            note: "Onde b = boost(%) / 100. Acima de fₙ, a tensão permanece limitada a Vₙ.",
          },
          {
            label: "Fluxo relativo aproximado",
            latex: "\\Phi_{\\text{pu}}(f) \\approx \\frac{V(f)/V_n}{f/f_n} \\propto \\frac{V}{f}",
            note: "Quando f > fₙ, Φ_pu cai como fₙ/f, causando a queda do torque máximo na região de enfraquecimento de campo.",
          },
        ],
      },
      {
        title: "Saturação magnética da reatância de magnetização Xₘ(Iₘ)",
        body: "À medida que a corrente de magnetização Iₘ ultrapassa a corrente de joelho I_sat, a permeabilidade efetiva do aço silício diminui. Isso reduz a reatância Xₘ e faz a corrente a vazio I₀ crescer mais rápido que a reta linear prevista pelo circuito equivalente com parâmetros fixos:",
        equations: [
          {
            label: "Modelo de saturação com joelho I_sat",
            latex:
              "X_m(I_m) = \\frac{X_{m,\\text{unsat}}}{\\left[1 + (I_m / I_{\\text{sat}})^k\\right]^{1/k}}",
            note: "Abaixo de I_sat, Xₘ permanece próximo do valor não saturado; acima do joelho, Xₘ cai progressivamente e eleva I₀ em regime a vazio.",
          },
        ],
      },
    ],
  },
  engcalc: {
    howToUse: [
      "1. Clique em 'Gerar pacote de dados (SI)' para exportar o motor atual e os 4 cenários de partida no formato padronizado exigido pelo EngCalc v1.",
      "2. Confira o resumo legível logo acima do código JSON para validar tensão, frequência, corrente nominal e status térmico de cada cenário.",
      "3. Clique em 'Baixar JSON' para salvar o arquivo e importá-lo diretamente no projeto EngCalc.",
    ],
    sectionIds: ["auditoria"],
    extraNotes: [
      {
        title: "O que significa cada bloco do JSON",
        body: "schema identifica a versão do contrato (motorlab.engcalc_contract.v1). Cada grandeza carrega value (número em SI), unit (unidade), origin (de onde veio: catálogo, estimativa ou usuário), status e confidence. Em scenarios ficam o tempo de partida, pico de corrente, queda de tensão, I²t, status térmico e a curva I(t).",
      },
    ],
  },
};
