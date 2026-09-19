# Public GitHub release checklist

## Before the first push

- [ ] Confirm the previously exposed API key has been revoked and replaced.
- [ ] Keep `.env` and `web/.env.local` ignored; never force-add them.
- [ ] Use demo data only. Remove real patient exports, images, logs, and screenshots.
- [ ] Review `git diff` and `git status --short` file by file.
- [ ] Stage intentionally; do not use `git add -A` for the first public commit.
- [ ] Run the complete backend and frontend checks.
- [ ] Choose a license with the project owner. Until then, no reuse license is granted.

## GitHub repository settings

- [ ] Create an empty repository without an auto-generated README, license, or `.gitignore`.
- [ ] Enable secret scanning and push protection.
- [ ] Enable private vulnerability reporting.
- [ ] Protect `main` and require the CI workflow before merging.
- [ ] Disable force pushes and branch deletion on `main`.
- [ ] Add a concise repository description and relevant topics.

## Safe first-push sequence

```bash
git status --short
git diff --check
git add .gitignore .editorconfig README.md SECURITY.md CONTRIBUTING.md .github
git add docs/PUBLIC_RELEASE_CHECKLIST.md
git add backend web docker-compose.yml Makefile
git status --short
git diff --cached --stat
git diff --cached
git commit -m "Prepare PeriVision for public release"
git remote add origin YOUR_GITHUB_REPOSITORY_URL
git push -u origin main
```

Review the staged diff before committing. Do not run the `remote` or `push` commands until the
GitHub repository exists and its URL has been verified.

## Before every later push

```bash
git status --short
git diff --check
git diff --cached
```

If a secret is committed, removing it in a later commit is not enough: revoke it immediately and
rewrite the affected Git history before making the repository public.
