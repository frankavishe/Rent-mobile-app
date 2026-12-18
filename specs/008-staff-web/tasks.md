---

description: "Task list for Phase 8: Staff Web (back-office replacing the Django admin)"
---

# Tasks: Staff Web (Back-Office Replacing the Django Admin)

**Input**: Design documents from `specs/008-staff-web/`

**Prerequisites**: plan.md, spec.md, research.md (R1–R15, R4b), data-model.md, contracts/api.md, contracts/web-routes.md, quickstart.md

**Tests**: Included. Constitution Principle V requires pytest coverage (contracts, permissions, privacy). The web must pass `npm run lint`, `npm run typecheck`, `npm test` and `npm run build`.

**Organization**: Grouped by user story, in priority order.
- **MVP**: Setup + Foundational + US1 (sign-in, dashboard, listings and verification).
- **Then**: US2–US7, each shippable on its own after Foundational.
- **Polish**: retires the Django admin only after the parity checklist passes.

## Milestones

Each milestone ends with its verification passing and its tasks marked `[X]`. The maintainer makes every commit and push.

| Milestone | Tasks | Deliverable | Verification |
|-----------|-------|-------------|--------------|
| M1 | T001–T008 | `staff` app, settings, `web/` scaffold, compose service | `docker compose up -d --build`; `migrate`; `cd web && npm run build` |
| M2 | T009–T040 | Auth, permissions, audit, error mapping, meta, BFF, shell, login, shared UI | `pytest tests/test_staff_auth.py tests/test_staff_permissions.py tests/test_staff_audit.py`; web lint/typecheck/test |
| M3 | T041–T064 | US1 dashboard + listings | `pytest tests/test_staff_dashboard.py tests/test_staff_listings.py`; web tests; quickstart §3 |
| M4 | T065–T076 | US2 scouting | `pytest tests/test_staff_scouting.py`; quickstart §4 |
| M5 | T077–T089 | US3 viewings, deposits, messages | `pytest tests/test_staff_viewings.py tests/test_staff_deposits.py`; quickstart §5 |
| M6 | T090–T101 | US4 deals | `pytest tests/test_staff_deals.py`; quickstart §6 |
| M7 | T102–T115 | US5 signs + rent | `pytest tests/test_staff_signs.py tests/test_staff_rent.py`; quickstart §7 |
| M8 | T116–T128 | US6 bills, moving, financing | `pytest tests/test_staff_bills.py tests/test_staff_moving.py tests/test_staff_financing.py`; quickstart §8 |
| M9 | T129–T139 | US7 settings, people, audit | `pytest tests/test_staff_settings.py tests/test_staff_people.py`; quickstart §9 |
| M10 | T140–T152 | Polish: privacy sweep, e2e, CI, docs, walk-throughs, parity, admin removal, analyze | full `pytest`, `e2e/`, web all scripts, `flutter test` unchanged |

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: User story from spec.md (US1–US7)

## Path Conventions

- Backend: `backend/staff/…`, domain apps `backend/<app>/…`, tests `backend/tests/…`
- Web: `web/…` (Next.js App Router; pages under `web/app/[locale]/(staff)/…`)
- E2E: `e2e/…`

## Conventions used by every story

- **Staff list**: a DRF `ListAPIView`/`ViewSet` subclassing `staff.mixins.StaffViewSet` (`IsStaff`, `StaffPagination` default 20 max 100, `SearchFilter`, `OrderingFilter`, `DjangoFilterBackend`), with the filters named in `contracts/api.md`.
- **Staff action**: a view built with `staff.mixins.action_view(service_call, *, audit_action, require=None|"reason"|"note"|"reference")`. It:
  - validates the payload: `require` → non-blank, "at most 500 characters", else 400 `reason_required`;
  - runs `service_call` and `staff.audit.record` inside one `transaction.atomic()`;
  - maps exceptions through `staff.errors.to_response`;
  - returns the fresh detail serialization plus `warnings`, with the `X-Staff-Action` header.
- **Web list page**: a server component that fetches the first page through `lib/api.server.ts`, plus `<DataTable>` (client) whose filters, search and page live in the URL query.
- **Web detail page**: the detail fetch, `<ActionBar>` built from `allowed_actions`/status, `<HistoryPanel object_type object_id>`.
- **i18n**: every new string goes in `web/messages/en.json` and `web/messages/sw.json`.

---

## Phase 1: Setup

- [X] T001 Create the Django app `staff` with `__init__.py`, `apps.py` (`StaffConfig`, name `staff`), `models.py`, `urls.py`, `migrations/__init__.py`, and empty packages `serializers/` and `views/` in `backend/staff/`; add `"staff"` to `INSTALLED_APPS` in `backend/config/settings.py`
- [X] T002 Mount `path("api/v1/staff/", include("staff.urls"))` before the other `api/v1/` includes in `backend/config/urls.py`
- [X] T003 Add settings `STAFF_ACCESS_TOKEN_LIFETIME = timedelta(minutes=env.int("STAFF_ACCESS_MINUTES", 15))` and `STAFF_REFRESH_TOKEN_LIFETIME = timedelta(hours=env.int("STAFF_REFRESH_HOURS", 12))` in `backend/config/settings.py`, and document `STAFF_ACCESS_MINUTES=15`, `STAFF_REFRESH_HOURS=12`, `API_INTERNAL_URL=http://api:8000` and `COOKIE_SECURE=false` in `.env.example`
- [X] T004 Scaffold the Next.js app in `web/` (App Router, TypeScript `strict: true`, ESLint, Tailwind, `src`-less layout, import alias `@/*`) and add the dependencies `next-intl`, `@tanstack/react-query`, `@tanstack/react-table`, `react-hook-form`, `zod`, `@hookform/resolvers`, `leaflet`, `react-leaflet`, and the dev dependencies `vitest`, `@vitejs/plugin-react`, `jsdom`, `@testing-library/react`, `@testing-library/user-event`, `@testing-library/jest-dom`, `msw`, `@playwright/test`, `@types/leaflet` in `web/package.json`
- [X] T005 Initialise shadcn/ui (`components.json`, `web/components/ui/` with button, input, label, dialog, sheet, select, checkbox, textarea, table, badge, card, dropdown-menu, toast/sonner, tabs, form) and Tailwind theme tokens in `web/app/globals.css`
- [X] T006 Add scripts `dev`, `build`, `start`, `lint` (`next lint`), `typecheck` (`tsc --noEmit`), `test` (`vitest run`), `e2e` (`playwright test`) to `web/package.json`; add `web/vitest.config.ts` (jsdom, setup file `web/tests/setup.ts` with jest-dom + MSW server) and `web/playwright.config.ts` (baseURL `http://localhost:3000`)
- [X] T007 Set `output: "standalone"` in `web/next.config.ts`, wired to next-intl's plugin; add `web/Dockerfile` (multi-stage on `node:24-alpine`: deps → build → runner with `node server.js` on port 3000) and `web/.dockerignore`
- [X] T008 Add the `web` service to `docker-compose.yml` (`build: ./web`, `ports: "3000:3000"`, `environment: API_INTERNAL_URL=http://api:8000, COOKIE_SECURE=false`, `depends_on: [api]`)

---

## Phase 2: Foundational (blocks all stories)

### Backend

- [X] T009 Add `STAFF_LOGIN = "staff_login"` to `OTPCode.Purpose` in `backend/accounts/models.py` with its choices-only migration in `backend/accounts/migrations/`
- [X] T010 Create the `StaffAction` model in `backend/staff/models.py` per data-model.md, with migration `0001_initial`:
  - `actor` FK `accounts.User` `on_delete=PROTECT` `related_name="staff_actions"`;
  - `action` `CharField(64)`, `object_type` `CharField(64)`, `object_id` `CharField(64)`, `object_repr` `CharField(200)`;
  - `reason` `TextField(blank=True)`, `changes` `JSONField(default=dict)`;
  - `created_at` `DateTimeField(default=timezone.now, db_index=True)`;
  - indexes `(object_type, object_id, created_at)`, `(actor, created_at)`, `(action, created_at)`;
  - `save()` refuses updates (raise if `pk` is set and the row exists), and `delete()` raises.
