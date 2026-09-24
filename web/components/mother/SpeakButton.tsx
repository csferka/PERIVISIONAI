"use client";

import { useEffect, useRef, useState } from "react";

import { motherApi } from "@/lib/api";

/** Reads a screen text aloud in Uzbek (VoiceLab, via the API — the token cannot ride on
 *  an <audio src>). One generated file is cached server-side, so a repeat tap is instant.
 *  Playback is a convenience: a failure is shown quietly and the text stays on screen. */
export function SpeakButton({ path, label, className }: { path: string; label: string; className?: string }) {
  const [state, setState] = useState<"idle" | "loading" | "playing" | "error">("idle");
  const audio = useRef<HTMLAudioElement | null>(null);
  const url = useRef<string | null>(null);

  useEffect(
    () => () => {
      audio.current?.pause();
      if (url.current) URL.revokeObjectURL(url.current);
    },
    [],
  );

  async function play() {
    if (state === "playing") {
      audio.current?.pause();
      setState("idle");
      return;
    }
    try {
      if (!url.current) {
        setState("loading");
        url.current = URL.createObjectURL(await motherApi.blob(path));
      }
      const player = (audio.current ??= new Audio(url.current));
      player.onended = () => setState("idle");
      player.currentTime = 0;
      await player.play();
      setState("playing");
    } catch {
      setState("error");
    }
  }

  return (
    <button
      type="button"
      onClick={play}
      disabled={state === "loading"}
      aria-label={state === "playing" ? `Toʻxtatish: ${label}` : `Ovozli oʻqish: ${label}`}
      title={state === "error" ? "Ovozli oʻqish hozir ishlamayapti" : undefined}
      className={
        className ??
        "flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-surface-2 text-lg text-ink-2 disabled:opacity-50"
      }
    >
      <span aria-hidden>{state === "loading" ? "…" : state === "playing" ? "■" : state === "error" ? "⚠" : "🔊"}</span>
    </button>
  );
}
