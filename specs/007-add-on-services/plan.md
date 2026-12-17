# Implementation Plan: Add-on Services (Bill Pay, Moving Trucks, Rent-Split Financing)

**Branch**: `007-add-on-services` | **Date**: 2026-12-08 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/007-add-on-services/spec.md`

## Summary

Three tenant add-ons, each a new Django app plus a mobile feature folder, all reusing the Phase 4–6 money plumbing (R1).

**Bill pay (`bills`).** The tenant looks up a LUKU meter or DAWASA account through a new `BillPayBackend` interface (console + locmem fakes, R2) and pays amount + a flat fee through `deposits.gateway`. When the shared payment callback confirms the exact total, the purchase is delivered synchronously on commit (token/receipt in app and by SMS). A failed delivery waits up to 10 minutes for a staff "Retry delivery" and is then refunded in full by `process_addons` (R3). Saved meters/accounts are per-user.

**Moving (`moving`).** The tenant requests a Kirikuu or Canter move (date, fixed window, two map pins, helpers), with the destination pre-filled from their closed deal (R6). Staff quote it in the admin with a partner mover; the quote snapshots price, commission % and mover share and expires. The tenant pays by wallet; on success the mover gets an SMS job sheet and the tenant the mover's contact. "Mark completed" pays the mover share through `deals.payouts` (R5). Cancellation and expiry refund in full.

**Rent-split financing (`financing`).** On an offered deal, the tenant applies with explicit, stored consent (R9); a `LenderBackend` submits the consented data (R8). The lender's decision arrives on a new signed callback. When the tenant (who has signed the lease) accepts the plan, `deals` creates a deal collect with the new method `lender` and the lender funds it through the existing payment callback, so the deal becomes paid by the normal rules (R7). `deals` emits `deal_paid`/`deal_ended` signals; `financing` listens to record the referral commission, withdraw stale applications and void commissions. Lender refunds are completed by staff, like bank refunds.

**Shared.** The payment callback fallback chain is flattened to an ordered handler list and gains `bills` and `moving` (R4). `NotificationLog.booking` becomes nullable with a `subject` (R10). One `process_addons` scheduler command (R11). Mobile adds a Services hub, bill-pay and moving screens, and a financing panel plugged into the deal screen through a provider slot (R12).

See [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.13 (backend container), Dart 3.12 / Flutter 3.44 (mobile)

**Primary Dependencies**: The existing stack only (Django 5.2, DRF, simplejwt, django-filter, GeoDjango; flutter_riverpod, dio, go_router, intl, the map/pin picker already used in Phase 2). No new packages.

**Storage**: PostgreSQL 16 + PostGIS.
- New `bills` tables (`BillSettings`, `SavedAccount`, `BillPurchase`, `BillPayment`).
- New `moving` tables (`MovingSettings`, `MoverPartner`, `MoveRequest`, `MovePayment`, `MovePayout`, `MovePayoutAttempt`).
- New `financing` tables (`FinancingSettings`, `FinancingApplication`, `ReferralCommission`).
- `deals_dealpayment.method` gains `lender`; `viewings_notificationlog.booking` nullable + `subject` + new kinds.

**Testing**:
- pytest in the container: new `tests/test_bills_*.py`, `tests/test_moving_*.py`, `tests/test_financing_*.py`; updates to `test_privacy.py` (all add-on serializers, mover SMS, lender payload), `test_deposits_callback*.py` (new fallbacks), `test_deals_*` (lender method, signals) and `test_seed_demo.py`.
- `flutter test` with new `FakeBillsRepository`, `FakeMovingRepository`, `FakeFinancingRepository`.
- `flutter analyze` must be clean.

**Target Platform**: Linux containers (api + scheduler loop); Android 7.0+.

**Project Type**: mobile-app + API

**Performance Goals**:
- Lookup and purchase creation answer within the provider's latency + 300 ms; the wait screen sees `delivered` within one 3 s poll of the payment callback (SC-001).
- Expiries and refunds run within about 1 minute of becoming due (scheduler tick).

**Constraints**:
- Integer TSh only; fee/commission splits are half-up and always sum to the amount collected.
- Each purchase/move is collected once, delivered or paid out once, and never both delivered and refunded (SC-002, SC-004), even with duplicate callbacks.
- No landlord data and no listing exact location (except the tenant's own move destination) in any add-on response or message; nothing reaches the lender without stored consent (SC-005, SC-006).
- `deals` must not import `financing`; mobile `deals` must not import `financing`.
- All strings in en and sw.

**Scale/Scope**:
- Hundreds of bill purchases a month, tens of moves, a handful of financing applications in the launch wards.
- Mobile: 1 hub screen, 3 bill screens, 3 moving screens, 1 financing panel (+ form sheet), router and Settings/My home entries.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How this plan complies | Status |
|-----------|------------------------|--------|
| I. Trust First | No listing visibility changes. The move pre-fill reads only the caller's own `closed` deal. Financing is offered only on the caller's own deal in `offered`/`tenant_signed`. | PASS |
| II. Landlord Privacy | No add-on serializer, SMS job sheet or lender payload contains the landlord's name, phone, payout account, or a listing location (the move destination is the tenant's own point, copied onto the request without a listing id). Privacy tests cover every new serializer, the mover SMS and the lender payload. Lender-funded deals look identical to the landlord. | PASS |
| III. Local-First | Amounts are `PositiveIntegerField` TSh; splits use integer half-up. Windows, dates and expiries use Dar es Salaam time. Lists are paginated. All screens and messages are sw/en. | PASS |
| IV. Small Vertical Phases | Exactly the roadmap row 7 scope. Real providers, mover dispatch/tracking, platform lending, financing of monthly rent and landlord add-ons are out of scope and not stubbed in the UI. Financing only appears when `FinancingSettings.active`. | PASS |
| V. Test-Backed | pytest covers lookups, amount rules, collect/deliver/refund paths, duplicate and late callbacks, the retry window, quotes and expiry, cancellation cut-off, mover payouts, consent enforcement, signed lender callbacks, lender funding through the deal path, refunds to the lender, commission create/void/receive, signals, and privacy. Flutter tests cover each screen state. Quickstart walk-throughs per service. | PASS |
| VI. Provider Abstraction | New `BillPayBackend` (`BILL_PAY_BACKEND`) and `LenderBackend` (`LENDER_BACKEND`) interfaces with console and locmem implementations; mobile money (`deposits.gateway`), payouts (`deals.payouts`) and SMS (`viewings.messaging`) are reused. `LENDER_CALLBACK_SECRET` comes from the environment. | PASS |

Post-design re-check (after data-model and contracts): PASS.

## Project Structure

### Documentation (this feature)

```text
specs/007-add-on-services/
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
docker-compose.yml                  # scheduler loop + process_addons
.env.example                        # + BILL_PAY_BACKEND, LENDER_BACKEND, LENDER_CALLBACK_SECRET
backend/
├── config/settings.py, urls.py     # bills, moving, financing apps + urls
├── viewings/models.py, services.py # NotificationLog.booking nullable, subject, kinds; _deliver(booking=None, subject=)
├── deals/models.py                 # DealPayment.Method.LENDER (+ migration)
├── deals/signals.py                # NEW: deal_paid, deal_ended
├── deals/services.py               # start_lender_funding; _mark_paid/cancel/expiry send signals;
│                                   # lender refunds stay pending; mark_refunded_manually for bank+lender
├── deals/serializers.py            # funded_by, lender_name
├── deals/admin.py                  # "Mark refunded manually" for lender refunds
├── deposits/views.py               # ordered callback handler list: deposits, deals, rent, bills, moving
├── deposits/management/commands/simulate_payment.py   # + BillPayment, MovePayment, MovePayoutAttempt
├── bills/                          # NEW app
│   ├── models.py                   # BillSettings, SavedAccount, BillPurchase, BillPayment
│   ├── provider.py                 # BillPayBackend, Console…, Locmem…
│   ├── services.py                 # lookup, create_purchase, start_payment, apply_result, deliver,
│   │                               # retry_delivery, refund_due, retry_refund, record_manual_refund, process
│   ├── messages.py, serializers.py, views.py, urls.py, admin.py
├── moving/                         # NEW app
│   ├── models.py                   # MovingSettings, MoverPartner, MoveRequest, MovePayment, MovePayout(+Attempt)
│   ├── services.py                 # defaults_for, create_request, send_quote, start_payment, apply_result,
│   │                               # cancel_by_tenant, cancel_by_staff, complete, send_payout, retry_payout, process
│   ├── messages.py, serializers.py, views.py, urls.py, admin.py
├── financing/                      # NEW app
│   ├── models.py                   # FinancingSettings, FinancingApplication, ReferralCommission
│   ├── lender.py                   # LenderBackend, Console…, Locmem…
│   ├── services.py                 # availability, apply, apply_decision, accept_offer, withdraw,
│   │                               # mark_commission_received, process
│   ├── receivers.py                # deal_paid / deal_ended handlers (connected in apps.ready)
│   ├── messages.py, serializers.py, views.py, urls.py, admin.py
│   └── management/commands/simulate_lender.py
├── addons command                  # bills/management/commands/process_addons.py (calls all three)
├── listings/management/commands/seed_demo.py   # settings, movers, saved meter, financing on, second offered deal
└── tests/
    ├── conftest.py                 # locmem bill-pay + lender backends; fixtures: bill_purchase, paid_purchase,
    │                               # mover, quoted_move, booked_move, financing_on, application, approved_application
    ├── test_bills_lookup.py, test_bills_pay.py, test_bills_refund.py, test_bills_api.py, test_bills_admin.py
    ├── test_moving_request.py, test_moving_quote_pay.py, test_moving_cancel.py, test_moving_payout.py, test_moving_api.py
    ├── test_financing_apply.py, test_financing_callback.py, test_financing_funding.py, test_financing_api.py
    └── test_privacy.py, test_deposits_callback*.py, test_deals_*.py, test_seed_demo.py (updated)
