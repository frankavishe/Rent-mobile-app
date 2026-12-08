---

description: "Task list for Phase 6: QR Gate Signs + Landlord Rent-Collection Management"
---

# Tasks: QR Gate Signs + Landlord Rent-Collection Management

**Input**: Design documents from `specs/006-qr-signs-rent-management/`

**Prerequisites**: plan.md, spec.md, research.md (R1–R13), data-model.md, contracts/api.md, quickstart.md

**Tests**: Included. Constitution Principle V requires pytest coverage (contracts, permissions, privacy) and `flutter test`.

**Organization**: Grouped by user story.
- **MVP**: US1 and US2 (both P1). Together they give a working gate sign, from staff printing it to a passer-by seeing the room.
- **To complete the phase**: US3, US4 and US5 (P2), then US6 (P3).

US1 tests create signs with the `gate_sign` fixture, which writes the row directly. US2 then adds the real staff flow (code generation, admin, print view).

## Milestones

Each milestone ends with its verification passing and its tasks marked `[X]`. The maintainer makes every commit and push.

| Milestone | Tasks | Deliverable | Verification |
|-----------|-------|-------------|--------------|
| M1 | T001–T019 | Apps, settings, models + migrations, schedule maths, messages, callback routing, fixtures, mobile foundations | migrate, existing pytest green, `flutter analyze` |
| M2 | T020–T029 | US1 scan → app or public page, scan counting | pytest signs page/api, `flutter test` |
| M3 | T030–T035 | US2 staff create, print, revoke, reissue | pytest signs admin |
| M4 | T036–T039 | US3 unavailable, revoked and unknown signs | pytest signs + privacy, `flutter test` |
| M5 | T040–T044 | US4 start management with landlord code, schedule | pytest rent manage/schedule |
| M6 | T045–T058 | US5 reminders, overdue notice, pay, payout, My home | pytest rent, `flutter test` |
| M7 | T059–T063 | US6 staff tools | pytest rent admin, `flutter test` |
| M8 | T064–T072 | Polish, seed, privacy, docs, quickstart | full pytest, analyze, flutter test |

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: User story from spec.md (US1–US6)

---

## Phase 1: Setup

- [X] T001 Create the two new apps, each with `__init__.py`, `apps.py`, `urls.py`, `migrations/__init__.py` and `templates/<app>/`:
  - `backend/signs/` (`SignsConfig`, name `signs`);
  - `backend/rent/` (`RentConfig`, name `rent`), which also gets `management/__init__.py` and `management/commands/__init__.py`.
- [X] T002 In `backend/config/settings.py`:
  - add `"signs"` and `"rent"` to `INSTALLED_APPS` after `"deals"`;
  - read `PLAY_STORE_URL` (default `"https://play.google.com/store/apps/details?id=tz.dalali.app"`), `ANDROID_APP_PACKAGE` (default `""`) and `ANDROID_CERT_SHA256` (default `""`, comma-separated) through `environ.Env`.

  Add all three to `.env.example` with comments.
- [X] T003 [P] Add the QR dependency: `cd backend && uv add segno`, which updates `backend/pyproject.toml` and `backend/uv.lock` (research R5). Rebuild the image with `docker compose build api scheduler`.
- [X] T004 In `backend/config/urls.py`:
  - mount `signs.urls` and `rent.urls` under `api/v1/`;
  - add `path("s/<str:code>/", signs.views.sign_page, name="sign-page")` and `path(".well-known/assetlinks.json", signs.views.assetlinks, name="assetlinks")`.

  Until T024/T025 fill them in, use stub views that return 404.
- [X] T005 [P] Change the `scheduler` command in `docker-compose.yml` to `sh -c "while true; do python manage.py send_viewing_reminders; python manage.py process_deposits; python manage.py process_deals; python manage.py process_rent; sleep 60; done"` (research R11). Until T052 implements it, add a placeholder `backend/rent/management/commands/process_rent.py` that does nothing.

---

## Phase 2: Foundational (blocks all stories)

- [X] T006 In `backend/accounts/models.py`, add `MANAGEMENT = "management", "Management agreement"` to `OtpCode.Purpose`. Update the `subject_id` comment: for management codes it is the `ManagedTenancy.id`. Generate the accounts migration (R8).
- [X] T007 In `backend/viewings/models.py`, add these to `NotificationLog.Kind` under a "Phase 6: rent management" comment: `RENT_STARTED = "rent_started"`, `RENT_REMINDER = "rent_reminder"`, `RENT_PAID = "rent_paid"`, `RENT_OVERDUE = "rent_overdue"`, `RENT_PAYOUT = "rent_payout"`, `RENT_REFUNDED = "rent_refunded"`, `RENT_PAUSED = "rent_paused"`, `RENT_RESUMED = "rent_resumed"` and `RENT_ENDED = "rent_ended"`. All fit `max_length=15`. Generate the viewings migration.
- [X] T008 [P] Create `GateSign` and `SignScan` in `backend/signs/models.py` exactly as in data-model.md, then generate the migration.
  - **GateSign**:
    - `listing` FK `listings.Listing` PROTECT, related `signs`;
    - `code` "Char(8), unique";
    - `status` "`active` | `revoked`", default `active`;
    - `scan_count` "PositiveInteger, default 0"; `last_scan_at` null;
    - `created_at`/`created_by`;
    - `revoked_at`/`revoked_by`/`revoke_reason` "Char(300)".
    - Constraint: `UniqueConstraint(fields=["listing"], condition=Q(status="active"), name="one_active_sign_per_listing")`.
    - Properties: `link` (`settings.PUBLIC_BASE_URL.rstrip("/") + "/s/" + code`) and `display_code` (`ABCD-EFGH`).
  - **SignScan**: `sign` FK CASCADE related `scans`; `at` auto_now_add, indexed; `via` "`web` | `app`".
