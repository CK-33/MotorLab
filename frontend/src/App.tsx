import { useEffect, useMemo, useState } from "react";
import {
  CircuitParams,
  ExplanationSection,
  LoadConfig,
  LoadKind,
  LossConfig,
  PresetItem,
  api,
} from "./api";
import { PageGuides } from "./components/PageGuides";
import { TheveninCircuit } from "./components/TheveninCircuit";
import { ChartMarker, ChartRegion, SvgLineChart } from "./components/SvgLineChart";

type Screen = "motor" | "simulacao" | "partida" | "lab" | "engcalc";
type ParamSourceMode = "manual" | "tests" | "catalog";
type LabTab = "dq" | "vf" | "sat";
type ParamOrigin = "medida" | "inferida" | "assumida" | "calculada";

interface CatalogEstimateForm {
  rated_kw: number;
  rated_rpm: number;
  rated_current: number;
  no_load_current: number;
  ip_in: number;
  cp_cn: number;
  cmax_cn: number;
  eff_100_pct: number;
  pf_100: number;
  eff_75_pct: number | null;
  eff_50_pct: number | null;
  pf_75: number | null;
  pf_50: number | null;
  design_class: string;
}

const DEFAULT_PARAMS: CircuitParams = {
  r1: 0.5,
  x1: 1.0,
  xm: 30.0,
  r2: 0.4,
  x2: 1.2,
};

const DEFAULT_LOSS: LossConfig = {
  iron_w: 150,
  friction_windage_w: 100,
  stray_fraction_pct: 0.5,
  rated_kw: 8.5,
};

const DEFAULT_LOAD: LoadConfig = {
  kind: "quadratic",
  torque_nm: 44,
  torque_static_nm: 15,
  speed_rpm: 1750,
  power_w: 7500,
  speed_min_rpm: 300,
  base_fraction: 0,
};

const WEG_DEFAULT_CATALOG = {
  rated_kw: 5.5,
  rated_rpm: 1750,
  rated_current: 11.4,
  no_load_current: 5.3,
  ip_in: 7.4,
  cp_cn: 2.5,
  cmax_cn: 3.1,
  eff_100_pct: 89.6,
  pf_100: 0.82,
  eff_75_pct: 89.5,
  eff_50_pct: 89.0,
  pf_75: 0.70,
  pf_50: 0.58,
  design_class: "B",
};

const NAV: { id: Screen; label: string }[] = [
  { id: "motor", label: "Motor & Estimação" },
  { id: "simulacao", label: "Simulação & Curvas" },
  { id: "partida", label: "Partida Dinâmica & I²t" },
  { id: "lab", label: "Laboratório Avançado" },
  { id: "engcalc", label: "EngCalc v1 (Handoff)" },
];

const LOAD_OPTIONS: { value: LoadKind; label: string }[] = [
  { value: "quadratic", label: "Quadrática (ventilador / bomba centrífuga)" },
  { value: "constant", label: "Torque constante (elevação / esteira)" },
  { value: "static_head_pump", label: "Bomba com altura estática (cota + atrito)" },
  { value: "constant_power", label: "Potência constante (bobinador / torno)" },
  { value: "none", label: "Sem carga (a vazio)" },
];

const ORIGIN_META: Record<ParamOrigin, { label: string; cls: string }> = {
  medida: { label: "Medida", cls: "badge badge-medida" },
  inferida: { label: "Inferida", cls: "badge badge-inferida" },
  assumida: { label: "Assumida", cls: "badge badge-assumida" },
  calculada: { label: "Calculada", cls: "badge badge-calculada" },
};

function OriginBadge({ origin }: { origin: string }) {
  const key = origin.toLowerCase() as ParamOrigin;
  const meta = ORIGIN_META[key] ?? { label: origin, cls: "badge badge-info" };
  return <span className={meta.cls}>{meta.label}</span>;
}

function fmt(val: number | null | undefined, digits = 2): string {
  if (val === null || val === undefined || !Number.isFinite(val)) return "—";
  return val.toFixed(digits).replace(".", ",");
}

function numVal(raw: string, fallback: number): number {
  const parsed = Number(raw.replace(",", "."));
  return Number.isFinite(parsed) ? parsed : fallback;
}

function regionBannerClass(region?: string): string {
  if (region === "motor") return "banner banner-motor";
  if (region === "gerador") return "banner banner-gen";
  return "banner banner-braking";
}

function rejectionReasons(a: Record<string, any>): string {
  const reasons: string[] = [];
  if (a.converged === false) {
    reasons.push("não atingiu 95% de nₛ em 15 s (timeout da simulação — verifique carga/inércia)");
  }
  if (a.cold_ok === false && a.converged !== false) reasons.push("excedeu I²t a frio");
  if (a.hot_ok === false && a.converged !== false) reasons.push("excedeu I²t a quente");
  if (a.rotor_status === "excedido") reasons.push("excedeu energia térmica no rotor");
  if (a.status === "APROVADO") return "Dentro dos limites (frio e quente)";
  if (a.status === "APROVADO_SO_FRIO") {
    return "Aprovado apenas a frio (excede I²t a quente)";
  }
  return reasons.length > 0
    ? reasons.join("; ")
    : `limite térmico ou elétrico ultrapassado (margem I²t frio: ${fmt(a.i2t_margin_cold_pct, 1)}%; quente: ${fmt(a.i2t_margin_hot_pct, 1)}%)`;
}

