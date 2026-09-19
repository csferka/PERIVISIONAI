# Demo runbook — 20 September

Four minutes, two screens: **the projector** (doctor dashboard, laptop) and **the phone**
(Zulfiya). Follow it exactly; every step below has been run end to end.

## 30 minutes before

```bash
cd ~/Desktop/PERIVISIONAI
docker compose up -d                       # api, worker, postgres, redis, minio
make seed-reset                            # fresh demo data, dates relative to today
cd web && npm run start -- -H 0.0.0.0 -p 3000   # skip if already running
ipconfig getifaddr en0                     # laptop IP for the phone
```

- **Projector:** `http://localhost:3000` → log in `doctor@demo.uz` / `Demo1234!` → *Bemorlar*.
- **Phone** (same Wi-Fi, or the laptop's hotspot): `http://<laptop-IP>:3000/m` → log in
  `zulfiya@demo.uz` / `Demo1234!`. Leave it on *Bosh sahifa*.
- **Check:** list shows Nilufar (Sariq, 31-hafta), Zulfiya (Yashil, 29), Madina (Yashil, 24);
  *Ogohlantirishlar* is empty (no red badge) — the calm starting point.
- **Alarm sound:** laptop volume up, projector/HDMI audio on. Sidebar must say
  *🔔 Ovozli signal yoqilgan* — press *Sinab koʻrish* to hear it. If it says *🔕 Signalni
  yoqish*, click it (browsers block sound until the first click after a reload).
- **AI explanation:** needs `ANTHROPIC_API_KEY` in `.env`, then `docker compose up -d worker`.
  Without it the "Izoh (AI)" line is simply absent — say "the explanation is generated a
  second later by the worker" and move on.

## The four minutes

| # | Where | Do | Say |
|---|---|---|---|
| 1 | Projector | Show *Bemorlar*: calm, Green and Yellow. | "Three pregnant women between visits." |
| 2 | Phone | *Oʻzimni yomon his qilyapman* → toggle **Qon ketishi** → *Yuborish*. | "Zulfiya, week 29, notices bleeding." |
| 3 | Phone | Calm screen: *Shikoyatingiz yuborildi* — the same for every report. Tap **Aloqa** (top right): clinic 24/7, her doctor, 103. | "She is never frightened by the app and never shown a risk level. Help is one tap away at any time, even offline." |
| 4 | Projector | Within ~15 s the **alarm rings** and a red banner covers every page. It does not stop until acknowledged: press **Koʻrish** (opens her page). | "Nobody typed anything. The doctor cannot miss it — it rings until someone looks. The rule that fired is on screen." |
| 5 | Projector | *Bemorlar* → **Nilufar** → *Prognoz · 4 hafta*. Hover week 34. | "BP 118 → 126 → 134. At week 34 she crosses 140. Her next appointment is in three weeks. We are telling him now." |
| 6 | Projector | *Yangi koʻrik* → systolic **142**, diastolic **94** → *Saqlash*. Badge turns **Qizil**; reason `≥ 140` shown. | "The checkup is the most trusted input; it moves the zone, with its reason." |
| 7 | — | Close. | "The system never guesses, never diagnoses, never reads a doctor's handwriting. It watches, and escalates to a human within seconds." |

Optional if time allows:
- *Qabulga yozish* on Zulfiya → phone *Xabarlar* → *Tasdiqlash*.
- Phone *Hujjatlar* → camera → *Tahlil natijasi* → the doctor's inbox shows *Yangi hujjatlar
  yuklandi* (quietly, no alarm) → *Solishtirish*: last visit and this visit side by side →
  *Koʻrib chiqdim*. Say: "No OCR guessing — the doctor reads and compares; the system makes
  sure he knows there is something new to compare."

## If something breaks

| Symptom | Fix |
|---|---|
| Alert not appearing | Wait 15 s (polling), or reload the page. |
| Banner but no sound | Click anywhere once (sound was blocked after a reload); check volume / HDMI audio output. |
| Phone can't load | Wrong Wi-Fi / client isolation → use the laptop hotspot; confirm `-H 0.0.0.0`. |
| Rehearsal left extra data | `make seed-reset` (also re-anchors weeks to today). |
| Whole app down | Engine-only fallback, no server: `cd backend && .venv/bin/python -m app.engine` — prints Zulfiya's bleeding → RED, Nilufar 142/94 → RED, and a mild report that cannot lower Red. |

## When a judge asks about the AI

The rules decide; the model only explains and the projection is a linear fit. Every zone
change stores the rules that fired and the score, so any decision can be audited, and a
doctor can change a threshold in `backend/app/engine/rules.yaml` without a developer.
Handwriting is never read; printed lab values are shown as unverified and never change a zone.