- [X] T009 Create the six models in `backend/rent/models.py` exactly as in data-model.md, then generate the migration:
  - **`ManagementSettings`**: a singleton like `DealSettings` (`save()` forces pk=1; `current()`).
    - Fields: `fee_percent` default 5 "1–20"; `reminder_offsets` JSON default `[-3, 0, 3, 7]` with `clean()` requiring "sorted, unique, −14…30"; `landlord_notice_days` default 7 "1–60"; `horizon_months` default 2 "1–12".
  - **`ManagedTenancy`**:
    - `deal` OneToOne `deals.Deal` PROTECT, related `management`;
    - `status` "`pending_confirmation` | `active` | `paused` | `ended`";
    - snapshots `fee_percent` and `rent_tsh`;
    - `first_due_date`, `end_date` null;
    - the `started_by`, `code_sent_at`, `confirmed_at`/`confirmed_by`, `paused_*`, `ended_*` fields, plus `cancelled_open_months` Bool, all from data-model.md.
  - **`RentMonth`**:
    - `tenancy` FK CASCADE, related `months`; `period_index`, with `UniqueConstraint(tenancy, period_index)`;
    - `due_date` indexed; `amount_tsh` ≥1;
    - `status` "`open` | `paid` | `paid_outside` | `cancelled`";
    - `paid_at`; `method` "`mpesa|airtel|mixx|bank|outside`";
    - `fee_tsh`/`landlord_tsh` null; `outside_note` "Char(300)"/`outside_by`; `cancelled_at`/`cancelled_by`;
    - `reminders_sent` JSON default list; `landlord_notice_sent_at`.
    - Methods: `display_status(today)` and `days_late(today)`, per the data-model rules.
  - **`RentPayment`**:
    - the fields from data-model.md, including `refund_of` FK self null and `request_id` UUID unique;
    - properties `provider` (= method) and `phone` (= payer_phone), for the `deposits.gateway` backends.
  - **`RentPayout`**: `month` OneToOne, related `payout`; `amount_tsh`; `status` "`needs_details|pending|paid_out|failed`".
  - **`RentPayoutAttempt`**: the same field names as `deals.PayoutAttempt`, so the `deals.payouts` backends accept it.
- [X] T010 [P] Implement `backend/rent/schedule.py` (R7):
  - `add_months(d, n, anchor_day)`: integer year/month arithmetic, clamping to `calendar.monthrange`;
  - `default_first_due(deal)` = `add_months(move_in, advance_months, move_in.day)`;
  - `due_date(first_due, i)`;
  - `split_fee(amount, pct) -> (fee, landlord)` with `fee = (amount * pct + 50) // 100`.

  Tests in `backend/tests/test_rent_schedule.py`:
  - 31 Jan → 28 Feb (29 in a leap year) → 31 Mar;
  - 30 Nov + 3 months;
  - an advance of 6 months from 15 Jun;
  - `split_fee(250000, 5) == (12500, 237500)`, `split_fee(10010, 5) == (501, 9509)`, and fee + landlord == amount for a range of values.
- [X] T011 [P] Create `backend/rent/messages.py` with sw/en templates and `render(kind, lang, **ctx)`, following the pattern of `deals/messages.py`. Amounts are formatted `TSh 250,000` and dates `1 Mar 2027`/`1 Machi 2027`.
  - **Tenant**: `tenant_started` (first due date, amount), `tenant_reminder_before` (in N days), `tenant_reminder_due` (today), `tenant_reminder_late` (N days late), `tenant_receipt`, `tenant_refunded`, `tenant_paused`, `tenant_resumed`, `tenant_ended`.
  - **Landlord**: `landlord_started` (first due, amount, fee %, landlord share), `landlord_overdue` (month, amount), `landlord_payout` (month, collected, fee, sent), `landlord_ended`.
  - **Code**: `management_code` (the SMS with the code).
  - No landlord template takes the tenant's phone.
- [X] T012 Create `backend/rent/services.py` scaffolding:
  - `RentError(code, detail)` with subclasses `NotEligible`, `ManagementPaused`, `NotPayable`, `NotOldest`, `TooEarly`, `PaymentPending`, `ActionRefused`, and `UnknownAttempt`;
  - `_now`, `_today_eat` (Dar es Salaam date);
  - `_lock_tenancy`, `_lock_month`;
  - `_tell_tenant(tenancy, kind, log_kind, **ctx)` and `_tell_landlord(tenancy, kind, log_kind, *, to="owner"|"recipient", **ctx)`. Both send on commit through `viewings.services._deliver` with `booking=deal.booking`. `"owner"` means the landlord's own phone and channel; `"recipient"` means `viewings.services.recipient(listing)` (R11).
