# Perinatal Zone Monitoring

Xorazm AI Hackathon — Problem 9. Monitors pregnant patients between clinic visits: the mother
reports symptoms, a deterministic rules engine assigns Green / Yellow / Red, and Red reaches
her gynecologist within seconds. The LLM only explains fired rules; it never chooses a zone.

The system-design PDF is the source of truth for scope and behaviour.

## Layout

- `backend/` — FastAPI + SQLAlchemy 2 + Alembic (Python 3.11)
- `web/` — Next.js doctor dashboard (App Router, TanStack Query, Recharts)
- `mobile/` — Flutter mother app *(not started)*

## Run

```bash
cp .env.example .env
make infra          # postgres :5433, redis :6380, minio :9100/:9101
cd backend && python3.11 -m venv .venv && .venv/bin/pip install -e '.[dev]' && cd ..
make migrate
make seed-reset     # deterministic demo data; re-run before every rehearsal
make api-dev        # http://localhost:8080/docs
```

Or everything in Docker: `make up` (the API migrates on start; seed separately).

Dashboard (needs the API on :8080):

```bash
cd web && npm install && cp .env.example .env.local
npm run dev         # http://localhost:3000  (the API's CORS allows this origin)
```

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
