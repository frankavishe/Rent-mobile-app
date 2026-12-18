# Research: Staff Web (Phase 8)

## R1. Web architecture and where the tokens live

- **Decision**: A Next.js App Router app (`web/`) whose server side acts as a BFF. Route handlers under `web/app/api/auth/*` run the staff OTP sign-in against Django and store the staff access and refresh tokens in `httpOnly`, `Secure` (except on `http://localhost` in dev), `SameSite=Strict`, `Path=/` cookies. `web/app/api/staff/[...path]` forwards requests to `API_INTERNAL_URL/api/v1/staff/…` with `Authorization: Bearer <access>`. On a 401 it refreshes once and retries, and if the refresh fails it clears the cookies. Server components read the session cookie and call Django directly from the server.
- **Rationale**: FR-006 (scripts never see tokens). Django needs no CORS. The browser talks only to the web's own origin, so `SameSite=Strict` cookies block cross-site requests. Server rendering also gives a fast first paint on 3G (SC-006).
- **Alternatives considered**:
  - Tokens in `localStorage` with direct calls to Django: XSS can read them, and Django would need CORS.
  - Django session cookies on a shared domain: this ties the web's deployment to Django's domain and needs CSRF handling in two stacks.
  - Flutter web, reusing the mobile code: a heavy first load, weak data-grid and print support, and the mobile code is tenant-oriented.

## R2. Staff tokens and the `IsStaff` check

- **Decision**: `staff/tokens.py` defines `StaffRefreshToken`/`StaffAccessToken` (simplejwt `RefreshToken` subclasses) that add the claim `scope: "staff"`. Their lifetimes are separate: `STAFF_ACCESS_TOKEN_LIFETIME` is 15 min and `STAFF_REFRESH_TOKEN_LIFETIME` is 12 h, both in settings. Refresh rotates the token. `IsStaff` requires `request.auth["scope"] == "staff"` and `request.user.is_active and request.user.is_staff`. simplejwt loads the user from the database on every request, so removing staff access takes effect on the next request (FR-005). A failed check is 403 `{"detail": …, "code": "not_staff"}`, and a missing or invalid token is 401. A staff member's normal app tokens therefore cannot reach `/staff/**`, and staff tokens on tenant endpoints act as that user, which is harmless.
- **Logout**: the web deletes both cookies. `token_blacklist` is not installed today, so there is no server-side revocation. Instead, the 15-minute access lifetime and the per-request `is_staff` check limit the damage of a stolen token, and removing a person's staff access ends their sessions at once.
- **Alternatives considered**:
  - Reusing app tokens with only an `is_staff` check: a staff member's tenant-app token would then work on the staff API, which weakens the separation FR-004 asks for.
  - Installing simplejwt's `token_blacklist` app: a new app with tables, kept for later if revocation is needed.
  - Opaque server-side sessions: more code, and nothing gained over short JWTs.

## R3. Staff OTP sign-in without revealing who is staff

- **Decision**:
  - `POST /staff/auth/otp/request/ {phone}` normalizes the phone with `accounts.phone.normalize_tz_phone` (400 `invalid_phone` on bad input, as in the app).
  - If an active `is_staff` user has that phone, it calls `accounts.otp.issue_code(phone, purpose=OTPCode.Purpose.STAFF_LOGIN, message=<staff text>)`, which can raise `OtpRateLimited` → 429 `otp_rate_limited`.
  - Either way it answers `200 {"sent": true}`. Non-staff phones store nothing and get no code.
  - The small timing difference is accepted: the body is identical, and the BFF also limits requests per IP (10 per 10 minutes).
  - `POST /staff/auth/otp/verify/ {phone, code}` calls `check_code(phone, code, STAFF_LOGIN)`. A non-staff phone has no `staff_login` code, so it gets `invalid_code`, the same answer as a wrong code.
  - Verify then requires the user to still be an active `is_staff` user (else `invalid_code`) and returns `{access, refresh, user}`. It never calls `create_user`.
- **Rationale**: FR-003/FR-004. A code is scoped by purpose, so app login codes never work here and staff codes never log in to the app.
- **Alternatives considered**: answering 404 for non-staff phones (this reveals who is staff); passwords (ruled out by the user and the constitution).

## R4. Thin views over existing services

