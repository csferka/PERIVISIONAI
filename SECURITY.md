# Security policy

PeriVision handles sensitive health information. Please do not include patient data,
credentials, access tokens, screenshots of real records, or vulnerability details in a public
GitHub issue.

## Reporting a vulnerability

Use GitHub's **Report a vulnerability** option in the repository Security tab. If private
vulnerability reporting is not enabled, contact the repository owner privately before sharing
technical details.

Include the affected component, reproduction steps, potential impact, and a suggested fix when
available. Do not test against systems or data you do not own or have permission to access.

## Supported version

This project is currently a prototype. Security fixes are applied to the latest commit on the
`main` branch.

## Deployment warning

- Never deploy the demo accounts, demo password, development JWT secret, or sample database.
- Never commit `.env`, `.env.local`, private keys, service-account JSON, or patient exports.
- Use HTTPS, unique production credentials, encrypted backups, least-privilege access, and an
  Uzbekistan-based hosting environment for production deployments.
- Treat the optional external LLM integration as a separate data-processing boundary and complete
  legal, privacy, and clinical review before enabling it with real data.
