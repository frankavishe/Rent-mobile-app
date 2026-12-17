# CI/CD

Workflow: `.github/workflows/ci.yml`.

## Branch flow

```
feature/<name>  ──PR──▶  development  ──(CI green)── auto PR + merge ──▶  main
```

1. Branch from `development`: `git switch development && git pull && git switch -c feature/<name>`.
2. Open a PR into `development`. CI runs on the PR.
3. Merge the PR. CI runs again on the push to `development`.
4. If unit, integration and E2E all pass on that push, the `promote to main` job opens (or reuses)
   a `development → main` PR and merges it. It merges only the exact commit that was tested; if
   `development` moved on meanwhile, the newer run promotes instead.
5. If any job fails (on a PR or a push), an email goes to `MAIL_TO`.

## Stages

| Job | What it runs |
|---|---|
| `unit` | `mobile/`: `flutter pub get`, `flutter gen-l10n` + check the generated files are committed, `flutter analyze`, `flutter test` (widget/unit tests with fakes). |
| `integration` | `backend/`: `uv sync --frozen`, `makemigrations --check`, `pytest` against a PostGIS 16 service container (models, services, API and DB together; locmem SMS/payment backends). |
| `e2e` | After unit + integration: `docker compose up` with `.env.example`, `migrate`, `seed_demo`, then `pytest e2e/`, which drives the running API over HTTP (browse, OTP login, book + pay a viewing through the signed payment callback, cancel and refund, gate signs, demo tenant rent). Compose logs are uploaded as an artifact on failure. |
| `promote to main` | Only on pushes to `development`, after all three pass. |
| `email on failure` | When any job above fails. |

## Run E2E locally

```bash
cp .env.example .env              # if you don't have one
docker compose up -d --build
docker compose exec api python manage.py migrate
docker compose exec api python manage.py seed_demo
uv run --no-project --with pytest --with requests pytest e2e/
```

The suite reads OTP codes and mobile-money request ids from `docker compose logs api` (console
backends) and signs callbacks with `PAYMENT_CALLBACK_SECRET` from `.env`. Each run adds a random
`+25571…` tenant with one cancelled viewing; `seed_demo --reset` cleans the dev data. Logging in as
the demo tenant twice within a minute hits the OTP resend limit, so wait a minute between runs.

## One-time GitHub setup

1. Push the branch: `git push -u origin development`. Keep `main` as the default branch and pick
   `development` as the base when opening feature PRs.
2. Settings → Secrets and variables → Actions → New repository secret:
   - `MAIL_USERNAME`: the Gmail address that sends the mail.
   - `MAIL_PASSWORD`: a Gmail **App Password** for that account (Google Account → Security →
     2-Step Verification must be on → App passwords). Not the normal password.
   - `MAIL_TO`: the address that receives failure mail.
3. Settings → Actions → General → Workflow permissions: **Read and write permissions** and tick
   **Allow GitHub Actions to create and approve pull requests** (needed by `promote`).
4. Recommended rules (Settings → Rules → Rulesets):
   - `development`: require a pull request, and require status checks `unit`, `integration`, `e2e`.
   - `main`: require a pull request. Do not require approvals or status checks on `main`: the
     promotion PR is created by `github-actions` and its own checks don't run (pushes made with
     `GITHUB_TOKEN` don't start workflows), so either would block the automatic merge.
