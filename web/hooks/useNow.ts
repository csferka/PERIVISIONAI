"use client";

import { useEffect, useState } from "react";

/** Current time, refreshed every `ms` so "3 daqiqa oldin" labels keep ticking. */
export function useNow(ms = 30_000): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), ms);
    return () => clearInterval(id);
  }, [ms]);
  return now;
}
