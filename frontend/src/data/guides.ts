export interface PageGuideConfig {
  howToUse: string[];
  sectionIds: string[];
  extraNotes?: { title: string; body: string }[];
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
      "1. Transitório dq (5ª ordem): analisa o pico assimétrico real nos primeiros ciclos da partida direta e o pico de religamento causado pelo tempo morto na comutação Estrela–Triângulo.",
      "2. Acionamento V/f (inversor): varre a frequência de 5 a 120 Hz. Use o 'Boost de tensão (%)' para recuperar o torque em baixas rotações e observe a perda de torque acima da frequência nominal (enfraquecimento de campo).",
      "3. Saturação magnética Xₘ(Iₘ): compara a corrente a vazio linear com a corrente saturada quando a tensão de alimentação sobe acima da nominal.",
    ],
    sectionIds: ["circuito", "limites"],
    extraNotes: [
      {
        title: "Sobre o modelo transitório dq",
        body: "O modelo fasorial de regime permanente ignora o fluxo magnético residual e a assimetria inicial da corrente. O modelo dq integra as 5 equações diferenciais (fluxos estatóricos, fluxos rotóricos e velocidade mecânica) para revelar os picos reais de corrente e conjugado na partida e no religamento Y→Δ.",
      },
      {
        title: "Sobre o controle escalar V/f e saturação",
        body: "Mantendo a razão tensão/frequência (V/f) constante até a frequência nominal, o fluxo magnético permanece aproximadamente constante. Acima dela, a tensão fica limitada à nominal e o fluxo cai (Φ ∝ fₙ/f). A saturação magnética reduz Xₘ quando a corrente magnetizante cresce.",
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