- [X] T011 Create `StaffRefreshToken`/`StaffAccessToken` in `backend/staff/tokens.py` (subclasses of simplejwt `RefreshToken`/`AccessToken`, `lifetime` from `STAFF_REFRESH_TOKEN_LIFETIME`/`STAFF_ACCESS_TOKEN_LIFETIME`, claim `scope="staff"` set in `for_user` and copied to the access token) and `StaffTokenRefreshSerializer` (rotates; rejects tokens without `scope=staff` or whose user is not active `is_staff`)
- [X] T012 Create `IsStaff` in `backend/staff/permissions.py`. It returns True only when `request.auth` has `scope == "staff"` and `request.user.is_active and request.user.is_staff`, and otherwise raises a `PermissionDenied` subclass with `default_code = "not_staff"`; unauthenticated stays 401
- [X] T013 Create `record(request, action, obj, *, reason="", changes=None)` in `backend/staff/audit.py`:
  - it builds `object_type` as `f"{obj._meta.app_label}.{obj._meta.model_name}"`, `object_id` as `str(obj.pk)` and `object_repr` as `str(obj)[:200]`;
  - JSON-safe `changes`: dates as ISO strings, money as int, FKs as ids;
  - any changed field whose name contains `phone` or `nida` is recorded as `"changed"`;
  - it returns the `StaffAction`, and `diff(instance_before, instance_after, fields)` builds `{field: [old, new]}`.
- [X] T014 Create `backend/staff/errors.py`: `to_response(exc)` maps each domain's exceptions to `(status, code, detail)`:
  - `deals.services` errors use `deals.views.ERROR_STATUS[code]`;
  - `signs.services.ActionRefused` → 409 `action_refused`, `SignNotFound` → 404;
  - `rent.services.NotEligible` → 400 `not_eligible`;
  - the scouting, viewings, deposits, bills, moving and financing service errors → 409 `conflict` for wrong-state errors, else 400 with their `code`;
  - `accounts.otp` errors → 400 with their code;
  - Django `ValidationError` → 400 with `field_errors`.

  A wrong-state 409 includes `"status"` when the object has one. Read each app's `services.py` exception classes and list every one explicitly; no catch-all hides unknown exceptions.
- [X] T015 Create `backend/staff/mixins.py`: `StaffPagination` (`page_size=20`, `page_size_query_param="page_size"`, `max_page_size=100`), `StaffViewSet` (`permission_classes=[IsStaff]`, filter backends Django-filter, Search and Ordering), `ReasonSerializer(field)` (CharField `max_length=500`, blank → `reason_required`) and `action_view(...)` as described in Conventions
- [X] T016 Create the staff auth views in `backend/staff/auth_views.py` and route them in `backend/staff/urls.py`:
  - `OtpRequestView` (`auth/otp/request/`): `normalize_tz_phone` → 400 `invalid_phone`; if an active `is_staff` user exists, `issue_code(phone, purpose=STAFF_LOGIN, message="Dalali Staff: msimbo wako wa kuingia ni {code}. Your staff sign-in code is {code}.")` → 429 `otp_rate_limited`; always 200 `{"sent": true}`.
  - `OtpVerifyView` (`auth/otp/verify/`): `check_code(phone, code, STAFF_LOGIN)`, then requires an active `is_staff` user (else 400 `invalid_code`); returns `{access, refresh, user}` from `StaffRefreshToken.for_user`; never calls `create_user`.
  - `StaffTokenRefreshView` (`auth/token/refresh/`).
  - `MeView` (`me/`, `IsStaff`).
- [X] T017 Create `console_flags()` in `backend/staff/meta.py`, returning:
  - `mobile_money`: `deposits.gateway.is_console()`;
  - `bank`: `deals.bank.is_console()`;
  - `payouts`: `deals.payouts.is_console()`;
  - `lender`: `settings.LENDER_BACKEND == "financing.lender.ConsoleLenderBackend"`;
  - `bill_pay`: `settings.BILL_PAY_BACKEND == "bills.provider.ConsoleBillPayBackend"`.

  Also create `MetaView` (`meta/`, returning `{console, languages: ["en","sw"], public_base_url}`) in `backend/staff/views/meta.py`, plus `require_console(flag)`, which raises 403 `simulate_unavailable`.
- [X] T018 Make the Django admin superuser-only during the phase: `admin.site.has_permission = lambda request: request.user.is_active and request.user.is_superuser` in `backend/config/urls.py` (R13); update `backend/tests/test_admin.py` and the `*_admin.py` test clients to log in as a superuser
- [X] T019 Add the demo staff user `+255711000001` (`full_name="Demo Staff"`, `role=staff`, `is_staff=True`, unusable password) to `backend/listings/management/commands/seed_demo.py`, idempotent and kept by `--reset`, and print it in the summary; extend `backend/tests/test_seed_demo.py`
- [X] T020 Add fixtures to `backend/tests/conftest.py`:
  - `staff_user` (`is_staff`, role staff, phone `+255711000001`);
  - `staff_client` (APIClient with `Bearer StaffRefreshToken.for_user(staff_user).access_token`);
  - `app_token_client(user)` (factory with a normal simplejwt token);
  - `superuser`;
  - the helper `staff_post(client, path, data=None)`, which returns the response and the new `StaffAction` (or None).

### Backend tests

- [X] T021 [P] Test staff sign-in in `backend/tests/test_staff_auth.py`:
  - a staff phone gets an SMS with purpose `staff_login`;
  - a tenant phone, a scout phone and an unknown phone all get 200 `{"sent": true}` and no SMS;
  - verify with a tenant phone → `invalid_code`, and the `User` count is unchanged;
  - an app `login` code fails on staff verify and a `staff_login` code fails on `/api/v1/auth/otp/verify/`;
  - rate limit → 429;
  - refresh rotates, and is refused after `is_staff=False`;
  - tokens carry `scope=staff` and access expires in 15 min.
- [X] T022 [P] Test permissions in `backend/tests/test_staff_permissions.py`. Iterate every URL pattern under `staff.urls` except `auth/otp/*` and `auth/token/refresh/`, filling path kwargs with `1` or a UUID, and assert:
  - anonymous → 401;
  - tenant app token, scout app token and a staff member's app token → 403 `not_staff`;
  - a staff token of a user whose `is_staff` was just cleared → 403.

  It is data-driven, so later stories get covered automatically.
- [X] T023 [P] Test audit in `backend/tests/test_staff_audit.py`:
  - `record` inside a transaction that then raises leaves no row;
  - `StaffAction` update and delete raise;
  - phone and nida changes are stored as `"changed"`;
  - `diff` returns only the changed fields.
- [X] T024 [P] Test `GET /staff/meta/` flags with the console vs locmem backends, and that `require_console` returns 403 `simulate_unavailable`, in `backend/tests/test_staff_meta.py`

### Web foundations

- [X] T025 Create `web/lib/session.ts`:
  - cookie names `dd_staff_access`/`dd_staff_refresh`;
  - `setSession(res, {access, refresh})`, which sets `dd_staff_access` "httpOnly, Secure*, SameSite=Strict, Path=/, Max-Age 15 min" and `dd_staff_refresh` "httpOnly, Secure*, SameSite=Strict, Path=/api/auth, Max-Age 12 h", with Secure from `COOKIE_SECURE`;
  - `clearSession(res)`;
  - `readAccess(cookies)`.
- [X] T026 Create `web/lib/api.server.ts`:
  - `apiFetch(path, init)` for server components: reads the access cookie, calls `${API_INTERNAL_URL}/api/v1/staff/${path}`, and on 401 redirects to `/{locale}/login?next=`;
  - typed helpers `getList<T>(path, query)` and `getOne<T>(path)`.
