# ADR 024 — Acionamento Escalar V/f e Enfraquecimento de Campo (M24)

- **Status:** Aceito (v3.1)
- **Base:** `0096a11` (M23 concluido)

## Contexto
Com o acoplamento termico `R(T)` concluido no M23, o proximo passo da fase `v3.1` e suportar operacao multifrequencia via inversor de frequencia em malha aberta (`V/f`), avaliando o impacto do *boost* em baixa frequencia e do enfraquecimento de campo acima de $f_n$.

## Decisao
Criar `src/motorlab/machines/induction/vf_drive.py` com:
- `VFDriveConfig`: lei linear com *boost* percentual abaixo de $f_n$ e teto de tensao em $V_n$ acima de $f_n$.
- Escalonamento exato de reatancias por $\alpha = f / f_n$ ($X_1, X_m, X_2$).
- `find_breakdown_torque(...)` e `sweep_vf_envelope(...)` para gerar as curvas de conjugado maximo, conjugado a escorregamento em Hz constante e potencia mecanica disponivel.

## Limitacoes
- Modelo em regime permanente fundamental (nao inclui harmonicos de chaveamento PWM).
