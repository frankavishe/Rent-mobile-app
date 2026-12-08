# Implementation Plan: QR Gate Signs + Landlord Rent-Collection Management

**Branch**: `006-qr-signs-rent-management` | **Date**: 2026-12-08 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/006-qr-signs-rent-management/spec.md`

## Summary

**Part A, gate signs.** Staff create a `GateSign` for a verified listing from the listing admin. It gets a random 8-character code (R1), and staff print an A4 sign with an inline SVG QR code (R5). The QR encodes `{PUBLIC_BASE_URL}/s/<code>`. On an Android phone with the app, an App Link opens go_router's new `/s/:code` route. That route resolves the code through `GET /api/v1/signs/<code>/` and jumps to `/listing/<id>` (R2). Anywhere else, Django serves a light, server-rendered public page at `/s/<code>/`, the same way the Phase 5 lease page works (R3). Both paths read only `Listing.verified` data, with the usual rounded location. A rented or unpublished listing shows "no longer available" with up to 3 verified listings in the same neighbourhood. Opens are counted per sign without personal data, and repeats within 10 minutes count once (R4).

**Part B, rent management.** From a closed deal, staff start a `ManagedTenancy` (R6). A `management`-purpose OTP goes to the landlord's own phone, and staff enter the code the landlord reads back (R8). The service then builds monthly `RentMonth`s from move-in + advance months, clamped to the end of short months (R7). A `process_rent` job in the scheduler loop does three things (R11):
- sends tenant reminders at −3/0/+3/+7 days;
- sends the landlord one overdue notice at +7;
- extends open-ended schedules.

Tenants pay the oldest open month from My home. Mobile money reuses `deposits.gateway`, and bank transfer reuses `deals.bank` (R9). Results arrive at the shared signed callback, which gains a third fallback (R10). A paid month splits into a 5% fee (rounded half up) and a landlord share. The landlord share is sent through `deals.payouts` as a `RentPayoutAttempt` (R6, R9). Staff pause, resume and end management, record off-platform payments, filter overdue months and retry payouts in the admin (R12). On mobile:
- `features/signs` adds the sign route;
- `features/rent` adds a rent section, a pay sheet and a wait screen, plugged into My home (R13).

See [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.13 (backend container), Dart 3.12 / Flutter 3.44 (mobile)

**Primary Dependencies**: The existing stack (Django 5.2, DRF, simplejwt, django-filter, GeoDjango; flutter_riverpod, dio, go_router, intl). There is one new backend dependency, `segno`, for QR SVGs (R5). Mobile has no new dependencies, because Flutter's built-in deep linking feeds go_router.

**Storage**: PostgreSQL 16 + PostGIS.
- New `signs` tables (`GateSign`, `SignScan`).
- New `rent` tables (`ManagementSettings`, `ManagedTenancy`, `RentMonth`, `RentPayment`, `RentPayout`, `RentPayoutAttempt`).
- `accounts_otpcode.purpose` gains `management`.
- `viewings_notificationlog.kind` gains the rent kinds.

**Testing**:
- pytest in the container: new `tests/test_signs_*.py` and `tests/test_rent_*.py`. These files get updates: `test_privacy.py` (sign API, public page, rent serializers), `test_deposits_callback*.py` (third fallback) and `test_seed_demo.py`.
- `flutter test` with new `FakeSignsRepository` and `FakeRentRepository`.
- `flutter analyze` must be clean.

**Target Platform**: Linux containers (api plus the scheduler loop); Android 7.0+; any browser for the public sign page.

**Project Type**: mobile-app + API (+ one public server-rendered page)

**Performance Goals**:
- The public sign page is under 30 KB of HTML/CSS before media, and the poster loads before the video (`preload="none"`). Rent and the poster show within 3 s on 3G (SC-002).
- The sign resolve call returns in under 300 ms.
- Reminders go out within about 1 minute of the scheduler tick once a reminder point's Dar es Salaam date arrives.
- The landlord payout is requested on commit of the payment result.

**Constraints**:
- Integer TSh only, and fee + landlord share = amount collected.
- Each month is collected once and paid out once, even when callbacks are duplicated.
- Each reminder point is sent at most once.
- Signs and public pages never expose the landlord, phones or the exact location.
- Management codes are scoped to one tenancy.
- All strings in en and sw.

**Scale/Scope**:
- Hundreds of signs and tens of managed tenancies in the launch wards.
- Mobile: 1 sign screen, a rent section in My home, 1 pay sheet, 1 wait screen, and router and manifest changes.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How this plan complies | Status |
|-----------|------------------------|--------|
| I. Trust First | Signs can be created only for `status=verified` listings. The public page, the sign API and the suggestions query only `Listing.verified`. A rented or unpublished listing behind a sign shows "no longer available", never its content. | PASS |
| II. Landlord Privacy | The sign API, the public page and the rent serializers never carry the landlord's name, phone or payout account, any phone number, or the exact or verified location. The public page uses the same 3-decimal `approx_lat`/`approx_lng` as `ListingCardSerializer`. Landlord messages never contain the tenant's phone. Privacy tests cover the sign API in every state, the public page HTML and the `/me/rent/` serializers. | PASS |
| III. Local-First | Amounts are `PositiveIntegerField` TSh, and the fee uses integer half-up rounding. The page and messages are in sw and en, with sw as the page default. Due dates and reminder points use Dar es Salaam dates. Month history is paginated. The page shows the poster before the video. | PASS |
| IV. Small Vertical Phases | This phase covers QR signs and rent management only. Moving trucks, bill pay and rent-split financing stay in Phase 7. Renewals, rent increases and a landlord portal are out of scope, and nothing is stubbed in the UI. | PASS |
| V. Test-Backed | pytest covers sign codes, revoke and reissue, page states, scan de-duplication, the schedule arithmetic, management OTP scoping, reminders and the overdue notice (once each), pay rules, callbacks (duplicate, wrong amount, cancelled month), the fee split, payouts and retries, staff actions and privacy. Flutter tests cover the sign screen states, the rent section, the pay sheet and the wait screen. There is a quickstart walk-through. | PASS |
| VI. Provider Abstraction | Mobile money (`deposits.gateway`), bank transfer (`deals.bank`), payouts (`deals.payouts`) and SMS/WhatsApp (`viewings.messaging`) are reused unchanged. QR generation is a local library, not an external provider. App Link verification uses a static JSON file with values from settings. | PASS |

Post-design re-check (after data-model and contracts): PASS.

## Project Structure

### Documentation (this feature)

```text
specs/006-qr-signs-rent-management/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/api.md
├── checklists/requirements.md
└── tasks.md            # created by /speckit-tasks
```

### Source Code (repository root)

```text
docker-compose.yml                  # scheduler loop + process_rent
.env.example                        # + PLAY_STORE_URL, ANDROID_APP_PACKAGE, ANDROID_CERT_SHA256
backend/
├── pyproject.toml / uv.lock        # + segno
├── config/settings.py, urls.py     # signs + rent apps, /s/<code>/, /.well-known/assetlinks.json
├── accounts/models.py              # OtpCode.Purpose + MANAGEMENT (+ migration)
├── viewings/models.py              # NotificationLog.Kind + rent kinds (+ migration)
├── signs/                          # NEW app
│   ├── models.py                   # GateSign, SignScan
│   ├── codes.py                    # new_code(), qr_svg(link)
│   ├── services.py                 # create_sign, revoke_sign, reissue_sign, resolve, record_scan
│   ├── serializers.py, views.py, urls.py   # /signs/<code>/, public page, assetlinks
│   ├── admin.py                    # GateSign admin, print view, actions; inline on Listing admin
│   └── templates/signs/            # sign_page.html, sign_print.html
├── rent/                           # NEW app
│   ├── models.py                   # ManagementSettings, ManagedTenancy, RentMonth, RentPayment,
│   │                               # RentPayout, RentPayoutAttempt
│   ├── schedule.py                 # add_months(), month_dates(), split_fee()
│   ├── services.py                 # start_management, send_confirmation_code, confirm_management,
│   │                               # pause, resume, end_management, extend_schedules, start_payment,
│   │                               # apply_result, send_payout, retry_payout, retry_refund,
│   │                               # record_offline_payment, send_due_reminders, process
│   ├── messages.py                 # sw/en tenant + landlord messages
│   ├── serializers.py, views.py, urls.py   # /me/rent/**
│   ├── admin.py                    # tenancies (+ confirm view), months (overdue filter), payments, payouts
│   └── management/commands/process_rent.py
├── deposits/views.py               # callback: deposits → deals → rent
├── deposits/management/commands/simulate_payment.py   # also rent payments + rent payouts
├── listings/admin.py               # GateSign inline + "Create gate sign" action
├── listings/management/commands/seed_demo.py   # a sign + a closed, managed demo deal
└── tests/
    ├── conftest.py                 # sign/rent fixtures (managed_tenancy, rent_month, pay_rent, settle_rent)
    ├── test_signs_admin.py, test_signs_page.py, test_signs_api.py
    ├── test_rent_schedule.py, test_rent_manage.py, test_rent_reminders.py
    ├── test_rent_pay.py, test_rent_payout.py, test_rent_api.py, test_rent_admin.py
    └── test_privacy.py, test_deposits_callback*.py, test_seed_demo.py (updated)