- [X] T013 Extend the callback in `backend/deposits/views.py`: after `deal_services.UnknownAttempt`, try `rent.services.apply_result` (function-level import), and answer 404 only if it raises `rent.services.UnknownAttempt` (R10). In `rent/services.py`, add an `apply_result(request_id, ok, *, provider_ref, amount_tsh, error, now=None)` stub that raises `UnknownAttempt` unless the id belongs to a `RentPayment` or a `RentPayoutAttempt`; T048/T050 fill it in. Apply the same fallback in `backend/deposits/management/commands/simulate_payment.py` and add rent ids to its lookup.
- [X] T014 Add fixtures and helpers to `backend/tests/conftest.py`:
  - the autouse reset of locmem backends stays as it is;
  - `gate_sign(listing)` (a direct `GateSign.objects.create` with a fixed code `"ABCDEFGH"`);
  - `closed_deal` (built from `paid_deal` + `payout_account` + `sign_as_landlord`; assert the deal status is `closed`);
  - `start_tenancy(deal, staff, first_due=None, end_date=None)` and `managed_tenancy` (active, created through the services once T042 exists; until then, directly);
  - `open_month(tenancy, i=0)`;
  - `pay_rent(client, month, method="mpesa", payer_phone=PAYER_PHONE)`;
  - `rent_payment(month, direction="collect")`;
  - `settle_rent(payment, ok=True, amount=None)`;
  - `rent_payout_attempt(month)`.
- [X] T015 [P] Mobile models: `mobile/lib/features/signs/models.dart` (`SignResolution` with `state`, `listingId`, `suggestions` as `List<ListingCard>`) and `mobile/lib/features/rent/models.dart` (`ManagedTenancy`, `RentMonth`, `RentPayment` with `BankInstructions?`), parsed from the shapes in contracts/api.md.
- [X] T016 [P] Mobile repositories:
  - `mobile/lib/features/signs/signs_repository.dart`: `resolve(code, {bool scan})` calls `GET /signs/<code>/`, and a 404 becomes `ApiException` with code `sign_not_found`;
  - `mobile/lib/features/rent/rent_repository.dart`: `myRent()`, `months(tenancyId, page)`, `pay(monthId, method, payerPhone)`, `payment(id)`.

  Each is wrapped in a Riverpod provider.
- [X] T017 [P] Add fakes to `mobile/test/helpers.dart`: `signJson({state, listingId, suggestions})`, `FakeSignsRepository` (a map from code to resolution; it records `scan` calls), `rentJson(...)`, `rentMonthJson(...)`, `rentPaymentJson(...)` and `FakeRentRepository` (`payments`, `settle(id, ok:)`, `paused` flag).
- [X] T018 [P] Add every Phase 6 string to `mobile/lib/l10n/app_en.arb` and `app_sw.arb`: sign screen states, the rent section, the pay sheet, the wait screen and status chips. Run `flutter gen-l10n`.
- [X] T019 Mobile plug points and a shared widget:
  - Add `myHomeExtraProvider` (`Provider<WidgetBuilder?>`, default `null`) in `mobile/lib/features/deals/deals_providers.dart`, and render it above the deals list in `my_home_screen.dart`.
  - Extract the bank-instructions block from `deal_pay_sheet.dart` into `mobile/lib/features/deals/bank_instructions.dart` (`BankInstructionsCard`), and use it from `deal_pay_sheet.dart` with no visual change. Existing deal tests must stay green.

**Checkpoint M1**: migrations apply, `docker compose run --rm api pytest` stays green (plus `test_rent_schedule.py`), and `flutter analyze` is clean.

---

## Phase 3: User Story 1 - Passer-by scans a gate sign and sees the room (P1) 🎯 MVP

**Goal**: A sign link opens the listing in the app, or a light public page, and every open is counted.

**Independent Test**: With the `gate_sign` fixture on a verified listing, open `/s/<code>/` and `GET /api/v1/signs/<code>/?scan=1`. Check the page content and the absence of private data, and check that the scan count goes 0 → 1, stays at 1 on a reload with the cookie, and goes to 2 with `via=app`.

- [X] T020 [P] [US1] Write the tests in `backend/tests/test_signs_page.py` (available state):
  - status 200, `Cache-Control: no-store`, `X-Robots-Tag: noindex`;
  - the page contains the title, the neighbourhood name, the rent formatted as `250,000`, the video `poster` with `preload="none"` (or the photos when there is no video), and the `PLAY_STORE_URL` link;
  - sw by default, English text with `?lang=en`;
  - the HTML contains no landlord `full_name`, `phone` or `caretaker_phone`, no `location` coordinates and no verified-location coordinates;
  - the first open sets the `dd_s_<code>` cookie and counts one scan (`via=web`), and a second open with the cookie doesn't count;
  - lowercase and dashed codes resolve;
  - the available page's HTML is under 30 KB (SC-002) and its `<video>` has `preload="none"` and a `poster`.
- [X] T021 [P] [US1] Write the tests in `backend/tests/test_signs_api.py` (available state):
  - `GET /api/v1/signs/<code>/` without auth → 200 with `state=available`, `listing_id`, `code` as `ABCD-EFGH` and empty `suggestions`;
  - without `?scan=1`, nothing is counted; with it, one `SignScan(via="app")` and `scan_count` = 1;
  - an unknown code → 404 `sign_not_found`;
  - the response keys never include landlord, phone, `location` or verification keys.
- [X] T022 [US1] Implement in `backend/signs/services.py`:
  - `normalize_code(raw)` (uppercase, strip `-` and spaces);
  - `get_sign(code)` (raises `SignNotFound`);
  - `resolve(sign)` → `("available", listing)` when `Listing.verified.filter(pk=sign.listing_id)` exists and the sign is active, otherwise `("unavailable" | "revoked", None)` (suggestions arrive in T037);
  - `record_scan(sign, via)`, which in one transaction creates a `SignScan` and runs `GateSign.objects.filter(pk=…).update(scan_count=F("scan_count") + 1, last_scan_at=now)`.
