import { useState } from "react";
import katex from "katex";
import "katex/dist/katex.min.css";
import { ExplanationSection } from "../api";
import { PAGE_GUIDES } from "../data/guides";

interface Props {
  pageId: string;
  allSections: ExplanationSection[];
}

function MathBlock({ latex }: { latex: string }) {
  const html = katex.renderToString(latex, {
    throwOnError: false,
    displayMode: true,
    strict: false,
  });
  return <div className="eq-math" dangerouslySetInnerHTML={{ __html: html }} />;
}

export function PageGuides({ pageId, allSections }: Props) {
  const [tab, setTab] = useState<"usar" | "funciona">("usar");
  const cfg = PAGE_GUIDES[pageId];
  if (!cfg) return null;

  const matched = allSections.filter((s) => cfg.sectionIds.includes(s.id));

  return (
    <section className="guide-panel">
      <div className="subtabs">
        <button className={tab === "usar" ? "active" : ""} onClick={() => setTab("usar")}>
          Como usar
        </button>
        <button className={tab === "funciona" ? "active" : ""} onClick={() => setTab("funciona")}>
          Como funcionamos
        </button>
      </div>

      {tab === "usar" && (
        <div className="card">
          <h3>Como usar esta página</h3>
          {cfg.howToUse.map((step) => (
            <p className="guide-step" key={step}>
              {step}
            </p>
          ))}
        </div>
      )}

      {tab === "funciona" && (
        <div className="card">
          <h3>Como funcionamos — equações, hipóteses e limites</h3>
          {cfg.extraNotes?.map((note) => (
            <div className="eq-card" key={note.title}>
              <div className="eq-label">{note.title}</div>
              <div style={{ fontSize: 13, color: "#cbd5e1" }}>{note.body}</div>
              {note.equations?.map((eq) => (
                <div key={eq.label} style={{ marginTop: 8 }}>
                  <div style={{ fontSize: 12, color: "#94a3b8", fontWeight: 600 }}>{eq.label}</div>
                  <MathBlock latex={eq.latex} />
                  {eq.note && <div className="eq-note">{eq.note}</div>}
                </div>
              ))}
            </div>
          ))}
          {matched.map((sec, idx) => (
            <div key={sec.id} style={{ marginBottom: 18 }}>
              <h4 style={{ margin: "12px 0 6px", color: "#e2e8f0", fontSize: 14.5 }}>
                {`${idx + 1}. ${sec.title.replace(/^\d+\.\s*/, "")}`}
              </h4>
              <p style={{ fontSize: 13, color: "#cbd5e1", marginTop: 0 }}>
                {sec.intro.replace(/\*\*/g, "")}
              </p>
              {sec.equations.map((eq) => (
                <div className="eq-card" key={eq.label}>
                  <div className="eq-label">{eq.label}</div>
                  <MathBlock latex={eq.latex} />
                  {eq.note && <div className="eq-note">{eq.note}</div>}
                </div>
              ))}
              {(sec.assumptions.length > 0 || sec.limitations.length > 0) && (
                <div style={{ fontSize: 12, color: "#94a3b8", marginTop: 6 }}>
                  {sec.assumptions.length > 0 && (
                    <div>
                      <strong>Hipóteses:</strong> {sec.assumptions.join(" · ")}
                    </div>
                  )}
                  {sec.limitations.length > 0 && (
                    <div>
                      <strong>Limitações:</strong> {sec.limitations.join(" · ")}
                    </div>
                  )}
                  {sec.source && (
                    <div>
                      <strong>Fonte:</strong> {sec.source}
                    </div>
                  )}
                </div>
              )}
              {sec.code.length > 0 && (
                <div style={{ marginTop: 6 }}>
                  {sec.code.map((c) => (
                    <span className="code-chip" key={c}>
                      {c}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
