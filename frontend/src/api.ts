export interface CircuitParams {
  r1: number;
  x1: number;
  xm: number;
  r2: number;
  x2: number;
}

export type LoadKind =
  | "none"
  | "constant"
  | "quadratic"
  | "static_head_pump"
  | "constant_power";

export interface LoadConfig {
  kind: LoadKind;
  torque_nm: number;
  torque_static_nm: number;
  speed_rpm: number;
  power_w: number;
  speed_min_rpm: number;
  base_fraction: number;
}

export interface LossConfig {
  iron_w: number;
  friction_windage_w: number;
  stray_fraction_pct: number;
  rated_kw: number;
}

export interface PresetItem {
  name: string;
  source: string;
  poles: number;
  v_line: number;
  frequency: number;
  rated_kw: number;
  rated_rpm?: number | null;
  rated_current?: number | null;
  no_load_current?: number | null;
  ip_in?: number | null;
  cp_cn?: number | null;
  cmax_cn?: number | null;
  eff_100_pct?: number | null;
  eff_75_pct?: number | null;
  eff_50_pct?: number | null;
  pf_100?: number | null;
  pf_75?: number | null;
  pf_50?: number | null;
  inertia_kgm2?: number | null;
  rated_torque_nm?: number | null;
  loss_iron_w?: number;
  loss_fw_w?: number;
  params?: CircuitParams;
  custom?: boolean;
  catalog_id?: string;
  catalog_code?: string;
  catalog_verified?: boolean;
  catalog_imported?: boolean;
  selectable_for_estimation?: boolean;
  manufacturer?: string;
  family?: string;
  design_class?: string;
}

export interface ExplanationSection {
  id: string;
  title: string;
  intro: string;
  equations: { label: string; latex: string; note: string }[];
  assumptions: string[];
  limitations: string[];
  source: string;
  code: string[];
  tests: string[];
}

const API_BASE = "/api/v1";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      headers: { "Content-Type": "application/json" },
      ...init,
    });
  } catch {
    throw new Error(
      "Não foi possível conectar ao servidor do MotorLab (porta 8000). Abra o app usando Iniciar_MotorLab.bat."
    );
  }
  if (!res.ok) {
    const text = (await res.text()).trim();
    if (res.status === 500 && !text) {
      throw new Error(
        "Servidor FastAPI offline na porta 8000. Abra pelo Iniciar_MotorLab.bat ou rode o uvicorn."
      );
    }
    try {
      const parsed = JSON.parse(text);
      if (parsed && typeof parsed.detail === "string") {
        throw new Error(parsed.detail);
      }
    } catch (inner) {
      if (inner instanceof Error && inner.message && !inner.message.startsWith("Unexpected")) {
        throw inner;
      }
    }
    throw new Error(`Erro HTTP ${res.status}: ${text || "sem detalhes"}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; version: string }>("/health"),
  presets: () => request<{ count: number; presets: PresetItem[] }>("/presets"),
  simulate: (body: Record<string, unknown>) =>
    request<Record<string, any>>("/motors/simulate", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  operatingPoint: (body: Record<string, unknown>) =>
    request<Record<string, any>>("/motors/operating-point", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  estimateTests: (body: Record<string, unknown>) =>
    request<Record<string, any>>("/estimation/tests", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  estimateCatalog: (body: Record<string, unknown>) =>
    request<Record<string, any>>("/estimation/catalog", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  thermalResistance: (body: Record<string, unknown>) =>
    request<Record<string, any>>("/thermal/resistance", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  startingCompare: (body: Record<string, unknown>) =>
    request<Record<string, any>>("/dynamics/starting-compare", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  thermalEnvelope: (body: Record<string, unknown>) =>
    request<Record<string, any>>("/dynamics/thermal-envelope", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  dqTransient: (body: Record<string, unknown>) =>
    request<Record<string, any>>("/lab/dq-transient", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  vfDrive: (body: Record<string, unknown>) =>
    request<Record<string, any>>("/lab/vf-drive", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  saturation: (body: Record<string, unknown>) =>
    request<Record<string, any>>("/lab/saturation", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  engcalcContract: (body: Record<string, unknown>) =>
    request<Record<string, any>>("/integration/engcalc-contract", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  reportMarkdown: (body: Record<string, unknown>) =>
    request<{ overall: string; unverified: string[]; markdown: string }>("/reports/markdown", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  saveCustomPreset: (body: Record<string, unknown>) =>
    request<{ count: number; presets: PresetItem[] }>("/presets/custom", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  deleteCustomPreset: (name: string) =>
    request<{ count: number; presets: PresetItem[] }>(
      `/presets/custom/${encodeURIComponent(name)}`,
      { method: "DELETE" }
    ),
  explanations: () =>
    request<{ count: number; sections: ExplanationSection[] }>("/docs/explanations"),
};