- [X] T023 [US1] Implement `SignResolutionSerializer` in `backend/signs/serializers.py` (reusing `listings.serializers.ListingCardSerializer` for suggestions) and `SignView` (`AllowAny`, `GET /signs/<code>/`) in `backend/signs/views.py`, wired in `signs/urls.py`. Map `SignNotFound` to 404 with code `sign_not_found` through the existing `config/exceptions.py` shape.
- [X] T024 [US1] Implement `sign_page(request, code)` in `backend/signs/views.py` and `backend/signs/templates/signs/sign_page.html` (R3):
  - available state: inline CSS, no JS, the native `<video controls preload="none" poster=…>` from the listing's first video media (or up to 4 photo thumbnails), title, type label, neighbourhood, landmark, `rent_tsh` with thousands separators, and the "Get the app" button;
  - an sw/en switch built from a small dict of strings in the view (`?lang=en`);
  - the headers from T020;
  - the cookie de-dup (`max_age=600`, `samesite="Lax"`).

  Use only fields already exposed by `ListingDetailSerializer`.
- [X] T025 [P] [US1] Implement `assetlinks(request)` in `backend/signs/views.py`. It returns `[{"relation": ["delegate_permission/common.handle_all_urls"], "target": {"namespace": "android_app", "package_name": ANDROID_APP_PACKAGE, "sha256_cert_fingerprints": [...]}}]`, or `[]` when the package is unset. Add a test to `test_signs_page.py`.
- [X] T026 [US1] Android App Link (R2):
  - In `mobile/android/app/src/main/AndroidManifest.xml`, add a second `<intent-filter android:autoVerify="true">` on `MainActivity` with `VIEW`, `DEFAULT`, `BROWSABLE` and `<data android:scheme="${signScheme}" android:host="${signHost}" android:pathPrefix="/s/"/>`.
  - In `mobile/android/app/build.gradle(.kts)`, set `manifestPlaceholders`: debug `signScheme=http`, `signHost=10.0.2.2`; release `signScheme=https` and `signHost` from a Gradle property `dalaliSignHost` (default `dalali.co.tz`).
  - Make sure Flutter deep linking is enabled. It is on by default; if the manifest sets `flutter_deeplinking_enabled=false`, remove that.
- [X] T027 [US1] Add `signResolutionProvider` (`FutureProvider.family<SignResolution, ({String code, bool scan})>`) in `mobile/lib/features/signs/signs_providers.dart`. In memory, remember codes counted in the last 10 minutes and pass `scan: false` for those (R4).
- [X] T028 [US1] Create `mobile/lib/features/signs/sign_screen.dart` (`SignScreen(code)`). While loading it shows a spinner. When the state is `available`, it calls `context.go('/listing/$id')` after the frame (other states arrive in T039). Add the top-level `GoRoute(path: '/s/:code', builder: …)` in `mobile/lib/router.dart`. The route must work when the app starts from the link.
- [X] T029 [P] [US1] Write the tests in `mobile/test/signs_test.dart`:
  - an available sign goes to the listing route (use `testRouterApp` with `/s/ABCDEFGH` as the initial location and a stub `/listing/:id`);
  - the first resolve sends `scan: true`, and a second open within 10 minutes sends `scan: false`.

**Checkpoint M2**: the US1 pytest files pass, and `flutter test test/signs_test.dart` passes.

---

## Phase 4: User Story 2 - Staff create, print and manage gate signs (P1)

**Goal**: Staff create a sign for a verified listing, print it, revoke it and reissue it.

**Independent Test**: Through the admin client, create a sign for a verified listing (an 8-character code), check it is refused for a draft, check the print page contains an SVG that encodes the link, revoke it (the reason is required; the page then says the sign is not active) and reissue it (new code, count 0, the old row is kept).

- [X] T030 [P] [US2] Write the tests in `backend/tests/test_signs_admin.py`:
  - `create_sign` on a verified listing gives an 8-character code from the R1 alphabet, not containing the listing id;
  - on a draft or rented listing it raises `ActionRefused`;
  - a second active sign is refused (by the service, with the DB constraint as backup);
  - `revoke_sign` without a reason is refused; with a reason it stamps who and when;
  - `reissue_sign` gives exactly one active sign with a new code, and the revoked sign keeps its scans;
  - the admin "Create gate sign" listing action and the GateSign "Revoke"/"Reissue" actions call these services;
  - the print view returns 200 for staff with `<svg`, `Inapangishwa — Scan Kuona Ndani` and the `display_code`; it is 403 or a redirect for non-staff and refused for a revoked sign.
- [X] T031 [P] [US2] Implement `backend/signs/codes.py`:
  - `ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"`;
  - `new_code()`, which retries up to 5 times on collision;
  - `qr_svg(link)` using `segno.make(link, error="q")`, returning an inline SVG string (`svg_inline` with `scale` and `border=4`).
- [X] T032 [US2] Implement in `backend/signs/services.py`:
  - `create_sign(listing, staff)`: lock the listing, require `status=verified`, refuse when an active sign exists;
  - `revoke_sign(sign, staff, reason)`: the reason is required and must be ≤300 characters;
  - `reissue_sign(sign, staff, reason)`: revoke then create, atomically.

  All raise `ActionRefused(code, detail)`.
- [X] T033 [US2] Implement the GateSign admin in `backend/signs/admin.py`:
  - list: listing, display code, status, scan count, last scan, created;
  - filter by status;
  - read-only fields;
  - "Revoke" and "Reissue" actions with an intermediate reason form (template under `backend/signs/templates/admin/signs/`);
  - a "Print" link column.
