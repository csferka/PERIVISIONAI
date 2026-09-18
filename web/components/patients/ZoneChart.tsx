"use client";

import { useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { cx } from "@/components/ui";
import { formatDateTime } from "@/lib/format";
import type { ZonePoint } from "@/lib/types";
import { CHART_INK, LEVEL_ZONE, SOURCE_LABEL, ZONE_HEX, ZONE_LABEL, ZONE_LEVEL } from "@/lib/zones";

interface Row extends ZonePoint {
  level: number;
}

interface DotProps {
  cx?: number;
  cy?: number;
  index?: number;
  payload?: Row;
}

/** Zone level is carried by POSITION (labelled y axis); colour only repeats it.
 *  `r` must be passed after spreading Recharts' props, which carry their own r=3. */
function ZoneDot({ cx: x, cy: y, payload, r }: DotProps & { r: number }) {
  if (x === undefined || y === undefined || !payload) return <g />;
  return <circle cx={x} cy={y} r={r} fill={ZONE_HEX[payload.zone]} stroke={CHART_INK.surface} strokeWidth={2} />;
}

function ChartTooltip({ active, payload }: { active?: boolean; payload?: readonly { payload?: Row }[] }) {
  const row = active ? payload?.[0]?.payload : undefined;
  if (!row) return null;
  return (
    <div className="max-w-64 rounded-lg border border-border bg-surface px-3 py-2 text-xs shadow-md">
      <p className="font-semibold text-ink">
        {row.week.toFixed(1)}-hafta · {ZONE_LABEL[row.zone]}
      </p>
      <p className="text-ink-2">
        {SOURCE_LABEL[row.source]} · {formatDateTime(row.at)}
      </p>
      {row.score !== null && <p className="text-ink-2">Ball: {row.score}</p>}
      {row.rules.length > 0 && <p className="mt-1 text-ink-muted">{row.rules.join(", ")}</p>}
    </div>
  );
}

export function ZoneChart({ points }: { points: ZonePoint[] }) {
  const [asTable, setAsTable] = useState(false);
  const rows: Row[] = points.map((p) => ({ ...p, level: ZONE_LEVEL[p.zone] }));
  const weeks = rows.map((r) => r.week);
  const minWeek = Math.floor(Math.min(...weeks));
  const maxWeek = Math.ceil(Math.max(...weeks, minWeek + 1));
  const ticks = Array.from({ length: maxWeek - minWeek + 1 }, (_, i) => minWeek + i);

  return (
    <div>
      <div className="mb-2 flex justify-end">
        <button
          onClick={() => setAsTable((v) => !v)}
          className="text-xs text-ink-2 underline-offset-2 hover:underline"
          aria-pressed={asTable}
        >
          {asTable ? "Grafik koʻrinishi" : "Jadval koʻrinishi"}
        </button>
      </div>
      {asTable ? (
        <table className="w-full text-left text-sm">
          <thead className="text-xs text-ink-muted">
            <tr>
              <th className="py-1.5 font-medium">Hafta</th>
              <th className="py-1.5 font-medium">Zona</th>
              <th className="py-1.5 font-medium">Manba</th>
              <th className="py-1.5 font-medium">Qoidalar</th>
            </tr>
          </thead>
          <tbody>
            {[...rows].reverse().map((r) => (
              <tr key={r.at} className="border-t border-border">
                <td className="py-1.5 text-ink-2">{r.week.toFixed(1)}</td>
                <td className="py-1.5 text-ink">{ZONE_LABEL[r.zone]}</td>
                <td className="py-1.5 text-ink-2">{SOURCE_LABEL[r.source]}</td>
                <td className="py-1.5 text-ink-muted">{r.rules.join(", ") || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <div className="h-56" role="img" aria-label={`Zona tarixi: ${rows.length} ta nuqta`}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={rows} margin={{ top: 12, right: 16, bottom: 4, left: 4 }}>
              <CartesianGrid vertical={false} stroke={CHART_INK.grid} />
              <XAxis
                dataKey="week"
                type="number"
                domain={[minWeek, maxWeek]}
                ticks={ticks}
                tickFormatter={(w: number) => `${w}`}
                tick={{ fill: CHART_INK.muted, fontSize: 12 }}
                axisLine={{ stroke: CHART_INK.grid }}
                tickLine={false}
                label={{ value: "hafta", position: "insideBottomRight", offset: -2, fill: CHART_INK.muted, fontSize: 11 }}
              />
              <YAxis
                domain={[-0.25, 2.25]}
                ticks={[0, 1, 2]}
                tickFormatter={(v: number) => ZONE_LABEL[LEVEL_ZONE[v]]}
                tick={{ fill: CHART_INK.muted, fontSize: 12 }}
                axisLine={false}
                tickLine={false}
                width={56}
              />
              <Tooltip content={ChartTooltip} cursor={{ stroke: CHART_INK.grid, strokeWidth: 1 }} />
              <Line
                type="stepAfter"
                dataKey="level"
                stroke={CHART_INK.line}
                strokeWidth={2}
                isAnimationActive={false}
                dot={(p: DotProps) => <ZoneDot key={`dot-${p.index}`} {...p} r={5} />}
                activeDot={(p: DotProps) => <ZoneDot key={`active-${p.index}`} {...p} r={7} />}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
      <p className={cx("mt-1 text-xs text-ink-muted", asTable && "hidden")}>
        Har bir nuqta — zona hisoblangan payt (shikoyat yoki koʻrik). Sababni koʻrish uchun nuqta ustiga olib boring.
      </p>
    </div>
  );
}