- [X] T027 Create the BFF auth handlers:
  - `web/app/api/auth/request/route.ts` (forwards; in-memory limit of 10 per IP per 10 min → 429);
  - `web/app/api/auth/verify/route.ts` (forwards; on 200 `setSession` and return `{user}` only, never the tokens);
  - `web/app/api/auth/refresh/route.ts`;
  - `web/app/api/auth/logout/route.ts` (clear → 204).
- [X] T028 Create the proxy `web/app/api/staff/[...path]/route.ts` (GET/POST/PUT/PATCH/DELETE):
  - refuse when `Origin` is not the web's own origin (403);
  - forward the method, query and body as a stream (`duplex: "half"`), including multipart, with `Authorization: Bearer <access>`;
  - on 401, refresh once using the refresh cookie and retry, else clear the session and return 401;
  - pass through the status, body stream, `Content-Type`, `Content-Disposition`, `Cache-Control` and `X-Staff-Action`.
- [X] T029 Create `web/middleware.ts`: next-intl locale routing (`en` default, `sw`) and a session gate that redirects any `/{locale}/…` page except `login` to `/{locale}/login?next=<path>` when neither session cookie is present; matcher excludes `/api`, `/_next` and static files
- [X] T030 Set up next-intl in `web/i18n/request.ts` and `web/i18n/routing.ts`; create `web/messages/en.json` and `web/messages/sw.json` with the shell, login, common action, status and error keys; add `web/tests/messages.test.ts`, which fails if any key is missing from either file or any value is empty
- [X] T031 [P] Create `web/lib/money.ts` (`formatTsh(n: number)` → `TSh 1,234,567`; throws on non-integers) and `web/lib/time.ts` (`formatDateTime`, `formatDate`, `formatTime` in `Africa/Dar_es_Salaam` via `Intl.DateTimeFormat` for the active locale), with `web/tests/format.test.ts`
- [X] T032 Create `web/lib/query.tsx` (TanStack Query provider; `useStaffMutation(path, {method})`: on 409, toast the current status and invalidate the object; on 401, save the form values to `sessionStorage` under the current path and go to login) and `web/lib/api.client.ts` (`staffFetch` to `/api/staff/...`, which parses `{detail, code, field_errors}` into a typed `StaffApiError`)
- [X] T033 Create `web/components/app-shell.tsx`: a sidebar of nav groups (Dashboard, Listings, Scouting, Viewings, Deposits, Deals, Signs, Rent, Bills, Moving, Financing, Settings, People, Audit) shown on desktop and as a `Sheet` drawer below 768 px; a top bar with the user name, an en/sw language switch and sign out (calls `/api/auth/logout`). Mount it in `web/app/[locale]/(staff)/layout.tsx`, which fetches `me/` and `meta/` on the server and provides `meta` through context (`web/lib/meta-context.tsx`)
- [X] T034 Create the login page `web/app/[locale]/(auth)/login/page.tsx`: step 1 is the phone field (accepts `07…`/`+255…`), step 2 is a 6-digit code with a resend after 60 s. It shows the same neutral error for wrong code or not staff, and on success goes to `next` or the dashboard, restoring any saved form values
- [X] T035 [P] Create `web/components/data-table.tsx`: TanStack Table with server pagination; filter, search and page in the URL via `useSearchParams`; configurable column defs and filter controls (select, boolean, date); a responsive card layout below 768 px; empty and loading states
- [X] T036 [P] Create `web/components/action-dialog.tsx` (a confirm dialog with `require?: "reason"|"note"|"reference"`, a zod textarea that must be non-blank and ≤ 500 characters, the server's `field_errors` shown inline) and `web/components/action-bar.tsx` (renders buttons from `allowed_actions` or a status map; marks the destructive ones)
- [X] T037 [P] Create `web/components/status-chip.tsx` (status → colour + translated label), `web/components/simulate-button.tsx` (renders only when `meta.console[flag]`; approve/decline menu) and `web/components/history-panel.tsx` (`audit/?object_type&object_id` list)
- [X] T038 [P] Create the MSW test harness `web/tests/msw/handlers.ts` (staff API fixtures per domain, added to by later stories) and `web/tests/render.tsx` (renders with providers, messages and meta)
- [X] T039 [P] Test the BFF in `web/tests/bff.test.ts`:
  - verify sets both httpOnly cookies and never returns tokens in the body;
  - the proxy refuses a foreign Origin;
  - the proxy retries once after a refresh;
  - a failed refresh clears the cookies and returns 401;
  - multipart is passed through;
  - logout clears the cookies.
- [X] T040 [P] Test the login page and shell in `web/tests/login.test.tsx` (two steps, neutral error, resend timer) and `web/tests/app-shell.test.tsx` (nav, drawer on narrow screens, language switch)

**Checkpoint**: Foundation ready; user stories can start.

---

## Phase 3: User Story 1 - Sign in, dashboard and listings (Priority: P1) 🎯 MVP

**Goal**: Staff sign in, see the queues, and create, edit, verify and manage listings (with media, windows, blocked dates and gate-sign creation), neighbourhoods and landlords.

**Independent Test**: quickstart §3. Sign in as `+255711000001`, open Draft listings from the dashboard, add a photo, mark verified, and see it in `GET /api/v1/listings/` and in Audit.

### Backend for US1

- [X] T041 [US1] Move the visiting-window overlap rule from `VisitingWindowFormSet.clean` into `viewings.services.validate_windows(windows)` and `replace_windows(listing, windows, staff)` (validate, then delete and recreate in one transaction; raise `ValidationError("Visiting windows on the same day must not overlap.")`) in `backend/viewings/services.py`; make the formset call `validate_windows` in `backend/viewings/inlines.py`
- [X] T042 [US1] Create the dashboard view in `backend/staff/views/dashboard.py`. It returns every count in contracts/api.md:
  - `listings_draft`, `visits_submitted`, `requests_new`, `viewings_today` (EAT day);
  - `deals_requested`, `deals_awaiting_landlord` (`paid`);
  - `payouts_failed`/`payouts_needs_details` (deals, rent, moving, with `by_app`);
  - `refunds_failed` (deposits, deals, rent, bills, moving, with `by_app`);
  - `rent_overdue`, `moves_to_quote`, `financing_awaiting_decision`, `commissions_owed`.

  Use `.count()` on status filters only.
- [X] T043 [P] [US1] Create the serializers in `backend/staff/serializers/listings.py`:
  - `NeighbourhoodSerializer`;
  - `LandlordSerializer` (phones through `normalize_tz_phone`) with a nested read-only `payout_account`;
  - `PayoutAccountSerializer` (`deals.LandlordPayoutAccount` fields and validation);
  - `ListingListSerializer` (with `media_count`, `not_as_advertised_count`, source);
  - `ListingDetailSerializer` (exact `location` as `{lat, lng}` with 6 decimals, landlord, media, windows, blocked dates, signs, `verified_by/at`, `verified_scout`, `allowed_actions`);
  - `ListingWriteSerializer` (`location` lat −90…90, lng −180…180, else `invalid_location`);
  - `MediaSerializer`: photos "JPEG/PNG/WebP ≤ 15 MB", videos "MP4 ≤ 200 MB with a poster"; calls `full_clean()`;
  - `WindowSerializer`, `BlockedDateSerializer`.
- [X] T044 [US1] Create the listing views in `backend/staff/views/listings.py` and route them per contracts/api.md:
  - neighbourhood and landlord list/create/detail/patch, and the landlord payout-account PUT;
  - listing list (filters `status`, `neighbourhood`, `landlord`, `source`, `not_as_advertised`, `has_media`; search; ordering), create (draft), detail and patch;
  - media POST/PATCH/DELETE;
  - `PUT windows/` (via `replace_windows`);
  - `PUT blocked-dates/`, whose `warnings` come from `viewings.services.upcoming_for_listing(listing, dates)`;
  - favourites list (read-only).

  Every write calls `audit.record`, with `changes` from `diff`.
- [X] T045 [US1] Add the listing actions to `backend/staff/views/listings.py` with `action_view`:
  - `mark-verified` → `listing.mark_verified(request.user)`: no media → 400 `no_media`; a scout-sourced listing → 409 `scout_listing` (mirror the check in `backend/listings/admin.py` `action_mark_verified`);
  - `mark-rented` → `mark_rented()`, and `unpublish` → `unpublish()`, each with `warnings` from `upcoming_for_listing`;
  - `create-sign` → `signs.services.create_sign(listing, request.user)` (`ActionRefused` → 409).
- [X] T046 [P] [US1] Test in `backend/tests/test_staff_dashboard.py` that each count matches seeded fixtures and that `viewings_today` uses the EAT day
- [X] T047 [P] [US1] Test in `backend/tests/test_staff_listings.py`:
  - CRUD and the payout account;
  - media: a photo gets a thumbnail; a video without a poster → 400; oversize → 400;
  - overlapping windows → 400, with replace in one transaction;
  - blocked-date warnings;
  - mark-verified succeeds and the listing appears in `GET /api/v1/listings/`;
  - no media → `no_media`; a scout listing → `scout_listing`;
  - mark-rented and unpublish warnings;
  - create-sign twice → 409;
  - every write creates a `StaffAction` with the right `action` and `changes`;
  - `viewings.inlines` still rejects overlaps (shared rule).

### Web for US1

- [X] T048 [P] [US1] Create the dashboard `web/app/[locale]/(staff)/dashboard/page.tsx`: queue cards (count + link to the filtered list, e.g. `/listings?status=draft`) grouped by area, with a "by app" breakdown for failed payouts and refunds
- [X] T049 [P] [US1] Create `web/components/map-pin.tsx`: react-leaflet with OSM tiles, loaded through `next/dynamic` with `ssr: false`, centred on `-6.7924, 39.2083` at zoom 13 (the admin's `DAR_MAP`); click or drag sets `{lat, lng}` rounded to 6 decimals; a read-only mode with several markers (used by US2)
- [X] T050 [US1] Create the listings list `web/app/[locale]/(staff)/listings/page.tsx` (DataTable with columns title, neighbourhood, rent, status, media, source, NAA; filters per contracts/api.md; a "New listing" button)
- [X] T051 [US1] Create `web/components/listings/listing-form.tsx` (react-hook-form + zod: title, description, type, rent as integer TSh, neighbourhood select, landlord select with search, the other listing fields, `MapPin`) and the pages `web/app/[locale]/(staff)/listings/new/page.tsx` and the edit tab in `listings/[id]/page.tsx`
- [X] T052 [US1] Create `web/components/listings/media-manager.tsx`:
  - multipart upload through `/api/staff/listings/<id>/media/` with progress;
  - a photo grid of thumbnails, and video + poster pairs;
  - reorder (drag → PATCH order) and delete;
  - client-side limits matching the server ("JPEG/PNG/WebP ≤ 15 MB", "MP4 ≤ 200 MB with a poster").
- [X] T053 [US1] Create `web/components/listings/windows-editor.tsx` (weekday + start/end rows, saved with PUT; the overlap error shown from the server) and `web/components/listings/blocked-dates-editor.tsx` (date + reason rows; the warnings banner lists bookings with a link to `/viewings?listing=<id>`)
- [X] T054 [US1] Create the listing detail `web/app/[locale]/(staff)/listings/[id]/page.tsx`: tabs Details (edit form), Media, Windows, Blocked dates, Signs (list, with a create-sign button and a link to print) and History; the ActionBar has Mark verified, Mark rented and Unpublish, with warnings shown in a toast
- [X] T055 [P] [US1] Create the landlord pages `web/app/[locale]/(staff)/listings/landlords/page.tsx` and `listings/landlords/[id]/page.tsx` (the form with name, phone, caretaker phone, channel, language, note; a payout-account card with a wallet/bank form; the landlord's listings)
- [X] T056 [P] [US1] Create the neighbourhoods page `web/app/[locale]/(staff)/listings/neighbourhoods/page.tsx` (inline create and edit) and the favourites page `listings/favourites/page.tsx` (read-only DataTable)
- [X] T057 [P] [US1] Add the US1 message keys (dashboard, listings, landlords, neighbourhoods, media, windows) to `web/messages/en.json` and `web/messages/sw.json`
- [X] T058 [P] [US1] Add the MSW handlers for dashboard, listings, landlords and neighbourhoods to `web/tests/msw/handlers.ts`
- [X] T059 [P] [US1] Test the dashboard in `web/tests/dashboard.test.tsx` (cards render the counts; links carry the filters)
- [X] T060 [P] [US1] Test the listing form in `web/tests/listing-form.test.tsx` (validation, integer rent, the pin required, server `field_errors` shown)
- [X] T061 [P] [US1] Test the media manager in `web/tests/media-manager.test.tsx` (an oversize file is refused client-side; a video needs a poster; reorder sends PATCH)
- [X] T062 [P] [US1] Test the listing detail in `web/tests/listing-detail.test.tsx` (mark verified calls the action; a 409 `scout_listing` shows the reason; warnings toast; the History panel loads)
- [X] T063 [P] [US1] Test the windows editor in `web/tests/windows-editor.test.tsx` (an overlap error is shown; save sends the whole list)
- [X] T064 [US1] Run quickstart §2 (security) and §3 (US1) and record the results in `specs/008-staff-web/quickstart.md`

**Checkpoint**: The MVP. Staff can sign in and publish listings without the admin.

---

## Phase 4: User Story 2 - Scouting (Priority: P2)

**Goal**: Assign requests, review visits (with the consent slip), approve or reject, and manage scout payouts.

**Independent Test**: quickstart §4.

- [X] T065 [US2] Move the assignment rule from `LandlordRequestAdmin.save_model` into `scouting.services.assign_scout(landlord_request, scout, staff)` in `backend/scouting/services.py`:
  - a non-scout → `NotScout` (`code="not_scout"`);
  - a request not in `new`/`assigned` → wrong-state error;
  - sets `assigned_scout`, stamps `assigned_at` and sets status `assigned`.

  Make the admin's `save_model` call it in `backend/scouting/admin.py`.
- [X] T066 [P] [US2] Create the serializers in `backend/staff/serializers/scouting.py`:
  - `LandlordRequestSerializer` (pin, requester, contact phone, status, duplicate flag);
  - `ScoutVisitListSerializer`;
  - `ScoutVisitDetailSerializer` (media, checklist, capture location, `distance_m`, `mismatch`, consent `{method, verified_at, slip_available, consent_id}`, `allowed_actions`);
  - `ScoutPayoutSerializer`.
- [X] T067 [US2] Create the views in `backend/staff/views/scouting.py`, routed per contracts/api.md:
  - request list/detail, `assign/` (→ `assign_scout`), `close-rejected/` (reason → `close_as_rejected`);
  - visit list/detail, `approve/` (→ `approve_visit(visit, request.user)`), `reject/` (reason → `reject_visit`);
  - consent `confirm/` (→ `confirm_manual_consent`);
  - consent `slip/`: a `FileResponse` from `storage.private_storage` with `Cache-Control: no-store, private`, `X-Content-Type-Options: nosniff` and `Content-Disposition: inline`; 404 without a slip;
  - payouts list, `mark-paid/` (`{"ids": [...]}` → `mark_paid(entries, staff)`, one audit row per payout), and `<id>/revert/` (reason → `revert_payout`).
- [X] T068 [P] [US2] Test in `backend/tests/test_staff_scouting.py`:
  - assigning a scout works and a non-scout → `not_scout`;
  - close without a reason → `reason_required`;
  - approve verifies the listing, creates the payout and writes the audit row;
  - reject needs a reason;
  - the slip streams with the no-store headers and is 401 without a token;
  - mark-paid in bulk writes N audit rows;
  - revert needs a reason;
  - approving the same visit twice concurrently → the second gets 409.
- [X] T069 [P] [US2] Extend `backend/tests/test_scouting_requests.py` to cover `assign_scout` through the admin (same behaviour as before)
- [X] T070 [P] [US2] Create the landlord requests pages `web/app/[locale]/(staff)/scouting/requests/page.tsx` and `scouting/requests/[id]/page.tsx` (read-only map pin; an assign dialog with a scout select listing `role=scout` users; close-rejected with a reason)
- [X] T071 [US2] Create the visit review `web/app/[locale]/(staff)/scouting/visits/page.tsx` and `scouting/visits/[id]/page.tsx`:
  - media gallery;
  - `MapPin` read-only with the landlord pin and the capture point;
  - distance and mismatch badge;
  - checklist;
  - consent card with a slip viewer `<img src="/api/staff/scouting/consents/<id>/slip/">` and "Confirm consent slip";
  - Approve, and Reject (reason).
- [X] T072 [P] [US2] Create the scout payouts page `web/app/[locale]/(staff)/scouting/payouts/page.tsx` (DataTable with row selection → "Mark paid"; a revert dialog with a reason)
- [X] T073 [P] [US2] Add the scouting message keys to `web/messages/en.json` and `web/messages/sw.json`, and the MSW handlers to `web/tests/msw/handlers.ts`
- [X] T074 [P] [US2] Test the visit review in `web/tests/visit-review.test.tsx` (the slip uses the proxy path; reject requires a reason; approve updates the status)
- [X] T075 [P] [US2] Test the payouts page in `web/tests/scout-payouts.test.tsx` (bulk selection sends ids; revert requires a reason)
- [X] T076 [US2] Run quickstart §4 and record the results in `specs/008-staff-web/quickstart.md`

---

## Phase 5: User Story 3 - Viewings, deposits and messages (Priority: P3)

**Goal**: Booking outcomes, deposit recovery actions, the message log with resend, and simulate in development.

**Independent Test**: quickstart §5.

- [ ] T077 [US3] Extract the target lookup and settle logic from `backend/deposits/management/commands/simulate_payment.py` into `backend/deposits/simulate.py` `settle(request_id, ok, *, amount_tsh=None)`: it finds the deposit attempt, deal payment, payout attempt, rent payment or payout attempt, bill payment, or move payment or payout attempt, calls the owning `apply_result`, and returns the result. Make the command call it (its output stays the same) and keep `backend/tests/` simulate tests green
- [ ] T078 [P] [US3] Create the serializers in `backend/staff/serializers/viewings.py` (`BookingListSerializer`, `BookingDetailSerializer` with the deposit summary and `allowed_actions`, `NotificationLogSerializer`) and `backend/staff/serializers/deposits.py` (`DepositListSerializer`, `DepositDetailSerializer` with attempts, credit and `reserved_by_deal`, `PaymentAttemptSerializer`)
- [ ] T079 [US3] Create the views in `backend/staff/views/viewings.py`:
  - bookings list (filter `date` = `today|upcoming|past|YYYY-MM-DD` in EAT; `status`, `listing`; search tenant phone or name) and detail;
  - `cancel/` (reason → `cancel_by_staff(booking, staff, reason)`);
  - `attended/` (`{taking_room}` → `mark_attended(booking, staff, taking_room=)`);
  - `no-show/` (→ `mark_no_show`);
  - the messages list (filters `status`, `channel`, `kind`, `booking`, `subject`) and `resend/` (→ `resend(log)`).
- [ ] T080 [US3] Create the views in `backend/staff/views/deposits.py`:
  - list (filters `status`, `needs_review`, `not_as_advertised`, `listing`) and detail;
  - `retry-refund/` (→ `retry_refund(deposit, staff)`);
  - `reverse/` (reason → `reverse`; a reserved credit → 409, mirroring `backend/deposits/admin.py` `action_reverse` and moving the check into `deposits.services.reverse` if it lives only in the admin);
  - `not-as-advertised/` (note → `report_not_as_advertised`);
  - attempts list, and `simulate/` (`require_console("mobile_money")` → `deposits.simulate.settle`).
- [ ] T081 [P] [US3] Test in `backend/tests/test_staff_viewings.py`:
  - each outcome leaves the booking, deposit and messages in the same state as the existing admin tests in `test_viewings_admin.py`;
  - cancel needs a reason;
  - `date=today` uses EAT;
  - resend creates a new log row.
- [ ] T082 [P] [US3] Test in `backend/tests/test_staff_deposits.py`:
  - retry refund after a `fail_next`;
  - reverse needs a reason, and a reserved credit → 409;
  - not-as-advertised flags the listing;
  - simulate approve and decline with the console backend, and 403 `simulate_unavailable` with locmem.
- [ ] T083 [P] [US3] Test in `backend/tests/test_simulate_settle.py` that `deposits.simulate.settle` settles each of the eight kinds and that the `simulate_payment` command output is unchanged
- [ ] T084 [P] [US3] Create the bookings pages `web/app/[locale]/(staff)/viewings/page.tsx` (date quick filters Today/Upcoming/Past) and `viewings/[id]/page.tsx` (tenant, listing, time in EAT, the deposit chip; actions Cancel (reason), Attended, Attended – taking the room, No-show, each with a confirm that explains the deposit outcome)
- [ ] T085 [P] [US3] Create the messages page `web/app/[locale]/(staff)/viewings/messages/page.tsx` (DataTable with filters; a Resend button on failed rows)
- [ ] T086 [P] [US3] Create the deposit pages `web/app/[locale]/(staff)/deposits/page.tsx`, `deposits/[id]/page.tsx` (Retry refund, Reverse (reason), Not as advertised (note); attempts with `SimulateButton flag="mobile_money"`) and `deposits/attempts/page.tsx`
- [ ] T087 [P] [US3] Add the viewings and deposits message keys to `web/messages/en.json`/`sw.json` and the MSW handlers to `web/tests/msw/handlers.ts`
- [ ] T088 [P] [US3] Test in `web/tests/viewings-deposits.test.tsx` that outcome buttons follow `allowed_actions`, that the reverse dialog requires a reason, and that `SimulateButton` is hidden when `meta.console.mobile_money` is false
- [ ] T089 [US3] Run quickstart §5 and record the results in `specs/008-staff-web/quickstart.md`

---

## Phase 6: User Story 4 - Deals (Priority: P4)

**Goal**: Issue offers, staff-assisted landlord signing, cancel, payouts, and refunds done by hand.

**Independent Test**: quickstart §6.

- [ ] T090 [P] [US4] Create the serializers in `backend/staff/serializers/deals.py`:
  - `DealListSerializer`;
  - `DealDetailSerializer`: snapshot (rent, months, commission, credit, total), lease sw/en, signatures with the full NIDA (staff only), payments, payout and attempts, `funded_by`/`lender_name`, and `allowed_actions` derived from status and payout status;
  - `IssueOfferSerializer` (`move_in_date`, `advance_months`, `rent_tsh` int > 0), `DealPaymentSerializer`, `PayoutAttemptSerializer`.
- [ ] T091 [US4] Create the views in `backend/staff/views/deals.py`:
  - list (filters `status`, `payout_status`, `listing`, `funded_by`; search reference or tenant) and detail;
  - `issue-offer/` (→ `issue_offer(deal, staff, move_in_date=, advance_months=, rent_tsh=)`);
  - `landlord-signing/start/` (`{nida}` → `start_landlord_signing(deal, nida, staff)`);
  - `landlord-signing/sign/` (`{code}` → `landlord_sign(deal, code, staff)`);
  - `cancel/` (reason + `expect` = the status the client saw → `cancel_deal(deal, staff, reason, expect=)`);
  - `send-payout/` (`send_payout` when `needs_details`, `retry_payout` when `failed`, else 409).

  Mirror the pre-checks of `backend/deals/admin.py` `offer_view`, the landlord-signature view and `action_send_payout`.
- [ ] T092 [US4] Create the payment views in `backend/staff/views/deals.py`:
  - payments list (filters `kind`, `method`, `status`);
  - `simulate/` (`require_console("bank")` for bank and `"mobile_money"` for wallets → `deposits.simulate.settle`);
  - `mark-refunded/` (reference → `mark_refunded_manually`);
  - `retry-refund/` (→ `retry_refund`);
  - payout-attempts list, `retry/` (→ `retry_payout(attempt.payout.deal, staff)`) and `simulate/` (`require_console("payouts")`).
- [ ] T093 [P] [US4] Test in `backend/tests/test_staff_deals.py`:
  - an offer on a requested deal;
  - landlord signing: NIDA `0000…` → `nida_not_found`; a name mismatch; the code goes to the landlord's own phone (not the caretaker); signing marks the listing rented and sends the payout;
  - cancel needs a reason, and a stale `expect` → 409;
  - send-payout without an account → `needs_details`;
  - mark-refunded needs a reference;
  - simulate is refused off-console;
  - every action is audited.
- [ ] T094 [P] [US4] Test in `backend/tests/test_staff_deals_concurrency.py` (`transaction=True`) that a cancel and a send-payout running at the same time on a signed or paid deal make exactly one money movement, and that the other request gets 409 with `status`
- [ ] T095 [US4] Create the deal detail `web/app/[locale]/(staff)/deals/[id]/page.tsx` with a step panel by status:
  - requested → the offer form (move-in date, months, rent, prefilled from the listing; shows commission and total from settings);
  - offered/tenant_signed → waiting on the tenant;
  - paid → the landlord signing panel;
  - signed/closed → the payout card.

  Plus a lease viewer (sw/en toggle), signatures, payments and History.
- [ ] T096 [US4] Create `web/components/deals/landlord-signing.tsx`: step 1 is the NIDA input (shows `nida_not_found`/`nida_name_mismatch`); step 2 is "Code sent to the landlord's phone" with a 6-digit input; on success it shows signed and the payout status
- [ ] T097 [P] [US4] Create the deals list `web/app/[locale]/(staff)/deals/page.tsx`, the payments page `deals/payments/page.tsx` (Mark refunded (reference), Retry refund, `SimulateButton`) and `deals/payout-attempts/page.tsx` (Retry, `SimulateButton flag="payouts"`)
- [ ] T098 [P] [US4] Add the deals message keys to `web/messages/en.json`/`sw.json` and the MSW handlers to `web/tests/msw/handlers.ts`
- [ ] T099 [P] [US4] Test in `web/tests/deal-detail.test.tsx` that the step panel follows status, that the offer form needs integer rent, and that cancel sends `expect` and a 409 shows the current status
- [ ] T100 [P] [US4] Test in `web/tests/landlord-signing.test.tsx` the NIDA errors, the code step and the success state
- [ ] T101 [US4] Run quickstart §6 and record the results in `specs/008-staff-web/quickstart.md`

---

## Phase 7: User Story 5 - Gate signs and rent (Priority: P5)

**Goal**: Revoke, reissue and print signs; rent management from start to end, months and money recovery.

**Independent Test**: quickstart §7.

- [ ] T102 [P] [US5] Create the serializers in `backend/staff/serializers/signs.py` (`GateSignSerializer` with `display_code`, `link`, `scan_count`, `last_scan_at`, scans by channel) and `backend/staff/serializers/rent.py` (`EligibleDealSerializer` with `suggested_first_due`, `TenancyListSerializer`, `TenancyDetailSerializer` with months, payments, payouts and `allowed_actions`, `RentMonthSerializer` with `display_status`, `RentPaymentSerializer`, `RentPayoutSerializer`, `RentPayoutAttemptSerializer`)
- [ ] T103 [US5] Create the views in `backend/staff/views/signs.py`:
  - list (filters `status`, `listing`) and detail;
  - `qr.svg` (`HttpResponse(signs.codes.qr_svg(sign.link), content_type="image/svg+xml")`);
  - `revoke/` (reason → `revoke_sign`);
  - `reissue/` (reason → `reissue_sign`, which returns the new sign).
- [ ] T104 [US5] Create the views in `backend/staff/views/rent.py`:
  - `eligible-deals/` (`eligible_deals()`);
  - tenancy create (`{deal, first_due_date?, end_date?}` → `start_management`), list and detail;
  - `confirm/` (`{code}` → `confirm_management`), `resend-code/`, `pause/`/`resume/` (reason), `end/` (reason + `cancel_open_months` → `end_management`);
  - months list (filters `status`, `display_status`, `payout_needs_details`, `tenancy`), `record-offline/` (note → `record_offline_payment`) and `retry-payout/` (`send_payout` or `retry_payout`, matching `backend/rent/admin.py` `action_retry_payout`);
  - payments list, `simulate/`, `retry-refund/` and `mark-refunded/` (reference);
  - payouts list;
  - payout-attempts list, `retry/` and `simulate/` (`require_console("payouts")`).
- [ ] T105 [P] [US5] Test in `backend/tests/test_staff_signs.py`:
  - the qr.svg content type;
  - revoke and reissue need a reason;
  - reissue returns a new code and the old one resolves `revoked`;
  - a second active sign → 409.
- [ ] T106 [P] [US5] Test in `backend/tests/test_staff_rent.py`:
  - eligible deals only;
  - start sends a code to the landlord's own phone;
  - confirm builds the months;
  - pause, resume and end need a reason, and `cancel_open_months` works;
  - an offline payment needs a note and records no fee and no payout;
  - retry payout for needs-details and failed;
  - payment simulate, retry refund and mark refunded need a reference;
  - every action is audited.
- [ ] T107 [P] [US5] Create the signs pages `web/app/[locale]/(staff)/signs/page.tsx` and `signs/[id]/page.tsx` (QR preview from `/api/staff/signs/<id>/qr.svg`, scan counts, Revoke and Reissue (reason), a "Print" link)
- [ ] T108 [US5] Create the print page `web/app/[locale]/print/signs/[id]/page.tsx`. It has no shell and print CSS `@page { size: A4; margin: 15mm }`. The layout matches `backend/signs/templates/signs/sign_print.html`: title "Chumba kinapangishwa / Room for rent", a large inline QR SVG, the display code, the short link and a "Print" button hidden in print
- [ ] T109 [US5] Create the rent start wizard `web/app/[locale]/(staff)/rent/start/page.tsx`: choose an eligible deal → first due date (prefilled with `suggested_first_due`) and optional end date → submit → code step (enter the landlord's code, Resend) → done
- [ ] T110 [US5] Create the tenancy pages `web/app/[locale]/(staff)/rent/page.tsx` and `rent/[id]/page.tsx`: status; Pause/Resume/End (reason, plus a "Cancel open months" checkbox on End); a months table (period, due date, amount, display status chip, payout status) with row actions "Record off-platform payment" (note) and "Retry payout"; payments and payouts
- [ ] T111 [P] [US5] Create `web/app/[locale]/(staff)/rent/payments/page.tsx` (Simulate, Retry refund, Mark refunded (reference)) and `rent/payout-attempts/page.tsx` (Retry, Simulate)
- [ ] T112 [P] [US5] Add the signs and rent message keys to `web/messages/en.json`/`sw.json` and the MSW handlers to `web/tests/msw/handlers.ts`
- [ ] T113 [P] [US5] Test in `web/tests/sign-print.test.tsx` that the print page shows the display code and the QR SVG, and has no app shell
- [ ] T114 [P] [US5] Test in `web/tests/rent.test.tsx` the wizard steps, that End sends `cancel_open_months`, and that record-offline requires a note
- [ ] T115 [US5] Run quickstart §7 and record the results in `specs/008-staff-web/quickstart.md`

---

## Phase 8: User Story 6 - Bill pay, moving and financing (Priority: P6)

**Goal**: Exception handling for add-on services and partner movers.

**Independent Test**: quickstart §8.

- [ ] T116 [P] [US6] Create the serializers in `backend/staff/serializers/bills.py` (`BillPurchaseListSerializer`, `BillPurchaseDetailSerializer` with payments and `allowed_actions`, `SavedAccountSerializer`), `backend/staff/serializers/moving.py` (`MoveListSerializer`, `MoveDetailSerializer` with `eligible_movers` = active movers whose `sizes` include the move size, `QuoteSerializer` with `mover` and `price_tsh` int > 0, `MoverPartnerSerializer` with a normalised phone, `MovePayoutAttemptSerializer`) and `backend/staff/serializers/financing.py` (`FinancingApplicationSerializer` with the stored consent text, language and time, `ReferralCommissionSerializer`)
- [ ] T117 [US6] Create the views in `backend/staff/views/bills.py`:
  - purchases list (filters `kind`, `status`; search number) and detail;
  - `retry-delivery/` (→ `retry_delivery`);
  - `retry-refund/` (→ `retry_refund`);
  - `manual-refund/` (reference → `record_manual_refund`);
  - `simulate/` (`require_console("mobile_money")` on the latest collect, mirroring `backend/bills/admin.py` `action_simulate_approve`);
  - saved-accounts list.
- [ ] T118 [US6] Create the views in `backend/staff/views/moving.py`:
  - moves list (filters `status`, `size`, `payout_status`, `move_date`) and detail;
  - `quote/` (→ `send_quote(move, staff, mover, price_tsh)`; 400 if the mover is not eligible);
  - `cancel/` (reason → `cancel_by_staff`);
  - `complete/` (→ `complete`);
  - `retry-payout/` (→ `retry_payout`);
  - `simulate/` (mobile money);
  - payout-attempts list, `retry/` and `simulate/` (`require_console("payouts")`);
  - movers CRUD.
- [ ] T119 [US6] Create the views in `backend/staff/views/financing.py`:
  - applications list and detail (read-only);
  - `simulate-decision/` (`require_console("lender")`, `{decision, plan?}` → `financing.services.apply_decision(app.ref, decision, plan=…)`, reusing the default plan built in `backend/financing/management/commands/simulate_lender.py`; extract it into `financing.services.default_plan(application)` if needed);
  - commissions list and `mark-received/` (reference → `mark_commission_received`).
- [ ] T120 [P] [US6] Test in `backend/tests/test_staff_bills.py` that retry delivery succeeds after the provider's first failure, that retry refund and manual refund need a reference, that simulate is console-only and that every action is audited
- [ ] T121 [P] [US6] Test in `backend/tests/test_staff_moving.py`:
  - a quote with an ineligible mover → 400;
  - cancel needs a reason, and a paid move is refunded;
  - complete pays the mover's share;
  - retry payout is for failed payouts only;
  - movers CRUD normalises phones.
- [ ] T122 [P] [US6] Test in `backend/tests/test_staff_financing.py` that simulate decision approves and declines with the console lender and gets 403 otherwise, and that mark-received needs a reference
- [ ] T123 [P] [US6] Create the bills pages `web/app/[locale]/(staff)/bills/page.tsx`, `bills/[id]/page.tsx` (Retry delivery, Retry refund, Record manual refund (reference), Simulate) and `bills/saved-accounts/page.tsx`
- [ ] T124 [P] [US6] Create the moving pages `web/app/[locale]/(staff)/moving/page.tsx` and `moving/[id]/page.tsx` (a quote dialog with a mover select limited to `eligible_movers` and the price; Cancel (reason), Mark completed, Retry payout, Simulate), `moving/movers/page.tsx` (CRUD with sizes checkboxes and wallet) and `moving/payout-attempts/page.tsx`
- [ ] T125 [P] [US6] Create the financing pages `web/app/[locale]/(staff)/financing/page.tsx`, `financing/[id]/page.tsx` (consent text, decision, plan, Simulate decision) and `financing/commissions/page.tsx` (Mark received (reference))
- [ ] T126 [P] [US6] Add the bills, moving and financing message keys to `web/messages/en.json`/`sw.json` and the MSW handlers to `web/tests/msw/handlers.ts`
- [ ] T127 [P] [US6] Test in `web/tests/addons.test.tsx` that the quote dialog lists only eligible movers, that manual refund requires a reference, and that the financing simulate button is gated by `meta.console.lender`
- [ ] T128 [US6] Run quickstart §8 and record the results in `specs/008-staff-web/quickstart.md`

---

## Phase 9: User Story 7 - Settings, people and audit (Priority: P7)

**Goal**: All settings rows, user management, the OTP log and the audit trail.

**Independent Test**: quickstart §9.

- [ ] T129 [P] [US7] Create the serializers in `backend/staff/serializers/settings.py`, one `ModelSerializer` per settings row (`scouting.ScoutSettings`, `viewings.ViewingSettings`, `deposits.DepositSettings`, `deals.DealSettings`, `rent.ManagementSettings`, `bills.BillSettings`, `moving.MovingSettings`, `financing.FinancingSettings`). Each `validate()` calls `instance.full_clean()` on a copy, so the model validators apply (e.g. deal commission 25–30 % or TSh 20,000–50,000)
- [ ] T130 [US7] Create `SettingsView` in `backend/staff/views/settings.py`: `GET`/`PATCH settings/<name>/`, where `name` ∈ `scouting|viewings|deposits|deals|rent|bills|moving|financing`, loading the single row the way each app does today (`get_solo()`/`load()`; check each model). `PATCH` audits `settings.update` with `changes` from `diff`
- [ ] T131 [P] [US7] Create the people serializers and views in `backend/staff/serializers/people.py` and `backend/staff/views/people.py`:
  - users list (filters `role`, `is_staff`, `is_active`; search phone or name; ordering `date_joined`, `full_name`), detail and `PATCH`;
  - a self-change of `is_staff` or `is_active` → 400 `action_refused`;
  - removing the scout role relies on the existing `scouting.signals` release;
  - `POST` create (`normalize_tz_phone`, an existing phone → 409 `conflict`, unusable password);
  - `otp-codes/` read-only (never `code_hash`).

  Every write is audited `people.update`/`people.create`.
- [ ] T132 [US7] Create `AuditListView` in `backend/staff/views/audit.py` (filters `actor`, `action`, `object_type`, `object_id`, `since`, `until`; default ordering `-created_at`; rows per contracts/api.md)
- [ ] T133 [P] [US7] Test in `backend/tests/test_staff_settings.py` that every settings row can be read and patched, that a deal commission of 35 % → 400 with `field_errors`, that a deposit amount change is audited with `{"amount_tsh": [5000, 6000]}`, and that a new booking then charges the new amount
- [ ] T134 [P] [US7] Test in `backend/tests/test_staff_people.py`:
  - creating a user, and a duplicate phone → 409;
  - removing the scout role releases assignments;
  - self-demotion is refused;
  - the OTP log hides `code_hash`;
  - the audit list filters by object and actor.
- [ ] T135 [P] [US7] Create the settings pages `web/app/[locale]/(staff)/settings/page.tsx` (index) and `settings/[name]/page.tsx` (a form generated from a per-name zod schema in `web/lib/settings-schemas.ts`, with server `field_errors` shown inline and a "Last changed by" line from History)
- [ ] T136 [P] [US7] Create the people pages `web/app/[locale]/(staff)/people/page.tsx`, `people/[id]/page.tsx` (role select, staff and active toggles, refused for yourself) and `people/otp-codes/page.tsx`
- [ ] T137 [P] [US7] Create the audit page `web/app/[locale]/(staff)/audit/page.tsx` (DataTable with the filters; a `changes` diff view; links to the object's page by `object_type`)
- [ ] T138 [P] [US7] Add the settings, people and audit message keys to `web/messages/en.json`/`sw.json`, the MSW handlers, and `web/tests/settings-people.test.tsx` (settings field errors, self-demotion disabled, audit diff rendering)
- [ ] T139 [US7] Run quickstart §9 and record the results in `specs/008-staff-web/quickstart.md`

---

## Phase 10: Polish & Cross-Cutting Concerns

- [ ] T140 Extend `backend/tests/test_privacy.py`:
  - tenant serializers still hide landlord and exact location after this phase;
  - no `/staff/**` response is reachable with tenant or scout tokens (reusing the sweep from T022);
  - `StaffAction.object_repr` and `changes` never contain a phone or NIDA number across a full run of the staff tests (scan every row created).
- [ ] T141 [P] Add `e2e/test_staff_journeys.py`: staff sign-in with the code from the logs (same approach as `e2e/test_journeys.py`), then one action per domain against the running stack (verify a draft, approve a visit, mark attended, issue an offer, revoke a sign, retry a bill delivery, change a setting), each checked in `audit/`
- [ ] T142 [P] Add the Playwright smoke test `web/e2e/smoke.spec.ts`: log in (the code comes from an env var or a log-reader helper), dashboard → draft listing → mark verified → audit shows it; switch to Swahili; a 390 px viewport run of the dashboard and a dialog
- [ ] T143 Add a `web` job to `.github/workflows/ci.yml` (`actions/setup-node` with Node 24 and npm cache on `web/package-lock.json`; `npm ci`, `npm run lint`, `npm run typecheck`, `npm test`, `npm run build` in `web/`), make `e2e` bring up `web` and run `e2e/test_staff_journeys.py`, add `web` to `promote`'s needs, and update `docs/ci-cd.md`
- [ ] T144 [P] Update `CLAUDE.md`:
  - Commands: the `web/` npm scripts and `docker compose` `web` on :3000;
  - Architecture: a `staff/` section (IsStaff + scope claim, `action_view`, audit, errors, meta, the R4b services) and a `web/` section (BFF cookies, proxy, middleware, i18n, components, MSW tests);
  - Workflow: the Phase 8 status;
  - Dev data: the staff user `+255711000001`.
- [ ] T145 [P] Add Phase 8 (staff web) to `docs/roadmap.md` and a staff-tool paragraph to `docs/source-of-truth.md` if it describes the back-office
- [ ] T146 Sync `specs/008-staff-web/contracts/api.md` and `contracts/web-routes.md` with the implemented endpoints and pages (paths, codes, filters)
- [ ] T147 Run every quickstart section (§1–§9) on a fresh `seed_demo --reset` and record the date, tester and pass/fail in the Results section of `specs/008-staff-web/quickstart.md`
- [ ] T148 Tick each row of the parity checklist (quickstart §10). Any row that fails goes back to its story as a new task before T149
- [ ] T149 Retire the Django admin. This task runs only when every parity row from T148 is ticked:
  - remove `path("admin/", …)`, `admin.site.*` and the `has_permission` override from `backend/config/urls.py`;
  - delete `backend/*/admin.py`, `backend/bills/admin_tools.py`, `backend/signs/inlines.py`, `backend/viewings/inlines.py`, and the templates under `backend/*/templates/admin/`, keeping `signs/templates/signs/sign_print.html` only if `sign_page` or tests still use it;
  - remove `django.contrib.admin` from `INSTALLED_APPS`;
  - keep the R4b services;
  - delete `backend/tests/test_admin.py` and `backend/tests/test_*_admin.py` once each of their behaviours has a staff-test equivalent (list them in the PR notes);
  - fix the import in `listings` that pulls in `signs.inlines`.
- [ ] T150 Run the full checks:
  - `docker compose run --rm api pytest`;
  - `uv run --no-project --with pytest --with requests pytest e2e/`;
  - `cd web && npm run lint && npm run typecheck && npm test && npm run build`;
  - `cd mobile && flutter analyze && flutter test`, to confirm the app is unaffected.
- [ ] T151 [P] Update the CLAUDE.md lines that mention the Django admin, the staff "Admin" actions and the `/admin/` staff instructions, so they point to the staff web after T149
- [ ] T152 Run `/speckit-analyze` for spec, plan and tasks consistency and fix any findings

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (T001–T008)**: no dependencies.
- **Foundational (T009–T040)**: depends on Setup; blocks every story.
  - The backend part T009–T024 and the web part T025–T040 can run in parallel.
  - T020 (fixtures) is needed by every backend test.
- **US1–US7 (Phases 3–9)**: each depends only on Foundational. They can run in priority order or in parallel.
- **Polish (T140–T152)**: depends on all stories. T149 (admin removal) depends on T148 (parity complete), and T151 depends on T149.

### User Story Dependencies

- **US1 (P1)**: none beyond Foundational.
- **US2 (P2)**: independent. The visit-review map reuses `MapPin` from T049; if US2 starts first, build T049 inside US2.
- **US3 (P3)**: independent. T077 (`deposits.simulate.settle`) is reused by US4–US6 simulate endpoints; if a later story starts first, do T077 there.
- **US4 (P4)**: code is independent. Its walk-through uses bookings and deposits already in the seed.
- **US5 (P5)**, **US6 (P6)**, **US7 (P7)**: independent.
- **History panels** (T037) need the audit list endpoint (T132). Until US7 is done, T132 can be pulled forward as part of Foundational if a story wants History working early.

### Within Each User Story

- Service extraction (R4b) → serializers → views/routes → backend tests → web pages → web tests → quickstart section.
- Backend tests for a story can be written first and expected to fail, then made to pass.

### Parallel Opportunities

- Setup: T004–T007 (web) in parallel with T001–T003 (backend).
- Foundational: backend T021–T024 together; web T031, T035–T040 together.
- In each story, the serializer files [P], backend test files [P], web pages [P] and message and MSW additions [P] touch different files.
- Different stories can be developed in parallel by different people after Foundational.

---

## Parallel Example: User Story 1

```text
# Backend in parallel once T041 is done:
T043 Serializers in backend/staff/serializers/listings.py
T046 Dashboard tests in backend/tests/test_staff_dashboard.py

# Web in parallel:
T048 Dashboard page in web/app/[locale]/(staff)/dashboard/page.tsx
T049 MapPin in web/components/map-pin.tsx
T055 Landlord pages in web/app/[locale]/(staff)/listings/landlords/
T056 Neighbourhoods + favourites pages
T057 US1 message keys

# Web tests in parallel after the pages:
T059 T060 T061 T062 T063
```

## Parallel Example: User Story 4

```text
T090 Serializers in backend/staff/serializers/deals.py
T093 Tests in backend/tests/test_staff_deals.py
T094 Concurrency test in backend/tests/test_staff_deals_concurrency.py
T097 Deals list, payments and payout-attempts pages
T098 Message keys + MSW handlers
```

---

## Implementation Strategy

### MVP First (US1)

1. Phase 1 Setup → Phase 2 Foundational (sign-in, permissions, audit, BFF, shell).
2. Phase 3 US1 (dashboard + listings).
3. **Stop and validate**: quickstart §2 and §3. Staff can publish listings without the admin, which stays available to superusers.

### Incremental Delivery

US2 → US3 → US4 → US5 → US6 → US7. Each adds screens and can be demonstrated on its own; the admin remains the superuser fallback for anything not yet built. After US7: Polish, the parity checklist, then admin retirement (T149).

### Parallel Team Strategy

After Foundational, one developer can take the backend of a story while another builds its web pages against the contract and MSW fixtures. The contract (`contracts/api.md`) is the hand-off.

## Notes

- [P] tasks touch different files and have no dependency on incomplete tasks.
- Every staff mutation goes through `action_view`/`audit.record`; never call a service from a staff view without auditing.
- No business rule in `staff/` views or in `web/`: if a rule lives in an admin file, move it into the app's services first (R4b).
- Mark tasks `[X]` as they are completed. The maintainer commits.