- [X] T034 [US2] Implement the print view `admin/signs/gatesign/<id>/print/`. It goes through `get_urls`, wrapped in `admin_site.admin_view`, and renders `backend/signs/templates/signs/sign_print.html` (R5): A4 `@page`, the bilingual heading, the QR at about 12 cm, `display_code`, "Digital Dalali" and the Play Store hint.
- [X] T035 [US2] In `backend/listings/admin.py`, add a read-only `GateSignInline` (code, status, scans, print link) to the Listing admin and a "Create gate sign" action that calls `signs.services.create_sign` and reports refusals with `message_user`. Use a function-level import so `listings` does not import `signs` at module load.

**Checkpoint M3**: `test_signs_admin.py` passes, and a printed sign scans correctly with a phone (manual check).

---

## Phase 5: User Story 3 - The room is taken: the sign says so without leaking anything (P2)

**Goal**: Rented, unpublished, revoked and unknown signs give helpful, private answers.

**Independent Test**: Mark the listing behind a sign rented. The page and the API say "unavailable" and list up to 3 verified listings from the same neighbourhood, with none of the old listing's rent, media or location. Revoked and unknown codes give their own messages.

- [X] T036 [P] [US3] Extend `test_signs_page.py` and `test_signs_api.py`:
  - **rented and unpublished/draft listing**:
    - `state=unavailable`, `listing_id=null`;
    - at most 3 suggestions, all `Listing.verified`, from the same neighbourhood, newest first, never the old listing;
    - the page shows none of the old listing's rent, title, media URLs or coordinates;
  - **no other verified listing in the neighbourhood**: an empty list and a "browse" link;
  - **revoked sign**: `state=revoked` and a "not active" page that is still counted;
  - **unknown code**: a 404 page with the same layout that counts nothing;
  - **a rented listing verified again**: shows as available again through its existing active sign.
- [X] T037 [US3] In `backend/signs/services.py`, implement `suggestions(listing, limit=3)` (`Listing.verified.filter(neighborhood=listing.neighborhood).exclude(pk=listing.pk).order_by("-verified_at")[:limit]`, with `select_related` and `prefetch_related` matching the feed). Use it in `resolve` for the unavailable state, then complete the serializer and the page template for the unavailable, revoked and not-found states.
- [X] T038 [US3] In `sign_page.html`, add the unavailable, revoked and not-found sections in sw and en. Suggestion cards show the thumbnail, title, rent and neighbourhood and link to the Play Store (no per-listing public page). Use status 404 for not found.
- [X] T039 [US3] Complete `SignScreen`:
  - unavailable: the message plus `ListingCard`s for the suggestions (tap → `/listing/<id>`), or a "Browse rooms" button to `/` when there are none;
  - revoked and not found (`ApiException` code `sign_not_found`): the message plus "Browse rooms";
  - a network error: retry.

  Add the matching cases to `mobile/test/signs_test.dart`.

**Checkpoint M4**: all `test_signs_*.py` pass, and `flutter test test/signs_test.dart` passes.

---

## Phase 6: User Story 4 - Staff enrol a let into rent-collection management (P2)

**Goal**: Staff start management on a closed deal, the landlord confirms by code, and the schedule is built and announced.

**Independent Test**: For the `closed_deal` fixture, start management. The code goes to the landlord's own phone. A wrong code is refused and the right one activates the tenancy. The months start at move-in + advance months, with month-end clamping. Both parties are told, and the landlord's message has no tenant phone.

- [X] T040 [P] [US4] Write the tests in `backend/tests/test_rent_manage.py`:
  - `start_management` is refused with `not_eligible` for:
    - a deal that is not `closed`;
    - a landlord without a `LandlordPayoutAccount`;
    - a deal that already has a tenancy.
  - Otherwise it creates `pending_confirmation` with `fee_percent` and `rent_tsh` snapshots and `first_due_date` = the default or the staff value.
  - The code SMS goes to `Landlord.phone` and never to `caretaker_phone`.
  - The code has purpose `management` with `subject_id=tenancy.pk`. It can't be used to log in, and a login code can't confirm.
  - A wrong code is refused, and too many wrong attempts lock confirmation, as other OTPs do.
  - "Resend" invalidates the old code.
  - `confirm_management` → `active`, `confirmed_at`/`confirmed_by` stamped.
  - The months:
    - all months up to `end_date` when it is set;
    - otherwise up to `today + horizon_months`;
    - each `amount_tsh == deal.rent_tsh`;
    - a 31st anchor clamps in short months.
  - `extend_schedules` is idempotent and adds months as time passes, never for `ended` tenancies.
  - The tenant gets `tenant_started` (`rent_started` log), and the landlord gets `landlord_started` with the fee % and share, and no tenant phone.
  - Changing `ManagementSettings.fee_percent` later doesn't change an existing tenancy.
