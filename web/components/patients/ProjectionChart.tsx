"use client";

import { useState } from "react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { cx } from "@/components/ui";
import type { Projection, SeriesProjection } from "@/lib/types";
import { CHART_INK, ZONE_HEX, ZONE_LABEL } from "@/lib/zones";

// One series per chart (design + dataviz: never two y-scales). Measured = solid,
// prognoz = dashed with a shaded 80% band — visually distinct from what was measured.
const SERIES = "#2a78d6";

interface Row {
  week: number;
  measured?: number;
  forecast?: number;
  band?: [number, number];
}

function rows(s: SeriesProjection): Row[] {
  const byWeek = new Map<number, Row>();
  for (const m of s.measured) byWeek.set(m.week, { week: m.week, measured: m.value });
  for (const p of s.projection) {
    const row = byWeek.get(p.week) ?? { week: p.week };
    row.forecast = p.value;
    row.band = [p.low, p.high];
    byWeek.set(p.week, row);
  }
  return [...byWeek.values()].sort((a, b) => a.week - b.week);
}

function fmtWeek(w: number): string {
  return Number.isInteger(w) ? `${w}` : w.toFixed(1);
}

function ChartTooltip({ active, payload, unit }: { active?: boolean; payload?: readonly { payload?: Row }[]; unit: string }) {
  const row = active ? payload?.[0]?.payload : undefined;
  if (!row) return null;
  return (
    <div className="rounded-lg border border-border bg-surface px-3 py-2 text-xs shadow-md">
      <p className="font-semibold text-ink">{fmtWeek(row.week)}-hafta</p>
      {row.measured !== undefined && (
        <p className="text-ink-2">
          Oʻlchangan: {row.measured} {unit}
        </p>
      )}
      {row.forecast !== undefined && row.measured === undefined && (
        <p className="text-ink-2">
          Prognoz: {row.forecast} {unit}
          {row.band && (
            <span className="text-ink-muted">
              {" "}
              ({row.band[0]}–{row.band[1]})
            </span>
          )}
        </p>
      )}
    </div>
  );
}

function SeriesChart({ series }: { series: SeriesProjection }) {
  const data = rows(series);
  const values = [
    ...data.flatMap((r) => [r.measured, r.band?.[0], r.band?.[1]]),
    ...series.thresholds.map((t) => t.value),
  ].filter((v): v is number => v !== undefined);
  const pad = (Math.max(...values) - Math.min(...values)) * 0.08 || 5;
  const domain: [number, number] = [Math.floor(Math.min(...values) - pad), Math.ceil(Math.max(...values) + pad)];
  const weeks = data.map((r) => r.week);
  const ticks = Array.from(
    { length: Math.ceil(Math.max(...weeks)) - Math.floor(Math.min(...weeks)) + 1 },
    (_, i) => Math.floor(Math.min(...weeks)) + i,
  );
  const red = series.crossings.find((c) => c.zone === "red");

  return (
    <div className="h-64" role="img" aria-label={`${series.label_uz}: oʻlchangan qiymatlar va 4 haftalik prognoz`}>
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ top: 16, right: 64, bottom: 4, left: 4 }}>
          <CartesianGrid vertical={false} stroke={CHART_INK.grid} />
          <XAxis
            dataKey="week"
            type="number"
            domain={[ticks[0], ticks[ticks.length - 1]]}
            ticks={ticks}
            tick={{ fill: CHART_INK.muted, fontSize: 12 }}
            axisLine={{ stroke: CHART_INK.grid }}
            tickLine={false}
            label={{ value: "hafta", position: "insideBottomRight", offset: -2, fill: CHART_INK.muted, fontSize: 11 }}
          />
          <YAxis
            domain={domain}
            tick={{ fill: CHART_INK.muted, fontSize: 12 }}
            axisLine={false}
            tickLine={false}
            width={44}
          />
          {series.thresholds.map((t) => (
            <ReferenceLine
              key={`${t.zone}-${t.value}`}
              y={t.value}
              stroke={ZONE_HEX[t.zone]}
              strokeWidth={1.5}
              label={{ value: `${ZONE_LABEL[t.zone]} ${t.value}`, position: "right", fill: CHART_INK.muted, fontSize: 11 }}
            />
          ))}
          {red && (
            <ReferenceLine
              x={red.week}
              stroke={ZONE_HEX.red}
              strokeDasharray="3 3"
              label={{ value: `${fmtWeek(red.week)}-h`, position: "top", fill: CHART_INK.muted, fontSize: 11 }}
            />
          )}
          <Tooltip content={(p) => <ChartTooltip {...p} unit={series.unit} />} cursor={{ stroke: CHART_INK.grid }} />
          <Area dataKey="band" stroke="none" fill={SERIES} fillOpacity={0.12} activeDot={false} isAnimationActive={false} connectNulls />
          <Line
            dataKey="forecast"
            stroke={SERIES}
            strokeWidth={2}
            strokeDasharray="6 5"
            dot={false}
            isAnimationActive={false}
            connectNulls
          />
          <Line
            dataKey="measured"
            stroke={SERIES}
            strokeWidth={2}
            dot={{ r: 5, fill: SERIES, stroke: CHART_INK.surface, strokeWidth: 2 }}
            activeDot={{ r: 7, fill: SERIES, stroke: CHART_INK.surface, strokeWidth: 2 }}
            isAnimationActive={false}
            connectNulls
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

