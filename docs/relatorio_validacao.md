# Relatório de Validação Cega — MotorLab v1 × v2 (M14)

- **Motor primário:** WEG W22 IR3 Premium 10 cv 4P 132S/M 3F 220/380/440 V IC411 - TFVE - B3D (`11407291`)
- **Fonte:** Folha de dados oficial WEG S/A (PDF direto do fabricante), revisão 0, 2026/12/13
- **Critérios atendidos:** **5/10** (`DEFAULT_ACCEPTANCE_V2`, ADR 011)
- **Motor secundário (`11407736`, 5,5 kW):** **subdeterminado** para dupla gaiola (sem curva completa).

## 1. Veredito por Critério

| Critério | Medido | Limiar | Status |
|---|---|---|---|
| Corrente de partida (Ip/In) | -6.6% (v1: -28.5%) | <= 10% | **APROVADO** |
| Conjugado de partida (Cp/Cn) | +0.4% (v1: -67.2%) | <= 10% | **APROVADO** |
| Conjugado máximo (Cmáx/Cn) | +3.3% (v1: +0.6%) | <= 5% | **APROVADO** |
| Posição do pico (s_máx) | s=0.170, erro 8.00 p.p. (v1: s=0.107, 14.30 p.p.) | <= 5.0 p.p. | **INSUFICIENTE** |
| Pontos de curva (teste cego, torque) | erro máx 1.04 pu (v1: 1.75 pu) | <= 0.20 pu | **INSUFICIENTE** |
| Conjugado mínimo (Cmín/Cn, teste cego) | 2.61 (erro +0.56 pu; v1: 0.85) | <= 0.20 pu | **INSUFICIENTE** |
| Nominal — corrente (I_n) | erro v2 1.41% vs v1 0.71% (degradação 0.70 p.p.) | degradação <= 1.0 p.p. | **APROVADO** |
| Corrente a vazio (I_0) | erro v2 1.30% vs v1 0.07% (degradação 1.23 p.p.) | degradação <= 1.0 p.p. | **INSUFICIENTE** |
| Nominal — fator de potência (cos φ) | erro v2 2.96% vs v1 0.27% (degradação 2.69 p.p.) | degradação <= 1.0 p.p. | **INSUFICIENTE** |
| Nominal — rendimento (η) | erro v2 0.08% vs v1 3.56% (degradação 0.00 p.p.) | degradação <= 1.0 p.p. | **APROVADO** |

## 2. Comparação nos Pontos de Teste Cego (WEG 11407291)

Incerteza declarada de leitura visual: ±0,05 pu em torque, ±0,20 pu em corrente, ±3% em velocidade.

| $n/n_s$ | $s$ | $T_{\text{cat}}$ (pu) | $T_{v1}$ (pu) | $T_{v2}$ (pu) | Erro $T_{v2}$ | $I_{\text{cat}}$ (pu) | $I_{v1}$ (pu) | $I_{v2}$ (pu) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.81 | 0.19 | 3.30 | 3.08 | 3.61 | +0.31 | 5.95 | 5.57 | 5.53 |
| 0.61 | 0.39 | 2.85 | 1.95 | 3.44 | +0.59 | 8.80 | 6.34 | 6.93 |
| 0.41 | 0.59 | 2.15 | 1.38 | 3.19 | +1.04 | 9.35 | 6.56 | 7.77 |
| 0.21 | 0.79 | 2.10 | 1.06 | 2.90 | +0.80 | 9.40 | 6.66 | 8.35 |
| 0.00 | 1.00 | 2.60 | 0.85 | 2.61 | +0.01 | 9.40 | 6.72 | 8.78 |

## 3. Parâmetros Estimados da v2 (7c) e Envelopes de Incerteza

| Parâmetro | Valor pontual (Ω) | Envelope multi-start + ±1% (Ω) |
|---|---:|---:|
| `r1_ohm` | 0.8566 | [0.8504; 0.8647] |
| `x1_ohm` | 0.7498 | [0.7347; 0.7630] |
| `xm_ohm` | 27.9984 | [27.7402; 28.2615] |
| `r_o_ohm` | 0.5232 | [0.5223; 0.5240] |
| `x_o_ohm` | 0.3251 | [0.3144; 0.3341] |
| `r_i_ohm` | 0.3789 | [0.3780; 0.3797] |
| `x_i_ohm` | 2.1734 | [2.1364; 2.2027] |

## 4. Diagnóstico Científico

O estimador 7c melhora drasticamente os escalares de partida (`Cp/Cn` e `Ip/In`) e aproxima o pico
da região de catálogo em relação à v1. Contudo, como apenas escalares nominais e de partida entram
no treino (split cego), os critérios de curva intermediária e `Cmín` devem ser lidos como
evidência direta de **não-identificabilidade da profundidade do vale** sem dados adicionais de curva
ou restrições físicas extra. Nenhum limiar foi flexibilizado.
