---

description: "Task list for Phase 2 — Landlord Request + Scout Mode"
---

# Tasks: Landlord Request + Scout Mode

**Input**: Design documents from `specs/002-landlord-request-scout-mode/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/api.md, quickstart.md

**Tests**: Included — Constitution Principle V requires pytest coverage (contracts, permissions, privacy) and `flutter test`.

**Organization**: Grouped by user story. US1 (P1) is the MVP; US2 + US3 (P1) complete the scout flow.

## Milestones

Each milestone ends with its verification passing and its tasks marked `[X]`. The maintainer makes every commit and push.

| Milestone | Tasks | Deliverable | Verification |
|-----------|-------|-------------|--------------|
| M1 | T001–T014 | Dependencies, settings, model changes, scouting models + migrations, fixtures, mobile services/fakes | migrate, existing pytest green, `flutter analyze` |
| M2 | T015–T023 | US1 landlord request API + FAB + My requests | pytest US1/privacy, `flutter test` |
| M3 | T024–T037 (incl. T030a) | US2 assignments, capture, checklist, offline queue, submit | pytest US2, `flutter test` |
| M4 | T038–T045 | US3 SMS + manual consent | pytest consent + auth regression, `flutter test` |
| M5 | T046–T050 | US4 staff approve/reject | pytest approval/privacy |
| M6 | T051–T056 | US5 payouts + earnings | pytest payouts, `flutter test` |
| M7 | T057–T060 | Polish + quickstart | quickstart results recorded |

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: User story from spec.md (US1–US5)

---

## Phase 1: Setup

- [X] T001 [P] Add `camera`, `geolocator`, `path_provider`, `uuid` to `mobile/pubspec.yaml` and run `flutter pub get`
- [X] T002 [P] Add `CAMERA`, `RECORD_AUDIO`, `ACCESS_FINE_LOCATION`, `ACCESS_COARSE_LOCATION` permissions to `mobile/android/app/src/main/AndroidManifest.xml`
- [X] T003 Create app `backend/scouting/` (`__init__.py`, `apps.py`, empty `urls.py`), add it to `INSTALLED_APPS` in `backend/config/settings.py` with settings `PRIVATE_MEDIA_ROOT = BASE_DIR / "private_media"`, `SCOUT_MATCH_RADIUS_M = 150`, `LANDLORD_REQUESTS_PER_DAY = 5`, `SCOUT_MAX_VIDEOS = 2`, `SCOUT_MAX_PHOTOS = 10`, `CONSENT_TEXT_VERSION = "v1"`; add `private_media/` to `.gitignore`; mount `scouting.urls` under `/api/v1/` in `backend/config/urls.py`

---

## Phase 2: Foundational (blocks all stories)

- [X] T004 Add `OTPCode.purpose` (choices `login` default | `consent`) and `subject_id` (positive int, null) to `backend/accounts/models.py` and generate the migration
- [X] T005 Refactor `backend/accounts/otp.py`: `issue_code(phone, purpose="login", subject_id=None, message=None)` with resend/hourly limits scoped to (phone, purpose); new `check_code(phone, code, purpose, subject_id=None)` applying the existing expiry, attempt and single-use rules without creating users; `verify_code` becomes `check_code(purpose="login")` + get/create user, behaviour unchanged
- [X] T006 [P] Regression tests in `backend/tests/test_auth.py`: a consent code cannot log in; a login code cannot satisfy consent; login rate limits are not consumed by consent codes
- [X] T007 Change `Listing` in `backend/listings/models.py`: `water_source` choices `piped_inside|shared_tap|none|other` default `piped_inside`, `dawasa_water` derived in `save()` (`piped_inside`/`shared_tap` → True, else False); `verified_scout` FK User null SET_NULL; `verified_location` Point SRID 4326 null (private); `verified_captured_at` datetime null; generate migration; add `water_source` to `ListingDetailSerializer` in `backend/listings/serializers.py`; update `backend/tests/test_listings.py` for the new detail field
- [X] T008 Create models in `backend/scouting/models.py` per data-model.md and generate migrations:
  `LandlordRequest` (requester FK User PROTECT; contact_phone char(16) E.164; pin Point 4326 required, private; listing_type optional `Listing.ListingType`; note char(300) optional; status `new|assigned|visited|submitted|approved|rejected` indexed; assigned_scout FK User null SET_NULL; assigned_at null; rejection_reason char(300); closed bool; possible_duplicate bool; created_at/updated_at),
  `ScoutVisit` (request OneToOne; scout FK PROTECT; listing OneToOne Listing PROTECT; client_visit_id UUID unique; capture_point Point; capture_accuracy_m positive int; captured_at; received_at; is_mocked_location bool; distance_m positive int; location_mismatch bool; mismatch_explanation char(500); status `submitted|approved|rejected`; reviewed_by FK null; reviewed_at null; rejection_reason char(300)),
  `LandlordConsent` (request OneToOne; method `sms|manual`; phone char(16); collected_by FK User; collected_at; consent_text_version char(10); slip_photo FileField on private storage, required for `manual`; confirmed_by FK null; confirmed_at null),
  `ScoutPayout` (scout FK PROTECT; listing OneToOne Listing PROTECT — unique; amount_tsh positive int; status `pending|paid`; created_at; paid_at null; paid_by FK null; reverted_reason char(300)),
  `ScoutSettings` (single row; payout_rate_tsh positive int default 4000; classmethod `current()`)
- [X] T009 [P] Private storage in `backend/scouting/storage.py`: `FileSystemStorage(location=settings.PRIVATE_MEDIA_ROOT)` with no `base_url`, used by `LandlordConsent.slip_photo`
- [X] T010 [P] `IsScout` permission in `backend/scouting/permissions.py` (authenticated, active, `role == "scout"`), raising 403 with `code=not_scout` in the `config/exceptions.py` error shape
- [X] T011 Fixtures in `backend/tests/conftest.py`: `scout_user`, `other_scout`, `landlord_request` factory (pin in Sinza Mori), `assigned_request`, helpers producing small mp4 and jpg uploads, `settings.PRIVATE_MEDIA_ROOT` pointed at `tmp_path`
- [X] T012 [P] Mobile device services: `mobile/lib/core/location_service.dart` (`LocationService` interface: permission status, `currentFix()` → lat, lng, accuracy, timestamp, isMocked; geolocator implementation; Riverpod provider) and `mobile/lib/core/capture_service.dart` (`CaptureService`: initialize camera, `takePoster()`, `startRecording()`/`stopRecording()` with 3-minute auto-stop, `takePhoto()`; `camera` implementation with `ResolutionPreset.medium`; provider)
- [X] T013 [P] Test fakes in `mobile/test/helpers.dart`: `FakeLocationService` (configurable fix / denied), `FakeCaptureService` (writes temp files)
- [X] T014 Add the shared Scout Mode / landlord-request ARB keys (tab label, statuses `new|assigned|visited|submitted|approved|rejected`, common errors `not_scout`, `request_rate_limited`, offline banner) to both `mobile/lib/l10n/app_en.arb` and `mobile/lib/l10n/app_sw.arb` and run `flutter gen-l10n`; later UI tasks add their own keys to both files the same way

**Checkpoint**: migrations apply, existing backend and mobile tests still pass.

---

## Phase 3: User Story 1 — Landlord sends a "Nina Chumba / Nyumba" request (P1) 🎯 MVP

**Goal**: Any logged-in user sends a request (pin + phone) from a floating button on the feed and tracks it under Settings → My requests.

**Independent Test**: Submit a request as an ordinary user; it appears in My requests as *New* and in the admin, never in tenant listing results.

- [X] T015 [P] [US1] Tests `backend/tests/test_scouting_requests.py`: 401 anonymous; 201 with contact phone defaulting to the user's; "0712 345 678" normalized and invalid phone 400 `invalid_phone`; note longer than 300 → 400; 6th request within 24 h → 429 `request_rate_limited`; `possible_duplicate` true within 50 m of a non-closed request from the last 30 days; `GET /me/landlord-requests/` returns only own requests, paginated, with no scout fields
- [X] T016 [P] [US1] Extend `backend/tests/test_privacy.py`: tenant list, detail, favourites and neighbourhoods responses never contain `verified_location`, `verified_scout`, request pin or contact phone, consent or visit keys
- [X] T017 [US1] Implement `create_request(user, ...)` (rate limit via `LANDLORD_REQUESTS_PER_DAY`, duplicate flag via PostGIS `dwithin`) in `backend/scouting/services.py`; `LandlordRequestCreateSerializer` (lat, lng, contact_phone using `accounts.serializers.PhoneField`, listing_type, note) and `MyRequestSerializer` in `backend/scouting/serializers.py`; views and routes `POST /landlord-requests/`, `GET /me/landlord-requests/` in `backend/scouting/views.py` and `backend/scouting/urls.py`
- [X] T018 [US1] `LandlordRequestAdmin` in `backend/scouting/admin.py`: list columns (status, possible_duplicate, assigned_scout, created_at), filters, OSM map widget for the pin, `assigned_scout` choices limited to role scout, saving a new assignee sets `assigned` and `assigned_at`; action "Close as rejected" with a reason
- [X] T019 [P] [US1] Mobile models and repository: `mobile/lib/features/landlord_request/models.dart` (MyRequest, RequestStatus) and `mobile/lib/features/landlord_request/landlord_request_repository.dart` (create, listMine paginated; `ApiException` with `request_rate_limited`)
- [X] T020 [US1] Providers in `mobile/lib/features/landlord_request/landlord_request_providers.dart` (submit notifier, paged `MyRequestsNotifier`)
- [X] T021 [US1] UI: `mobile/lib/features/landlord_request/request_screen.dart` (flutter_map pin picker centred on the current fix from `LocationService`, falling back to Sinza; phone pre-filled from the current user; room-type chips; note ≤ 300; bilingual confirmation) and `my_requests_screen.dart` (status chips, empty state); routes `/landlord-request` and `/my-requests` in `mobile/lib/router.dart`; `feedFabBuilderProvider` (default null) rendered by `mobile/lib/features/listings/feed_screen.dart` and overridden in `mobile/lib/main.dart` with the "Nina Chumba / Nyumba" FAB (anonymous users go through `await context.push<bool>('/login')` first); "My requests" tile for logged-in users in `mobile/lib/features/settings/settings_screen.dart`; en/sw strings
- [X] T022 [P] [US1] `FakeLandlordRequestRepository` in `mobile/test/helpers.dart` and `mobile/test/landlord_request_test.dart` (FAB visible on feed; anonymous tap goes to login; successful submit shows confirmation; rate-limit message; My requests shows statuses)
- [X] T023 [US1] Checkpoint: `docker compose run --rm api pytest` (backend/tests) and `flutter test` (mobile/test) green

---

## Phase 4: User Story 2 — Scout receives assignments and records a verified visit (P1)

**Goal**: Role-gated Scout tab; assigned requests; live-camera, GPS-locked capture; checklist; offline queue; one idempotent submit that creates a private draft listing.

**Independent Test**: With a scout, an assigned request and a consent row from a fixture, record at the pin, complete the checklist, submit; a draft listing exists, the request is *Submitted*, and tenants can't see it.

- [X] T024 [P] [US2] Tests `backend/tests/test_scouting_scout_api.py`: non-scouts, including staff users, get 403 `not_scout` on every `/scout/**` route; `capture_accuracy_m` stored as sent with no accuracy limit; list shows only my assignments, newest first, with contact_phone, pin and area; detail 404 for other scouts' and after reassignment; submit creates a draft listing (Landlord from `landlord_name` + contact phone, `location` = pin, video at order 0 with poster thumbnail, photos), sets request and visit `submitted`, `received_at`, `distance_m`; distance > 150 m without explanation → 400 `mismatch_explanation_required`, with explanation → 201 and `location_mismatch` true; exactly 150 m is not a mismatch; no video → 400 `video_required`; more than 2 videos or 10 photos → 400; no consent → 400 `consent_required`; retry with the same `client_visit_id` → 200 with the same body and no duplicates; closed request → 409 `request_closed`; resubmission after rejection updates the same visit and listing and replaces media; draft listing 404 on the tenant detail endpoint
- [X] T025 [P] [US2] Role-revocation tests in `backend/tests/test_scouting_scout_api.py`: changing a scout's role to tenant returns their `assigned`/`visited` requests to `new` with no assignee
- [X] T026 [US2] `submit_visit(scout, request, data, files)` in `backend/scouting/services.py`: one transaction; assignment and `closed` checks; idempotency on `client_visit_id`; geography distance from capture point to pin; mismatch when `distance_m > SCOUT_MATCH_RADIUS_M`; consent required; create or update draft `Listing`, `Landlord` and `ListingMedia` (video thumbnail = uploaded `video_poster`); visit fields; status `submitted`
- [X] T027 [US2] `AssignmentSerializer` (area = nearest `Neighborhood.center`) and `VisitSubmitSerializer` (multipart fields per contracts/api.md; choice validation; rent 10,000–10,000,000; amenities ⊆ `Listing.Amenity`; title ≤ 120; landlord_name ≤ 120) in `backend/scouting/serializers.py`; views `GET /scout/assignments/`, `GET /scout/assignments/{id}/`, `POST /scout/assignments/{id}/visit/` (`MultiPartParser`, `IsScout`) in `backend/scouting/views.py` and `backend/scouting/urls.py`
- [X] T028 [US2] `backend/scouting/signals.py`: `post_save` on User releasing open assignments when role is no longer scout; connect in `backend/scouting/apps.py`
- [X] T029 [P] [US2] `mobile/lib/features/scout/models.dart` (Assignment, Consent, VisitDraft with checklist fields, file paths, capture fix and state `editing|waiting|uploading|failed`) and `mobile/lib/features/scout/scout_repository.dart` (list, detail, `submitVisit` as dio `FormData`)
- [X] T030 [US2] `mobile/lib/features/scout/visit_queue.dart`: assignment cache JSON in the app documents directory; one folder per draft (JSON + files); `save`, `list`, `submitPending()` called on Scout tab open, app resume and tap; delete on 2xx, and on 404/409 with a notice; file store behind an interface with an in-memory implementation for tests
- [X] T030a [US2] Cache clean-up in `mobile/lib/features/scout/visit_queue.dart` and `mobile/lib/features/scout/scout_providers.dart`: clear the assignment cache and all drafts on logout (hook into `AuthNotifier` logout in `mobile/lib/features/auth/auth_providers.dart`) and when the current user's role is no longer scout; after a successful assignments refresh, drop cached assignments (and their drafts, with a notice) that are no longer returned (FR-017a)
- [X] T031 [US2] `mobile/lib/features/scout/scout_providers.dart`: `isScoutProvider` (current user role), `AssignmentsNotifier` (load, cache, fall back to cache offline), `VisitDraftNotifier`, queue state provider
- [X] T032 [US2] Scout branch in `mobile/lib/router.dart`: fourth `StatefulShellBranch` at `/scout`; Scout destination shown only when `isScoutProvider`; map visible destination indexes to branch indexes; redirect non-scouts from `/scout/**` to `/`; refresh `/me` on app resume so role changes apply
- [X] T033 [US2] `mobile/lib/features/scout/assignments_screen.dart` (list, statuses, "Waiting to upload" badges, pull to refresh, offline banner) and `mobile/lib/features/scout/assignment_screen.dart` (details, phone, pin map, rejection reason, steps consent → record → checklist → submit); en/sw strings
- [X] T034 [US2] `mobile/lib/features/scout/capture_screen.dart`: live preview only; recording blocked with a bilingual explanation when location is off or denied; on record take `currentFix()`; if accuracy is worse than 100 m show "waiting for a better GPS fix" with a "record anyway" option; then `takePoster()` and start recording with a 3-minute countdown; offline distance check (latlong2 `Distance`) > 150 m prompts for an explanation; up to 2 videos and 10 optional photos
- [X] T035 [US2] `mobile/lib/features/scout/checklist_screen.dart`: title, description, landlord name, listing type, neighbourhood (cached `/neighborhoods/`), rent (integer TSh 10,000–10,000,000), advance months, LUKU `own|shared|none`, water `piped_inside|shared_tap|none|other`, water tank, amenities, landmark; submit saves the draft to the queue and calls `submitPending()`
- [X] T036 [P] [US2] `FakeScoutRepository` and in-memory queue store in `mobile/test/helpers.dart`; `mobile/test/scout_gating_test.dart` (no Scout tab for tenants, tab for scouts, redirect) and `mobile/test/scout_visit_test.dart` (recording blocked without location, poor-accuracy prompt with "record anyway", mismatch requires explanation, checklist validation, successful submit)
- [X] T037 [P] [US2] `mobile/test/visit_queue_test.dart` (draft survives a simulated restart; failed upload stays waiting; 409 deletes the draft with a notice; retry reuses the same `client_visit_id`; logout and role loss clear the cache and drafts; assignments missing from a refresh are dropped)

---

## Phase 5: User Story 3 — Landlord consent by SMS code (P1)

**Goal**: Consent by SMS code, or by a photographed paper slip when SMS isn't possible; submission blocked without consent.

**Independent Test**: Send a code (visible in the SMS log), enter it, consent recorded; wrong code refused; manual slip lets an offline visit submit, flagged for staff.

- [X] T038 [P] [US3] Tests `backend/tests/test_scouting_consent.py`: send code puts a bilingual consent SMS in `LocmemSmsBackend` for the contact phone and moves `assigned → visited`; rate limit → 429 `otp_rate_limited`; wrong / expired / too many attempts → 400 with the matching code; correct code creates `LandlordConsent(method=sms)`; a code for request A can't confirm request B; `consent_slip` on submit creates `method=manual` with the file under `PRIVATE_MEDIA_ROOT` and not reachable under `/media/`
- [X] T039 [US3] `send_consent_code(scout, request)` and `verify_consent_code(scout, request, code)` in `backend/scouting/services.py`, using `issue_code`/`check_code` with `purpose="consent"`, `subject_id=request.id` and a bilingual message (version `CONSENT_TEXT_VERSION`)
- [X] T040 [US3] Views and routes `POST /scout/assignments/{id}/consent/sms/` and `POST /scout/assignments/{id}/consent/sms/verify/` in `backend/scouting/views.py` and `backend/scouting/urls.py`
- [X] T041 [US3] Manual consent in `submit_visit` in `backend/scouting/services.py`: accept `consent_slip` when no SMS consent exists and create `LandlordConsent(method=manual, slip_photo=...)`
- [X] T042 [US3] Staff-only slip view (admin `admin_view`, streams the private file) and its link in `backend/scouting/admin.py`
- [X] T043 [US3] `mobile/lib/features/scout/consent_panel.dart` plus repository methods in `scout_repository.dart`: send code with resend countdown, code entry, error messages; "Manual consent" takes a slip photo with `CaptureService.takePhoto()` into the draft and works offline; en/sw strings including the consent explanation
- [X] T044 [P] [US3] `mobile/test/scout_consent_test.dart` (send/verify with fake repository; wrong-code message; manual slip enables submit offline)
- [X] T045 [US3] Checkpoint: `docker compose run --rm api pytest` (backend/tests) and `flutter test` (mobile/test) green

---

## Phase 6: User Story 4 — Staff approve or reject a submitted visit (P2)

**Goal**: Staff review visits in the admin and approve (listing verified with scout, location and time) or reject with a reason.

**Independent Test**: Approve a visit → listing in the tenant feed with approximate location only; reject another → scout sees the reason, listing hidden.

- [X] T046 [P] [US4] Tests `backend/tests/test_scouting_approval.py`: approve verifies the listing with `verified_by` = staff, `verified_scout`, `verified_location` = capture point, `verified_captured_at`, request and visit `approved`, tenant API shows it with 3-decimal coordinates only; refused without consent, without video, and for manual consent until the slip is confirmed; reject requires a reason, keeps the listing hidden and exposes the reason on the scout's assignment; resubmission after reject → `submitted`; non-staff can't reach the admin actions; the listing admin "Mark verified" action refuses a listing linked to a `ScoutVisit`; an approved visit whose listing was unpublished can be approved again (listing verified again, checks re-run)
- [X] T047 [US4] `approve_visit(visit, staff)`, `reject_visit(visit, staff, reason)`, `confirm_manual_consent(consent, staff)` in `backend/scouting/services.py` (transactions; reuse `Listing.mark_verified`); `approve_visit` accepts visits in `submitted`, or `approved` with the listing back in `draft` (re-approval)
- [X] T048 [US4] `ScoutVisitAdmin` in `backend/scouting/admin.py` (read-only review: video link, photos, map with pin and capture point, distance, mismatch + explanation, is_mocked, captured_at vs received_at, consent record and slip link; actions Approve, Reject with an intermediate reason form, Confirm consent slip) and in `backend/listings/admin.py` read-only verification metadata plus `action_mark_verified` refusing listings linked to a `ScoutVisit` with a message pointing to the visit admin
- [X] T049 [US4] Withdrawn requests in `backend/scouting/services.py` and `backend/scouting/admin.py`: "Close as rejected" sets `closed=True`, keeps any draft listing as draft and blocks further submissions
- [X] T050 [US4] Checkpoint: `docker compose run --rm api pytest` (backend/tests) green

---

## Phase 7: User Story 5 — Scout payout ledger and earnings (P3)

**Goal**: One payout entry per approved listing at the flat rate; staff mark paid; scouts see earnings.

**Independent Test**: Approve a visit → pending TSh 4,000 entry; mark paid in the admin → earnings totals update.

- [X] T051 [P] [US5] Tests `backend/tests/test_scouting_payouts.py`: approval creates one pending entry at the current rate; unpublish + re-approval of the visit keeps one entry; rate change affects only new entries; mark paid sets `paid_at`/`paid_by`; paid → pending requires `reverted_reason`; `GET /scout/earnings/` shows only my entries with totals across all pages; non-scouts get 403
- [X] T052 [US5] Payout creation in `approve_visit` (`ScoutPayout.objects.get_or_create(listing=...)` with `ScoutSettings.current().payout_rate_tsh`), `mark_paid(entries, staff)`, `revert_payout(entry, staff, reason)` in `backend/scouting/services.py`
- [X] T053 [US5] `ScoutPayoutAdmin` (filters by status and scout; actions "Mark paid", "Revert to pending" with reason) and single-row `ScoutSettingsAdmin` in `backend/scouting/admin.py`
- [X] T054 [US5] `EarningsSerializer` and `GET /scout/earnings/` (paginated, plus `pending_total_tsh` and `paid_total_tsh` aggregates) in `backend/scouting/serializers.py`, `backend/scouting/views.py`, `backend/scouting/urls.py`
- [X] T055 [US5] `mobile/lib/features/scout/earnings_screen.dart` (totals using `core/formatters.dart`, entry list, empty state) reachable from the Scout tab; repository method and provider in `mobile/lib/features/scout/`; en/sw strings
- [X] T056 [P] [US5] `mobile/test/earnings_test.dart` (totals and entries render; empty state)

---

## Phase 8: Polish & Cross-Cutting

- [X] T057 [P] Extend `backend/listings/management/commands/seed_demo.py`: demo scout `+255711000002`, 3 landlord requests (one assigned), a `ScoutSettings` row; update `backend/tests/test_seed_demo.py`
- [X] T058 [P] Update `README.md` and root `CLAUDE.md` (scouting app, new mobile features, new test fakes in `mobile/test/helpers.dart`)
- [X] T059 Run `flutter gen-l10n` and `flutter analyze` (clean) in `mobile/`; `mobile/test/l10n_test.dart` ARB parity passes
- [X] T060 Run `specs/002-landlord-request-scout-mode/quickstart.md` end to end, including the emulator steps, and record results in its notes

---

## Dependencies & Execution Order

- Setup (T001–T003) → Foundational (T004–T014) → user stories.
- **US1** depends only on Foundational.
- **US2** needs the request and consent models (Foundational); its tests create consent rows with fixtures, so it doesn't wait for US3's endpoints.
- **US3** builds on US2's `submit_visit` (T041 edits it) and the scout screens (T043).
- **US4** needs US2, and US3 for the full consent rules.
- **US5** needs US4's `approve_visit`.
- Same-file tasks run in ID order: `backend/scouting/services.py`, `views.py`, `urls.py`, `admin.py`, `mobile/lib/router.dart`, `mobile/test/helpers.dart`.

## Parallel Opportunities

- Setup: T001 ∥ T002.
- Foundational: T006 ∥ T009 ∥ T010 ∥ T012 ∥ T013.
- US1: T015 ∥ T016 ∥ T019.
- US2: T024 ∥ T025 ∥ T029; T030a after T030; then T036 ∥ T037.
- US3: T038 ∥ T044.
- US5: T051 ∥ T056.
- Polish: T057 ∥ T058.

```text
# Example: start US2 in parallel
Task: "Backend tests in backend/tests/test_scouting_scout_api.py (T024, T025)"
Task: "Mobile models + repository in mobile/lib/features/scout/ (T029)"
```

## Implementation Strategy

1. **MVP**: Setup + Foundational + US1. Requests flow in and staff can follow up by phone.
2. Add US2 + US3: scouts capture verified visits with consent, online or offline.
3. Add US4: approval makes listings live with verification metadata.
4. Add US5: payout ledger and earnings.
5. Validate at each checkpoint; run the full quickstart at T060.

## Notes

- Never expose request, visit, consent or scout data through tenant serializers; extend `test_privacy.py` whenever a tenant-facing field changes.
- Money stays integer TSh; strings go in both ARB files; keep `contracts/api.md` in sync with any endpoint change.
