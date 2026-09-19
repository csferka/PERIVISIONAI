# PeriVision web application

This Next.js application contains two role-specific interfaces:

- `/login` and the dashboard routes provide the doctor portal.
- `/m/login` and `/m/*` provide the mobile-first patient portal.
- `/` is the role-selection entry page.

The browser calls `/api/v1` on the same origin. [`next.config.ts`](next.config.ts) forwards those
requests to `API_PROXY_TARGET`, which defaults to `http://localhost:8080`.

## Development

```bash
npm ci
cp .env.example .env.local
npm run dev
```

For a phone on the same local network:

```bash
npm run dev -- -H 0.0.0.0
```

## Checks

```bash
npm run lint
npx tsc --noEmit
npm run build -- --webpack
```

See the [repository README](../README.md) for backend setup, demo accounts, safety boundaries, and
deployment guidance.
