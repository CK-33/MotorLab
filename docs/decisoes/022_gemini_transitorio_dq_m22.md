# ADR 022 — Transitorio Eletromagnetico dq de 5a Ordem (M22)

- **Status:** Aceito (v3.0-beta concluido)
- **Base:** `7dab25d` (M21 concluido)

## Contexto
Os modulos M19–M21 operam na envoltoria fasorial quase-estatica, sem capturar a assimetria CC do *inrush*, o pico subciclo de conjugado eletromagnetico nem o religamento com fluxo residual do rotor em comutacoes Y-Delta.

## Decisao
Criar `src/motorlab/dynamics/dq_transient.py` em referencial estacionario ($\omega_k = 0$) com vetor de estados em fluxos concatenados $[\psi_{ds}, \psi_{qs}, \psi_{dr}, \psi_{qr}, \omega_r]^T$:
1. Invencao de correntes via determinante exato $\Delta = L_s L_r - L_m^2$ e transformada de Clarke inversa invariante em amplitude ($i_a + i_b + i_c = 0$).
2. Conjugado instantaneo $T_e = \frac{3}{2} p (\psi_{ds} i_{qs} - \psi_{qs} i_{ds})$.
3. `simulate_star_delta_transient(...)` com tres estagios explicitos: estrela ($V/\sqrt{3}$), tempo morto com estator aberto (decaimento livre $\tau_r = L_r/R_r$) e religamento em triangulo (continuidade de fluxo $\psi_s = (L_m/L_r)\psi_r$).

## Limitacoes
- Nao inclui saturacao magnetica dinamica nem efeito pelicular de barra profunda no modelo `dq` (parametros constantes em Henry).
