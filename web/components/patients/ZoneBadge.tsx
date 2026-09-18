"use client";

import { useEffect, useRef, useState } from "react";

import { cx } from "@/components/ui";
import type { Zone } from "@/lib/types";
import { ZONE_BG, ZONE_COLOR, ZONE_LABEL } from "@/lib/zones";

/** Zone = colour dot + word, never colour alone. Animates when the zone changes. */
export function ZoneBadge({ zone, size = "md" }: { zone: Zone | null; size?: "sm" | "md" | "lg" }) {
  const previous = useRef(zone);
  const [changed, setChanged] = useState(false);

  useEffect(() => {
    if (previous.current !== zone) {
      previous.current = zone;
      setChanged(true);
      const t = setTimeout(() => setChanged(false), 700);
      return () => clearTimeout(t);
    }
  }, [zone]);

  if (zone === null) {
    return <span className="text-xs text-ink-muted">Baholanmagan</span>;
  }
  return (
    <span
      className={cx(
        "inline-flex items-center gap-1.5 rounded-full font-semibold text-ink",
        size === "sm" && "px-2 py-0.5 text-xs",
        size === "md" && "px-2.5 py-1 text-xs",
        size === "lg" && "px-3.5 py-1.5 text-sm",
        changed && "zone-changed",
      )}
      style={{ background: ZONE_BG[zone] }}
      data-zone={zone}
    >
      <span
        aria-hidden
        className={size === "lg" ? "h-3 w-3 rounded-full" : "h-2 w-2 rounded-full"}
        style={{ background: ZONE_COLOR[zone] }}
      />
      {ZONE_LABEL[zone]}
    </span>
  );
}
