"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { audioRunning, ring, unlockAudio } from "@/lib/alarm";
import type { Alert } from "@/lib/types";

const RING_EVERY_MS = 3_000;

/** Alerts that must interrupt the doctor: Red, and "scoring failed" (assess manually). */
export function urgentAlerts(alerts: Alert[] | undefined): Alert[] {
  return (alerts ?? []).filter(
    (a) => a.status === "new" && (a.kind === "zone_red" || a.kind === "scoring_failed"),
  );
}

/**
 * Rings until every urgent alert is SEEN on the server — there is no mute. Also flashes the
 * tab title and raises a persistent system notification per alert (if permitted).
 */
export function useUrgentAlarm(urgent: Alert[]) {
  const router = useRouter();
  const active = urgent.length > 0;
  const [audioReady, setAudioReady] = useState(false);
  const [rings, setRings] = useState(0);
  const notified = useRef<Set<string>>(new Set());

  // Unlock sound on the first user gesture (and immediately if already allowed).
  useEffect(() => {
    const unlock = () => void unlockAudio().then(setAudioReady);
    unlock();
    window.addEventListener("pointerdown", unlock);
    window.addEventListener("keydown", unlock);
    return () => {
      window.removeEventListener("pointerdown", unlock);
      window.removeEventListener("keydown", unlock);
    };
  }, []);

  // The ring loop.
  useEffect(() => {
    if (!active) return;
    const tick = () => {
      ring();
      if (audioRunning()) setRings((n) => n + 1);
    };
    const first = setTimeout(tick, 0);
    const loop = setInterval(tick, RING_EVERY_MS);
    return () => {
      clearTimeout(first);
      clearInterval(loop);
    };
  }, [active]);

  // Flashing tab title, so a background tab is noticed too.
  const count = urgent.length;
  useEffect(() => {
    if (!active) return;
    const original = document.title;
    let on = false;
    const id = setInterval(() => {
      on = !on;
      document.title = on ? `🔴 SHOSHILINCH (${count})` : original;
    }, 1_000);
    return () => {
      clearInterval(id);
      document.title = original;
    };
  }, [active, count]);

  // One persistent OS notification per new urgent alert.
  useEffect(() => {
    if (typeof Notification === "undefined" || Notification.permission !== "granted") return;
    for (const a of urgent) {
      if (notified.current.has(a.id)) continue;
      notified.current.add(a.id);
      const n = new Notification("Shoshilinch ogohlantirish", {
        body: `${a.patient.full_name ?? "Bemor"}: ${a.symptoms.join(", ") || "xavf darajasini tekshiring"}`,
        tag: a.id,
        requireInteraction: true,
      });
      n.onclick = () => {
        window.focus();
        router.push(`/patients/${a.patient.id}`);
      };
    }
  }, [urgent, router]);

  return { active, audioReady, rings };
}

/** Called from an explicit click: enables sound + asks for system notifications. */
export async function enableAlarm(): Promise<boolean> {
  const ok = await unlockAudio();
  if (typeof Notification !== "undefined" && Notification.permission === "default") {
    try {
      await Notification.requestPermission();
    } catch {
      // older Safari: callback-only API; the sound still works
    }
  }
  return ok;
}