mobile/
├── lib/
│   ├── router.dart                 # /services, /services/bills, /services/bills/history, /services/bills/:id,
│   │                               # /services/moves, /services/moves/new, /services/moves/:id
│   ├── main.dart                   # dealPaymentExtraProvider override → FinancingPanel
│   ├── core/widgets/pin_picker.dart   # extracted from landlord_request/request_screen.dart
│   ├── l10n/app_en.arb, app_sw.arb
│   └── features/
│       ├── services/               # NEW: services_screen
│       ├── bills/                  # NEW: models, bills_repository, bills_providers, bill_pay_screen,
│       │                           # bill_wait_screen, bill_history_screen
│       ├── moving/                 # NEW: models, moving_repository, moving_providers, move_request_screen,
│       │                           # moves_screen, move_detail_screen
│       ├── financing/              # NEW: models, financing_repository, financing_providers, financing_panel,
│       │                           # financing_apply_sheet
│       ├── deals/deal_screen.dart, deals_providers.dart   # dealPaymentExtraProvider slot; "funded by" line
│       └── settings/settings_screen.dart, deals/my_home_screen.dart   # Services entry
└── test/
    ├── helpers.dart                # FakeBillsRepository, FakeMovingRepository, FakeFinancingRepository,
    │                               # billPurchaseJson, moveJson, financingJson
    └── services_test.dart, bills_test.dart, moving_test.dart, financing_test.dart
```

**Structure Decision**: Same mobile + API monorepo with three new Django apps.
- `bills` and `moving` depend on `accounts`, `viewings`, `deposits` and `deals` (wallet list, payouts, split helper).
- `financing` depends on `accounts`, `viewings` and `deals`.
- Reverse links are only function-level imports in the shared payment callback and `simulate_payment`, and `deals` → `financing` goes through Django signals (no import). On mobile, the new features may import `features/deals` (wallet chips, formatters) and `features/viewings/wallets.dart`; `deals` hosts the financing panel through `dealPaymentExtraProvider`.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Two more fallbacks in the shared payment callback (flattened into an ordered list) | Providers allow one callback URL, and bill/move payments and mover payouts are new attempt tables with UUID ids. | A generic payment table: migrating Phase 4–6 tables mid-roadmap. Deeper nesting: unreadable. |
| Django signals from `deals` | Financing must react to deal payment and cancellation without `deals` importing `financing`. | A direct call from `deals` to `financing`: breaks the dependency direction and the "deals never imports later apps" rule kept since Phase 6. |
| `NotificationLog.booking` made nullable | Add-on messages are not about a viewing. | A second log table per app: staff would resend from several places. |
