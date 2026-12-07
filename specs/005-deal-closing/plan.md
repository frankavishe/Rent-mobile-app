# Implementation Plan: Deal Closing

**Branch**: `005-deal-closing` | **Date**: 2026-12-07 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/005-deal-closing/spec.md`

## Summary

A tenant who attended a viewing taps "Take this room" and a `Deal` is created in `requested`. Staff agree terms with the landlord by phone and issue an offer from the admin (R13). The offer snapshots rent × advance months, the commission from `DealSettings` (R10) and the tenant's rent credit on that listing (reserved, R9). It also renders a bilingual lease (R7). The tenant reads the lease and passes a NIDA check through an identity interface (R5). They sign with a lease-scoped SMS code (R6), then pay the total. Payment uses the Phase 4 mobile-money gateway, or bank transfer behind a new interface (R2). Results arrive at the existing signed callback (R3), and the platform holds the money.

Staff then collect the landlord's signature in the admin: they run a NIDA check, a code goes to the landlord's phone, and staff enter the code the landlord reads to them. That signature:
- locks the lease;
- marks the listing rented;
- withdraws other deals and cancels other bookings on that listing (R11);
- requests the landlord payout of rent × months through a payout interface (R4).

The deal is Closed once the payout is requested. A `process_deals` job (R8) expires unpaid offers, and cancels and refunds paid deals the landlord has not signed within 3 days. On mobile, a new `deals` feature adds the deal screen (offer → lease → sign → pay → status) and My home, and "Take this room" plugs into viewing detail (R15). See [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.13 (backend container), Dart 3.12 / Flutter 3.44 (mobile)

**Primary Dependencies**: The existing stack (Django 5.2, DRF, simplejwt, django-filter, GeoDjango; flutter_riverpod, dio, go_router, intl). There are no new dependencies. The lease is rendered with Django's template engine, and hashing uses `hashlib`.

**Storage**: PostgreSQL 16 + PostGIS.
- New `deals` tables.
- `deposits_rentcredit` gains `deal` and `used_at`.
- `accounts_otpcode.purpose` gains `lease`.

**Testing**:
- pytest in the container: new `tests/test_deals_*.py`; extended `test_privacy.py`, `test_deposits_*.py` (credit reservation, callback routing) and `test_seed_demo.py`.
- `flutter test` with a new `FakeDealsRepository`.
- `flutter analyze` must be clean.

**Target Platform**: Linux containers (api plus the scheduler loop); Android 7.0+.

**Project Type**: mobile-app + API

**Performance Goals**:
- The pay request returns in < 1 s.
- Landlord payout requested within 1 minute of the landlord's signature (SC-004; on commit).
- Overdue offers and signatures handled within about 1 minute (scheduler every 60 s).

**Constraints**:
- Integer TSh only.
- Every payment, credit and payout is applied exactly once under duplicate callbacks.
- Payment only after the tenant's signature.
- Money is held until the landlord signs.
- Signing codes are scoped to one lease.
- Landlord phone, NIDA number and payout account never reach tenants.
- All strings in en and sw.

**Scale/Scope**: tens of deals a month in the launch ward. Mobile: 2 screens (deal, My home), 2 sheets (NIDA + code, pay), plus changes to viewing detail, Settings and the router.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How this plan complies | Status |
|-----------|------------------------|--------|
| I. Trust First | Deals only on `Listing.verified` listings, and only for tenants who attended a viewing there. When the landlord signs, the listing becomes `rented`, which already removes it from every tenant queryset. | PASS |
| II. Landlord Privacy | The landlord's phone, NIDA number and payout account are never serialized for tenants. The landlord's name and the property address appear only in the lease text, shown only to the deal's own tenant from the offer onwards. The spec approves this as a narrow exception, needed so the tenant reads what they sign. Landlord messages carry no tenant phone or NIDA number. Privacy tests cover every deal serializer and the public lease page. | PASS (justified exception, see Complexity Tracking) |
| III. Local-First | Every amount is a `PositiveIntegerField` in TSh and percentages are rounded with integer arithmetic. The lease and all messages exist in sw and en. Dates are in Dar es Salaam time and the deal list is paginated. | PASS |
| IV. Small Vertical Phases | Model, API, admin, mobile and tests for deal closing only. Monthly rent collection, reminders, the 5% management fee and QR signs stay in Phase 6; add-ons in Phase 7. | PASS |
| V. Test-Backed | pytest covers offers, the commission maths, credit reservation and use, NIDA and OTP signing, payment and callbacks (signature, idempotency, mismatch), the landlord signing window, payouts and retries, closing side effects and privacy. Flutter tests cover the deal screen states, the sign and pay sheets and My home. There is a quickstart walk-through. | PASS |
| VI. Provider Abstraction | Mobile money reuses `deposits.gateway`. Bank transfer (`BANK_TRANSFER_BACKEND`), payouts (`PAYOUT_BACKEND`) and NIDA (`IDENTITY_BACKEND`) are new interfaces, each with a console and a locmem backend chosen by environment. | PASS |

Post-design re-check (after data-model and contracts): PASS.

## Project Structure

### Documentation (this feature)

```text
specs/005-deal-closing/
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
docker-compose.yml                  # scheduler loop + process_deals
.env.example                        # + BANK_TRANSFER_BACKEND, PAYOUT_BACKEND, IDENTITY_BACKEND,
                                    #   PLATFORM_BANK_* (account shown for bank transfer), PUBLIC_BASE_URL