function Legend() {
  return (
    <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-xs text-ink-2">
      <span className="inline-flex items-center gap-1.5">
        <svg width="22" height="8" aria-hidden>
          <line x1="0" y1="4" x2="22" y2="4" stroke={SERIES} strokeWidth="2" />
          <circle cx="11" cy="4" r="3.5" fill={SERIES} />
        </svg>
        Oʻlchangan
      </span>
      <span className="inline-flex items-center gap-1.5">
        <svg width="22" height="8" aria-hidden>
          <line x1="0" y1="4" x2="22" y2="4" stroke={SERIES} strokeWidth="2" strokeDasharray="5 4" />
        </svg>
        Prognoz
      </span>
      <span className="inline-flex items-center gap-1.5">
        <span aria-hidden className="h-2.5 w-5 rounded-sm" style={{ background: SERIES, opacity: 0.18 }} />
        80% ishonch oraligʻi
      </span>
    </div>
  );
}

const REASON: Record<string, string> = {
  not_enough_measurements: "Prognoz uchun kamida 2 ta koʻrik kerak.",
  measurements_too_close: "Koʻriklar orasidagi vaqt prognoz uchun juda qisqa.",
};

export function ProjectionPanel({ projection }: { projection: Projection }) {
  const projectable = projection.series.filter((s) => s.projectable);
  const initial = projection.headline_metric ?? projectable[0]?.metric ?? projection.series[0]?.metric;
  const [metric, setMetric] = useState(initial);
  const [asTable, setAsTable] = useState(false);
  const series = projection.series.find((s) => s.metric === metric);
  const headlineSeries = projection.series.find((s) => s.metric === projection.headline_metric);

  if (projectable.length === 0) {
    return <p className="text-sm text-ink-muted">{REASON[projection.series[0]?.reason ?? ""] ?? "Prognoz uchun maʼlumot yetarli emas."}</p>;
  }

  return (
    <div>
      {projection.headline && headlineSeries && (
        <p className="mb-3 rounded-lg bg-[var(--zone-red-bg)] px-3 py-2 text-sm text-ink">
          <span className="font-semibold">Prognoz:</span> {headlineSeries.label_uz.toLowerCase()} taxminan{" "}
          <span className="font-semibold">{fmtWeek(projection.headline.week)}-haftada</span>{" "}
          {projection.headline.threshold_label} {headlineSeries.unit} chegarasiga yetadi.
        </p>
      )}

      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <div role="tablist" className="flex flex-wrap gap-1.5">
          {projection.series.map((s) => (
            <button
              key={s.metric}
              role="tab"
              aria-selected={metric === s.metric}
              disabled={!s.projectable}
              onClick={() => setMetric(s.metric)}
              className={cx(
                "rounded-full border px-3 py-1 text-xs disabled:opacity-40",
                metric === s.metric ? "border-ink font-semibold text-ink" : "border-border text-ink-2",
              )}
            >
              {s.label_uz}
            </button>
          ))}
        </div>
        <button onClick={() => setAsTable((v) => !v)} aria-pressed={asTable} className="text-xs text-ink-2 hover:underline">
          {asTable ? "Grafik koʻrinishi" : "Jadval koʻrinishi"}
        </button>
      </div>

      {series && !series.projectable ? (
        <p className="py-8 text-center text-sm text-ink-muted">{REASON[series.reason ?? ""]}</p>
      ) : series && asTable ? (
        <table className="w-full text-left text-sm">
          <thead className="text-xs text-ink-muted">
            <tr>
              <th className="py-1.5 font-medium">Hafta</th>
              <th className="py-1.5 font-medium">Qiymat, {series.unit}</th>
              <th className="py-1.5 font-medium">Turi</th>
            </tr>
          </thead>
          <tbody>
            {rows(series).map((r) => (
              <tr key={r.week} className="border-t border-border">
                <td className="py-1.5 text-ink-2">{fmtWeek(r.week)}</td>
                <td className="py-1.5 text-ink">
                  {r.measured ?? r.forecast}
                  {r.measured === undefined && r.band && <span className="text-ink-muted"> ({r.band[0]}–{r.band[1]})</span>}
                </td>
                <td className="py-1.5 text-ink-2">{r.measured !== undefined ? "oʻlchangan" : "prognoz"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        series && (
          <>
            <SeriesChart series={series} />
            <Legend />
          </>
        )
      )}

      <p className="mt-2 text-xs text-ink-muted">
        Chiziqli taxmin — tashxis emas. Zona faqat koʻrik va shikoyat qoidalari bilan belgilanadi.
      </p>
    </div>
  );
}
