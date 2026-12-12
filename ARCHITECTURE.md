# MotorLab — ARCHITECTURE (rascunho v0.1, escopo v1)

> Fonte da verdade do projeto. Qualquer pessoa ou assistente deve ler este arquivo antes de alterar código.
> Fonte teórica: *MotorLab — Fundamentos teóricos* (apostila do Italo, dez/2026), citada abaixo como "Apostila".
> Status: rascunho para revisão. Itens marcados **[ABERTO]** dependem de decisão do Italo.

## 1. Propósito

Laboratório de máquinas elétricas em Python. A partir de dados de placa, catálogo ou ensaios, estima o circuito equivalente e calcula o comportamento do motor: curvas, perdas, rendimento, fator de potência, partida e ponto de operação. Cada resultado diz se vem de medida, inferência ou suposição.

**Primeira máquina:** motor de indução trifásico de gaiola.
**Futuras (fora da v1):** síncrono (rotor bobinado e PMSM), linear, relutância chaveada, de passo.

## 2. Escopo da v1

Requisitos rastreáveis à Apostila (A = comentário em azul do Italo; B = extraído do texto).

| Bloco | Requisitos |
|---|---|
| Grandezas básicas | A1 velocidades e polos (calcular o que a placa não traz), A2 escorregamento, A3 frequência do rotor |
| Região de operação | A4 motor / gerador / frenagem para a velocidade informada |
| Potência e torque | A5 Prcl = s·Pag, Pconv, τ = Pag/ωs; A6 curva τ×s; A7 marcar τ no ponto e T_max na curva |
| Rastreabilidade | A8 medida/inferida/assumida; metadados do ensaio (método, norma e edição, temperatura de referência, V e f) |
| Perdas e eficiência | A9 perdas separadas; A11 η e FP no ponto de operação; B5 balanço completo; B6 curvas η e cos φ × carga |
| Catálogo | A10 classe de projeto, classe IE, Ip/In, Cp/Cn, Cmáx/Cn exibidos como dados informados (nunca inferidos de uma letra) |
| Parâmetros | B1–B4 (ensaios e Thévenin) e o **estimador a partir de placa/catálogo** (seção 6) |
| Partida e carga | B8 métodos de partida; B9 perfis de carga e cruzamento; B10 estabilidade e alcançabilidade; B11 tempo de aceleração |

**Fora da v1:** limitações do modelo simples (pelicular, saturação, V/f, temperatura, Kr/Kx), proteção e curvas I×t (B12–B14), modelo dinâmico dq, motor síncrono e demais máquinas.

## 3. Convenções (valem para todo o código)

- Unidades internas em **SI**. rpm, CV e kW só aparecem na entrada e na saída (conversão em um único módulo).
- Grandezas de circuito **por fase**, ligação estrela equivalente: Vφ = V_linha/√3. Fasores em valor eficaz.
- Rotor referido ao estator (R'2, X'2). Reatâncias na frequência nominal.
- Escorregamento s = (ns − n)/ns. **Velocidade negativa é permitida** (s > 1: frenagem por contracorrente).
- Convenção de motor: potência elétrica absorvida positiva; torque positivo no sentido do campo girante.
- Todo resultado de torque diz se é **eletromagnético** (Pag/ωs) ou **de eixo** (Psai/ωm).
- Perdas no ferro, atrito/ventilação e suplementares são **assumidas** por padrão e sempre rotuladas assim.

## 4. Princípios de arquitetura

1. **O núcleo trabalha sempre com `ParametrosCircuito`** (R1, X1, Xm, R'2, X'2 e opcional Rc). Usuário, ensaios e estimador são só maneiras de produzi-lo.
2. **Camadas com dependência em um sentido só:** `core` ← `machines` ← `app`. `core` nunca importa de `machines`.
3. **Mecânica e carga são genéricas** (nada de escorregamento em `core`). O que é do motor de indução fica em `machines/induction`.
4. **Sem abstração prematura entre máquinas.** A interface comum será definida quando a segunda máquina entrar, olhando as duas lado a lado. Para linear, relutância chaveada e passo, o que se espera compartilhar é só a mecânica (translacional ou rotacional), a carga e a camada de relatório.
5. **Proveniência obrigatória:** cada grandeza carrega valor, unidade, origem (medida / inferida / assumida), método ou fonte e condição (T, V, f).
6. **Testes são o árbitro.** Nada entra sem teste com valor de referência.