backend/
├── config/settings.py, urls.py     # deals app + urls, /lease/<token>/ page, new settings
├── accounts/models.py              # OTPCode.Purpose + LEASE (+ migration)
├── deals/                          # NEW app
│   ├── models.py                   # Deal, DealPayment, Lease, LeaseSignature, LandlordPayoutAccount,
│   │                               # Payout, PayoutAttempt, DealSettings
│   ├── identity.py                 # IdentityBackend, Console…, Locmem…; name_matches()
│   ├── bank.py                     # BankTransferBackend, Console…, Locmem…
│   ├── payouts.py                  # PayoutBackend, Console…, Locmem…
│   ├── lease.py                    # render(deal, lang) from templates/deals/lease_{sw,en}.txt; terms_hash
│   ├── services.py                 # request_deal, issue_offer, start_tenant_signing, tenant_sign,
│   │                               # start_payment, apply_result, start_landlord_signing, landlord_sign,
│   │                               # send_payout, retry_payout, cancel_deal, process_deadlines,
│   │                               # mark_refunded_manually
│   ├── messages.py                 # sw/en tenant + landlord messages
│   ├── serializers.py, views.py, urls.py   # /me/deals/**, lease page
│   ├── admin.py                    # deals, payments, payouts, settings; issue-offer + landlord-sign views
│   ├── templates/deals/            # lease_sw.txt, lease_en.txt, lease_page.html, admin forms
│   └── management/commands/        # process_deals
├── deposits/
│   ├── models.py                   # RentCredit + deal, used_at (+ migration)
│   ├── services.py                 # available_credit(tenant, listing); void refuses reserved credits
│   ├── views.py                    # callback routes UnknownAttempt to deals.services.apply_result
│   └── management/commands/simulate_payment.py   # also finds deal and payout request ids
├── viewings/serializers.py         # MyViewing + can_take_room, deal_id
├── listings/admin.py               # LandlordPayoutAccount inline on Landlord
├── listings/management/commands/seed_demo.py   # payout account + an offered demo deal
└── tests/
    ├── conftest.py                 # locmem bank/payout/identity backends, deal fixtures
    ├── test_deals_offer.py, test_deals_sign.py, test_deals_pay.py
    ├── test_deals_payout_close.py, test_deals_api.py, test_deals_admin.py
    └── test_privacy.py, test_deposits_*.py, test_seed_demo.py (updated)
mobile/
├── lib/
│   ├── main.dart / router.dart     # /deal/:id, /deal/:id/pay, /my-home; viewingDetailActionProvider override
│   ├── l10n/app_en.arb, app_sw.arb
│   └── features/
│       ├── viewings/viewing_detail_screen.dart, viewings_providers.dart  # action slot + can_take_room
│       ├── deals/                  # NEW: models, deals_repository, deals_providers, deal_screen,
│       │                           # lease_view, sign_sheet, deal_pay_sheet, deal_payment_wait_screen,
│       │                           # my_home_screen, take_room_button
│       └── settings/settings_screen.dart   # "My home" tile
└── test/
    ├── helpers.dart                # FakeDealsRepository, dealJson
    └── deals_test.dart, viewings_test.dart (updated)
```

**Structure Decision**: The same mobile + API monorepo. The new `deals` app depends on `accounts`, `listings`, `viewings` and `deposits`. The only reverse links are:
- the payment callback view in `deposits` delegating unknown request ids to `deals.services.apply_result` through a function-level import;
- `viewings/serializers.py` reading `deal_id`/`can_take_room` through a function-level import.

On mobile, `features/deals` may import `features/viewings` (wallet chips and formatters). `viewings` reaches deals only through the `viewingDetailActionProvider` override in `main.dart`.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Landlord name and property address shown to a tenant (Principle II) | A tenant cannot sign a lease without seeing who and what they are signing for; a legal lease must name the parties and the premises. | Hiding them until after payment was rejected: the tenant would be signing a blank contract. The exposure is limited to the deal's own tenant, from the offer onwards, inside the lease text only; the phone, NIDA number and payout details stay private. |
