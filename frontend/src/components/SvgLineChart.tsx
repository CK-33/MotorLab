export interface ChartSeries {
  label: string;
  color: string;
  data: { x: number; y: number | null }[];
  dashed?: boolean;
}

export interface ChartRegion {
  x0: number;
  x1: number;
  label: string;
  fill: string;
  textColor: string;
}

export interface ChartMarker {
  x: number;
  y: number;
  label: string;
  color: string;
  shape?: "circle" | "diamond" | "square";
}

interface Props {
  series: ChartSeries[];
  xLabel: string;
  yLabel: string;
  height?: number;
  regions?: ChartRegion[];
  markers?: ChartMarker[];
  zeroLineY?: boolean;
}

export function SvgLineChart({
  series,
  xLabel,
  yLabel,
  height = 280,
  regions = [],
  markers = [],
  zeroLineY = false,
}: Props) {
  const width = 680;
  const padL = 56;
  const padR = 18;
  const padT = 18;
  const padB = 36;

  const allPts = [
    ...series.flatMap((s) =>
      s.data.filter(
        (p): p is { x: number; y: number } =>
          p.y !== null && Number.isFinite(p.x) && Number.isFinite(p.y)
      )
    ),
    ...markers.filter((m) => Number.isFinite(m.x) && Number.isFinite(m.y)),
  ];

  if (allPts.length === 0) {
    return <p style={{ color: "#94a3b8", fontSize: 13 }}>Sem dados para exibir.</p>;
  }

  let xMin = Math.min(...allPts.map((p) => p.x));
  let xMax = Math.max(...allPts.map((p) => p.x));
  let yMin = Math.min(...allPts.map((p) => p.y));
  let yMax = Math.max(...allPts.map((p) => p.y));
  if (xMin === xMax) xMax = xMin + 1;
  if (yMin === yMax) yMax = yMin + 1;
  const yPad = (yMax - yMin) * 0.1;
  yMin = Math.min(zeroLineY ? 0 : yMin, yMin - yPad);
  yMax = yMax + yPad;

  const sx = (x: number) => padL + ((x - xMin) / (xMax - xMin)) * (width - padL - padR);
  const sy = (y: number) => height - padB - ((y - yMin) / (yMax - yMin)) * (height - padT - padB);
  const ticks = [0, 0.25, 0.5, 0.75, 1];

  const buildPath = (pts: { x: number; y: number | null }[]) => {
    let d = "";
    let penDown = false;
    for (const p of pts) {
      if (p.y === null || !Number.isFinite(p.x) || !Number.isFinite(p.y)) {
        penDown = false;
        continue;
      }
      d += `${penDown ? "L" : "M"}${sx(p.x)},${sy(p.y)} `;
      penDown = true;
    }
    return d.trim();
  };

  return (
    <div className="chart-wrap">
      <svg viewBox={`0 0 ${width} ${height}`} style={{ width: "100%", height: "auto" }}>
        {regions.map((r) => {
          const rx0 = Math.max(xMin, Math.min(xMax, r.x0));
          const rx1 = Math.max(xMin, Math.min(xMax, r.x1));
          const px = sx(rx0);
          const pw = Math.max(0, sx(rx1) - px);
          return (
            <g key={r.label}>
              <rect
                x={px}
                y={padT}
                width={pw}
                height={height - padT - padB}
                fill={r.fill}
              />
              {pw > 45 && (
                <text
                  x={px + pw / 2}
                  y={height - padB - 10}
                  fill={r.textColor}
                  fontSize={11}
                  fontWeight={600}
                  textAnchor="middle"
                >
                  {r.label}
                </text>
              )}
            </g>
          );
        })}

        {ticks.map((t) => {
          const yVal = yMin + t * (yMax - yMin);
          const y = sy(yVal);
          return (
            <g key={`gy-${t}`}>
              <line x1={padL} x2={width - padR} y1={y} y2={y} stroke="#1e293b" strokeWidth={1} />
              <text x={padL - 8} y={y + 4} fill="#94a3b8" fontSize={10.5} textAnchor="end">
                {yVal.toFixed(Math.abs(yVal) >= 100 ? 0 : 1).replace(".", ",")}
              </text>
            </g>
          );
        })}

        {zeroLineY && yMin < 0 && yMax > 0 && (
          <line
            x1={padL}
            x2={width - padR}
            y1={sy(0)}
            y2={sy(0)}
            stroke="#64748b"
            strokeWidth={1.2}
          />
        )}

        {ticks.map((t) => {
          const xVal = xMin + t * (xMax - xMin);
          const x = sx(xVal);
          return (
            <text
              key={`gx-${t}`}
              x={x}
              y={height - padB + 16}
              fill="#94a3b8"
              fontSize={10.5}
              textAnchor="middle"
            >
              {xVal.toFixed(Math.abs(xMax) >= 50 ? 0 : 2).replace(".", ",")}
            </text>
          );
        })}

        <text x={width / 2} y={height - 4} fill="#94a3b8" fontSize={11} textAnchor="middle">
          {xLabel}
        </text>
        <text
          x={14}
          y={height / 2}
          fill="#94a3b8"
          fontSize={11}
          textAnchor="middle"
          transform={`rotate(-90 14 ${height / 2})`}
        >
          {yLabel}
        </text>

        {series.map((s) => (
          <path
            key={s.label}
            d={buildPath(s.data)}
            fill="none"
            stroke={s.color}
            strokeWidth={2.2}
            strokeDasharray={s.dashed ? "5 4" : undefined}
          />
        ))}

        {markers.map((m) => {
          const mx = sx(m.x);
          const my = sy(m.y);
          if (m.shape === "diamond") {
            return (
              <polygon
                key={m.label}
                points={`${mx},${my - 6} ${mx + 6},${my} ${mx},${my + 6} ${mx - 6},${my}`}
                fill={m.color}
                stroke="#0f172a"
                strokeWidth={1}
              >
                <title>{m.label}</title>
              </polygon>
            );
          }
          if (m.shape === "square") {
            return (
              <rect
                key={m.label}
                x={mx - 5}
                y={my - 5}
                width={10}
                height={10}
                fill={m.color}
                stroke="#0f172a"
                strokeWidth={1}
              >
                <title>{m.label}</title>
              </rect>
            );
          }
          return (
            <circle
              key={m.label}
              cx={mx}
              cy={my}
              r={5}
              fill={m.color}
              stroke="#0f172a"
              strokeWidth={1}
            >
              <title>{m.label}</title>
            </circle>
          );
        })}
      </svg>

      <div className="chart-legend">
        {series.map((s) => (
          <span key={s.label} className="legend-item">
            <span className="legend-swatch" style={{ background: s.color }} />
            {s.label}
          </span>
        ))}
        {markers.map((m) => (
          <span key={m.label} className="legend-item">
            <span className="legend-dot" style={{ background: m.color }} />
            {m.label}
          </span>
        ))}
      </div>
    </div>
  );
}
