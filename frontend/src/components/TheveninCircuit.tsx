import { CircuitParams } from "../api";

interface Props {
  vLine: number;
  params: CircuitParams;
  slipPct?: number;
}

function fmt(val: number, digits = 3): string {
  if (!Number.isFinite(val)) return "—";
  return val.toFixed(digits).replace(".", ",");
}

export function TheveninCircuit({ vLine, params, slipPct = 3.0 }: Props) {
  const { r1, x1, xm, r2, x2 } = params;
  const vPhase = vLine / Math.sqrt(3);

  // Z_th = (j*Xm * (R1 + j*X1)) / (R1 + j*(X1 + Xm))
  const denR = r1;
  const denI = x1 + xm;
  const denMag2 = denR * denR + denI * denI;

  let vTh = 0;
  let rTh = 0;
  let xTh = 0;
  if (denMag2 > 0) {
    // V_th = V_phase * |j*Xm| / |R1 + j*(X1 + Xm)|
    vTh = (vPhase * Math.abs(xm)) / Math.sqrt(denMag2);
    // j*Xm * (R1 + j*X1) = -Xm*X1 + j*Xm*R1
    const numR = -xm * x1;
    const numI = xm * r1;
    rTh = (numR * denR + numI * denI) / denMag2;
    xTh = (numI * denR - numR * denI) / denMag2;
  }

  const s = Math.max(0.001, slipPct / 100);
  const r2OverS = r2 / s;

  return (
    <div className="circuit-card">
      <div className="circuit-header">
        <div>
          <h4 style={{ margin: 0, fontSize: 14.5, color: "#e2e8f0" }}>
            Circuito Equivalente de Thévenin (por fase, ligação Y equivalente)
          </h4>
          <p className="hint" style={{ margin: "2px 0 0" }}>
            Visualização de auditoria do que o modelo fasorial está considerando agora.
          </p>
        </div>
        <div className="circuit-pills">
          <span className="code-chip">Vₜₕ = {fmt(vTh, 1)} V</span>
          <span className="code-chip">Rₜₕ = {fmt(rTh, 4)} Ω</span>
          <span className="code-chip">Xₜₕ = {fmt(xTh, 4)} Ω</span>
        </div>
      </div>

      <svg
        viewBox="0 0 820 226"
        style={{ width: "100%", height: "auto", maxWidth: 820, display: "block", margin: "10px auto 0" }}
        role="img"
        aria-label="Diagrama do circuito equivalente de Thévenin do motor de indução"
      >
        {/* Top wire */}
        <line x1="100" y1="70" x2="185" y2="70" stroke="#94a3b8" strokeWidth="2.2" />
        <line x1="275" y1="70" x2="335" y2="70" stroke="#94a3b8" strokeWidth="2.2" />
        <line x1="425" y1="70" x2="515" y2="70" stroke="#94a3b8" strokeWidth="2.2" />
        <line x1="605" y1="70" x2="700" y2="70" stroke="#94a3b8" strokeWidth="2.2" />

        {/* Return bottom wire */}
        <line x1="100" y1="180" x2="700" y2="180" stroke="#94a3b8" strokeWidth="2.2" />

        {/* Left branch with V_th source */}
        <line x1="100" y1="70" x2="100" y2="95" stroke="#94a3b8" strokeWidth="2.2" />
        <line x1="100" y1="155" x2="100" y2="180" stroke="#94a3b8" strokeWidth="2.2" />
        <circle cx="100" cy="125" r="30" fill="#0f172a" stroke="#14b8a6" strokeWidth="2.4" />
        <text x="100" y="117" fill="#5eead4" fontSize="13" fontWeight="700" textAnchor="middle">
          +
        </text>
        <text x="100" y="141" fill="#94a3b8" fontSize="14" fontWeight="700" textAnchor="middle">
          −
        </text>
        <text x="58" y="120" fill="#e2e8f0" fontSize="13" fontWeight="650" textAnchor="end">
          V<tspan fontSize="9.5" dy="3">th</tspan>
        </text>
        <text x="58" y="138" fill="#5eead4" fontSize="11.5" textAnchor="end">
          {fmt(vTh, 1)} V
        </text>

        {/* R_th box */}
        <rect
          x="185"
          y="55"
          width="90"
          height="30"
          rx="4"
          fill="#111827"
          stroke="#38bdf8"
          strokeWidth="2"
        />
        <text x="230" y="42" fill="#e2e8f0" fontSize="12.5" fontWeight="650" textAnchor="middle">
          R<tspan fontSize="9.5" dy="3">th</tspan>
        </text>
        <text x="230" y="74" fill="#7dd3fc" fontSize="11.5" fontWeight="600" textAnchor="middle">
          {fmt(rTh, 3)} Ω
        </text>

        {/* jX_th inductor */}
        <path
          d="M335,70 C341,50 353,50 357,70 C363,50 375,50 379,70 C385,50 397,50 401,70 C407,50 419,50 425,70"
          fill="none"
          stroke="#38bdf8"
          strokeWidth="2.3"
        />
        <text x="380" y="42" fill="#e2e8f0" fontSize="12.5" fontWeight="650" textAnchor="middle">
          j X<tspan fontSize="9.5" dy="3">th</tspan>
        </text>
        <text x="380" y="96" fill="#7dd3fc" fontSize="11.5" fontWeight="600" textAnchor="middle">
          j {fmt(xTh, 3)} Ω
        </text>

        {/* Current arrow I'_2 */}
        <line x1="444" y1="54" x2="488" y2="54" stroke="#f59e0b" strokeWidth="1.8" />
        <polygon points="488,50 498,54 488,58" fill="#f59e0b" />
        <text x="470" y="42" fill="#fbbf24" fontSize="12.5" fontWeight="650" textAnchor="middle">
          I'₂
        </text>

        {/* jX'_2 inductor */}
        <path
          d="M515,70 C521,50 533,50 537,70 C543,50 555,50 559,70 C565,50 577,50 581,70 C587,50 599,50 605,70"
          fill="none"
          stroke="#a78bfa"
          strokeWidth="2.3"
        />
        <text x="560" y="42" fill="#e2e8f0" fontSize="12.5" fontWeight="650" textAnchor="middle">
          j X'₂
        </text>
        <text x="560" y="96" fill="#c4b5fd" fontSize="11.5" fontWeight="600" textAnchor="middle">
          j {fmt(x2, 3)} Ω
        </text>

        {/* Right vertical branch with R'_2 / s */}
        <line x1="700" y1="70" x2="700" y2="92" stroke="#94a3b8" strokeWidth="2.2" />
        <line x1="700" y1="158" x2="700" y2="180" stroke="#94a3b8" strokeWidth="2.2" />
        <rect
          x="672"
          y="92"
          width="56"
          height="66"
          rx="4"
          fill="#111827"
          stroke="#fbbf24"
          strokeWidth="2"
        />
        {/* Variable arrow across R'2/s */}
        <line x1="662" y1="148" x2="736" y2="100" stroke="#fbbf24" strokeWidth="1.6" />
        <polygon points="732,97 741,97 736,105" fill="#fbbf24" />
        <text x="752" y="118" fill="#e2e8f0" fontSize="12.5" fontWeight="650">
          R'₂ / s
        </text>
        <text x="752" y="136" fill="#fde68a" fontSize="11.5">
          {fmt(r2OverS, 2)} Ω
        </text>
        <text x="752" y="152" fill="#94a3b8" fontSize="10.5">
          (s = {fmt(slipPct, 1)}%)
        </text>

        {/* Origin note footer */}
        <text x="410" y="210" fill="#64748b" fontSize="11" textAnchor="middle">
          Base: R₁ = {fmt(r1, 3)} Ω · X₁ = {fmt(x1, 3)} Ω · Xₘ = {fmt(xm, 2)} Ω · R'₂ = {fmt(r2, 3)} Ω · X'₂ = {fmt(x2, 3)} Ω
        </text>
      </svg>
    </div>
  );
}