- [X] T041 [US4] Implement `start_management(deal, staff, *, first_due_date=None, end_date=None, now=None)`, `send_confirmation_code(tenancy, staff)` (through the `accounts.otp` helpers with purpose `management`; an SMS using the `management_code` template, in the landlord's language) and `resend_code` in `backend/rent/services.py` (R8).
- [X] T042 [US4] Implement `confirm_management(tenancy, code, staff, now=None)`: verify the code with `otp.check_code(phone, code, purpose="management", subject_id=tenancy.pk)`, activate, `_build_months`, pre-record already-passed reminder offsets (and the landlord notice if its point has passed) on months already due (research R11), then tell both parties on commit. Also implement `extend_schedules(now)` (R7). Switch the `managed_tenancy` fixture to use these services.
- [X] T043 [US4] In `backend/rent/admin.py`, register the ManagedTenancy admin:
  - list: deal reference, tenant, listing, status, first due, next open month, fee %;
  - a read-only `RentMonth` inline;
  - a custom "Start management" add view whose form offers only eligible deals (closed, with a payout account, no tenancy), plus first due date (prefilled through a "suggest" link or JS-free default help text) and end date;
  - "Confirm management" (code entry) and "Resend code" object views, following the Phase 5 "Landlord signature" admin view in `backend/deals/admin.py`.

  `deals` is never changed to import `rent`.
- [X] T044 [P] [US4] Add admin tests to `backend/tests/test_rent_admin.py`: the start form lists only eligible deals; confirm with a wrong code shows an error; confirm with the right code activates the tenancy.

**Checkpoint M5**: `test_rent_schedule.py`, `test_rent_manage.py` and the US4 part of `test_rent_admin.py` pass.

---

## Phase 7: User Story 5 - Tenant is reminded and pays monthly rent in the app (P2)

**Goal**: Reminders and the overdue notice go out once each. The tenant pays the oldest month in the app, the month splits into fee and landlord share, and the landlord is paid out.

**Independent Test**: Run `process` on a fixed "today" for each reminder point (one message each, and a catch-up sends one). Pay a month with the locmem gateway, settle it, then settle it again (duplicate). The month is paid once, `fee_tsh + landlord_tsh == amount_tsh`, and one payout attempt goes to the locmem payout outbox.

- [X] T045 [P] [US5] Write the tests in `backend/tests/test_rent_reminders.py`:
  - for an open month with due date D, `process(now)` on D−3, D, D+3 and D+7 sends exactly one tenant reminder each (`rent_reminder` logs, tenant phone, tenant language);
  - running again on the same day sends nothing;
  - starting on D+7 with nothing sent sends one reminder (`tenant_reminder_late`) and records all passed offsets;
  - no reminders for `paid`, `paid_outside` or `cancelled` months or for `paused`/`ended` tenancies, including months kept open after ending;
  - the landlord overdue notice (`rent_overdue`) is sent once at D+7 to `viewings.services.recipient(listing)` (the caretaker when set), contains no tenant phone, and is not sent if the month is paid first;
  - the settings offsets are honoured;
  - `process` extends open-ended schedules;
  - management confirmed at D+5 sends no reminder for D+3 or earlier; the next run on D+7 sends exactly one.
- [X] T046 [P] [US5] Write the tests in `backend/tests/test_rent_pay.py`:
  - **wallet pay**: creates a pending `RentPayment` with `amount_tsh == month.amount_tsh` and calls the locmem gateway `collect`;
  - **gateway down**: `fail_next` gives 503 `payment_unavailable` and no rows;
  - **bank pay**: returns instructions with reference `RM-<month>-xxxx` and makes no gateway call;
  - **refusals**: `not_oldest` (a newer month while an older one is open), `too_early` (more than one month ahead), `management_paused`, `not_payable` (a paid, cancelled or `paid_outside` month), and `payment_pending` (a pending collect under 5 minutes old; allowed again after 5 minutes);
  - **ended tenancy**: a month kept open after ending is payable, and a cancelled month is not;
  - **exact success**: the month is `paid` with `method`, `paid_at`, `fee_tsh`/`landlord_tsh` from `split_fee` with the tenancy's snapshot percent, a `tenant_receipt` (`rent_paid`) and a `RentPayout` created;
  - **duplicate result**: `duplicate`, `duplicate_results` incremented, one payout;
  - **wrong amount**: the month stays open and the payment is refunded in full (`rent_refunded`);
  - **already paid or cancelled month**: success on it is refunded in full;
  - **decline**: the month stays open, and the tenant can pay again;
  - **paused tenancy**: a success that arrives while paused is still applied.
- [X] T047 [P] [US5] Write the tests in `backend/tests/test_rent_payout.py`:
  - a paid month sends one `RentPayoutAttempt` to the landlord's payout account destination (a copy), with `amount_tsh == landlord_tsh`, to the locmem payout outbox;
  - a succeeded result → `paid_out` and the landlord gets `landlord_payout` (collected, fee, sent; no tenant phone; on the landlord's own phone);
  - a failed result → `failed`;
  - payout account deleted → `needs_details` with no attempt, and the month appears under the admin "Payout needs details" filter;
  - duplicate payout results count once;
  - a month is never paid out twice.
- [X] T048 [US5] Implement `start_payment(month, tenant, method, payer_phone="", now=None)` in `backend/rent/services.py` per R9: lock order tenancy → month; all the checks in order with the error codes from contracts/api.md; `deposits.gateway.get_backend().collect(payment)` inside the transaction; `deals.bank.get_backend().instructions(payment)` for bank, with a reference `RM-<month id>-<request_id hex[:4]>`.
- [X] T049 [US5] Implement payment results in `rent.services.apply_result` for `RentPayment` (R9):
  - lock tenancy → month → payment;
  - final payments count duplicates;
  - an exact amount on an open month → `_mark_paid` (split, stamp, receipt, payout on commit);
  - otherwise a full refund through `deposits.gateway` `refund`, with a refund `RentPayment` row (`refund_of`) and `tenant_refunded`;
  - decline → `failed`.

  Results for refund rows update only that row. Also add `retry_refund(payment, staff)`.
- [X] T050 [US5] Implement `send_payout(month, staff=None)`. It copies the destination from `deal.listing.landlord.payout_account`, or sets `needs_details` when there is none, creates a `RentPayoutAttempt` and calls `deals.payouts.get_backend().send(attempt)` on commit. Also implement payout results in `apply_result` (`paid_out`/`failed`, landlord message, duplicates) and `retry_payout(month, staff)`, which is allowed only when the payout is `failed` or `needs_details`.
- [X] T051 [US5] Implement `process(now=None)` in `backend/rent/services.py` (R11):
  1. extend schedules;
  2. iterate open months of active tenancies with `due_date <= today + 3`, each in its own transaction with `select_for_update(skip_locked=True)`;
  3. send only the latest passed offset not yet in `reminders_sent`, choosing the before, due or late template by sign;
  4. record every passed offset;
  5. send the landlord notice once at `landlord_notice_days` with `to="recipient"`.
- [X] T052 [US5] Replace the placeholder `backend/rent/management/commands/process_rent.py`. It calls `services.process()`. Its `--today YYYY-MM-DD` option is allowed only when `settings.DEBUG`; it builds `now` at 09:00 Dar es Salaam time on that date. It prints counts.
- [X] T053 [P] [US5] Write the tests in `backend/tests/test_rent_api.py`:
  - every `/me/rent/**` endpoint needs auth (401);
  - `GET /me/rent/` and the months list are paginated (`count`, `next`, `previous`, `results`, 20 per page);
  - `GET /me/rent/` returns only the caller's tenancies, excludes `pending_confirmation`, and gives `next_month` with `display_status`, `days_left`, `days_late` and `payable` per the R9 rules;
  - the months list is paginated, newest first;
  - another tenant's month or payment gives 404 for pay and status;
  - the payment status endpoint shows `month_status`;
  - masked payer phone;
  - the response never contains the fee %, `landlord_tsh`, payout account fields, landlord phones or `provider_ref`;
  - the callback routes a rent payment id and a rent payout id, and an id unknown everywhere gives 404;
  - `simulate_payment` settles a rent payment and a rent payout attempt with the console backends.
- [X] T054 [US5] Implement `ManagedTenancySerializer`, `RentMonthSerializer` and `RentPaymentSerializer` in `backend/rent/serializers.py`, and `MyRentView`, `MyRentMonthsView`, `PayRentMonthView` and `RentPaymentStatusView` in `backend/rent/views.py`, with `rent/urls.py`. `MyRentView` and `MyRentMonthsView` use the default page-number pagination (constitution III). Map `RentError` codes to the HTTP statuses in contracts/api.md through `ERROR_STATUS`, as `deals.views` does.
- [X] T055 [US5] Add `rentProvider` (the tenancies) and `rentMonthsProvider` (paged) to `mobile/lib/features/rent/rent_providers.dart`, plus `rentPaymentPollProvider(id)`, modelled on `dealPollProvider`.
- [X] T056 [US5] Create `mobile/lib/features/rent/rent_section.dart` (`RentSection`). For each tenancy it shows:
  - the listing title;
  - a status chip (active, paused, ended);
  - the next due date in Dar es Salaam time, the amount, and "in N days" or "N days late";
  - a Pay button when `payable` (which opens the sheet);
  - an expandable history (paid date, method, "paid outside", "cancelled").

  It renders nothing when there are no tenancies. Override `myHomeExtraProvider` in `mobile/lib/main.dart` to show it.
- [X] T057 [US5] Create `mobile/lib/features/rent/rent_pay_sheet.dart` (wallet chips from `wallets.dart`, phone check, a bank option showing `BankInstructionsCard` after the pay call) and `rent_payment_wait_screen.dart` (route `/rent/pay/:paymentId` in `router.dart`; polls every 3 s; succeeded → back to My home with a snackbar; failed or refunded → message with "Try again").
- [X] T058 [P] [US5] Write the tests in `mobile/test/rent_test.dart`:
  - the rent section shows the next due date and amount and "N days late" for an overdue month;
  - no Pay button when it is not payable;
  - wallet pay → wait screen → `settle(ok: true)` shows paid (use `pump(duration)`, not `pumpAndSettle`);
  - bank pay shows the reference;
  - a declined payment offers "Try again";
  - My home with no tenancies shows only the deals.

**Checkpoint M6**: all `test_rent_*.py` written so far pass, and `flutter test test/rent_test.dart` passes.

---

## Phase 8: User Story 6 - Staff run managed tenancies (P3)

**Goal**: Staff find overdue months, pause, resume and end management, record off-platform payments and retry payouts and refunds, with every action recorded.

**Independent Test**: With one overdue month: the overdue filter shows it. Recording an off-platform payment with a note → `paid_outside`, no payout, no more reminders. Pausing → no reminders and no pay. Ending with and without "cancel open months" behaves as specified.

- [X] T059 [P] [US6] Extend `backend/tests/test_rent_admin.py`:
  - the `OverdueFilter` lists only open months past due, with days late;
  - "Record off-platform payment" without a note is refused; with a note → `paid_outside` with `outside_by`, `paid_at`, `method="outside"`, no fee, no payout, and later `process` runs send nothing for it;
  - pause and resume need a reason, notify the tenant (`rent_paused`), and the tenant's pay call returns 409 `management_paused` while paused;
  - ending with `cancel_open_months=True` → open months `cancelled`; with `False` → they stay open and payable but get no reminders; both parties get `rent_ended`; no new months are added after ending;
  - "Retry payout" on a failed payout creates one new attempt, and is refused on `paid_out`;
  - "Retry refund" on a failed refund;
  - simulate approve/decline is offered only with the console backend;
  - every action stores who, when and why.
- [X] T060 [US6] Implement `pause(tenancy, staff, reason)`, `resume(tenancy, staff, reason)`, `end_management(tenancy, staff, reason, *, cancel_open_months)` and `record_offline_payment(month, staff, note)` in `backend/rent/services.py`, with the state checks from data-model.md and messages on commit.
- [X] T061 [US6] Complete `backend/rent/admin.py`:
  - ManagedTenancy actions Pause, Resume and End, with intermediate reason forms (End adds the "Cancel open months" checkbox);
  - the RentMonth admin (list: tenant, listing, due date, amount, status, days late; `OverdueFilter` and a "Payout needs details" filter; the "Record off-platform payment" action with a note form);
  - the RentPayment admin (read-only; "Simulate approve/decline" when `deposits.gateway.is_console()`; "Retry refund");
  - the RentPayoutAttempt admin ("Retry payout"; simulate when `deals.payouts.is_console()`);
  - the ManagementSettings admin (single row).
- [X] T062 [US6] Mobile: show "Rent collection is paused" and "Rent collection has ended" states in `RentSection`. Disable Pay while paused, and keep Pay for months kept open after ending.
- [X] T063 [P] [US6] Add cases to `mobile/test/rent_test.dart`: the paused tenancy chip, with Pay hidden; an ended tenancy with a kept open month still shows Pay.

**Checkpoint M7**: all `test_rent_*.py` pass, and `flutter test` passes.

---

## Phase 9: Polish & Cross-Cutting

- [X] T064 Extend `backend/listings/management/commands/seed_demo.py` and update `backend/tests/test_seed_demo.py`:
  - create an active gate sign on one verified demo listing, and print its link;
  - create a closed demo deal for the demo tenant `+255700000097` on another listing, with an active tenancy (confirmed directly by the seed) that has one month due today and one month 8 days overdue (as built: the oldest month is 8 days overdue and later months are monthly from it, because the schedule cannot hold two months 8 days apart);
  - `--reset` deletes rent payout attempts, payouts, payments, months, tenancies, sign scans and signs before the Phase 5 rows.
- [X] T065 [P] Extend `backend/tests/test_privacy.py`:
  - `SignResolutionSerializer` (every state), the public sign page HTML (every state) and the three rent serializers never contain the landlord's name, phone or caretaker phone, payout account fields, exact `location` or verified-location coordinates, or `provider_ref`;
  - no landlord message in `NotificationLog` with a `rent_*` kind contains the tenant's phone.
- [X] T066 [P] Sync `specs/006-qr-signs-rent-management/contracts/api.md` with the final serializers, error codes and routes, including the final wait-screen route.
- [X] T067 [P] Update `CLAUDE.md`:
  - the `signs` app (codes, page, API, assetlinks, admin print and actions, scan counting);
  - the `rent` app (models, `services.py` functions, `process_rent`, the callback fallback, `simulate_payment`);
  - the new settings and `segno`;
  - mobile `features/signs`, `features/rent`, `myHomeExtraProvider` and `BankInstructionsCard`;
  - the new test helpers and conftest fixtures;
  - the commands list (`process_rent`, `--today`);
  - the seed data;
  - the Phase 6 status line.
- [X] T068 [P] If `README.md` lists the scheduler commands, add `process_rent` there; otherwise mark this task done with "no README change needed". Done: no README change needed.
- [X] T069 Run the full backend suite with `docker compose run --rm api pytest`. Everything must pass.
- [X] T070 Run `flutter gen-l10n`, `flutter analyze` (must be clean) and `flutter test` (all must pass) in `mobile/`.
- [X] T071 Run quickstart.md sections 1, 2, 4, 5 and 7 (tests, browser, admin, logs) against the Docker stack with the console backends, and record the results in quickstart.md.
- [ ] T072 Maintainer: run the quickstart.md sections 3 and 6 emulator walk-throughs (app link and paying rent in the app).

---

## Dependencies

- Setup (T001–T005) → Foundational (T006–T019) → stories.
- US1 (T020–T029) needs Foundational. It uses the `gate_sign` fixture, so it doesn't wait for US2.
- US2 (T030–T035) needs Foundational. It changes `signs/services.py` after US1 (T022), so run it after US1.
- US3 (T036–T039) needs US1 (`resolve`, page, `SignScreen`).
- US4 (T040–T044) needs Foundational (T006, T009, T010, T011, T012, T014). It is independent of the sign stories.
- US5 (T045–T058) needs US4 (active tenancies and months).
- US6 (T059–T063) needs US5 (payments, payouts and `process` for its assertions).
- Polish (T064–T072) comes after all stories.
- The sign track (US1–US3) and the rent track (US4–US6) touch different apps and can be built in parallel after M1.

## Parallel examples

- **Setup**: T003 and T005 alongside T001–T002/T004.
- **Foundational**: T008, T010 and T011 together after T001; T015, T016, T017 and T018 together on mobile while T009–T014 proceed.
- **US1**: T020 and T021 (tests) together, then T025 alongside T022–T024; T029 after T028.
- **US2**: T030 and T031 together, then T032–T035 in order.
- **US4**: T040 and T044 alongside T041–T043.
- **US5**: T045, T046, T047 and T053 (tests) together, then T048–T052 in order, with T055–T057 on mobile in parallel and T058 last.
- **US6**: T059 and T063 together with T060–T062.
- **Polish**: T065, T066, T067 and T068 together.

## Implementation strategy

The MVP is M1–M3 (US1 and US2): staff can print a gate sign, and a passer-by who scans it sees the room in the app or the browser, with scans counted. M4 makes old signs safe and useful. M5–M7 add optional rent management (enrolment, reminders and payment, then the staff tools). M8 seeds, checks privacy, updates the docs and verifies the quickstart. Each milestone is verified before the next, and tasks are marked `[X]` as they pass.
