# PeriVision

PeriVision is a perinatal monitoring prototype that connects pregnant patients with their
assigned doctors between clinic visits. Patients report structured symptoms and upload medical
documents; a deterministic rules engine assigns a Green, Yellow, or Red monitoring zone and
alerts the doctor when review is required.

> **Clinical disclaimer:** This is a research and demonstration prototype, not a certified medical
> device. It does not diagnose, prescribe treatment, or replace professional clinical judgment or
> emergency services.

## Pitch deck

[View the PeriVision pitch deck](docs/presentation/PeriVision-Pitch-Deck.pdf) for the product,
market, business model, roadmap, and team overview.

## Product boundaries

- The rules engine—not an LLM—assigns every monitoring zone.
- The patient portal never displays risk scores or zones.
- Red alerts remain visible and audible until a doctor acknowledges them.
- Every zone evaluation stores its score and fired rules for auditability.
- Uploaded documents remain available for doctor review and side-by-side comparison.
- The optional LLM produces a short, de-identified explanation for the doctor only; its output
  cannot modify clinical state.
- Voice input only pre-fills the Shikoyat form; the patient confirms the text before anything is
  submitted, and a transcript never reaches the rules engine on its own.
- Optional voice entry transcribes patient audio and proposes symptom choices. The patient must
  review and confirm them; only selected symptoms influence the zone. The confirmed transcript
  is kept as a doctor-visible note and creates a review alert when no zone alert exists, while
  raw audio is not stored by this application.
- Optional document Q&A sends only the selected patient's document images to the configured
  OpenAI model after a separate patient opt-in. Answers link back to the original documents;
  the doctor must verify clinical facts in the images.

## Architecture

```mermaid
flowchart LR
    P[Patient portal] --> W[Next.js web application]
    D[Doctor portal] --> W
    W --> A[FastAPI]
    A --> DB[(PostgreSQL)]
    A --> S[(MinIO documents)]
    A --> R[(Redis queue)]
    R --> Q[RQ worker]
    Q -. optional de-identified explanation .-> L[Configured LLM]
```

| Component | Technology | Responsibility |
|---|---|---|
| API | FastAPI, Pydantic | Authentication, authorization, clinical workflows |
| Data | PostgreSQL, SQLAlchemy, Alembic | Transactional data and auditable history |
| Jobs | Redis, RQ | Explanations, reminders, and notification hand-off |
| Documents | MinIO | Private medical-document storage |
| Web | Next.js, React, TanStack Query | Doctor and mobile patient portals |
| Rules | Versioned YAML and Python engine | Deterministic zone evaluation |
| Voice | VoiceLab | Uzbek speech-to-text and read-aloud, patient side only |

## Quick start with Docker

Requirements: Docker Desktop, Node.js 22+, and npm.

```bash
cd PERIVISIONAI
cp .env.example .env
docker compose up -d --build
docker compose exec api python -m app.seed

cd web
npm ci
cp .env.example .env.local
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) and choose the appropriate portal. The API
documentation is available at [http://localhost:8080/docs](http://localhost:8080/docs) in
development.

To open the patient portal on a phone connected to the same Wi-Fi, run the web server with a
network host and use the laptop's LAN address:

```bash
npm run dev -- -H 0.0.0.0
```

## Demo data

The seed command creates fictional records only. **Never expose the demo accounts on a public
deployment.** All demo users use the password `Demo1234!`.

| Role | Login | Scenario |
|---|---|---|
| Doctor | `doctor@demo.uz` | Assigned obstetrician dashboard |
| Patient | `madina@demo.uz` | Stable history with one resolved Yellow event |
| Patient | `nilufar@demo.uz` | Blood-pressure trend used by the projection view |
| Patient | `zulfiya@demo.uz` | Live red-flag demonstration |

Unused onboarding codes: `DEMO24` and `DEMO25`. Seed dates are relative to the current day in the
configured Uzbekistan timezone. To erase rehearsal changes and reload the fictional dataset:

```bash
docker compose exec api python -m app.seed --reset
```

## Local development

Install the backend development dependencies if you want to run tests and host processes outside
Docker:

```bash
cd backend
python3.11 -m venv .venv
.venv/bin/pip install -e '.[dev]'
cd ..

make infra
make migrate
make api-dev
make worker-dev
```

Useful commands:

```bash
make test
make lint
make web-check
make web-build
```

The automated GitHub workflow runs backend tests, Python lint/format checks, frontend lint,
TypeScript validation, and a production web build.

## Configuration and secrets

Copy [`.env.example`](.env.example) to `.env`. The example contains development-only placeholders;
replace every credential for a deployment. The following files are intentionally ignored:

- `.env` and environment-specific variants
- `web/.env.local`
- private keys and service-account files
- local databases, logs, coverage, dependencies, and build output

`OPENAI_API_KEY` is optional. Without it, AI explanations are skipped and zone evaluation continues
normally. Do not put a real key in `.env.example`, source files, screenshots, issues, or commits.

`VOICELAB_API_KEY` is optional and powers the Uzbek voice features through VoiceLab
(`api.voicelab.uz`): speech-to-text for the Shikoyat form, and read-aloud of inbox messages and
symptom lines. Without it those buttons report that voice is unavailable and every screen still
works by typing and tapping. Generated speech is cached in MinIO keyed by a hash of the text, so a
repeated line costs one generation, not one per tap.

The optional AI features require explicit patient AI consent. Symptom suggestions on top of a
transcript and document-image questions use `LLM_MODEL=gpt-4o-mini` and need the OpenAI key; the
transcript itself does not. Audio transcription and vision are request-scoped; the application does
not persist raw audio or the doctor chat. A patient can revoke AI consent in their portal; the
doctor document assistant then becomes unavailable for that patient.

`OCR_ENABLED` turns printed-document OCR back on (local Tesseract, `rus+uzb+eng`). It applies to
uploads made after the change; documents already stored keep their status.

## Privacy and deployment

Production infrastructure, databases, documents, logs, replicas, and backups are intended to be
hosted in Uzbekistan. Enabling an external LLM introduces a separate cross-border processing
boundary even when the prompt is de-identified; review this legally and clinically before using
real patient data. See [`SECURITY.md`](SECURITY.md) for reporting and deployment guidance.
Unlike the brief zone explanation, voice recordings and document images can contain identifying
medical information. Voice goes to VoiceLab and document images to OpenAI; the patient-facing UI
names the service that receives each one.
The in-app opt-in is a prototype control, not a substitute for a reviewed privacy notice,
processor agreement, clinical validation, and applicable legal consent requirements.

## Repository structure

```text
backend/              FastAPI application, engine, migrations, workers, and tests
web/                  Next.js doctor and patient portals
docs/                 Project and release documentation
.github/workflows/    Continuous integration
docker-compose.yml    Local application infrastructure
```

Contributions should follow [`CONTRIBUTING.md`](CONTRIBUTING.md). A project license has not yet been
selected; until one is added, copyright law reserves reuse rights to the repository owner.