mobile/
├── android/app/src/main/AndroidManifest.xml    # App Link intent-filter for /s/
├── android/app/build.gradle(.kts)              # manifestPlaceholders: signHost, signScheme
├── lib/
│   ├── router.dart                 # /s/:code, /rent/pay/:paymentId
│   ├── l10n/app_en.arb, app_sw.arb
│   └── features/
│       ├── signs/                  # NEW: models, signs_repository, signs_providers, sign_screen
│       ├── rent/                   # NEW: models, rent_repository, rent_providers, rent_section,
│       │                           # rent_pay_sheet, rent_payment_wait_screen
│       └── deals/my_home_screen.dart   # hosts RentSection for managed tenancies
└── test/
    ├── helpers.dart                # FakeSignsRepository, FakeRentRepository, signJson, rentJson
    └── signs_test.dart, rent_test.dart
```

**Structure Decision**: The same mobile + API monorepo, with two new Django apps.
- `signs` depends only on `listings`.
- `rent` depends on `accounts`, `listings`, `viewings`, `deposits` and `deals`.

The only reverse links are function-level imports: the payment callback in `deposits` falls back to `rent.services.apply_result`, and `simulate_payment` looks up rent ids. On mobile, `features/rent` may import `features/deals` (wallet chips, bank-instructions widget, formatters). `features/signs` imports the listings card widget. `deals/my_home_screen.dart` shows the rent section through a provider slot (`myHomeExtraProvider`, overridden in `main.dart`), so `deals` never imports `rent`.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| New backend dependency `segno` | The admin must print a scannable QR code, and generating QR codes correctly (error correction, masking) is not worth hand-writing. | A third-party QR image web service: it would send sign links to an external host and need a provider interface. A mobile-side generator: staff print from the admin, not the app. |
| A third fallback in the shared payment callback | Providers allow one callback URL. Rent payments and rent payouts are new attempt tables with globally unique UUID request ids. | Reusing `DealPayment`/`PayoutAttempt` for rent: both are tied one-to-one to a `Deal` and its single payout. Making them generic would migrate Phase 5 tables and blur their status rules. |