export default function App() {
  const [screen, setScreen] = useState<Screen>("motor");
  const [health, setHealth] = useState<"online" | "offline">("offline");
  const [presets, setPresets] = useState<PresetItem[]>([]);
  const [presetName, setPresetName] = useState("WEG W22 5.5 kW — Cód. 11407736 (Catálogo)");
  const [presetFilter, setPresetFilter] = useState("");
  const [explanations, setExplanations] = useState<ExplanationSection[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Motor & Supply
  const [vLine, setVLine] = useState(380);
  const [freq, setFreq] = useState(60);
  const [poles, setPoles] = useState(4);
  const [params, setParams] = useState<CircuitParams>(DEFAULT_PARAMS);
  const [paramOrigins, setParamOrigins] = useState<Record<keyof CircuitParams, ParamOrigin>>({
    r1: "assumida",
    x1: "assumida",
    xm: "assumida",
    r2: "assumida",
    x2: "assumida",
  });
  const [loss, setLoss] = useState<LossConfig>(DEFAULT_LOSS);
  const [inertia, setInertia] = useState(0.5);
  const [load, setLoad] = useState<LoadConfig>(DEFAULT_LOAD);

  // Exclusive parameter source
  const [paramMode, setParamMode] = useState<ParamSourceMode>("manual");
  const [manualDraft, setManualDraft] = useState<Record<keyof CircuitParams, string>>({
    r1: "",
    x1: "",
    xm: "",
    r2: "",
    x2: "",
  });
  const [newPresetName, setNewPresetName] = useState("");
  const [activeRotorModel, setActiveRotorModel] = useState<"single_cage" | "double_cage">("single_cage");
  const [catResultSingle, setCatResultSingle] = useState<any>(null);
  const [catResultDouble, setCatResultDouble] = useState<any>(null);
  const [catErrorSingle, setCatErrorSingle] = useState<string | null>(null);
  const [catErrorDouble, setCatErrorDouble] = useState<string | null>(null);
  const [showNewMachineModal, setShowNewMachineModal] = useState(false);
  const [newMachineType, setNewMachineType] = useState<"induction">("induction");
  const [newMachineSource, setNewMachineSource] = useState<"manual" | "tests" | "catalog">("manual");
  const [newMachineError, setNewMachineError] = useState<string | null>(null);
  const [newMachineForm, setNewMachineForm] = useState({
    v_line: 380,
    frequency: 60,
    poles: 4,
    inertia_kgm2: 0.05,
    r1: 0.72,
    x1: 0.96,
    xm: 34.0,
    r2: 0.56,
    x2: 1.05,
  });
  const [newMachineTests, setNewMachineTests] = useState({
    r_term_ohm: 0.92,
    connection: "Y",
    t_meas_c: 25,
    t_ref_c: 75,
    v_nl: 380,
    i_nl: 6.72,
    p_nl: 420,
    v_bl: 85,
    i_bl: 15.0,
    p_bl: 750,
  });
  const [newMachineCat, setNewMachineCat] = useState({
    rated_kw: 7.5,
    rated_rpm: 1750,
    rated_current: 15.0,
    no_load_current: 6.72,
    ip_in: 7.3,
    cp_cn: 2.8,
    cmax_cn: 3.3,
    eff_100_pct: 91.0,
    pf_100: 0.77,
  });

  // Bench tests (IEEE Std 112)
  const [testForm, setTestForm] = useState({
    r_term_ohm: 0.92,
    connection: "Y",
    t_meas_c: 25,
    t_ref_c: 75,
    f_ref_hz: 60,
    nl_v_line_v: 380,
    nl_current_a: 6.72,
    nl_power_w: 380,
    lr_v_line_v: 95,
    lr_current_a: 15.0,
    lr_power_w: 1120,
    lr_freq_hz: 15,
    x1_fraction: 0.5,
  });
  const [testResult, setTestResult] = useState<Record<string, any> | null>(null);

  // Catalog estimation (coherent default matching WEG W22 5.5 kW)
  const [catForm, setCatForm] = useState<CatalogEstimateForm>(WEG_DEFAULT_CATALOG);
  const [catResult, setCatResult] = useState<Record<string, any> | null>(null);

  // Simulation & Operating Point
  const [simResult, setSimResult] = useState<Record<string, any> | null>(null);
  const [opSpeed, setOpSpeed] = useState(1746);
  const [opResult, setOpResult] = useState<Record<string, any> | null>(null);
  const [reportModal, setReportModal] = useState<{
    overall: string;
    unverified: string[];
    markdown: string;
  } | null>(null);

  // Dynamic Starting & Thermal Envelope
  const [feederX, setFeederX] = useState(0.35);
  const [limIn, setLimIn] = useState(15);
  const [limIlr, setLimIlr] = useState(75);
  const [limTHot, setLimTHot] = useState(7.0);
  const [limTCold, setLimTCold] = useState(12.0);
  const [limRotorJ, setLimRotorJ] = useState(50000);
  const [startResult, setStartResult] = useState<Record<string, any> | null>(null);
  const [envResult, setEnvResult] = useState<Record<string, any> | null>(null);
  const [rtResult, setRtResult] = useState<Record<string, any> | null>(null);

  // Advanced Lab
  const [labTab, setLabTab] = useState<LabTab>("dq");
  const [dqMode, setDqMode] = useState<"dol" | "star_delta">("dol");
  const [dqResultMode, setDqResultMode] = useState<"dol" | "star_delta" | null>(null);
  const [dqResult, setDqResult] = useState<Record<string, any> | null>(null);
  const [vfBoost, setVfBoost] = useState(4.0);
  const [vfResult, setVfResult] = useState<Record<string, any> | null>(null);
  const [satISat, setSatISat] = useState(8.0);
  const [satResult, setSatResult] = useState<Record<string, any> | null>(null);

  // EngCalc v1 Handoff
  const [contract, setContract] = useState<Record<string, any> | null>(null);

  const syncRpm = useMemo(() => (120 * freq) / poles, [freq, poles]);
  const selectedPreset = presets.find((preset) => preset.name === presetName);
  const visiblePresets = useMemo(() => {
    const query = presetFilter.trim().toLocaleLowerCase("pt-BR");
    if (!query) return presets;
    return presets.filter((preset) =>
      [
        preset.name,
        preset.manufacturer,
        preset.family,
        preset.catalog_code,
        String(preset.rated_kw),
        `${preset.rated_kw} kW`,
      ]
        .filter(Boolean)
        .join(" ")
        .toLocaleLowerCase("pt-BR")
        .includes(query)
    );
  }, [presets, presetFilter]);

  useEffect(() => {
    Promise.allSettled([api.health(), api.presets(), api.explanations()]).then(
      ([h, p, e]) => {
        if (h.status === "fulfilled" && h.value.status === "ok") setHealth("online");
        else setHealth("offline");
        if (p.status === "fulfilled") setPresets(p.value.presets);
        if (e.status === "fulfilled") setExplanations(e.value.sections);
      }
    );
  }, []);

  function applyPreset(name: string) {
    setPresetName(name);
    setError(null);
    const found = presets.find((p) => p.name === name);
    if (!found) return;
    setVLine(found.v_line);
    setFreq(found.frequency);
    setPoles(found.poles);
    if (found.inertia_kgm2 != null) setInertia(found.inertia_kgm2);
    setLoad((prev) => ({
      ...prev,
      ...(found.rated_torque_nm != null ? { torque_nm: found.rated_torque_nm } : {}),
      speed_rpm: found.rated_rpm ?? Math.round((120 * found.frequency) / found.poles * 0.97),
      power_w: Math.round(found.rated_kw * 1000),
    }));
    setLoss({
      iron_w: found.loss_iron_w ?? 150,
      friction_windage_w: found.loss_fw_w ?? 100,
      stray_fraction_pct: 0.5,
      rated_kw: found.rated_kw,
    });
    if (found.params) {
      setParams(found.params);
      setParamOrigins({
        r1: "assumida",
        x1: "assumida",
        xm: "assumida",
        r2: "assumida",
        x2: "assumida",
      });
    }
    if (found.source === "catalog") {
      setParamMode("catalog");
      setCatForm({
        rated_kw: found.rated_kw,
        rated_rpm: found.rated_rpm ?? 1750,
        rated_current: found.rated_current ?? 11.4,
        no_load_current: found.no_load_current ?? 5.3,
        ip_in: found.ip_in ?? 7.4,
        cp_cn: found.cp_cn ?? 2.5,
        cmax_cn: found.cmax_cn ?? 3.1,
        eff_100_pct: found.eff_100_pct ?? 89.6,
        pf_100: found.pf_100 ?? 0.82,
        eff_75_pct: found.catalog_imported ? found.eff_75_pct ?? null : 89.5,
        eff_50_pct: found.catalog_imported ? found.eff_50_pct ?? null : 89.0,
        pf_75: found.catalog_imported ? found.pf_75 ?? null : 0.70,
        pf_50: found.catalog_imported ? found.pf_50 ?? null : 0.58,
        design_class: found.design_class ?? "B",
      });
      if (found.rated_current) {
        setLimIn(found.rated_current);
        setLimIlr(Math.round(found.rated_current * (found.ip_in ?? 7.0)));
      }
    } else if (found.source === "tests") {
      setParamMode("tests");
    } else {
      setParamMode("manual");
      setLimIn(15);
      setLimIlr(75);
    }
    setOpSpeed(found.rated_rpm ?? Math.round(((120 * found.frequency) / found.poles) * 0.97));
  }

  async function wrap<T>(fn: () => Promise<T>, onOk?: (res: T) => void) {
    setBusy(true);
    setError(null);
    try {
      const res = await fn();
      setHealth("online");
      onOk?.(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  function buildStartingPayload() {
    return {
      v_line: vLine,
      frequency: freq,
      poles,
      params,
      j_total_kgm2: inertia,
      p_rot_w: loss.friction_windage_w,
      load,
      feeder: {
        r_grid_ohm: 0.02,
        x_grid_ohm: 0.05,
        r_xfmr_ohm: 0.04,
        x_xfmr_ohm: feederX,
        r_cable_ohm: 0.02,
        x_cable_ohm: 0.03,
      },
      star_delta_switch_ratio: 0.85,
      autotrafo_tap: 0.65,
      soft_current_limit_a: Math.max(limIn * 2.5, 40),
      target_speed_ratio: 0.95,
      t_max_s: 15,
      n_points: 180,
    };
  }

  function buildLimitsPayload() {
    return {
      rated_current_a: limIn,
      locked_rotor_current_a: limIlr,
      t_locked_cold_s: limTCold,
      t_locked_hot_s: limTHot,
      rotor_thermal_capacity_j: limRotorJ,
    };
  }

  function handleApplyManual() {
    const keys: (keyof CircuitParams)[] = ["r1", "x1", "xm", "r2", "x2"];
    const next = { ...params };
    for (const k of keys) {
      const parsed = Number(manualDraft[k].trim().replace(",", "."));
      if (!manualDraft[k].trim() || !Number.isFinite(parsed) || parsed <= 0) {
        setError(`Preencha um valor numérico positivo para ${k.toUpperCase()} antes de aplicar.`);
        return;
      }
      next[k] = parsed;
    }
    setError(null);
    setParams(next);
    setParamOrigins({
      r1: "medida",
      x1: "medida",
      xm: "medida",
      r2: "medida",
      x2: "medida",
    });
  }

  function openNewMachineModal() {
    setNewMachineError(null);
    setNewMachineType("induction");
    setNewMachineSource(paramMode);
    setNewMachineForm({
      v_line: vLine,
      frequency: freq,
      poles,
      inertia_kgm2: inertia,
      r1: params.r1,
      x1: params.x1,
      xm: params.xm,
      r2: params.r2,
      x2: params.x2,
    });
    setNewMachineTests({
      r_term_ohm: testForm.r_term_ohm,
      connection: testForm.connection,
      t_meas_c: testForm.t_meas_c,
      t_ref_c: testForm.t_ref_c,
      v_nl: testForm.nl_v_line_v,
      i_nl: testForm.nl_current_a,
      p_nl: testForm.nl_power_w,
      v_bl: testForm.lr_v_line_v,
      i_bl: testForm.lr_current_a,
      p_bl: testForm.lr_power_w,
    });
    setNewMachineCat({
      rated_kw: catForm.rated_kw,
      rated_rpm: catForm.rated_rpm,
      rated_current: catForm.rated_current,
      no_load_current: catForm.no_load_current,
      ip_in: catForm.ip_in,
      cp_cn: catForm.cp_cn,
      cmax_cn: catForm.cmax_cn,
      eff_100_pct: catForm.eff_100_pct,
      pf_100: catForm.pf_100,
    });
    setShowNewMachineModal(true);
  }

  async function handleSaveCustomPreset() {
    const name = newPresetName.trim();
    if (name.length < 2) {
      setNewMachineError("Informe um nome com pelo menos 2 caracteres para a máquina.");
      return;
    }

    const useManual = newMachineSource === "manual";
    const useCatalog = newMachineSource === "catalog";
    const targetVLine = newMachineForm.v_line;
    const targetFreq = newMachineForm.frequency;
    const targetPoles = Math.round(newMachineForm.poles);
    const targetInertia = newMachineForm.inertia_kgm2;
    const targetParams = useManual
      ? {
          r1: newMachineForm.r1,
          x1: newMachineForm.x1,
          xm: newMachineForm.xm,
          r2: newMachineForm.r2,
          x2: newMachineForm.x2,
        }
      : params;

    if (useManual) {
      const checks = [
        { label: "V_L", val: targetVLine },
        { label: "f", val: targetFreq },
        { label: "Polos", val: targetPoles },
        { label: "J", val: targetInertia },
        { label: "R₁", val: targetParams.r1 },
        { label: "X₁", val: targetParams.x1 },
        { label: "Xₘ", val: targetParams.xm },
        { label: "R'₂", val: targetParams.r2 },
        { label: "X'₂", val: targetParams.x2 },
      ];
      const bad = checks.find((c) => !Number.isFinite(c.val) || c.val <= 0);
      if (bad) {
        setNewMachineError(`O campo "${bad.label}" deve ser um número positivo.`);
        return;
      }
    }

    setNewMachineError(null);
    await wrap(
      () =>
        api.saveCustomPreset({
          name,
          machine_type: newMachineType,
          source: newMachineSource,
          poles: targetPoles,
          v_line: targetVLine,
          frequency: targetFreq,
          rated_kw: useCatalog ? newMachineCat.rated_kw : loss.rated_kw,
          rated_rpm: useCatalog ? newMachineCat.rated_rpm : undefined,
          rated_current: useCatalog ? newMachineCat.rated_current : undefined,
          no_load_current: useCatalog ? newMachineCat.no_load_current : undefined,
          ip_in: useCatalog ? newMachineCat.ip_in : undefined,
          cp_cn: useCatalog ? newMachineCat.cp_cn : undefined,
          cmax_cn: useCatalog ? newMachineCat.cmax_cn : undefined,
          eff_100_pct: useCatalog ? newMachineCat.eff_100_pct : undefined,
          pf_100: useCatalog ? newMachineCat.pf_100 : undefined,
          inertia_kgm2: targetInertia,
          rated_torque_nm: load.torque_nm,
          loss_iron_w: loss.iron_w,
          loss_fw_w: loss.friction_windage_w,
          params: targetParams,
        }),
      (res) => {
        setPresets(res.presets);
        setPresetName(name);
        setNewPresetName("");
        setShowNewMachineModal(false);
        setVLine(targetVLine);
        setFreq(targetFreq);
        setPoles(targetPoles);
        setInertia(targetInertia);
        setParamMode(newMachineSource);
        if (useManual) {
          setParams(targetParams);
        } else if (newMachineSource === "tests") {
          setTestForm((prev) => ({ ...prev, ...newMachineTests }));
        } else if (useCatalog) {
          setCatForm((prev) => ({ ...prev, ...newMachineCat }));
        }
      }
    );
  }

  async function handleDeleteCustomPreset(name: string) {
    await wrap(
      () => api.deleteCustomPreset(name),
      (res) => {
        setPresets(res.presets);
        const fallback = res.presets[0];
        if (fallback) applyPreset(fallback.name);
      }
    );
  }

  async function handleEstimateTests() {
    await wrap(
      () =>
        api.estimateTests({
          ...testForm,
          method_name: "IEEE Std 112",
          standard: "IEEE Std 112",
          edition: "2017",
        }),
      (res) => {
        setTestResult(res);
        setParams(res.parameters);
        setParamOrigins({
          r1: (res.circuit_quantities?.r1?.origin ?? "medida") as ParamOrigin,
          x1: (res.circuit_quantities?.x1?.origin ?? "inferida") as ParamOrigin,
          xm: (res.circuit_quantities?.xm?.origin ?? "inferida") as ParamOrigin,
          r2: (res.circuit_quantities?.r2?.origin ?? "inferida") as ParamOrigin,
          x2: (res.circuit_quantities?.x2?.origin ?? "inferida") as ParamOrigin,
        });
      }
    );
  }

  function applyCatalogResult(res: any) {
    if (!res) return;
    setCatResult(res);
    setParams(res.parameters);
    setLoss((prev) => ({
      ...prev,
      iron_w: res.loss?.iron ?? res.loss?.iron_w ?? prev.iron_w,
      friction_windage_w:
        res.loss?.friction_windage ?? res.loss?.friction_windage_w ?? prev.friction_windage_w,
      rated_kw: catForm.rated_kw,
    }));
    setParamOrigins({
      r1: (res.circuit_quantities?.r1?.origin ?? "inferida") as ParamOrigin,
      x1: (res.circuit_quantities?.x1?.origin ?? "inferida") as ParamOrigin,
      xm: (res.circuit_quantities?.xm?.origin ?? "inferida") as ParamOrigin,
      r2: (res.circuit_quantities?.r2?.origin ?? "inferida") as ParamOrigin,
      x2: (res.circuit_quantities?.x2?.origin ?? "inferida") as ParamOrigin,
    });
  }

  function selectActiveRotorModel(model: "single_cage" | "double_cage") {
    setActiveRotorModel(model);
    const chosen = model === "double_cage" ? catResultDouble : catResultSingle;
    if (chosen) applyCatalogResult(chosen);
  }

  async function handleEstimateCatalog() {
    setBusy(true);
    setError(null);
    setCatErrorSingle(null);
    setCatErrorDouble(null);
    try {
      const baseBody = {
        poles,
        frequency: freq,
        v_line: vLine,
        ...catForm,
        use_refine: true,
      };
      const [singleRes, doubleRes] = await Promise.allSettled([
        api.estimateCatalog({ ...baseBody, rotor_model: "single_cage" }),
        api.estimateCatalog({ ...baseBody, rotor_model: "double_cage" }),
      ]);

      const sVal = singleRes.status === "fulfilled" ? singleRes.value : null;
      const dVal = doubleRes.status === "fulfilled" ? doubleRes.value : null;
      const sErr =
        singleRes.status === "rejected"
          ? singleRes.reason instanceof Error
            ? singleRes.reason.message
            : String(singleRes.reason)
          : null;
      const dErr =
        doubleRes.status === "rejected"
          ? doubleRes.reason instanceof Error
            ? doubleRes.reason.message
            : String(doubleRes.reason)
          : null;

      setCatResultSingle(sVal);
      setCatResultDouble(dVal);
      setCatErrorSingle(sErr);
      setCatErrorDouble(dErr);

      const preferred = activeRotorModel === "double_cage" ? dVal : sVal;
      const fallback = preferred ?? sVal ?? dVal;
      if (fallback) {
        if (!preferred && dVal && activeRotorModel === "single_cage") {
          setActiveRotorModel("double_cage");
        } else if (!preferred && sVal && activeRotorModel === "double_cage") {
          setActiveRotorModel("single_cage");
        }
        applyCatalogResult(fallback);
      } else {
        setError(sErr || dErr || "Falha ao estimar parâmetros a partir do catálogo.");
      }
    } finally {
      setBusy(false);
    }
  }

  async function runSimulationAndOp(targetSpeed = opSpeed) {
    await wrap(async () => {
      const [sim, op] = await Promise.all([
        api.simulate({
          v_line: vLine,
          frequency: freq,
          poles,
          params,
          load,
          soft_k: 0.7,
          n_points: 200,
        }),
        api.operatingPoint({
          v_line: vLine,
          frequency: freq,
          poles,
          params,
          loss,
          speed_rpm: targetSpeed,
        }),
      ]);
      return { sim, op };
    }, ({ sim, op }) => {
      setSimResult(sim);
      setOpResult(op);
    });
  }

  async function updateOperatingPoint(speed: number) {
    setOpSpeed(speed);
    if (!simResult) return;
    try {
      const op = await api.operatingPoint({
        v_line: vLine,
        frequency: freq,
        poles,
        params,
        loss,
        speed_rpm: speed,
      });
      setOpResult(op);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function handleGenerateReport() {
    if (load.kind === "none") {
      setError("Selecione uma carga (diferente de 'Sem carga') para gerar o relatório técnico.");
      return;
    }
    await wrap(
      () =>
        api.reportMarkdown({
          title: `Relatório MotorLab — ${presetName}`,
          v_line: vLine,
          frequency: freq,
          poles,
          params,
          loss,
          load,
          inertia_kgm2: inertia,
          start_kind: "Direta",
          switch_rpm: Math.round(syncRpm * 0.85),
          soft_k: 0.7,
          soft_ramp_time_s: 2.0,
          use_limits: false,
        }),
      (res) => setReportModal(res)
    );
  }

  function downloadText(filename: string, content: string, mime = "text/markdown") {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function handleRunStarting() {
    const starting = buildStartingPayload();
    const limits = buildLimitsPayload();
    await wrap(async () => {
      const [comp, env, rt] = await Promise.all([
        api.startingCompare(starting),
        api.thermalEnvelope({ starting, limits, export_points: 120 }),
        api.thermalResistance({
          v_line: vLine,
          frequency: freq,
          poles,
          params,
          j_total_kgm2: inertia,
          p_rot_w: loss.friction_windage_w,
          load,
          feeder: starting.feeder,
          t_ref_c: 25,
          t_cold_c: 25,
          t_hot_c: 115,
          stator_material: "copper",
          rotor_material: "aluminum",
        }),
      ]);
      return { comp, env, rt };
    }, ({ comp, env, rt }) => {
      setStartResult(comp);
      setEnvResult(env);
      setRtResult(rt);
    });
  }

  async function handleRunDq() {
    const requestedMode = dqMode;
    await wrap(
      () =>
        api.dqTransient({
          v_line_rms_v: vLine,
          freq_hz: freq,
          poles,
          params,
          j_total_kgm2: inertia,
          p_rot_w: loss.friction_windage_w,
          load,
          mode: requestedMode,
          switch_time_s: 0.18,
          dead_time_s: 0.05,
          t_end_s: 0.45,
          max_step_s: 0.0005,
        }),
      (res) => {
        setDqResult(res);
        setDqResultMode(requestedMode);
      }
    );
  }

  async function handleRunVf() {
    await wrap(
      () =>
        api.vfDrive({
          v_rated_line_v: vLine,
          f_rated_hz: freq,
          poles,
          params,
          v_boost_pct: vfBoost,
          f_min_hz: 5,
          f_max_hz: 120,
          n_freqs: 60,
          slip_freq_hz: 1.5,
        }),
      (res) => setVfResult(res)
    );
  }

  async function handleRunSat() {
    await wrap(
      () =>
        api.saturation({
          freq_hz: freq,
          poles,
          params,
          i_sat_a: satISat,
          exponent: 4.0,
          v_min_v: vLine * 0.4,
          v_max_v: vLine * 1.35,
          n_voltages: 30,
          operating_v_line_v: vLine,
          operating_slip: 0.03,
        }),
      (res) => setSatResult(res)
    );
  }

  async function handleBuildContract() {
    const starting = buildStartingPayload();
    const limits = buildLimitsPayload();
    await wrap(
      () =>
        api.engcalcContract({
          motor_id: presetName,
          motor_source: paramMode === "catalog" ? "catalog+estimated" : paramMode,
          starting,
          limits,
          export_points: 60,
        }),
      (res) => setContract(res)
    );
  }

  // Chart helpers for Simulação & Curvas
  const torqueRegions: ChartRegion[] = useMemo(() => {
    const ns = simResult?.sync_speed_rpm ?? syncRpm;
    return [
      { x0: -0.5 * ns, x1: 0, label: "Frenagem", fill: "rgba(248, 113, 113, 0.08)", textColor: "#fca5a5" },
      { x0: 0, x1: ns, label: "Motor", fill: "rgba(20, 184, 166, 0.08)", textColor: "#5eead4" },
      { x0: ns, x1: 1.5 * ns, label: "Gerador", fill: "rgba(56, 189, 248, 0.08)", textColor: "#7dd3fc" },
    ];
  }, [simResult, syncRpm]);

  const torqueMarkers: ChartMarker[] = useMemo(() => {
    const ms: ChartMarker[] = [];
    if (simResult?.n_tmax_rpm != null && simResult?.t_max_nm != null) {
      ms.push({
        x: simResult.n_tmax_rpm,
        y: simResult.t_max_nm,
        label: `Tₘáₓ (${fmt(simResult.t_max_nm, 1)} N·m)`,
        color: "#f87171",
        shape: "circle",
      });
    }
    if (simResult?.stable_crossing) {
      ms.push({
        x: simResult.stable_crossing.speed_rpm,
        y: simResult.stable_crossing.torque_nm,
        label: `Cruzamento estável (${fmt(simResult.stable_crossing.speed_rpm, 0)} rpm)`,
        color: "#34d399",
        shape: "diamond",
      });
    }
    if (opResult?.torque_point_nm != null) {
      ms.push({
        x: opResult.speed_rpm,
        y: opResult.torque_point_nm,
        label: `Ponto de operação (${fmt(opResult.speed_rpm, 0)} rpm)`,
        color: "#f59e0b",
        shape: "square",
      });
    }
    return ms;
  }, [simResult, opResult]);

  function renderLoadFields() {
    return (
      <div className="form-grid">
        <div className="field" style={{ gridColumn: "span 2" }}>
          <label>Perfil da carga mecânica</label>
          <select
            value={load.kind}
            onChange={(e) => setLoad({ ...load, kind: e.target.value as LoadKind })}
          >
            {LOAD_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </div>

        {(load.kind === "constant" ||
          load.kind === "quadratic" ||
          load.kind === "static_head_pump") && (
          <div className="field">
            <label>Torque nominal da carga (N·m)</label>
            <input
              type="number"
              step="0.5"
              value={load.torque_nm}
              onChange={(e) => setLoad({ ...load, torque_nm: numVal(e.target.value, load.torque_nm) })}
            />
          </div>
        )}

        {(load.kind === "quadratic" || load.kind === "static_head_pump") && (
          <div className="field">
            <label>Velocidade nominal da carga (rpm)</label>
            <input
              type="number"
              step="10"
              value={load.speed_rpm}
              onChange={(e) => setLoad({ ...load, speed_rpm: numVal(e.target.value, load.speed_rpm) })}
            />
          </div>
        )}

        {load.kind === "static_head_pump" && (
          <div className="field">
            <label>Parcela estática inicial (N·m)</label>
            <input
              type="number"
              step="0.5"
              value={load.torque_static_nm}
              onChange={(e) =>
                setLoad({ ...load, torque_static_nm: numVal(e.target.value, load.torque_static_nm) })
              }
            />
            <small>Torque mínimo já em 0 rpm (altura estática)</small>
          </div>
        )}

        {load.kind === "constant_power" && (
          <>
            <div className="field">
              <label>Potência mecânica constante (W)</label>
              <input
                type="number"
                step="100"
                value={load.power_w}
                onChange={(e) => setLoad({ ...load, power_w: numVal(e.target.value, load.power_w) })}
              />
            </div>
            <div className="field">
              <label>Velocidade mínima (rpm)</label>
              <input
                type="number"
                step="10"
                value={load.speed_min_rpm}
                onChange={(e) =>
                  setLoad({ ...load, speed_min_rpm: numVal(e.target.value, load.speed_min_rpm) })
                }
              />
              <small>Evita divisão por zero em baixa rotação</small>
            </div>
          </>
        )}
      </div>
    );
  }

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">
          <h1>
            <span className="dot" /> MotorLab v3.2
          </h1>
          <p>FastAPI + React · Laboratório</p>
        </div>

        <nav className="nav">
          {NAV.map((item) => (
            <button
              key={item.id}
              className={screen === item.id ? "active" : ""}
              onClick={() => setScreen(item.id)}
            >
              {item.label}
            </button>
          ))}
        </nav>

        <div className="side-footer">
          <div>
            Servidor API:{" "}
            <span className={health === "online" ? "status-ok" : "status-bad"}>
              {health}
            </span>
          </div>
          <div style={{ marginTop: 6, fontSize: 11.5 }}>
            R₁={fmt(params.r1)} · R'₂={fmt(params.r2)} · Xₘ={fmt(params.xm, 1)} Ω
          </div>
          <div style={{ marginTop: 2, fontSize: 11 }}>
            {vLine} V · {freq} Hz · {poles} polos
          </div>
        </div>
      </aside>

      <main className="main">
        <header className="topbar">
          <div>
            <h2>{NAV.find((n) => n.id === screen)?.label}</h2>
            <p>
              {vLine} V · {freq} Hz · {poles} polos · nₛ = {fmt(syncRpm, 0)} rpm · J ={" "}
              {fmt(inertia, 2)} kg·m²
            </p>
          </div>

          <div className="preset-bar">
            <div className="preset-selector">
              <input
                className="preset-filter"
                type="search"
                aria-label="Buscar motores por fabricante, potência, código ou família"
                placeholder="Buscar fabricante, potência, código ou família"
                value={presetFilter}
                onChange={(e) => setPresetFilter(e.target.value)}
              />
              <select
                aria-label="Preset de motor"
                value={presetName}
                onChange={(e) => applyPreset(e.target.value)}
              >
                {selectedPreset && !visiblePresets.some((p) => p.name === presetName) && (
                  <option value={presetName}>
                    {selectedPreset.name} — selecionado, fora do filtro
                  </option>
                )}
                {visiblePresets.map((p) => (
                  <option key={p.custom ? `${p.name} (Personalizado)` : p.name} value={p.name}>
                    {p.name}
                    {p.catalog_verified ? " · Catálogo verificado" : ""}
                  </option>
                ))}
                {visiblePresets.length === 0 && (
                  <option value="" disabled>
                    Nenhum outro preset corresponde à busca
                  </option>
                )}
              </select>
              {selectedPreset?.catalog_verified && (
                <span className="badge badge-ok">Catálogo verificado</span>
              )}
            </div>
            <button className="btn btn-ghost no-print" onClick={handleGenerateReport} disabled={busy}>
              Relatório / Imprimir
            </button>
            <button
              className="btn btn-primary no-print"
              onClick={openNewMachineModal}
              disabled={busy}
            >
              Nova máquina
            </button>
            {presets.find((x) => x.name === presetName)?.custom && (
              <button
                className="btn btn-ghost no-print"
                style={{ color: "#fca5a5", borderColor: "rgba(248, 113, 113, 0.45)" }}
                onClick={() => handleDeleteCustomPreset(presetName)}
                disabled={busy}
                title="Excluir preset personalizado selecionado"
              >
                Excluir
              </button>
            )}
          </div>
        </header>

        {showNewMachineModal && (
          <div
            className="modal-backdrop no-print"
            role="dialog"
            aria-modal="true"
            aria-labelledby="new-machine-title"
            onClick={(e) => {
              if (e.target === e.currentTarget && !busy) setShowNewMachineModal(false);
            }}
          >
            <div className="modal-card">
              <h3 id="new-machine-title">Nova máquina</h3>
              <p className="hint" style={{ marginTop: 0, marginBottom: 14 }}>
                Cadastre um novo preset personalizado salvo em <code>presets_custom.json</code>.
              </p>

              {newMachineError && <div className="alert-err" style={{ marginBottom: 12 }}>{newMachineError}</div>}

              <div className="form-grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 12 }}>
                <label className="field" style={{ gridColumn: "1 / -1" }}>
                  <span>Tipo de máquina</span>
                  <select
                    value={newMachineType}
                    onChange={(e) => setNewMachineType(e.target.value as "induction")}
                  >
                    <option value="induction">Motor de indução trifásico</option>
                    <option value="sync" disabled>
                      Motor síncrono (em breve)
                    </option>
                    <option value="dc" disabled>
                      Motor de corrente contínua (em breve)
                    </option>
                  </select>
                </label>

                <label className="field" style={{ gridColumn: "1 / -1" }}>
                  <span>Nome da máquina / preset</span>
                  <input
                    type="text"
                    placeholder="Ex.: Bomba Casa 1 (7,5 cv)"
                    value={newPresetName}
                    onChange={(e) => setNewPresetName(e.target.value)}
                    autoFocus
                  />
                </label>

                <label className="field" style={{ gridColumn: "1 / -1" }}>
                  <span>Origem do cadastro</span>
                  <select
                    value={newMachineSource}
                    onChange={(e) =>
                      setNewMachineSource(e.target.value as "manual" | "tests" | "catalog")
                    }
                  >
                    <option value="manual">Digitar valores</option>
                    <option value="tests">Ensaios de bancada (IEEE Std 112)</option>
                    <option value="catalog">Placa / catálogo</option>
                  </select>
                </label>

                {newMachineSource === "tests" && (
                  <>
                    <label className="field">
                      <span>R_borne (Ω)</span>
                      <input
                        type="number"
                        step="any"
                        value={newMachineTests.r_term_ohm}
                        onChange={(e) =>
                          setNewMachineTests({
                            ...newMachineTests,
                            r_term_ohm: Number(e.target.value),
                          })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>Ligação</span>
                      <select
                        value={newMachineTests.connection}
                        onChange={(e) =>
                          setNewMachineTests({ ...newMachineTests, connection: e.target.value })
                        }
                      >
                        <option value="Y">Estrela (Y)</option>
                        <option value="D">Triângulo (Δ)</option>
                      </select>
                    </label>
                    <label className="field">
                      <span>T medição (°C)</span>
                      <input
                        type="number"
                        step="any"
                        value={newMachineTests.t_meas_c}
                        onChange={(e) =>
                          setNewMachineTests({
                            ...newMachineTests,
                            t_meas_c: Number(e.target.value),
                          })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>T referência (°C)</span>
                      <input
                        type="number"
                        step="any"
                        value={newMachineTests.t_ref_c}
                        onChange={(e) =>
                          setNewMachineTests({
                            ...newMachineTests,
                            t_ref_c: Number(e.target.value),
                          })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>V_vazio (V)</span>
                      <input
                        type="number"
                        step="any"
                        value={newMachineTests.v_nl}
                        onChange={(e) =>
                          setNewMachineTests({ ...newMachineTests, v_nl: Number(e.target.value) })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>I_vazio (A)</span>
                      <input
                        type="number"
                        step="any"
                        value={newMachineTests.i_nl}
                        onChange={(e) =>
                          setNewMachineTests({ ...newMachineTests, i_nl: Number(e.target.value) })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>P_vazio (W)</span>
                      <input
                        type="number"
                        step="any"
                        value={newMachineTests.p_nl}
                        onChange={(e) =>
                          setNewMachineTests({ ...newMachineTests, p_nl: Number(e.target.value) })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>V_bloq (V)</span>
                      <input
                        type="number"
                        step="any"
                        value={newMachineTests.v_bl}
                        onChange={(e) =>
                          setNewMachineTests({ ...newMachineTests, v_bl: Number(e.target.value) })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>I_bloq (A)</span>
                      <input
                        type="number"
                        step="any"
                        value={newMachineTests.i_bl}
                        onChange={(e) =>
                          setNewMachineTests({ ...newMachineTests, i_bl: Number(e.target.value) })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>P_bloq (W)</span>
                      <input
                        type="number"
                        step="any"
                        value={newMachineTests.p_bl}
                        onChange={(e) =>
                          setNewMachineTests({ ...newMachineTests, p_bl: Number(e.target.value) })
                        }
                      />
                    </label>
                  </>
                )}

                {newMachineSource === "catalog" && (
                  <>
                    <label className="field">
                      <span>Potência (kW)</span>
                      <input
                        type="number"
                        step="any"
                        value={newMachineCat.rated_kw}
                        onChange={(e) =>
                          setNewMachineCat({ ...newMachineCat, rated_kw: Number(e.target.value) })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>Rotação nominal (rpm)</span>
                      <input
                        type="number"
                        step="any"
                        value={newMachineCat.rated_rpm}
                        onChange={(e) =>
                          setNewMachineCat({ ...newMachineCat, rated_rpm: Number(e.target.value) })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>Iₙ (A)</span>
                      <input
                        type="number"
                        step="any"
                        value={newMachineCat.rated_current}
                        onChange={(e) =>
                          setNewMachineCat({
                            ...newMachineCat,
                            rated_current: Number(e.target.value),
                          })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>I₀ (A)</span>
                      <input
                        type="number"
                        step="any"
                        value={newMachineCat.no_load_current}
                        onChange={(e) =>
                          setNewMachineCat({
                            ...newMachineCat,
                            no_load_current: Number(e.target.value),
                          })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>Iₚ / Iₙ</span>
                      <input
                        type="number"
                        step="any"
                        value={newMachineCat.ip_in}
                        onChange={(e) =>
                          setNewMachineCat({ ...newMachineCat, ip_in: Number(e.target.value) })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>Cₚ / Cₙ</span>
                      <input
                        type="number"
                        step="any"
                        value={newMachineCat.cp_cn}
                        onChange={(e) =>
                          setNewMachineCat({ ...newMachineCat, cp_cn: Number(e.target.value) })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>Cmáx / Cₙ</span>
                      <input
                        type="number"
                        step="any"
                        value={newMachineCat.cmax_cn}
                        onChange={(e) =>
                          setNewMachineCat({ ...newMachineCat, cmax_cn: Number(e.target.value) })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>Rendimento 100% (%)</span>
                      <input
                        type="number"
                        step="any"
                        value={newMachineCat.eff_100_pct}
                        onChange={(e) =>
                          setNewMachineCat({
                            ...newMachineCat,
                            eff_100_pct: Number(e.target.value),
                          })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>cos φ 100%</span>
                      <input
                        type="number"
                        step="0.01"
                        value={newMachineCat.pf_100}
                        onChange={(e) =>
                          setNewMachineCat({ ...newMachineCat, pf_100: Number(e.target.value) })
                        }
                      />
                    </label>
                  </>
                )}

                {newMachineSource === "manual" && (
                  <>
                    <label className="field">
                      <span>Tensão de linha V_L (V)</span>
                      <input
                        type="number"
                        step="any"
                        min="0.01"
                        value={newMachineForm.v_line}
                        onChange={(e) =>
                          setNewMachineForm({ ...newMachineForm, v_line: Number(e.target.value) })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>Frequência f (Hz)</span>
                      <input
                        type="number"
                        step="any"
                        min="0.01"
                        value={newMachineForm.frequency}
                        onChange={(e) =>
                          setNewMachineForm({ ...newMachineForm, frequency: Number(e.target.value) })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>Polos</span>
                      <input
                        type="number"
                        step="2"
                        min="2"
                        max="16"
                        value={newMachineForm.poles}
                        onChange={(e) =>
                          setNewMachineForm({ ...newMachineForm, poles: Number(e.target.value) })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>Inércia J (kg·m²)</span>
                      <input
                        type="number"
                        step="any"
                        min="0.0001"
                        value={newMachineForm.inertia_kgm2}
                        onChange={(e) =>
                          setNewMachineForm({
                            ...newMachineForm,
                            inertia_kgm2: Number(e.target.value),
                          })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>R₁ (Ω)</span>
                      <input
                        type="number"
                        step="any"
                        min="0.0001"
                        value={newMachineForm.r1}
                        onChange={(e) =>
                          setNewMachineForm({ ...newMachineForm, r1: Number(e.target.value) })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>X₁ (Ω)</span>
                      <input
                        type="number"
                        step="any"
                        min="0.0001"
                        value={newMachineForm.x1}
                        onChange={(e) =>
                          setNewMachineForm({ ...newMachineForm, x1: Number(e.target.value) })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>Xₘ (Ω)</span>
                      <input
                        type="number"
                        step="any"
                        min="0.0001"
                        value={newMachineForm.xm}
                        onChange={(e) =>
                          setNewMachineForm({ ...newMachineForm, xm: Number(e.target.value) })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>R'₂ (Ω)</span>
                      <input
                        type="number"
                        step="any"
                        min="0.0001"
                        value={newMachineForm.r2}
                        onChange={(e) =>
                          setNewMachineForm({ ...newMachineForm, r2: Number(e.target.value) })
                        }
                      />
                    </label>
                    <label className="field">
                      <span>X'₂ (Ω)</span>
                      <input
                        type="number"
                        step="any"
                        min="0.0001"
                        value={newMachineForm.x2}
                        onChange={(e) =>
                          setNewMachineForm({ ...newMachineForm, x2: Number(e.target.value) })
                        }
                      />
                    </label>
                  </>
                )}
              </div>

              <div className="modal-actions">
                <button
                  className="btn btn-ghost"
                  onClick={() => setShowNewMachineModal(false)}
                  disabled={busy}
                >
                  Cancelar
                </button>
                <button
                  className="btn btn-primary"
                  onClick={handleSaveCustomPreset}
                  disabled={busy || newPresetName.trim().length < 2}
                >
                  Salvar máquina
                </button>
              </div>
            </div>
          </div>
        )}

        {error && <div className="alert-err">{error}</div>}

        {reportModal && (
          <div className="card" style={{ borderColor: "var(--accent)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10 }}>
              <h3 style={{ margin: 0 }}>Relatório Técnico — {presetName}</h3>
              <div className="no-print" style={{ display: "flex", gap: 8 }}>
                <button
                  className="btn btn-ghost"
                  onClick={() => window.print()}
                >
                  Imprimir / Salvar PDF
                </button>
                <button
                  className="btn btn-ghost"
                  onClick={() =>
                    downloadText(
                      `relatorio_motorlab_${presetName.replace(/\W+/g, "_").toLowerCase()}.md`,
                      reportModal.markdown
                    )
                  }
                >
                  Baixar .md
                </button>
                <button className="btn btn-ghost" onClick={() => setReportModal(null)}>
                  Fechar
                </button>
              </div>
            </div>
            <p className="hint" style={{ marginTop: 8 }}>
              Parecer geral: <strong>{reportModal.overall}</strong>
              {reportModal.unverified.length > 0 &&
                ` · Itens não verificados: ${reportModal.unverified.join(", ")}`}
            </p>
            <pre className="json-box" style={{ whiteSpace: "pre-wrap", fontFamily: "inherit" }}>
              {reportModal.markdown}
            </pre>
          </div>
        )}

        {/* ==================== 1. MOTOR & ESTIMAÇÃO ==================== */}
        {screen === "motor" && (
          <>
            <div className="card">
              <h3>Dados da rede e inércia mecânica</h3>
              <div className="form-grid">
                <div className="field">
                  <label>Tensão de linha V_L (V)</label>
                  <input
                    type="number"
                    value={vLine}
                    onChange={(e) => setVLine(numVal(e.target.value, vLine))}
                  />
                </div>
                <div className="field">
                  <label>Frequência (Hz)</label>
                  <input
                    type="number"
                    value={freq}
                    onChange={(e) => setFreq(numVal(e.target.value, freq))}
                  />
                </div>
                <div className="field">
                  <label>Número de polos</label>
                  <input
                    type="number"
                    step="2"
                    min="2"
                    value={poles}
                    onChange={(e) => setPoles(Math.max(2, Math.round(numVal(e.target.value, poles))))}
                  />
                </div>
                <div className="field">
                  <label>Inércia total J (kg·m²)</label>
                  <input
                    type="number"
                    step="0.05"
                    value={inertia}
                    onChange={(e) => setInertia(numVal(e.target.value, inertia))}
                  />
                </div>
              </div>
            </div>

            <div className="subtabs">
              <button
                className={paramMode === "manual" ? "active" : ""}
                onClick={() => setParamMode("manual")}
              >
                Digitar valores
              </button>
              <button
                className={paramMode === "tests" ? "active" : ""}
                onClick={() => setParamMode("tests")}
              >
                Calcular a partir de ensaios (IEEE 112)
              </button>
              <button
                className={paramMode === "catalog" ? "active" : ""}
                onClick={() => setParamMode("catalog")}
              >
                Estimar a partir de placa / catálogo
              </button>
            </div>

            {paramMode === "manual" && (
              <div className="card">
                <h3>Parâmetros do circuito equivalente (por fase, Ω)</h3>
                <p className="hint">
                  Digite diretamente os valores conhecidos do motor. Os campos começam vazios para
                  não misturar com nenhum motor didático ou de catálogo.
                </p>
                <div className="form-grid">
                  {(
                    [
                      ["r1", "R₁ (Ω) — estator", "ex.: 0,50"],
                      ["x1", "X₁ (Ω) — dispersão estator", "ex.: 1,00"],
                      ["xm", "Xₘ (Ω) — magnetização", "ex.: 30,0"],
                      ["r2", "R'₂ (Ω) — rotor referido", "ex.: 0,40"],
                      ["x2", "X'₂ (Ω) — dispersão rotor", "ex.: 1,20"],
                    ] as [keyof CircuitParams, string, string][]
                  ).map(([key, label, ph]) => (
                    <div className="field" key={key}>
                      <label>{label}</label>
                      <input
                        type="text"
                        inputMode="decimal"
                        placeholder={ph}
                        value={manualDraft[key]}
                        onChange={(e) =>
                          setManualDraft({ ...manualDraft, [key]: e.target.value })
                        }
                      />
                    </div>
                  ))}
                </div>
                <button className="btn" onClick={handleApplyManual} style={{ marginBottom: 14 }}>
                  Aplicar parâmetros digitados
                </button>
                <div className="form-grid">
                  <div className="field">
                    <label>
                      Perdas no ferro (W) <OriginBadge origin="assumida" />
                    </label>
                    <input
                      type="number"
                      value={loss.iron_w}
                      onChange={(e) => setLoss({ ...loss, iron_w: numVal(e.target.value, loss.iron_w) })}
                    />
                  </div>
                  <div className="field">
                    <label>
                      Atrito e ventilação (W) <OriginBadge origin="assumida" />
                    </label>
                    <input
                      type="number"
                      value={loss.friction_windage_w}
                      onChange={(e) =>
                        setLoss({ ...loss, friction_windage_w: numVal(e.target.value, loss.friction_windage_w) })
                      }
                    />
                  </div>
                  <div className="field">
                    <label>
                      Suplementares (% da entrada) <OriginBadge origin="assumida" />
                    </label>
                    <input
                      type="number"
                      step="0.1"
                      value={loss.stray_fraction_pct}
                      onChange={(e) =>
                        setLoss({ ...loss, stray_fraction_pct: numVal(e.target.value, loss.stray_fraction_pct) })
                      }
                    />
                  </div>
                </div>
              </div>
            )}

            {paramMode === "tests" && (
              <div className="card">
                <h3>Ensaios de bancada (IEEE Std 112)</h3>
                <p className="hint">
                  Use exclusivamente os resultados de ensaio em corrente contínua, a vazio e com
                  rotor bloqueado para inferir os 5 parâmetros do circuito equivalente.
                </p>
                <div className="form-grid">
                  <div className="field">
                    <label>Ligação do estator</label>
                    <select
                      value={testForm.connection}
                      onChange={(e) => setTestForm({ ...testForm, connection: e.target.value })}
                    >
                      <option value="Y">Estrela (Y)</option>
                      <option value="D">Triângulo (Δ)</option>
                    </select>
                  </div>
                  <div className="field">
                    <label>R entre terminais CC (Ω)</label>
                    <input
                      type="number"
                      step="0.01"
                      value={testForm.r_term_ohm}
                      onChange={(e) =>
                        setTestForm({ ...testForm, r_term_ohm: numVal(e.target.value, testForm.r_term_ohm) })
                      }
                    />
                  </div>
                  <div className="field">
                    <label>Temp. medição CC (°C)</label>
                    <input
                      type="number"
                      value={testForm.t_meas_c}
                      onChange={(e) =>
                        setTestForm({ ...testForm, t_meas_c: numVal(e.target.value, testForm.t_meas_c) })
                      }
                    />
                  </div>
                  <div className="field">
                    <label>Temp. referência (°C)</label>
                    <input
                      type="number"
                      value={testForm.t_ref_c}
                      onChange={(e) =>
                        setTestForm({ ...testForm, t_ref_c: numVal(e.target.value, testForm.t_ref_c) })
                      }
                    />
                  </div>
                  <div className="field">
                    <label>A vazio — V_L (V)</label>
                    <input
                      type="number"
                      value={testForm.nl_v_line_v}
                      onChange={(e) =>
                        setTestForm({ ...testForm, nl_v_line_v: numVal(e.target.value, testForm.nl_v_line_v) })
                      }
                    />
                  </div>
                  <div className="field">
                    <label>A vazio — I₀ (A)</label>
                    <input
                      type="number"
                      step="0.05"
                      value={testForm.nl_current_a}
                      onChange={(e) =>
                        setTestForm({ ...testForm, nl_current_a: numVal(e.target.value, testForm.nl_current_a) })
                      }
                    />
                  </div>
                  <div className="field">
                    <label>A vazio — P₀ (W)</label>
                    <input
                      type="number"
                      value={testForm.nl_power_w}
                      onChange={(e) =>
                        setTestForm({ ...testForm, nl_power_w: numVal(e.target.value, testForm.nl_power_w) })
                      }
                    />
                  </div>
                  <div className="field">
                    <label>Rotor bloq. — V_L (V)</label>
                    <input
                      type="number"
                      value={testForm.lr_v_line_v}
                      onChange={(e) =>
                        setTestForm({ ...testForm, lr_v_line_v: numVal(e.target.value, testForm.lr_v_line_v) })
                      }
                    />
                  </div>
                  <div className="field">
                    <label>Rotor bloq. — I (A)</label>
                    <input
                      type="number"
                      step="0.1"
                      value={testForm.lr_current_a}
                      onChange={(e) =>
                        setTestForm({ ...testForm, lr_current_a: numVal(e.target.value, testForm.lr_current_a) })
                      }
                    />
                  </div>
                  <div className="field">
                    <label>Rotor bloq. — P (W)</label>
                    <input
                      type="number"
                      value={testForm.lr_power_w}
                      onChange={(e) =>
                        setTestForm({ ...testForm, lr_power_w: numVal(e.target.value, testForm.lr_power_w) })
                      }
                    />
                  </div>
                  <div className="field">
                    <label>Freq. rotor bloq. (Hz)</label>
                    <input
                      type="number"
                      value={testForm.lr_freq_hz}
                      onChange={(e) =>
                        setTestForm({ ...testForm, lr_freq_hz: numVal(e.target.value, testForm.lr_freq_hz) })
                      }
                    />
                  </div>
                </div>
                <button className="btn" onClick={handleEstimateTests} disabled={busy}>
                  Calcular e aplicar parâmetros
                </button>
                {testResult && (
                  <p className="hint" style={{ marginTop: 10, color: "var(--green)" }}>
                    Parâmetros calculados e aplicados ao motor ativo.
                  </p>
                )}
              </div>
            )}

            {paramMode === "catalog" && (
              <div className="card">
                <h3>Estimar a partir de placa / catálogo</h3>
                <p className="hint">
                  Preencha com os dados de <strong>um único motor</strong> (use o seletor de presets
                  no topo para carregar WEG W22 5,5 kW ou 7,5 kW sem misturar placas).
                </p>
                <div className="form-grid">
                  <div className="field">
                    <label>Potência nominal (kW)</label>
                    <input
                      type="number"
                      step="0.1"
                      value={catForm.rated_kw}
                      onChange={(e) => setCatForm({ ...catForm, rated_kw: numVal(e.target.value, catForm.rated_kw) })}
                    />
                  </div>
                  <div className="field">
                    <label>Rotação nominal (rpm)</label>
                    <input
                      type="number"
                      value={catForm.rated_rpm}
                      onChange={(e) => setCatForm({ ...catForm, rated_rpm: numVal(e.target.value, catForm.rated_rpm) })}
                    />
                  </div>
                  <div className="field">
                    <label>Corrente nominal Iₙ (A)</label>
                    <input
                      type="number"
                      step="0.1"
                      value={catForm.rated_current}
                      onChange={(e) =>
                        setCatForm({ ...catForm, rated_current: numVal(e.target.value, catForm.rated_current) })
                      }
                    />
                  </div>
                  <div className="field">
                    <label>Corrente a vazio I₀ (A)</label>
                    <input
                      type="number"
                      step="0.05"
                      value={catForm.no_load_current}
                      onChange={(e) =>
                        setCatForm({ ...catForm, no_load_current: numVal(e.target.value, catForm.no_load_current) })
                      }
                    />
                  </div>
                  <div className="field">
                    <label>Relação Iₚ / Iₙ</label>
                    <input
                      type="number"
                      step="0.1"
                      value={catForm.ip_in}
                      onChange={(e) => setCatForm({ ...catForm, ip_in: numVal(e.target.value, catForm.ip_in) })}
                    />
                  </div>
                  <div className="field">
                    <label>Relação Cₚ / Cₙ</label>
                    <input
                      type="number"
                      step="0.1"
                      value={catForm.cp_cn}
                      onChange={(e) => setCatForm({ ...catForm, cp_cn: numVal(e.target.value, catForm.cp_cn) })}
                    />
                  </div>
                  <div className="field">
                    <label>Rendimento 100% (%)</label>
                    <input
                      type="number"
                      step="0.1"
                      value={catForm.eff_100_pct}
                      onChange={(e) =>
                        setCatForm({ ...catForm, eff_100_pct: numVal(e.target.value, catForm.eff_100_pct) })
                      }
                    />
                  </div>
                  <div className="field">
                    <label>Fator de potência 100%</label>
                    <input
                      type="number"
                      step="0.01"
                      value={catForm.pf_100}
                      onChange={(e) => setCatForm({ ...catForm, pf_100: numVal(e.target.value, catForm.pf_100) })}
                    />
                  </div>
                  <div className="field" style={{ gridColumn: "1 / -1" }}>
                    <label>Modelo de rotor ativo na simulação</label>
                    <select
                      value={activeRotorModel}
                      onChange={(e) =>
                        selectActiveRotorModel(e.target.value as "single_cage" | "double_cage")
                      }
                    >
                      <option value="single_cage">
                        Gaiola simples (5 parâmetros — mais rápido)
                      </option>
                      <option value="double_cage">
                        Dupla gaiola / 7d (barra profunda — maior precisão em Iₚ e Cₚ/Cₙ)
                      </option>
                    </select>
                  </div>
                </div>
                <button className="btn" onClick={handleEstimateCatalog} disabled={busy}>
                  Estimar e aplicar parâmetros
                </button>
              </div>
            )}

            <div className="card">
              <h3>Parâmetros Equivalentes do Motor</h3>
              <table>
                <thead>
                  <tr>
                    <th>Grandeza</th>
                    <th className="num">Valor</th>
                    <th>Unidade</th>
                    <th>Origem</th>
                  </tr>
                </thead>
                <tbody>
                  {(
                    [
                      ["r1", "R₁ (resistência do estator)"],
                      ["x1", "X₁ (dispersão do estator)"],
                      ["xm", "Xₘ (reatância de magnetização)"],
                      ["r2", "R'₂ (resistência do rotor referida)"],
                      ["x2", "X'₂ (dispersão do rotor referida)"],
                    ] as [keyof CircuitParams, string][]
                  ).map(([key, label]) => (
                    <tr key={key}>
                      <td>{label}</td>
                      <td className="num">{fmt(params[key], 4)}</td>
                      <td>Ω</td>
                      <td>
                        <OriginBadge origin={paramOrigins[key]} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <TheveninCircuit
                vLine={vLine}
                params={params}
                slipPct={opResult?.slip_pct ?? 3.0}
              />
            </div>

            {(catResultSingle?.fit_rows?.length > 0 || catResultDouble?.fit_rows?.length > 0) && (() => {
              const singleRows: Record<string, any>[] = catResultSingle?.fit_rows ?? [];
              const doubleRows: Record<string, any>[] = catResultDouble?.fit_rows ?? [];
              const baseRows = singleRows.length > 0 ? singleRows : doubleRows;

              const errColorFor = (label: string, errVal: number) => {
                const absErr = Math.abs(errVal);
                const lower = label.toLowerCase();
                const isStrict =
                  lower.includes("rendimento") ||
                  lower.includes("rotação") ||
                  lower.includes("rotacao") ||
                  lower.includes("η") ||
                  lower.startsWith("n ");
                if (isStrict) {
                  return absErr <= 1.0 ? "#4ade80" : absErr <= 2.0 ? "#fbbf24" : "#f87171";
                }
                return absErr <= 5.0 ? "#4ade80" : absErr <= 10.0 ? "#fbbf24" : "#f87171";
              };

              return (
                <div className="card">
                  <h3>Comparação com os dados de placa</h3>
                  <p className="hint" style={{ marginBottom: 10 }}>
                    Tolerância geral: ≤ 5% (verde), 5–10% (amarelo), &gt; 10% (vermelho). Para
                    rendimento (η) e rotação nominal (n): ≤ 1% (verde), 1–2% (amarelo), &gt; 2%
                    (vermelho).
                  </p>
                  <table>
                    <thead>
                      <tr>
                        <th>Grandeza</th>
                        <th className="num">Catálogo</th>
                        <th className="num">Simples</th>
                        <th className="num">Erro (%)</th>
                        <th className="num">Dupla gaiola</th>
                        <th className="num">Erro (%)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {baseRows.map((row: Record<string, any>) => {
                        const label = String(row.name || row.label || row.metric || "");
                        const sRow = singleRows.find(
                          (r) => String(r.name || r.label || r.metric || "") === label
                        );
                        const dRow = doubleRows.find(
                          (r) => String(r.name || r.label || r.metric || "") === label
                        );
                        const sErr = sRow ? Number(sRow.error_pct ?? sRow.erro_pct) : null;
                        const dErr = dRow ? Number(dRow.error_pct ?? dRow.erro_pct) : null;
                        return (
                          <tr key={label}>
                            <td>{label}</td>
                            <td className="num">
                              {fmt(row.catalog ?? row.target ?? row.catalogo, 4)}
                            </td>
                            <td className="num">
                              {sRow ? fmt(sRow.model ?? sRow.modelo, 4) : "—"}
                            </td>
                            <td
                              className="num"
                              style={{
                                color: sErr !== null ? errColorFor(label, sErr) : "#94a3b8",
                                fontWeight: sErr !== null ? 600 : 400,
                              }}
                            >
                              {sErr !== null ? `${fmt(sErr, 2)}%` : "—"}
                            </td>
                            <td className="num">
                              {dRow ? fmt(dRow.model ?? dRow.modelo, 4) : "—"}
                            </td>
                            <td
                              className="num"
                              style={{
                                color: dErr !== null ? errColorFor(label, dErr) : "#94a3b8",
                                fontWeight: dErr !== null ? 600 : 400,
                              }}
                            >
                              {dErr !== null ? `${fmt(dErr, 2)}%` : "—"}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                  {(catErrorSingle || catErrorDouble) && (
                    <p className="hint" style={{ color: "#fbbf24", marginTop: 10 }}>
                      {catErrorSingle ? `Gaiola simples: ${catErrorSingle} ` : ""}
                      {catErrorDouble ? `Dupla gaiola (7d): ${catErrorDouble}` : ""}
                    </p>
                  )}
                </div>
              );
            })()}
          </>
        )}

        {/* ==================== 2. SIMULAÇÃO & CURVAS ==================== */}
        {screen === "simulacao" && (
          <>
            <div className="card">
              <h3>Carga e simulação</h3>
              {renderLoadFields()}
              <button className="btn" onClick={() => runSimulationAndOp()} disabled={busy}>
                Simular motor e calcular curvas
              </button>
            </div>

            {simResult && opResult && (
              <>
                <div className="card">
                  <h3>Ponto de operação</h3>
                  <div className="shortcut-row">
                    <button className="btn btn-ghost" onClick={() => updateOperatingPoint(0)}>
                      Partida (0 rpm)
                    </button>
                    <button
                      className="btn btn-ghost"
                      onClick={() => updateOperatingPoint(opResult.nominal_rpm)}
                    >
                      Nominal ({fmt(opResult.nominal_rpm, 0)} rpm)
                    </button>
                    <button
                      className="btn btn-ghost"
                      onClick={() => updateOperatingPoint(Math.round(opResult.n_tmax_rpm))}
                    >
                      Tₘáₓ ({fmt(opResult.n_tmax_rpm, 0)} rpm)
                    </button>
                    <button
                      className="btn btn-ghost"
                      onClick={() => updateOperatingPoint(Math.round(opResult.sync_speed_rpm))}
                    >
                      Síncrona ({fmt(opResult.sync_speed_rpm, 0)} rpm)
                    </button>
                  </div>

                  <div style={{ marginBottom: 14 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13, marginBottom: 4 }}>
                      <span>Velocidade do rotor (n)</span>
                      <strong>{fmt(opSpeed, 0)} rpm</strong>
                    </div>
                    <input
                      type="range"
                      min={Math.round(-0.5 * opResult.sync_speed_rpm)}
                      max={Math.round(1.5 * opResult.sync_speed_rpm)}
                      step={2}
                      value={opSpeed}
                      onChange={(e) => updateOperatingPoint(Number(e.target.value))}
                    />
                  </div>

                  <div className={regionBannerClass(opResult.region)}>{opResult.verdict}</div>

                  <div className="grid-kpis-4">
                    <div className="kpi">
                      <div className="kpi-label">Velocidade síncrona (nₛ)</div>
                      <div className="kpi-value">{fmt(opResult.sync_speed_rpm, 0)} rpm</div>
                    </div>
                    <div className="kpi">
                      <div className="kpi-label">Escorregamento (s)</div>
                      <div className="kpi-value">{fmt(opResult.slip_pct, 2)}%</div>
                    </div>
                    <div className="kpi">
                      <div className="kpi-label">Frequência do rotor (fᵣ)</div>
                      <div className="kpi-value">{fmt(opResult.rotor_frequency_hz, 2)} Hz</div>
                    </div>
                    <div className="kpi">
                      <div className="kpi-label">Região de operação</div>
                      <div className="kpi-value" style={{ textTransform: "capitalize" }}>
                        {opResult.region}
                      </div>
                    </div>
                    <div className="kpi">
                      <div className="kpi-label">Torque eletromagnético (τₑₘ)</div>
                      <div className="kpi-value">{fmt(opResult.torque_em_nm, 1)} N·m</div>
                    </div>
                    <div className="kpi">
                      <div className="kpi-label">Torque no eixo (τₑᵢₓₒ)</div>
                      <div className="kpi-value">{fmt(opResult.torque_shaft_nm, 1)} N·m</div>
                    </div>
                    <div className="kpi">
                      <div className="kpi-label">Potência de entrada (Pₑₙₜ)</div>
                      <div className="kpi-value">{fmt(opResult.p_in_kw, 2)} kW</div>
                    </div>
                    <div className="kpi">
                      <div className="kpi-label">Potência no eixo (Pₑᵢₓₒ)</div>
                      <div className="kpi-value">{fmt(opResult.p_out_kw, 2)} kW</div>
                    </div>
                    <div className="kpi">
                      <div className="kpi-label">Rendimento (η)</div>
                      <div className="kpi-value">{fmt(opResult.efficiency_pct, 1)}%</div>
                    </div>
                    <div className="kpi">
                      <div className="kpi-label">Fator de potência (cos φ)</div>
                      <div className="kpi-value">{fmt(opResult.power_factor, 3)}</div>
                    </div>
                    <div className="kpi">
                      <div className="kpi-label">Corrente de linha (I₁)</div>
                      <div className="kpi-value">{fmt(opResult.line_current_a, 1)} A</div>
                    </div>
                    <div className="kpi">
                      <div className="kpi-label">Corrente nos enrolamentos</div>
                      <div className="kpi-value">{fmt(opResult.stator_current_a, 1)} A</div>
                    </div>
                  </div>
                </div>

                <div className="grid-2">
                  <div className="card">
                    <h3>Curva Torque × Velocidade (τ × n)</h3>
                    <SvgLineChart
                      xLabel="Velocidade (rpm)"
                      yLabel="Torque (N·m)"
                      regions={torqueRegions}
                      markers={torqueMarkers}
                      zeroLineY
                      series={[
                        {
                          label: "Motor",
                          color: "#14b8a6",
                          data: simResult.curve.map((c: any) => ({ x: c.speed_rpm, y: c.torque_nm })),
                        },
                        ...(load.kind !== "none"
                          ? [
                              {
                                label: "Carga",
                                color: "#f59e0b",
                                dashed: true,
                                data: simResult.curve.map((c: any) => ({
                                  x: c.speed_rpm,
                                  y: c.load_torque_nm,
                                })),
                              },
                            ]
                          : []),
                      ]}
                    />
                  </div>

                  <div className="card">
                    <h3>Corrente de linha × Velocidade (I₁ × n)</h3>
                    <SvgLineChart
                      xLabel="Velocidade (rpm)"
                      yLabel="Corrente I₁ (A)"
                      series={[
                        {
                          label: "Corrente de linha (A)",
                          color: "#38bdf8",
                          data: simResult.curve
                            .filter((c: any) => c.speed_rpm >= 0 && c.speed_rpm <= simResult.sync_speed_rpm)
                            .map((c: any) => ({ x: c.speed_rpm, y: c.current_a })),
                        },
                      ]}
                    />
                  </div>
                </div>

                <div className="card">
                  <h3>Distribuição de perdas no ponto de operação</h3>
                  <table>
                    <thead>
                      <tr>
                        <th>Perda</th>
                        <th className="num">Potência (W)</th>
                        <th className="num">% da entrada</th>
                        <th>Origem</th>
                      </tr>
                    </thead>
                    <tbody>
                      {opResult.losses.map((row: any) => (
                        <tr key={row.label}>
                          <td>{row.label}</td>
                          <td className="num">{fmt(row.watts, 1)}</td>
                          <td className="num">{row.pct_input != null ? `${fmt(row.pct_input, 2)}%` : "—"}</td>
                          <td>
                            <OriginBadge origin={row.origin} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {simResult.starting_table?.length > 0 && (
                  <div className="card">
                    <h3>Comparativo estático dos métodos de partida</h3>
                    <table>
                      <thead>
                        <tr>
                          <th>Método</th>
                          <th className="num">Corrente (A)</th>
                          <th className="num">Torque (N·m)</th>
                          <th className="num">I / I direta</th>
                          <th className="num">T / T direta</th>
                        </tr>
                      </thead>
                      <tbody>
                        {simResult.starting_table.map((row: any) => (
                          <tr key={row["Método"] ?? row.method ?? row.metodo}>
                            <td>{row["Método"] ?? row.method ?? row.metodo}</td>
                            <td className="num">
                              {fmt(row["Corrente de linha (A)"] ?? row.current_a ?? row.corrente_a, 1)}
                            </td>
                            <td className="num">
                              {fmt(row["Torque (N·m)"] ?? row.torque_nm ?? row.torque, 1)}
                            </td>
                            <td className="num">
                              {fmt(row["Corrente (rel. à direta)"] ?? row.current_ratio ?? row.i_ratio, 3)}
                            </td>
                            <td className="num">
                              {fmt(row["Torque (rel. à direta)"] ?? row.torque_ratio ?? row.t_ratio, 3)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </>
            )}
          </>
        )}

        {/* ==================== 3. PARTIDA DINÂMICA & I²t ==================== */}
        {screen === "partida" && (
          <>
            <div className="card">
              <h3>Configuração mecânica, alimentador e limites térmicos</h3>
              {renderLoadFields()}
              <div className="form-grid">
                <div className="field">
                  <label>Inércia total do eixo (kg·m²)</label>
                  <input
                    type="number"
                    step="0.05"
                    value={inertia}
                    onChange={(e) => setInertia(numVal(e.target.value, inertia))}
                  />
                  <small>Soma do rotor + carga acoplada</small>
                </div>
                <div className="field">
                  <label>Reatância do transformador (Ω)</label>
                  <input
                    type="number"
                    step="0.05"
                    value={feederX}
                    onChange={(e) => setFeederX(numVal(e.target.value, feederX))}
                  />
                  <small>Determina a queda de tensão na partida</small>
                </div>
                <div className="field">
                  <label>Corrente nominal Iₙ (A)</label>
                  <input
                    type="number"
                    step="0.5"
                    value={limIn}
                    onChange={(e) => setLimIn(numVal(e.target.value, limIn))}
                  />
                </div>
                <div className="field">
                  <label>Corrente rotor bloqueado Iₚ (A)</label>
                  <input
                    type="number"
                    step="1"
                    value={limIlr}
                    onChange={(e) => setLimIlr(numVal(e.target.value, limIlr))}
                  />
                </div>
                <div className="field">
                  <label>Tempo máximo a frio (s)</label>
                  <input
                    type="number"
                    step="0.5"
                    value={limTCold}
                    onChange={(e) => setLimTCold(numVal(e.target.value, limTCold))}
                  />
                </div>
                <div className="field">
                  <label>Tempo máximo a quente (s)</label>
                  <input
                    type="number"
                    step="0.5"
                    value={limTHot}
                    onChange={(e) => setLimTHot(numVal(e.target.value, limTHot))}
                  />
                  <small>Limite do relé com motor já aquecido</small>
                </div>
                <div className="field">
                  <label>Capacidade térmica do rotor (J)</label>
                  <input
                    type="number"
                    step="1000"
                    value={limRotorJ}
                    onChange={(e) => setLimRotorJ(numVal(e.target.value, limRotorJ))}
                  />
                </div>
              </div>
              <button className="btn" onClick={handleRunStarting} disabled={busy}>
                Comparar partidas e verificar limites
              </button>
            </div>

            {startResult && envResult && (
              <>
                <div className="card">
                  <h3>Veredito dinâmico e envelope térmico</h3>
                  <table>
                    <thead>
                      <tr>
                        <th>Método</th>
                        <th className="num">Tempo de partida (s)</th>
                        <th className="num">Pico de linha (A)</th>
                        <th className="num">Queda máx. tensão (%)</th>
                        <th className="num">Energia I²t (A²s)</th>
                        <th className="num">Energia no rotor (J)</th>
                        <th>Status</th>
                        <th>Motivo</th>
                      </tr>
                    </thead>
                    <tbody>
                      {startResult.scenarios.map((s: any, idx: number) => {
                        const a = envResult.assessments[idx] ?? {};
                        const status = String(a.status || (a.approved ? "APROVADO" : "REPROVADO"));
                        const statusClass =
                          status === "APROVADO"
                            ? "badge badge-ok"
                            : status === "APROVADO_SO_FRIO"
                              ? "badge badge-warn"
                              : "badge badge-bad";
                        const statusLabel =
                          status === "APROVADO"
                            ? "APROVADO"
                            : status === "APROVADO_SO_FRIO"
                              ? "SÓ FRIO"
                              : "REPROVADO";
                        const statusColor =
                          status === "APROVADO" || status === "APROVADO_SO_FRIO"
                            ? "var(--muted)"
                            : "#fca5a5";
                        return (
                          <tr key={s.method_label}>
                            <td>{s.method_label}</td>
                            <td className="num">{fmt(s.start_time_s, 2)}</td>
                            <td className="num">{fmt(s.peak_line_current_a, 1)}</td>
                            <td className="num">{fmt(s.max_voltage_drop_pct, 1)}%</td>
                            <td className="num">{fmt(s.i2t_line_a2s, 0)}</td>
                            <td className="num">{fmt(s.rotor_energy_dissipated_j, 0)}</td>
                            <td>
                              <span className={statusClass}>{statusLabel}</span>
                            </td>
                            <td style={{ fontSize: 12, color: statusColor }}>
                              {rejectionReasons(a)}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <p className="hint" style={{ fontSize: 12, marginTop: 8 }}>
                  ΔV é a queda de tensão no barramento; não inclui a redução intencional de tensão do método.
                  <br />
                  I²t exibido é referido à corrente de linha (alimentador): no Autotransformador, a corrente
                  no lado do motor é maior; em Y–Δ, o limite compara corrente de linha com a referência de
                  rotor bloqueado em DOL.
                </p>

                <div className="grid-2">
                  <div className="card">
                    <h3>Aceleração (velocidade relativa n / nₛ)</h3>
                    <SvgLineChart
                      xLabel="Tempo (s)"
                      yLabel="Velocidade (pu)"
                      series={startResult.scenarios.map((s: any, i: number) => ({
                        label: s.method_label,
                        color: ["#14b8a6", "#38bdf8", "#f59e0b", "#f87171"][i % 4],
                        data: s.time_s.map((t: number, k: number) => ({ x: t, y: s.speed_ratio[k] })),
                      }))}
                    />
                  </div>

                  <div className="card">
                    <h3>Corrente de linha durante a partida</h3>
                    <SvgLineChart
                      xLabel="Tempo (s)"
                      yLabel="Corrente de linha (A)"
                      series={startResult.scenarios.map((s: any, i: number) => ({
                        label: s.method_label,
                        color: ["#14b8a6", "#38bdf8", "#f59e0b", "#f87171"][i % 4],
                        data: s.time_s.map((t: number, k: number) => ({ x: t, y: s.i_line_a[k] })),
                      }))}
                    />
                  </div>
                </div>

                {rtResult && (
                  <div className="card">
                    <h3>Efeito da temperatura nos enrolamentos (25 °C frio → 115 °C quente)</h3>
                    <div className="grid-kpis-4">
                      <div className="kpi">
                        <div className="kpi-label">Aumento de R₁ (cobre)</div>
                        <div className="kpi-value">
                          {fmt(rtResult.pair?.r1_factor, 3)}×
                        </div>
                        <div className="kpi-sub">
                          {fmt(params.r1, 3)} → {fmt(rtResult.pair?.r1_ohm, 3)} Ω
                        </div>
                      </div>
                      <div className="kpi">
                        <div className="kpi-label">Aumento de R'₂ (alumínio)</div>
                        <div className="kpi-value">
                          {fmt(rtResult.pair?.r2_factor, 3)}×
                        </div>
                        <div className="kpi-sub">
                          {fmt(params.r2, 3)} → {fmt(rtResult.pair?.r2_ohm, 3)} Ω
                        </div>
                      </div>
                      <div className="kpi">
                        <div className="kpi-label">Variação do pico de corrente</div>
                        <div className="kpi-value">{fmt(rtResult.delta_peak_current_pct, 1)}%</div>
                        <div className="kpi-sub">Motor quente vs. frio</div>
                      </div>
                      <div className="kpi">
                        <div className="kpi-label">Variação de energia I²t</div>
                        <div className="kpi-value">{fmt(rtResult.delta_i2t_pct, 1)}%</div>
                        <div className="kpi-sub">Motor quente vs. frio</div>
                      </div>
                    </div>
                  </div>
                )}
              </>
            )}
          </>
        )}

        {/* ==================== 4. LABORATÓRIO AVANÇADO ==================== */}
        {screen === "lab" && (
          <>
            <div className="subtabs">
              <button className={labTab === "dq" ? "active" : ""} onClick={() => setLabTab("dq")}>
                Transitório dq (picos reais)
              </button>
              <button className={labTab === "vf" ? "active" : ""} onClick={() => setLabTab("vf")}>
                Acionamento V/f (inversor)
              </button>
              <button className={labTab === "sat" ? "active" : ""} onClick={() => setLabTab("sat")}>
                Saturação magnética Xₘ(Iₘ)
              </button>
            </div>

            {labTab === "dq" && (
              <div className="card">
                <h3>Transitório eletromagnético (modelo dq de 5ª ordem)</h3>
                <p className="hint">
                  Captura a assimetria inicial da corrente nos primeiros ciclos da partida direta e
                  o pico de religamento causado pelo tempo morto na comutação Estrela–Triângulo.
                </p>
                <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap", marginBottom: 14 }}>
                  <select value={dqMode} onChange={(e) => setDqMode(e.target.value as "dol" | "star_delta")}>
                    <option value="dol">Partida direta (assimetria inicial)</option>
                    <option value="star_delta">Estrela–Triângulo (com tempo morto 50 ms)</option>
                  </select>
                  <button className="btn" onClick={handleRunDq} disabled={busy}>
                    Executar simulação dq
                  </button>
                </div>

                {dqResult && (
                  <>
                    <div className="banner banner-gen">
                      Resultado exibido:{" "}
                      <strong>
                        {dqResultMode === "star_delta"
                          ? "Estrela–Triângulo (tempo morto de 50 ms)"
                          : "Partida direta (DOL)"}
                      </strong>
                      {dqResultMode !== dqMode &&
                        " — você alterou o seletor acima; clique em 'Executar simulação dq' para atualizar a curva."}
                    </div>
                    <div className="grid-kpis">
                      <div className="kpi">
                        <div className="kpi-label">Pico de corrente de fase</div>
                        <div className="kpi-value">{fmt(dqResult.peak_phase_current_a, 1)} A</div>
                      </div>
                      <div className="kpi">
                        <div className="kpi-label">Pico de conjugado</div>
                        <div className="kpi-value">{fmt(dqResult.peak_torque_nm, 1)} N·m</div>
                      </div>
                      <div className="kpi">
                        <div className="kpi-label">I²t acumulado (fase A)</div>
                        <div className="kpi-value">{fmt(dqResult.i2t_phase_a_a2s, 0)} A²s</div>
                      </div>
                    </div>
                    <SvgLineChart
                      xLabel="Tempo (s)"
                      yLabel="Corrente fase A (A)"
                      series={[
                        {
                          label: "iₐ(t)",
                          color: "#38bdf8",
                          data: dqResult.time_s.map((t: number, i: number) => ({ x: t, y: dqResult.ia_a[i] })),
                        },
                      ]}
                    />
                  </>
                )}
              </div>
            )}

            {labTab === "vf" && (
              <div className="card">
                <h3>Envelope de controle escalar V/f (inversor de frequência)</h3>
                <p className="hint">
                  Até a frequência nominal o inversor mantém V/f constante (torque aproximadamente
                  constante). Acima dela ocorre enfraquecimento de campo e o torque cai.
                </p>
                <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap", marginBottom: 14 }}>
                  <label style={{ fontSize: 13, color: "var(--muted)" }}>Boost de tensão (%)</label>
                  <input
                    type="number"
                    step="0.5"
                    style={{ width: 90 }}
                    value={vfBoost}
                    onChange={(e) => setVfBoost(numVal(e.target.value, vfBoost))}
                  />
                  <button className="btn" onClick={handleRunVf} disabled={busy}>
                    Calcular envelope V/f
                  </button>
                </div>
                {vfResult && (
                  <div
                    style={{
                      display: "grid",
                      gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))",
                      gap: 16,
                    }}
                  >
                    <div>
                      <div style={{ fontSize: 13, fontWeight: 600, color: "#14b8a6", marginBottom: 6 }}>
                        Torque máximo (N·m)
                      </div>
                      <SvgLineChart
                        xLabel="Frequência (Hz)"
                        yLabel="Torque máximo (N·m)"
                        series={[
                          {
                            label: "Torque máximo (N·m)",
                            color: "#14b8a6",
                            data: vfResult.envelope.map((p: any) => ({ x: p.freq_hz, y: p.t_max_nm })),
                          },
                        ]}
                      />
                    </div>
                    <div>
                      <div style={{ fontSize: 13, fontWeight: 600, color: "#f59e0b", marginBottom: 6 }}>
                        Tensão de linha (V)
                      </div>
                      <SvgLineChart
                        xLabel="Frequência (Hz)"
                        yLabel="Tensão de linha (V)"
                        series={[
                          {
                            label: "Tensão de linha (V)",
                            color: "#f59e0b",
                            dashed: true,
                            data: vfResult.envelope.map((p: any) => ({ x: p.freq_hz, y: p.v_line_v })),
                          },
                        ]}
                      />
                    </div>
                  </div>
                )}
              </div>
            )}

            {labTab === "sat" && (
              <div className="card">
                <h3>Saturação magnética do núcleo — Xₘ(Iₘ)</h3>
                <p className="hint">
                  Compara a corrente a vazio ideal (linear, sem saturação) com a corrente real
                  quando o fluxo magnético começa a saturar o aço silício do estator.
                </p>
                <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap", marginBottom: 14 }}>
                  <label style={{ fontSize: 13, color: "var(--muted)" }}>Corrente de joelho I_sat (A)</label>
                  <input
                    type="number"
                    step="0.5"
                    style={{ width: 90 }}
                    value={satISat}
                    onChange={(e) => setSatISat(numVal(e.target.value, satISat))}
                  />
                  <button className="btn" onClick={handleRunSat} disabled={busy}>
                    Varredura de saturação
                  </button>
                </div>
                {satResult && (
                  <SvgLineChart
                    xLabel="Tensão de linha (V)"
                    yLabel="Corrente a vazio I₀ (A)"
                    series={[
                      {
                        label: "I₀ linear (sem saturação)",
                        color: "#94a3b8",
                        dashed: true,
                        data: satResult.no_load_sweep.map((p: any) => ({ x: p.v_line_v, y: p.i0_linear_a })),
                      },
                      {
                        label: "I₀ saturada (núcleo real)",
                        color: "#f59e0b",
                        data: satResult.no_load_sweep.map((p: any) => ({ x: p.v_line_v, y: p.i0_sat_a })),
                      },
                    ]}
                  />
                )}
              </div>
            )}
          </>
        )}

        {/* ==================== 5. ENGCALC V1 (HANDOFF) ==================== */}
        {screen === "engcalc" && (
          <div className="card">
            <h3>Pacote de exportação para EngCalc v1 (SI)</h3>
            <p className="hint">
              Exporta os dados do motor ativo e os 4 cenários dinâmicos de partida no contrato
              padronizado <code>motorlab.engcalc_contract.v1</code>, com unidade e origem de cada
              grandeza.
            </p>
            <div style={{ display: "flex", gap: 10, marginBottom: 14, flexWrap: "wrap" }}>
              <button className="btn" onClick={handleBuildContract} disabled={busy}>
                Gerar pacote de dados (SI)
              </button>
              {contract && (
                <button
                  className="btn btn-ghost"
                  onClick={() =>
                    downloadText(
                      `engcalc_contract_${presetName.replace(/\W+/g, "_").toLowerCase()}.json`,
                      JSON.stringify(contract, null, 2),
                      "application/json"
                    )
                  }
                >
                  Baixar JSON
                </button>
              )}
            </div>

            {contract && (
              <>
                <div className="grid-kpis-4">
                  <div className="kpi">
                    <div className="kpi-label">Versão do contrato</div>
                    <div className="kpi-value" style={{ fontSize: 13.5 }}>
                      {contract.schema}
                    </div>
                  </div>
                  <div className="kpi">
                    <div className="kpi-label">Motor identificado</div>
                    <div className="kpi-value" style={{ fontSize: 14 }}>
                      {contract.motor_id}
                    </div>
                  </div>
                  <div className="kpi">
                    <div className="kpi-label">Origem dos parâmetros</div>
                    <div className="kpi-value" style={{ fontSize: 14 }}>
                      {contract.motor_source}
                    </div>
                  </div>
                  <div className="kpi">
                    <div className="kpi-label">Cenários exportados</div>
                    <div className="kpi-value">{contract.scenarios?.length ?? 0}</div>
                  </div>
                </div>
                <pre className="json-box">{JSON.stringify(contract, null, 2)}</pre>
              </>
            )}
          </div>
        )}

        {/* ==================== GUIAS POR PÁGINA ==================== */}
        <PageGuides pageId={screen} allSections={explanations} />
      </main>
    </div>
  );
}