- **Decision**: Each staff action endpoint (`POST /staff/<domain>/<resource>/<id>/<action>/`) loads the object, checks the payload with a serializer (reason, note or reference required where FR-011 says so → 400 `reason_required`), calls the same service the admin action calls today, writes the audit entry and returns the fresh object serialization. Service exceptions are mapped in `staff/errors.py`:
  - each app's error `code` (deals `ERROR_STATUS`, `signs.ActionRefused`, rent `NotEligible`, …) keeps its code;
  - "wrong state" refusals become 409 `conflict`, and other refusals 400.

  The admin action bodies in `backend/*/admin.py` are the reference for which service is called and which pre-checks run. The mapping is listed per endpoint in `contracts/api.md`.
- **Rationale**: Constitution v1.1.0 (no business rules in views) and FR-010.
- **Alternatives considered**: generic CRUD with model saves (this bypasses service rules); reusing the admin's forms through an API (fragile).

## R4b. Rules that live only in the admin today

Some behaviour exists only in admin hooks. It moves into services, and the admin is changed to call them, so both tools behave the same:

| Today (admin) | Moves to | Used by |
|---|---|---|
| `LandlordRequestAdmin.save_model`: setting `assigned_scout` stamps `assigned_at` and sets status `assigned` | `scouting.services.assign_scout(request, scout, staff)` (refuses a non-scout, `not_scout`; refuses closed/submitted requests, `conflict`) | admin + `POST /staff/scouting/requests/<id>/assign/` |
| `VisitingWindowFormSet.clean`: no overlapping windows on the same weekday | `viewings.services.replace_windows(listing, windows, staff)` (validates, then replaces in one transaction) | admin inline + `PUT /staff/listings/<id>/windows/` |
| `ListingAdmin.save_formset`: warn about upcoming bookings on blocked dates | `viewings.services.upcoming_for_listing` already exists; the staff endpoint returns `warnings` | `PUT /staff/listings/<id>/blocked-dates/` |
| `ListingAdmin` mark-rented / unpublish warnings about upcoming bookings | same helper; returned as `warnings` | listing actions |
| `ListingMedia.clean` (MP4 only, poster required) and thumbnail on save | stays on the model; the staff media endpoint calls `full_clean()` before `save()` | `POST /staff/listings/<id>/media/` |
| `accounts.admin` `clean_phone` normalization | `accounts.phone.normalize_tz_phone` in the staff user and landlord serializers | people + landlords |
| `deposits.admin` refusal to touch a reserved credit | already in `deposits.services`; check during implementation and move it if it's admin-only | deposit actions |

## R5. Audit trail

- **Decision**: `staff.audit.record(request, action, obj, *, reason="", changes=None)` creates a `StaffAction` inside the action's transaction (`transaction.atomic()` wraps the service call and the audit write). A failed action therefore leaves no audit row, and a successful one always has one. Edits and settings changes store `changes = {field: [old, new]}` for the fields that changed. `object_repr` is a short label (e.g. `Deal DL-2026-000012`). It never contains phones or NIDA numbers; the audit list shows only the actor's name or phone to staff.
- **Rationale**: FR-007/FR-008, SC-003.
- **Alternatives considered**: Django `LogEntry` (admin-specific, with no reason field); a generic history package (a new dependency and more than needed).

## R6. Concurrency

- **Decision**: Rely on the services' existing `select_for_update` lock order and status checks. Because they are what decide, a second action on stale state raises the service's "wrong state" error, which becomes 409 `{"code": "conflict", "detail": …, "status": <current>}`. The web refetches the object and shows the current state. Payout and refund sends already happen once per attempt row (one pending per payout), which gives SC-008.
- **Alternatives considered**: optimistic `version` fields on every model (a schema change across 12 apps, and it duplicates what the locks already guarantee).

## R7. Private media (consent slips)

- **Decision**: `GET /staff/scouting/consents/<id>/slip/` streams the file from `storage.private_storage` with `Content-Disposition: inline`, `Cache-Control: no-store, private` and `X-Content-Type-Options: nosniff`. The web exposes it only as `/api/staff/scouting/consents/<id>/slip/` through the proxy, which needs the session cookie. A copied address therefore fails without a session (FR-016). Listing media stays on the public `MEDIA_URL` as today, because it is already public to tenants.
- **Alternatives considered**: signed expiring URLs (they work while the link is valid, which FR-016 forbids).

## R8. Simulate actions

