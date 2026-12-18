<!--
Sync Impact Report
- Version change: 1.0.0 → 1.1.0 (MINOR: materially expanded guidance on staff tooling)
- Modified principles: none
- Modified sections: Technology & Platform Constraints ("Admin operations use the Django admin
  until a dedicated tool is justified" → Next.js staff web + `/api/v1/staff/**`, staff OTP login,
  audit log, admin kept only as a superuser fallback until the Phase 8 parity checklist passes)
- Added sections: none
- Removed sections: none
- Templates: plan/spec/tasks templates read the constitution at runtime; no changes needed
- Deferred TODOs: none
-->
# Digital Dalali Constitution

Digital Dalali is an Android app that acts as the sole digital broker between landlords and
tenants in Dar es Salaam. Product intent is defined in `docs/source-of-truth.md`; the phased
delivery order is defined in `docs/roadmap.md`.

## Core Principles

### I. Trust First
- Only listings verified by the platform (staff now, scouts from Phase 2) MUST be visible to
  tenants. Draft, unverified, or rented listings MUST NOT appear in tenant-facing results.
- Listing media MUST be the unedited capture; verification metadata (who verified, when,
  GPS location) MUST be stored with every verified listing.

Rationale: the product replaces street brokers by being more trustworthy than them.

### II. Landlord Privacy
- Landlord name, phone number, and exact address MUST NEVER be returned by any tenant-facing
  API or rendered in the tenant app. Tests MUST assert this for every listing serializer.
- Tenant-facing map locations MUST be approximate (rounded) until a viewing is confirmed.
- Contact between parties happens only through platform-mediated channels (later phases).

Rationale: "Privacy Shield — no spam calls" is a core landlord promise.

### III. Local-First Experience
- The app MUST support Swahili and English; every user-facing string goes through localization.
- Money is stored as integer Tanzanian Shillings (TSh); no floats for money.
- Server timezone is `Africa/Dar_es_Salaam`; phone numbers are normalized to E.164 (`+255...`).
- APIs MUST be paginated and the app MUST show thumbnails before loading full media, to work
  on low-bandwidth mobile data.

### IV. Small Vertical Phases
- Work is delivered in numbered phases (`specs/NNN-*`), each a working end-to-end slice:
  data model + API + mobile UI + tests. No phase may depend on unbuilt later-phase features.
- Scope that belongs to a later roadmap phase MUST be deferred, not stubbed into the UI.

### V. Test-Backed Delivery
- Backend behaviour MUST be covered by pytest tests (API contract, permissions, privacy rules).
- Mobile state and key widgets MUST be covered by `flutter test`; `flutter analyze` MUST be clean.
- A phase is done only when its quickstart steps pass.

### VI. Provider Abstraction
- External providers (SMS/WhatsApp, mobile money, file storage, maps) MUST sit behind an
  internal interface with a local/console fake used in development and tests.
- Real provider integrations are introduced only in the phase that needs them, with secrets
  supplied via environment variables, never committed.

## Technology & Platform Constraints

- Database: PostgreSQL 16 with PostGIS, run locally via Docker Compose.
- Backend: Django 5 + Django REST Framework + GeoDjango, managed with `uv`; JWT auth
  (phone number + OTP login, no passwords for end users); versioned API under `/api/v1/`.
- Mobile: Flutter, Android as the primary target; Riverpod for state, dio for HTTP,
  go_router for navigation, flutter_localizations with ARB files (en, sw).
- Staff operations run in a dedicated staff web (`web/`): Next.js (App Router) + TypeScript.
  It talks only to a staff API under `/api/v1/staff/**`. Every staff view MUST require
  `is_staff`, MUST stay thin by calling the owning app's `services.py` (no business rule is
  reimplemented in a view or in the web), and every staff mutation MUST be recorded in an audit
  log (who, what, object, reason, when).
- Staff sign in with phone + OTP (purpose `staff_login`), with no passwords. Staff login MUST
  accept only existing `is_staff` users and MUST NEVER create a user. The web's server side (BFF)
  holds staff tokens in httpOnly cookies; browser JavaScript never sees them.
- Staff-facing strings go through localization (en, sw), as in the app.
- The Django admin remains only as a superuser fallback until the Phase 8 parity checklist
  passes, and is retired after that.

Rationale: the Django admin cannot be localized, made usable on phones for field staff, or
audited per action, and staff workflows now span twelve apps.

## Development Workflow

- Each phase follows Spec Kit: specify → (clarify) → plan → tasks → implement, on a feature
  branch named after the spec directory.
- Contracts for every endpoint live in `specs/NNN-*/contracts/` and are kept in sync with code.
- Commits are small and scoped to a task or task group; secrets and `.env` files are never committed.

## Governance

- This constitution supersedes ad-hoc practices. Plans MUST include a Constitution Check and
  justify any violation in their Complexity Tracking table.
- Amendments: edit this file via `/speckit-constitution`, record a Sync Impact Report, and bump
  the version (MAJOR: principle removed/redefined; MINOR: principle/section added; PATCH: wording).
- Reviews verify privacy (Principle II) and verified-only visibility (Principle I) on every phase.

**Version**: 1.1.0 | **Ratified**: 2026-12-04 | **Last Amended**: 2026-12-18