## 5. Estrutura de pastas

```
motorlab/
├─ ARCHITECTURE.md
├─ README.md
├─ pyproject.toml
├─ src/motorlab/
│  ├─ core/
│  │  ├─ units.py          # conversões SI <-> rpm, CV, kW
│  │  ├─ provenance.py     # Grandeza(valor, unidade, origem, fonte, condição)
│  │  ├─ mechanics.py      # J dω/dt = τm − τL; tempo de aceleração
│  │  ├─ loads.py          # constante, quadrática, potência constante, bomba (τ0 + kω²)
│  │  └─ operating.py      # cruzamento motor×carga, estabilidade, alcançabilidade
│  ├─ machines/
│  │  └─ induction/
│  │     ├─ params.py      # ParametrosCircuito, DadosPlaca, DadosCatalogo, DadosEnsaio
│  │     ├─ circuit.py     # I1, FP, Pent, Pag no escorregamento s
│  │     ├─ thevenin.py    # VTh, ZTh, s_max, T_max, τ(s)
│  │     ├─ losses.py      # balanço de potência, η, curvas de carga parcial
│  │     ├─ regions.py     # motor / gerador / frenagem a partir da velocidade
│  │     ├─ starting.py    # direta, Y-Δ, soft-starter (escala de tensão), inversor (referência)
│  │     └─ estimation/
│  │        ├─ from_tests.py      # ensaios CC, vazio, rotor bloqueado (B1–B3)
│  │        ├─ from_nameplate.py  # placa (+ regras assumidas)
│  │        ├─ from_catalog.py    # placa + catálogo (mínimos quadrados)
│  │        └─ assumptions.py     # divisão X1/X'2 por classe, perdas padrão
│  ├─ validation/
│  │  ├─ references.py     # MD-1 e motores de catálogo (dados + resultados esperados)
│  │  └─ compare.py        # valor esperado, calculado, erro relativo
│  └─ report/              # relatório "atende / não atende, e por quê"
├─ app/streamlit_app.py    # interface (entrada: velocidade em rpm)
├─ tests/
├─ docs/teoria/            # uma nota por conceito (derivação, hipóteses, onde falha)
└─ examples/
```

## 6. Estimador de parâmetros (decisão central)

Cinco incógnitas (R1, X1, Xm, R'2, X'2) contra o que cada fonte de dados oferece:

| Dados | Condições | Estratégia | Confiança |
|---|---|---|---|
| Só placa | I_n, cos φ, η, s_n (4) | Assumir divisão X1/X'2 por classe e perdas padrão; resolver o restante | Baixa |
| Placa + catálogo (Ip/In, Cp/Cn, Cmáx/Cn, η e FP a 50/75/100 %) | 7 ou mais | Mínimos quadrados (`scipy.optimize.least_squares`) com limites físicos | Média |
| Ensaios | R1, X0, R_RB | Fórmulas de B1–B3 com correção do viés de R'2 | Maior |

Regras:
- A solução **não é única**; o software informa isso e mostra o **resíduo** contra cada dado informado.
- A divisão X1/X'2 por classe usa regra empírica **a conferir no Chapman** (edição do Italo) antes de ser codificada.
- Com parâmetros constantes, motores de projeto B e C não reproduzem Ip/In e Cp/Cn ao mesmo tempo; o resíduo é esperado e é o efeito do pelicular (tema da v2). Mostrar, não esconder.
- **Validação em ida e volta:** gerar dados de placa a partir do MD-1, estimar e comparar com os parâmetros verdadeiros.
- **Validação cruzada:** ajustar com parte dos dados de um catálogo real e comparar a previsão do restante com o catálogo.