- **Decision**: `GET /staff/meta/` returns `{"console": {"mobile_money": bool, "bank": bool, "payouts": bool, "lender": bool, "bill_pay": bool}, "languages": ["en","sw"], "user": {...}}`. The flags come from `deposits.gateway.is_console()`, `deals.bank.is_console()`, `deals.payouts.is_console()`, and `settings.LENDER_BACKEND`/`BILL_PAY_BACKEND` compared with their console class paths (as `simulate_lender` does). The comparison is wrapped in a small `staff.meta.console_flags()`. Simulate endpoints (`…/simulate/ {outcome: approve|decline}`) check the matching flag and return 403 `simulate_unavailable` otherwise. They call the owning module's `apply_result(request_id, ok, …)` exactly as `deposits/management/commands/simulate_payment.py` does (its target lookup is pulled into a reusable `deposits.simulate.settle(request_id, ok)` that the command also uses). The lender decision reuses `financing.services.apply_decision` the way `simulate_lender` does.
- **Rationale**: FR-013; no duplicate settle logic.

## R9. Gate-sign print page

- **Decision**: `GET /staff/signs/<id>/qr.svg` returns `signs.codes.qr_svg(sign.link)` (error level Q). The web page `/[locale]/print/signs/[id]` renders the A4 layout (logo, "Chumba kinapangishwa / Room for rent", QR, display code, the short link) in print CSS (`@page { size: A4 }`), with no app shell. It matches `signs/templates/signs/sign_print.html`.

## R10. Media upload

- **Decision**: `POST /staff/listings/<id>/media/` takes multipart (`kind`, `file`, optional `thumbnail` poster, `order`). The BFF forwards the request body as a stream (no buffering in Node, `duplex: "half"`). Size limits: Django's `DATA_UPLOAD_MAX_MEMORY_SIZE`/`FILE_UPLOAD_MAX_MEMORY_SIZE` are as today, plus a staff media limit of 200 MB per video and 15 MB per photo, checked in the serializer. In the web, Next's route handler body limit doesn't apply to streamed proxies. Reorder is `PATCH …/media/<mid>/ {order}` and delete is `DELETE`.
- **Alternatives considered**: direct browser upload to Django (needs CORS and exposes the token).

## R11. Map pin picker

- **Decision**: react-leaflet with OpenStreetMap tiles, loaded only on the client (`dynamic(..., { ssr: false })`), centered on Dar es Salaam. The pin is sent as `{lat, lng}` with 6 decimals, and the serializer builds the `Point(lng, lat, srid=4326)`. No API key is needed.
- **Alternatives considered**: Google Maps (needs a key and billing); typing coordinates only (error-prone).

## R12. Localization

- **Decision**: next-intl with locale-prefixed routes (`/en/…`, `/sw/…`, default `en`), `messages/en.json` as the source and `sw.json` kept in step. A Vitest test fails if any key is missing in either file. Status labels come from message keys per status value. Money is formatted by `lib/money.ts` (`TSh 1,234,567`, integers only) and times by `lib/time.ts` (`Africa/Dar_es_Salaam`, via `Intl.DateTimeFormat`).

## R13. The Django admin during and after the phase

- **Decision**: During the phase, `config/urls.py` sets `admin.site.has_permission = lambda r: r.user.is_active and r.user.is_superuser`, so it is a superuser-only fallback (FR-022). In Polish, after every row of the parity checklist is ticked (FR-023), `path("admin/", …)` and the `admin.py` modules are removed. The R4b services stay. Templates under `*/templates/admin/` are deleted with them.

## R14. Demo data

- **Decision**: `seed_demo` creates the staff user `+255711000001` (`is_staff`, role `staff`, full name "Demo Staff"). It is idempotent, and `--reset` keeps it. The walk-throughs sign in with it, reading the code from `docker compose logs api`.

## R15. Web tooling and CI

- **Decision**:
  - `web/package.json` scripts: `dev`, `build`, `start`, `lint` (ESLint with next config), `typecheck` (`tsc --noEmit`), `test` (Vitest), `e2e` (Playwright).
  - Node 24 in `web/Dockerfile` (multi-stage, `output: "standalone"`).
  - CI gets a `web` job: `npm ci`, lint, typecheck, test, build.
  - The existing `e2e` job brings up `web` too and runs `e2e/test_staff_*.py` against the API. The Playwright smoke run is a manual quickstart step at first.
  - `docs/ci-cd.md` is updated.
