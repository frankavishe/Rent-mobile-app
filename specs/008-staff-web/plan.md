# Implementation Plan: Staff Web (Back-Office Replacing the Django Admin)

**Branch**: `feature/staff-web` | **Date**: 2026-12-18 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/008-staff-web/spec.md`

## Summary

A dedicated staff web replaces the Django admin. It has two halves.

**Staff API (`backend/staff/`).** A new Django app serves `/api/v1/staff/**`. Every view requires `IsStaff`: a staff-scoped token (R2) plus `is_staff` read from the database on each request. Views are thin. Each action calls the same service function the admin action calls today, and service errors map to HTTP in one table (R4). A few rules that live only inside admin forms today (scout assignment, visiting-window overlap, the blocked-date booking warning, media checks, phone normalization) move into services first. The admin and the staff API then share one copy (R4b). Every mutation writes an append-only `StaffAction` in the same transaction (R5). Staff sign in with phone + OTP (purpose `staff_login`). Only existing staff get a code, every phone gets the same answer, and no user is ever created (R3).

**Staff web (`web/`).** A Next.js App Router app in TypeScript. Its server side is a BFF (R1). Route handlers do the OTP sign-in, keep the staff access and refresh tokens in httpOnly cookies, refresh them, and proxy `/api/staff/*` to Django, including multipart uploads and the private consent-slip stream (R7, R10). Middleware sends anyone without a session to `/login?next=…`. Screens follow one pattern per record type: a paged, searchable and filterable list (TanStack Table + TanStack Query), a detail page, and action buttons that open a dialog when a reason, note or reference is needed (react-hook-form + zod). Simulate buttons appear only when `GET /staff/meta/` reports console backends (R8). The web is in English and Swahili (next-intl, R12), works on phones, and has an exact-pin map (react-leaflet + OSM, R11) and an A4 gate-sign print page (R9).

**Transition.** During the phase `/admin/` is limited to superusers (R13). After the parity checklist in `quickstart.md` passes, the Polish tasks remove it.

See [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.13 (backend container); TypeScript 5 (strict) on Node.js 24 LTS (web).

**Primary Dependencies**:
- Backend: the existing stack only (Django 5.2, DRF, simplejwt, django-filter, GeoDjango). No new packages.
- Web: Next.js (App Router, current stable), React, Tailwind CSS, shadcn/ui (Radix primitives), TanStack Query, TanStack Table, react-hook-form + zod, next-intl, react-leaflet + Leaflet (OpenStreetMap tiles).
- Web tests: Vitest + Testing Library + MSW; Playwright.

**Storage**: PostgreSQL 16 + PostGIS.
- New table `staff_staffaction`.
- `accounts_otpcode.purpose` gains `staff_login` (choices-only migration).
- No other schema changes.

**Testing**:
- pytest in the container:
  - new `tests/test_staff_auth.py`, `test_staff_permissions.py` (every `/staff/**` route: 401 anonymous, 403 tenant, scout and app-token staff), `test_staff_audit.py`, and one `test_staff_<domain>.py` per domain;
  - `test_privacy.py` gains the staff-route sweep;
  - the existing admin tests keep passing until the admin is removed.
- Web:
  - `npm run lint`, `npm run typecheck`, `npm test` (Vitest);
  - a messages parity test (every en key exists in sw);
  - `npm run build`;
  - a Playwright smoke run against `docker compose`.
- E2E: `e2e/test_staff_*.py` drives the staff API over HTTP.

**Target Platform**: Linux containers (`db`, `api`, `scheduler`, new `web`). Staff use current Chrome or Edge on desktop and Chrome on Android.

**Project Type**: web app + API (next to the existing Flutter mobile app).

**Performance Goals**:
- Lists and the dashboard render in under 3 s on a 3G-class connection (SC-006): the shell is rendered on the server, lists are paged (20 by default, up to 100), only thumbnails are loaded, and the dashboard counts come from one request.
- Dashboard counts query only indexed status fields.

**Constraints**:
- No business rule in staff views or in the web (constitution v1.1.0).
- Money moves at most once under concurrent staff actions; this relies on the services' existing row locks (R6).
- Tokens never reach browser JavaScript (FR-006).
- Private material is not reachable through any address without a session (FR-016).
- Tenant-facing behaviour is unchanged (FR-017).
- Integer TSh; EAT display; en/sw.

**Scale/Scope**:
- About 10 staff accounts and a few concurrent sessions.
- About 60 screens across 12 domains, roughly 70 action endpoints.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.* (Constitution v1.1.0)

| Principle / rule | How this plan complies | Status |
|------------------|------------------------|--------|
| I. Trust First | Verification still goes through `Listing.mark_verified` and `scouting.services.approve_visit`; scout-sourced listings still refuse manual verify. Tenant querysets are untouched. | PASS |
| II. Landlord Privacy | Landlord data, exact pins, slips and full NIDA exist only in `/staff/**` serializers behind `IsStaff`. Slips are streamed with `no-store` through the BFF (R7). Tenant serializers are unchanged; `test_privacy.py` gains the staff-route sweep. | PASS |
| III. Local-First | en/sw message files with a parity test; integer TSh formatting; times shown in `Africa/Dar_es_Salaam`; paged lists and thumbnails. | PASS |
| IV. Small Vertical Phases | Phase 8 adds a staff tool only. Each user story is a vertical slice (staff API + web screens + tests). Nothing from a later roadmap phase is included. | PASS |
| V. Test-Backed Delivery | pytest for every staff endpoint, permission and audit; web unit tests, build and a Playwright smoke run; per-story quickstart sections and a parity checklist. | PASS |
| VI. Provider Abstraction | No new provider. Simulate endpoints reuse the console backends and `apply_result` paths that `simulate_payment`/`simulate_lender` use, and are refused otherwise. | PASS |
| Tech: staff web | `web/` (Next.js + TS) talks only to `/api/v1/staff/**`; thin views; every mutation audited; phone + OTP `staff_login` for existing staff only, no user creation; httpOnly cookies held by the BFF; admin kept as a superuser fallback until parity. | PASS |

Post-design re-check (after data-model and contracts): PASS. R4b moves the admin-only rules into services without changing what they do, so a single code path serves both tools.

## Project Structure

### Documentation (this feature)

```text
specs/008-staff-web/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md          # includes the parity checklist
├── contracts/
│   ├── api.md             # /api/v1/staff/**
│   └── web-routes.md      # web pages and BFF handlers
├── checklists/requirements.md
└── tasks.md               # /speckit-tasks
```

### Source Code (repository root)

```text
backend/
├── staff/                         # new app
│   ├── apps.py, models.py         # StaffAction
│   ├── permissions.py             # IsStaff (scope claim + is_staff from DB)
│   ├── tokens.py                  # StaffRefreshToken / StaffAccessToken (scope=staff, 15 min / 12 h)
│   ├── auth_views.py              # otp request/verify, refresh, logout, me
│   ├── audit.py                   # record(request, action, obj, *, reason="", changes=None)
│   ├── errors.py                  # service exception → HTTP status/code table
│   ├── mixins.py                  # StaffViewSet base, ActionMixin (reason checks, audit, 409)
│   ├── serializers/<domain>.py    # accounts, listings, scouting, viewings, deposits, deals,
│   ├── views/<domain>.py          #   signs, rent, bills, moving, financing, settings, audit,
│   │                              #   dashboard, meta
│   ├── urls.py
│   └── migrations/
├── scouting/services.py           # + assign_scout (from admin save_model)
├── viewings/services.py           # + validate_windows, set_blocked_dates warnings (from inlines/admin)
├── accounts/otp.py, models.py     # + Purpose.STAFF_LOGIN, issue/check reuse
├── config/urls.py, settings.py    # mount staff urls; STAFF_TOKEN_* lifetimes; admin superuser-only
└── tests/test_staff_*.py

web/
├── app/
│   ├── [locale]/(auth)/login/              # phone → code
│   ├── [locale]/(staff)/layout.tsx         # shell: sidebar, language switch, sign out
│   ├── [locale]/(staff)/dashboard/
│   ├── [locale]/(staff)/listings/…  scouting/…  viewings/…  deposits/…  deals/…  signs/…
│   │                     rent/…  bills/…  moving/…  financing/…  settings/…  people/…  audit/
│   ├── [locale]/print/signs/[id]/          # A4 print page (no shell)
│   ├── api/auth/{request,verify,refresh,logout}/route.ts
│   └── api/staff/[...path]/route.ts        # proxy (JSON, multipart, file streams)
├── proxy.ts                                 # session gate + locale (Next 16's middleware)
├── lib/ (api.ts, session.ts, money.ts, time.ts, query.ts)
├── components/ (data-table, action-dialog, status-chip, map-pin, media-upload, …)
├── messages/en.json, messages/sw.json
├── tests/ (vitest), e2e/ (playwright)
├── Dockerfile, package.json, next.config.ts, tsconfig.json
docker-compose.yml                  # + web on :3000
.github/workflows/ci.yml            # + web job; e2e includes staff tests
e2e/test_staff_*.py
```

**Structure Decision**: Add `backend/staff/` as the only place staff HTTP endpoints live. Domain apps keep their models and services, and `staff` imports them, never the other way round. Add `web/` as a separate Node project with its own Dockerfile and compose service. The mobile app is unchanged.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| A second frontend codebase (Node/TypeScript) next to Flutter | The amended constitution (v1.1.0) names a dedicated staff web; staff need en/sw, phone use and per-action audit across 12 apps | Keeping the Django admin cannot be localized well, is poor on phones and has no per-action audit with reasons; Flutter web was rejected (heavy first load on 3G, weak table/print tooling, research R1) |