## 7. Fluxo de uso na v1

Entrada: dados (placa / catálogo / ensaios), tensão, frequência, **velocidade do eixo em rpm**.
Saída (`PontoDeOperacao`): s, fr, região (motor/gerador/frenagem), I1, cos φ, Pent, Pag, Prcl, Pconv, perdas por categoria, Psai, τ eletromagnético, τ de eixo, η — cada uma com sua origem.
Gráficos: τ×velocidade com o ponto e o T_max marcados e regiões coloridas; η e cos φ × carga.

## 8. Testes de referência (MD-1)

Parâmetros: R1 = 0,50 Ω; X1 = 1,00 Ω; Xm = 30,0 Ω; R'2 = 0,40 Ω; X'2 = 1,20 Ω; 4 polos; 380 V; 60 Hz. Valores da Apostila **conferidos numericamente** com o modelo (tolerância sugerida: 0,5 % relativo, pelo arredondamento da apostila):

| Grandeza | Valor |
|---|---|
| Vφ; \|VTh\| | 219,39 V; 212,29 V |
| R_Th; X_Th | 0,468 Ω; 0,975 Ω |
| s_max; n em s_max | 0,180; ≈ 1476 rpm |
| T_max | 133,2 N·m |
| Partida (s = 1) | τ = 52,3 N·m; I = 94,3 A |
| s = 0,01 / 0,02 / 0,03 / 0,05 / 0,10 / 0,20 | I1 = 8,86 / 12,74 / 17,18 / 26,07 / 44,79 / 67,25 A |
| cos φ nas mesmas linhas | 0,585 / 0,790 / 0,856 / 0,884 / 0,845 / 0,718 |
| τ nas mesmas linhas | 17,5 / 33,9 / 49,0 / 75,1 / 116,2 / 132,5 N·m |

**A conferir na implementação** (valores da apostila ainda não verificados): balanço de perdas da Fig. 4.1 (η = 89,8 %), Tabela 4.1, Tabela 6.1 de partida, ventilador de J = 0,5 kg·m² (1,31 s até 1700 rpm), estrela-triângulo (1/3 de corrente e de torque).

Cada módulo também tem teste de propriedade (por exemplo, T_max independente de R'2; τ ∝ V²; Prcl = s·Pag).

## 9. Qualidade e fluxo de trabalho

- Python ≥ 3.11, `pytest`, `ruff`, type hints, `uv` para o ambiente. CI no GitHub Actions rodando ruff e pytest.
- Commits pequenos, um por tarefa. Mudou interface ou fórmula física: passa por revisão do Italo.
- README com instalação em 5 minutos, imagens das curvas e tabela de validação (esperado, calculado, erro relativo, causa).

## 10. Roadmap

- **v1:** seção 2.
- **v2:** efeito pelicular (Kr, Kx), saturação, V/f, temperatura.
- **v3:** proteção (curvas I×t reais fornecidas pelo usuário, energia do rotor na partida, queda de tensão pela Scc), modelo dinâmico dq.
- **Depois:** motor síncrono (P(δ), curva V, curva de capacidade, polos salientes, PMSM); então definir a interface comum; depois linear, relutância chaveada e passo.

## 11. Decisões abertas

1. **[ABERTO]** Idioma de identificadores no código (sugestão: inglês) e da documentação (sugestão: português).
2. **[ABERTO]** Motor real de catálogo (por exemplo, WEG) para a validação cruzada, com todos os campos disponíveis.
3. **[ABERTO]** Campos mínimos obrigatórios por nível de dados (placa, catálogo, ensaios).
4. **[ABERTO]** Valores padrão assumidos para perdas no ferro, atrito/ventilação e suplementares (a apostila usa 150 W, 100 W e 0,5 % de Pconv no exemplo do MD-1).
5. **[ABERTO]** Tabela de divisão X1/X'2 por classe (conferir no Chapman).
