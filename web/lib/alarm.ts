// Urgent-alert ringtone, synthesised with the Web Audio API (no audio file to ship or load).
//
// Browsers only allow sound after the user has interacted with the page. Logging in counts
// (client-side navigation keeps that permission); after a full reload, the first click or
// key press anywhere unlocks it — the dashboard shows a banner until then.

let ctx: AudioContext | null = null;

function context(): AudioContext | null {
  if (typeof window === "undefined") return null;
  if (!ctx) {
    const Ctor =
      window.AudioContext ??
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!Ctor) return null;
    ctx = new Ctor();
  }
  return ctx;
}

/** Try to start audio; resolves to whether sound can play now. */
export async function unlockAudio(): Promise<boolean> {
  const c = context();
  if (!c) return false;
  if (c.state !== "running") {
    try {
      await c.resume();
    } catch {
      // still blocked: needs a user gesture
    }
  }
  return c.state === "running";
}

export function audioRunning(): boolean {
  return ctx?.state === "running";
}

// Two double-chirps, like a phone ringing: high-low, high-low.
const PATTERN: [offset: number, hz: number][] = [
  [0, 1046],
  [0.18, 784],
  [0.5, 1046],
  [0.68, 784],
];

/** One ~0.9 s ring. Silently does nothing if audio is still locked. */
export function ring(volume = 0.35): void {
  const c = context();
  if (!c || c.state !== "running") return;
  const t0 = c.currentTime + 0.02;
  for (const [offset, hz] of PATTERN) {
    const osc = c.createOscillator();
    const gain = c.createGain();
    osc.type = "triangle";
    osc.frequency.value = hz;
    const start = t0 + offset;
    gain.gain.setValueAtTime(0.0001, start);
    gain.gain.exponentialRampToValueAtTime(volume, start + 0.02);
    gain.gain.exponentialRampToValueAtTime(0.0001, start + 0.16);
    osc.connect(gain).connect(c.destination);
    osc.start(start);
    osc.stop(start + 0.17);
  }
}
