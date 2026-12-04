# Implementation Plan: Refundable Commitment Deposit

**Branch**: `004-refundable-deposit` | **Date**: 2026-12-04 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/004-refundable-deposit/spec.md`

## Summary

A viewing booking now needs a paid TSh 5,000 deposit before it is confirmed. Booking a slot creates the booking in a new `awaiting_payment` state that holds the slot for the payment window (R3), plus a `Deposit` and a collect `PaymentAttempt`. After commit, a mobile-money gateway (one interface for M-Pesa, Airtel Money and Mixx by Yas, with console and locmem backends; R1) sends a payment prompt to the tenant's phone. The provider's signed callback (R2) settles the attempt: on success the deposit is `held`, the booking `confirmed`, and the Phase 3 alert and confirmation go out; on failure or timeout the hold is released with no landlord message (R4). A 60-second scheduler job expires stale holds (R5). Phase 3's booking outcomes now drive the deposit (R6): tenant or staff cancellation and plain "Attended" refund it, "No-show" forfeits it, and "Attended – taking the room" turns it into a `RentCredit` (R9) for Phase 5 to consume. Refunds go back to the paying wallet; failed refunds are retried by staff, who can also reverse a forfeit or credit and record "not as advertised" (R7, R8). Tenants get SMS for each outcome (R10). On mobile, the slot picker gains a pay sheet and a waiting screen, My viewings shows deposit status, and a new Deposits screen lists deposits and the rent-credit total (R11). See [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.13 (backend container), Dart 3.12 / Flutter 3.44 (mobile)

**Primary Dependencies**: The existing stack (Django 5.2, DRF, simplejwt, django-filter, GeoDjango; flutter_riverpod, dio, go_router, intl). No new dependencies: HMAC comes from the Python standard library.

**Storage**: PostgreSQL 16 + PostGIS: new `deposits` tables; `viewings_viewingbooking` gains `hold_expires_at`, two statuses and a widened partial unique constraint.

**Testing**: pytest in the container (new `tests/test_deposits_*.py`; extended `test_viewings_*.py`, `test_privacy.py`, `test_seed_demo.py`). `flutter test` with an extended `FakeViewingsRepository` and a new `FakeDepositsRepository`; `flutter analyze` clean.

**Target Platform**: Linux containers (api plus the scheduler loop); Android 7.0+.

**Project Type**: mobile-app + API

**Performance Goals**: the booking request returns in < 1 s with the payment prompt sent after commit; automatic refunds requested within 1 minute of their trigger (SC-003, on commit); stale holds released within about 1 minute of expiry (scheduler every 60 s, and immediately on the next booking attempt for that slot).

**Constraints**: integer TSh only; each deposit settles exactly once under duplicate callbacks; no landlord alert before payment; refunds always to the paying number and wallet; only signed callbacks accepted; en and sw strings.

**Scale/Scope**: a few hundred bookings a week in the launch ward. Mobile: 1 sheet (pay), 2 screens (payment waiting, Deposits), changes to slot picker, My viewings, viewing detail and Settings.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How this plan complies | Status |
|-----------|------------------------|--------|
| I. Trust First | Booking and payment only for `Listing.verified`; "not as advertised" reports are recorded against the listing for staff review | PASS |
| II. Landlord Privacy | No landlord data added to tenant responses; landlord/caretaker messages carry no deposit details or tenant phone; the paying phone is masked in tenant responses and never shown to landlords. Privacy tests extended to deposit serializers. | PASS |
| III. Local-First | Money is `PositiveIntegerField` TSh everywhere, shown with `formatTsh`; en and sw for every screen and SMS; Dar es Salaam time; deposit lists paginated | PASS |
| IV. Small Vertical Phases | Model + API + admin + mobile + tests for the deposit only. Rent credit is recorded and shown, not consumed; checkout, disbursement and platform fees stay in Phase 5. | PASS |
| V. Test-Backed | pytest for the payment flow, callbacks (signature, idempotency, amount mismatch), hold expiry, every outcome, refunds, reversals, privacy; flutter tests for the pay sheet, waiting screen, deposit status and Deposits screen; quickstart walk-through | PASS |
| VI. Provider Abstraction | Mobile money behind `deposits.gateway` with console and locmem backends chosen by `MOBILE_MONEY_BACKEND`; the callback secret comes from `PAYMENT_CALLBACK_SECRET` in `.env` | PASS |

Post-design re-check (after data-model and contracts): PASS.

## Project Structure

### Documentation (this feature)

```text
specs/004-refundable-deposit/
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
docker-compose.yml                  # scheduler: every 60 s, + process_deposits
.env.example                        # + MOBILE_MONEY_BACKEND, PAYMENT_CALLBACK_SECRET
backend/
├── config/settings.py, urls.py     # deposits app + urls, new settings
├── deposits/                       # NEW app
│   ├── models.py                   # Deposit, PaymentAttempt, RentCredit, DepositSettings
│   ├── gateway.py                  # MobileMoneyBackend, Console…, Locmem…; get_backend()
│   ├── services.py                 # start_payment, apply_result, expire_holds, refund,
│   │                               # forfeit, credit, retry_refund, reverse, report_not_as_advertised
│   ├── serializers.py, views.py, urls.py   # /me/deposits/, /payments/callback/
│   ├── admin.py                    # deposits, attempts, settings; staff actions
│   └── management/commands/        # process_deposits, simulate_payment
├── viewings/
│   ├── models.py                   # + awaiting_payment/expired, hold_expires_at, constraint (+ migration)
│   ├── services.py                 # create_booking starts payment; outcomes call deposits.services
│   ├── messages.py                 # + refunded/forfeited/credited/payment_failed, confirmation mentions deposit
│   ├── serializers.py, views.py    # booking body: provider, payer_phone; MyViewing.deposit
│   └── admin.py                    # "Mark attended – taking the room"
├── listings/admin.py               # not-as-advertised count + filter
├── listings/management/commands/seed_demo.py   # deposits on demo bookings, --reset order
└── tests/
    ├── conftest.py                 # locmem mobile-money backend, callback-signing helper
    ├── test_deposits_payment.py, test_deposits_callback.py, test_deposits_outcomes.py
    ├── test_deposits_api.py, test_deposits_admin.py
    └── test_viewings_*.py, test_privacy.py, test_seed_demo.py (updated)
mobile/
├── lib/
│   ├── main.dart / router.dart     # /viewing/:id/pay, /deposits
│   ├── l10n/app_en.arb, app_sw.arb
│   └── features/
│       ├── viewings/               # models (+ Deposit summary), repository.book(provider, payerPhone),
│       │                           # pay_sheet.dart, payment_wait_screen.dart, deposit status chip
│       ├── deposits/               # NEW: models, deposits_repository, deposits_providers, deposits_screen
│       └── settings/settings_screen.dart   # "Deposits" tile
└── test/
    ├── helpers.dart                # FakeViewingsRepository (payment), FakeDepositsRepository, depositJson
    └── deposits_test.dart, viewings_test.dart (updated)
```

**Structure Decision**: The same mobile + API monorepo. The backend gets one new app, `deposits`, which depends on `accounts`, `listings` and `viewings`. Viewings services own every booking status change and call `deposits.services` for the money side. The one call the other way, `deposits.services.apply_result` settling a payment, reaches `viewings.services.payment_settled(booking, ok)` through a function-level import (R4). On mobile, payment UI sits inside `features/viewings` because it is part of booking; the Deposits history is its own feature linked from Settings.

## Complexity Tracking

No constitution violations to justify.
