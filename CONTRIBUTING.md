# Contributing

Thank you for helping improve PeriVision. This repository contains a clinical decision-support
prototype, so safety, privacy, and auditability take priority over speed.

## Development workflow

1. Create a branch from `main`.
2. Keep changes focused and add tests for behavior changes.
3. Do not use real patient information in fixtures, screenshots, logs, issues, or commits.
4. Run the checks below before opening a pull request.
5. Explain clinical-rule changes and their source in the pull request description.

```bash
make test
make lint
make web-check
```

## Engineering expectations

- The deterministic rules engine is the only component allowed to assign a risk zone.
- LLM output must never change a zone, diagnose, prescribe, or invent clinical facts.
- Every doctor query must remain scoped to the authenticated doctor's patients.
- Schema changes require an Alembic migration and migration tests.
- User-facing changes should remain accessible and usable on mobile screens.
- Secrets belong in ignored environment files, never source code.

## Pull requests

Include a short summary, test evidence, screenshots for visible UI changes, privacy/security impact,
and any deployment or migration steps. Report security issues privately as described in
[`SECURITY.md`](SECURITY.md).
