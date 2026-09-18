import type { FiredRule, Zone, ZoneSource } from "./types";

export const ZONE_LABEL: Record<Zone, string> = {
  red: "Qizil",
  yellow: "Sariq",
  green: "Yashil",
};

export const ZONE_COLOR: Record<Zone, string> = {
  red: "var(--zone-red)",
  yellow: "var(--zone-yellow)",
  green: "var(--zone-green)",
};

export const ZONE_BG: Record<Zone, string> = {
  red: "var(--zone-red-bg)",
  yellow: "var(--zone-yellow-bg)",
  green: "var(--zone-green-bg)",
};

/** y position on the zone chart. */
export const ZONE_LEVEL: Record<Zone, number> = { green: 0, yellow: 1, red: 2 };
export const LEVEL_ZONE: Zone[] = ["green", "yellow", "red"];

export const SOURCE_LABEL: Record<ZoneSource, string> = {
  initial: "Roʻyxatga olish",
  symptom_report: "Shikoyat",
  checkup: "Koʻrik",
};

const STAGE_LABEL: Record<FiredRule["stage"], string> = {
  red_flag: "Shoshilinch belgi",
  score: "Belgilar balli",
  clinical: "Klinik koʻrsatkich",
  safety: "Xavfsizlik",
};

/**
 * One line of human-readable Uzbek per fired rule. `symptomLabels` maps symptom codes to
 * Uzbek labels (from GET /symptoms).
 */
export function describeRule(rule: FiredRule, symptomLabels: Record<string, string> = {}): string {
  switch (rule.stage) {
    case "red_flag": {
      if (typeof rule.label_uz === "string") return `${STAGE_LABEL.red_flag}: ${rule.label_uz}`;
      const code = typeof rule.symptom === "string" ? rule.symptom : rule.code;
      return `${STAGE_LABEL.red_flag}: ${symptomLabels[code] ?? code}`;
    }
    case "score":
      return `${STAGE_LABEL.score}: ${rule.score}`;
    case "clinical": {
      const unit = rule.unit ? ` ${rule.unit}` : "";
      return `${rule.label_uz ?? rule.code}: ${rule.value}${unit} (${rule.threshold})`;
    }
    case "safety":
      return "Bemor shikoyati zonani pasaytira olmaydi — oldingi zona saqlandi";
  }
}

/** Hex values for SVG (chart) attributes, where CSS variables are not reliable. */
export const ZONE_HEX: Record<Zone, string> = {
  red: "#d03b3b",
  yellow: "#fab219",
  green: "#0ca30c",
};
export const CHART_INK = { line: "#898781", grid: "#e3e2dc", surface: "#fcfcfb", muted: "#898781" };
