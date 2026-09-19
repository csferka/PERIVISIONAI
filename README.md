# Perinatal Zone Monitoring

Xorazm AI Hackathon — Problem 9. Monitors pregnant patients between clinic visits: the mother
reports symptoms, a deterministic rules engine assigns Green / Yellow / Red, and Red reaches
her gynecologist within seconds. The LLM only explains fired rules; it never chooses a zone.

The system-design PDF is the source of truth for scope and behaviour.
Stage demo steps and fallbacks: [docs/DEMO_RUNBOOK.md](docs/DEMO_RUNBOOK.md).

## Layout

- `backend/` — FastAPI + SQLAlchemy 2 + Alembic (Python 3.11)
- `web/` — Next.js: doctor dashboard (`/`) **and** the mother app (`/m`, phone-sized)

The mother app was built as a mobile web app instead of Flutter (team decision, 2026-09-19:
Flutter SDK unavailable on the build machine, demo on 2026-09-20). It uses the same API.

## Run

```bash
cp .env.example .env
make infra          # postgres :5433, redis :6380, minio :9100/:9101
cd backend && python3.11 -m venv .venv && .venv/bin/pip install -e '.[dev]' && cd ..
make migrate
make seed-reset     # deterministic demo data; re-run before every rehearsal
make api-dev        # http://localhost:8080/docs
make worker-dev     # background jobs: LLM explanation, push, 30-min Red reminder
```

The worker needs `ANTHROPIC_API_KEY` in `.env` for the Uzbek "Izoh (AI)" explanations
(model `claude-opus-5`, server-side refusal fallback on). Without it the job is skipped and
logged; zones never depend on it. Push (FCM) is logged, not sent: it needs a Firebase
project and a native app's device tokens.

Or everything in Docker: `make up` (api + worker; the API migrates on start; seed separately).

Web (needs the API on :8080; Next proxies `/api/v1` to it, so the browser only ever
talks to one origin):

```bash
cd web && npm install && cp .env.example .env.local
npm run build && npm run start -- -H 0.0.0.0 -p 3000
```

- Doctor dashboard: http://localhost:3000
- Mother app: http://localhost:3000/m — on the demo phone, open `http://<laptop-LAN-IP>:3000/m`
  (phone and laptop on the same Wi-Fi; `ipconfig getifaddr en0` prints the IP)

Ports are shifted from the defaults because another local stack already uses them.

## Demo accounts (seed)

| Who | Login | Notes |
|---|---|---|
| Doctor | `doctor@demo.uz` / `Demo1234!` | Dilnoza Ahmedova, Urganch Oilaviy Klinikasi |
| Madina | `madina@demo.uz` | week 24, green, one yellow blip cleared by a checkup |
| Nilufar | `nilufar@demo.uz` | week 31, BP 118→126→134, projection hits 140 at week 34 |
| Zulfiya | `zulfiya@demo.uz` | week 29, green — the live red-flag case |

Unused invite codes for registering a new mother live: `DEMO24`, `DEMO25`.

Dates are relative to the day the seed runs (Asia/Tashkent), so run `make seed-reset` on
demo morning.

## Checks

```bash
make test       # needs `make infra`; uses throwaway databases perinatal_test*
make lint
make web-check  # tsc + eslint for the dashboard
```
