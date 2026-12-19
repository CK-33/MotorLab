# Mini-Relatório Científico — Módulo 12 (Curvas de Catálogo e Split Cego)

- **Projeto:** MotorLab v2
- **Módulo:** M12 — `src/motorlab/validation/catalog_curves.py`
- **Autor:** Gemini (sob governança de Italo Gustavo Souza)
- **Revisão independente solicitada:** Claude
- **Data:** 2026-12-19
- **ADR associada:** `docs/decisoes/011_gemini_curvas_catalogo_split_cego_m12.md`

## 1. Objetivo e Escopo

Estabelecer uma representação tipada, imutável e auditável das curvas de catálogo oficiais (`CatalogCurves`), com incertezas de leitura visual explícitas (`CurveUncertainty`), guarda programática contra vazamento de dados (`BlindSplit`) e codificação dos limiares formais de aceite da v2.0 (`AcceptanceThresholdsV2`).

Mantém-se estritamente o conjunto de 3 motores (`11407291`, `11407736`, `MD-1`); a bateria expandida de motores ficará para o fechamento da v2.0.

## 2. Estrutura de Dados e Propriedades

- **`TorqueSpeedPoint` / `CurrentSpeedPoint`:** armazenam $(n/n_s,\,T/T_n)$ e $(n/n_s,\,I/I_n)$ com $n/n_s \in [0, 1]$ e conversão direta $s = 1 - n/n_s$.
- **`CatalogCurves`:** `motor_id`, `label`, tuplas imutáveis de pontos, `c_min_pu`, `peak_speed_ratio_range`, `uncertainty` e `source_note`.
- **Invariante de subdeterminação:** `is_underdetermined_for_double_cage` retorna `True` quando `len(torque_points) < 4` (`True` para `11407736` e `MD-1`; `False` para `11407291`).
- **`BlindSplit`:** garante por teoria de conjuntos (`frozenset` disjuntos) que nenhuma chave de `FORBIDDEN_TEST_KEYS` apareça em `train_keys` nem em `used_keys` do estimador 7c (M13).

## 3. Técnicas Computacionais e Matemáticas Utilizadas

- **Imutabilidade estrutural (`@dataclass(frozen=True)` + `tuple` + `frozenset`):** impede mutação acidental de dados de referência e de partições treino/teste durante otimizações iterativas.
- **Teoria de conjuntos para prevenção de *data leakage*:** checagem de interseção vazia $T_{\text{train}} \cap T_{\text{test}} = \emptyset$ no construtor e em `assert_no_leakage`.
- **Conversão e ordenação vetorizada em IEEE 754 (`float64`):** `torque_arrays()` e `current_arrays()` retornam vetores ordenados por escorregamento crescente $s = 1 - n/n_s$ prontos para interpolação ou cálculo de resíduos no M13/M14.
- **Quantificação de incerteza de digitalização:** propagação explícita das barras de leitura visual ($\pm 0{,}05$ pu em torque, $\pm 0{,}20$ pu em corrente e $\pm 3\%$ em velocidade) na avaliação gráfica e na definição dos limiares da v2.0.
- **Critério estrutural de identificabilidade:** piso mínimo de pontos de curva (`>= 4`) distinguindo motores aptos a validação de dupla gaiola daqueles apenas com escalares nominais/partida.

## 4. Pontos para Revisão do Claude

1. **Piso de identificabilidade (`len(torque_points) < 4`):** verificar se exige-se também cobertura mínima de região (ex.: pelo menos um ponto em $s \ge 0{,}8$, um intermediário e um próximo ao pico) quando a bateria final de motores for adicionada.
2. **Propósito do `DEFAULT_TRAIN_KEYS`:** confirmar se todos os nomes de escalares de `DEFAULT_TRAIN_KEYS` batem com os campos reais consumidos por `estimation/refine.py` antes de iniciar o M13.
3. **Semântica de `nominal_degradation_pp_tol = 1.0`:** confirmada como *degradação máxima relativa à v1* (em pontos percentuais), evitando penalizar a v2 por viés já presente na v1.

## 5. Verificação Executada

- `tests/test_catalog_curves.py`: **23/23 execuções aprovadas** (13 funções `test_*`) em sandbox isolado (`Python 3.11`, `NumPy 2.1.3`).
- Integração completa (`ruff` + `pytest`) pendente no repositório local via `docs/PROMPT_DEPLOY_M12.md`.
