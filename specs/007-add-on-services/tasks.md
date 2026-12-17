---

description: "Task list for Phase 7: Add-on Services (Bill Pay, Moving Trucks, Rent-Split Financing)"
---

# Tasks: Add-on Services (Bill Pay, Moving Trucks, Rent-Split Financing)

**Input**: Design documents from `specs/007-add-on-services/`

**Prerequisites**: plan.md, spec.md, research.md (R1–R13), data-model.md, contracts/api.md, quickstart.md

**Tests**: Included. Constitution Principle V requires pytest coverage (contracts, permissions, privacy) and `flutter test`.

**Organization**: Grouped by user story, in priority order.
- **MVP**: US1, US2 and US7 (all P1): bill pay end to end, staff recovery, and the Services hub that reaches it.
- **Then**: US3 + US4 (P2, moving), then US5 + US6 (P3, financing). Each pair ships on its own.

## Milestones

Each milestone ends with its verification passing and its tasks marked `[X]`. The maintainer makes every commit and push.

| Milestone | Tasks | Deliverable | Verification |
|-----------|-------|-------------|--------------|
| M1 | T001–T016 | Apps, settings, NotificationLog change, callback list, process_addons shell, fixtures, mobile foundations | migrate, existing pytest green, `flutter analyze` |
| M2 | T017–T031 | US1 bill pay (lookup, pay, deliver, refund window, saved accounts, app) | pytest bills, `flutter test` |
| M3 | T032–T035 | US2 staff bill tools | pytest bills admin |
| M4 | T036–T039 | US7 Services hub | `flutter test` |
| M5 | T040–T055 | US3 moving request, quote, pay, cancel, app | pytest moving, `flutter test` |
| M6 | T056–T061 | US4 movers, completion payouts, staff tools | pytest moving payout/admin |
| M7 | T062–T080 | US5 financing (deals lender method + signals, lender interface, callback, app) | pytest financing + deals, `flutter test` |
| M8 | T081–T084 | US6 referral tracking | pytest financing admin |
| M9 | T085–T094 | Polish: seed, privacy sweep, docs, quickstart | full pytest, analyze, flutter test |

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: User story from spec.md (US1–US7)

---

## Phase 1: Setup

- [X] T001 Create Django apps `bills`, `moving`, `financing` (each with `__init__.py`, `apps.py`, `models.py`, `admin.py`, `services.py`, `messages.py`, `serializers.py`, `views.py`, `urls.py`, `migrations/__init__.py`) in `backend/bills/`, `backend/moving/`, `backend/financing/`; add them to `INSTALLED_APPS` in `backend/config/settings.py` (done for `bills`; `moving` and `financing` exist as stubs with `apps.py`, `services.process` and empty `urls.py`, and get their models, admin, serializers, views and messages in T044–T049 and T071–T076)
- [X] T002 Add settings `BILL_PAY_BACKEND` (default `bills.provider.ConsoleBillPayBackend`), `LENDER_BACKEND` (default `financing.lender.ConsoleLenderBackend`), `LENDER_CALLBACK_SECRET` (default `dev-lender-secret`) to `backend/config/settings.py` and `.env.example`
- [X] T003 Mount `bills.urls`, `moving.urls`, `financing.urls` under `/api/v1/` in `backend/config/urls.py`
- [X] T004 Add `python manage.py process_addons` to the scheduler loop in `docker-compose.yml`

---

## Phase 2: Foundational (blocks all stories)

- [X] T005 Make `NotificationLog.booking` nullable, add `subject = CharField(max_length=32, blank=True)` and the kinds `bill_delivered`, `bill_refunded`, `move_quoted`, `move_booked`, `move_job`, `move_cancelled`, `move_expired`, `mover_payout`, `finance_decided`, `finance_funded` (each ≤ 15 chars) in `backend/viewings/models.py` + migration (R10)
- [X] T006 Change `_deliver(booking, kind, role, phone, channel, lang, body, subject="")` to accept `booking=None` and store `subject`; keep `resend` working for logs without a booking; show `subject` in the NotificationLog admin list in `backend/viewings/services.py` and `backend/viewings/admin.py`
- [X] T007 Replace the nested fallbacks in `PaymentCallbackView.post` with an ordered tuple `PAYMENT_RESULT_HANDLERS` of handler module paths, starting with `deposits.services`, `deals.services`, `rent.services` (T024 appends `bills.services`, T046 appends `moving.services`), trying each `apply_result` and moving on on its `UnknownAttempt`; 404 when none match, in `backend/deposits/views.py` (R4)
- [X] T008 Confirm the reusable helpers and use them everywhere below instead of new copies: `rent.schedule.split_fee(amount_tsh, percent)` for every commission/fee split and `deposits.services.mask_phone(phone)` for every masked payer phone (no new module)
- [X] T009 Create `process_addons` command (function-level imports of each app's `process`, so `bills` does not import `moving`/`financing` at module level) calling `bills.services.process(now)`, `moving.services.process(now)`, `financing.services.process(now)` (each a no-op stub until its story), with `--now` ISO datetime allowed only when `DEBUG`, in `backend/bills/management/commands/process_addons.py` (R11)
- [X] T010 Extend the conftest autouse fixture to select `bills.provider.LocmemBillPayBackend` and `financing.lender.LocmemLenderBackend`, set `LENDER_CALLBACK_SECRET="test-lender-secret"` and reset both outboxes; add helper `post_lender_callback(client, body)` in `backend/tests/conftest.py`
- [X] T011 [P] Test that existing deposit/deal/rent callbacks still resolve through the new handler list and an unknown id is 404, in `backend/tests/test_deposits_callback_routing.py`
- [X] T012 [P] Test `_deliver(None, …, subject="bill:1")` logs a row with no booking and `resend` works, in `backend/tests/test_notification_log.py`
- [X] T013 Extract the map pin picker from `mobile/lib/features/landlord_request/request_screen.dart` into `mobile/lib/core/widgets/pin_picker.dart` (same behaviour; the request screen uses it)
- [X] T014 Add `dealPaymentExtraProvider = Provider<Widget Function(Deal)?>((ref) => null)` in `mobile/lib/features/deals/deals_providers.dart` and render it under the payment options in `mobile/lib/features/deals/deal_screen.dart` when not null
- [X] T015 [P] Add shared ARB keys (services title, wallet/total/fee labels, generic status labels `processing`, `refundInProgress`, `refunded`) to `mobile/lib/l10n/app_en.arb` and `mobile/lib/l10n/app_sw.arb`; run `flutter gen-l10n`
- [X] T016 Run `docker compose exec api python manage.py makemigrations && migrate`, full `pytest`, and `flutter analyze` (M1 gate)

---

## Phase 3: User Story 1 - Tenant buys a LUKU token or pays a DAWASA bill (P1) 🎯 MVP

**Goal**: Logged-in tenant looks up a meter/account, pays amount + fee by wallet, gets the token/receipt in app and by SMS, or a full refund.

**Independent Test**: quickstart §2 and §3.

### Tests for US1

- [X] T017 [P] [US1] Lookup tests: format validation (`invalid_number`; LUKU 11–13 digits, DAWASA 6–12), not found (404 `account_not_found`), provider down (503 `provider_unavailable`), DAWASA outstanding returned, in `backend/tests/test_bills_lookup.py`
- [X] T018 [P] [US1] Pay/deliver tests: amount rules (`amount_out_of_range`, `nothing_to_pay`), fee snapshot, total = amount + fee, collect via locmem gateway, approve → delivered with token + SMS logged with `subject="bill:<id>"`, duplicate approve → `duplicate` and one delivery, wrong amount → refund of received amount, declined → `payment_failed` and retry pay, gateway down → 503 and nothing saved, in `backend/tests/test_bills_pay.py`
- [X] T019 [P] [US1] Refund-window tests: delivery failure → `delivery_failed` with `refund_due_at`; `process` before due does nothing; after due → `refund_pending` + refund collect of total; refund success → `refunded` + SMS; never both delivered and refunded (retry delivery after refund started is refused), in `backend/tests/test_bills_refund.py`
- [X] T020 [P] [US1] API tests: auth required, only own purchases/accounts (404 for others), status mapping for tenant view (`processing`, `refund_in_progress`), token hidden until delivered, saved accounts CRUD with `limit_reached` (10) and `duplicate`, pagination, in `backend/tests/test_bills_api.py`

### Implementation for US1

- [X] T021 [US1] Models `BillSettings` (single row: `fee_tsh` default 500 range 0–5,000; `luku_min_tsh` 1,000; `luku_max_tsh` 500,000; `dawasa_min_tsh` 1,000; `delivery_retry_minutes` 10 ≥ 1), `SavedAccount` (unique user+kind+number), `BillPurchase` (fields and statuses exactly as data-model.md), `BillPayment` (one pending collect / one pending refund per purchase constraints) + migration in `backend/bills/models.py`
- [X] T022 [US1] `BillPayBackend` interface with `lookup(kind, number)` and `deliver(purchase)`, exceptions `AccountNotFound`, `ProviderUnavailable`, `DeliveryRejected`; `ConsoleBillPayBackend` (`0000…` not found, DAWASA outstanding 23,500, `…9999` fails first delivery attempt, 20-digit token, `DW-` receipt, logs `[BillPay …]`); `LocmemBillPayBackend` (`outbox`, `fail_next`, `not_found`, `outstanding`, `reset()`), `get_backend()` in `backend/bills/provider.py` (R2)
- [X] T023 [US1] sw/en templates `bill_delivered` (token + units or receipt, amount) and `bill_refunded` (total) in `backend/bills/messages.py`
- [X] T024 [US1] Append `bills.services` to `PAYMENT_RESULT_HANDLERS` in `backend/deposits/views.py`. Services `lookup`, `create_purchase` (re-lookup, amount rules, fee snapshot, create + collect in one transaction; gateway failure → `PaymentUnavailable`, nothing saved), `start_payment` (retry/replace rules, `REPLACEABLE_AFTER` 5 min), `apply_result` (raises `UnknownAttempt`; results `applied|duplicate|refunded`; exact total → `paid` then deliver on commit; wrong amount → refund received; refund results → `refunded`/`refund_failed`), `deliver` (row lock; increments `delivery_attempts` and records `delivery_error` on every try, logged as `[BillPay …]` for staff; success → `delivered` + SMS; failure → `delivery_failed`, `refund_due_at`), `process` (refund due failed deliveries; lock order purchase → payment) in `backend/bills/services.py` (R3, R4)
- [X] T025 [US1] Serializers (`BillPurchaseSerializer` with tenant status mapping and masked payer phone; `SavedAccountSerializer`; lookup/create/pay input serializers) in `backend/bills/serializers.py`
- [X] T026 [US1] Views + urls for `/me/bills/settings/`, `/me/bills/lookup/`, `/me/bills/purchases/` (list/create), `/me/bills/purchases/<id>/` and `/pay/`, `/me/bills/accounts/` (+ `<id>/` PATCH/DELETE); map service errors to the codes in contracts/api.md in `backend/bills/views.py` and `backend/bills/urls.py`
- [X] T027 [US1] Extend `simulate_payment` to find `BillPayment` request ids and print the purchase status in `backend/deposits/management/commands/simulate_payment.py`
- [X] T028 [P] [US1] Mobile models `BillPurchase`, `SavedAccount`, `BillLookup`, `BillSettings` and `BillsRepository` (dio calls per contract, `ApiException`) with providers `billsRepositoryProvider`, `billSettingsProvider`, `savedAccountsProvider`, `billPurchasesProvider` (paged), `billPurchasePollProvider` (3 s) in `mobile/lib/features/bills/models.dart`, `bills_repository.dart`, `bills_providers.dart`
- [X] T029 [US1] `BillPayScreen` (`/services/bills`): LUKU/DAWASA segmented control, saved account chips, number field + Look up (shows customer name / outstanding), amount field with min/max hint, fee and total, wallet chips from `features/viewings/wallets.dart` + phone, Pay → `/services/bills/:id`; "Save this meter" with nickname after a delivered purchase, in `mobile/lib/features/bills/bill_pay_screen.dart`
- [X] T030 [US1] `BillWaitScreen` (`/services/bills/:id`, polls until final; delivered shows token in large monospace groups of 4 with copy button, units/receipt; failed/refund states with messages) and `BillHistoryScreen` (`/services/bills/history`, paged) + routes in `mobile/lib/features/bills/bill_wait_screen.dart`, `bill_history_screen.dart`, `mobile/lib/router.dart`; all strings in both ARB files
- [X] T031 [P] [US1] Widget tests with `FakeBillsRepository` (+ `billPurchaseJson`, `savedAccountJson` in `mobile/test/helpers.dart`): lookup error, amount out of range disables Pay, totals, wait screen shows token on settle, refund state, history list, in `mobile/test/bills_test.dart` (use `pump(duration)` on the wait screen)

---

## Phase 4: User Story 2 - Staff fix a failed bill payment (P1)

**Goal**: Staff see and recover failed deliveries and refunds.

**Independent Test**: spec US2 Independent Test; quickstart §2 step 4.

- [X] T032 [P] [US2] Admin tests: list filters, "Retry delivery" only for `delivery_failed` before refund (success → delivered, no refund), "Retry refund" only for `refund_failed`, "Record manual refund" requires a reference and records who/when, refusals for other states, in `backend/tests/test_bills_admin.py`
- [X] T033 [US2] Services `retry_delivery(purchase, staff)`, `retry_refund(purchase, staff)`, `record_manual_refund(purchase, staff, reference)` with `ActionRefused(detail)` in `backend/bills/services.py`
- [X] T034 [US2] Admin: `BillPurchase` (filters kind/status, read-only fields, inline payments, the three actions with a reason/reference form), `SavedAccount` read-only, `BillSettings` single-row admin in `backend/bills/admin.py`
- [X] T035 [US2] Run `pytest tests/test_bills_*.py` (M2–M3 gate)

---

## Phase 5: User Story 7 - Tenant finds the services in the app (P1)

**Goal**: A Services hub reachable from Settings and My home.

**Independent Test**: spec US7 Independent Test.

- [X] T036 [US7] `ServicesScreen` (`/services`): Bill pay and Moving tiles with a one-line description each, links to bill history and my moves; tapping while logged out does `context.push<bool>('/login')` first, in `mobile/lib/features/services/services_screen.dart` and route in `mobile/lib/router.dart` (Moving tile hidden until US3 routes exist — do not stub it)
- [X] T037 [US7] Add a "Services" ListTile to `mobile/lib/features/settings/settings_screen.dart` and a Services button on `mobile/lib/features/deals/my_home_screen.dart`
- [X] T038 [P] [US7] Widget tests: hub opens from Settings and My home, logged-out tap goes to login, Swahili and English labels, in `mobile/test/services_test.dart`
- [X] T039 [US7] Run `flutter analyze` and `flutter test` (M4 gate)

---

## Phase 6: User Story 3 - Tenant books a moving truck (P2)

**Goal**: Request → staff quote → tenant pays → mover job sheet; tenant cancel rules.

**Independent Test**: quickstart §4 steps 1–3, 5, 6 and §5.

### Tests for US3

- [X] T040 [P] [US3] Request tests: date range (tomorrow … +`max_days_ahead`, `invalid_date`), window/size/helpers validation, destination defaults from the newest closed deal only (other tenants' deals ignored; `null` without one), defaults response has no listing/landlord fields, in `backend/tests/test_moving_request.py`
- [X] T041 [P] [US3] Quote + pay tests: `send_quote` snapshots price, commission %, commission and mover share (half-up, sum = price), expiry = min(quoted_at + window, window start), only active movers with the size; pay → collect; approve → `booked`, tenant confirmation and mover `move_job` SMS (contains map links, window, helpers, tenant first name + phone; no landlord name/phone); duplicate → once; wrong amount → refund; re-quote closes a pending collect, in `backend/tests/test_moving_quote_pay.py`
- [X] T042 [P] [US3] Expiry/cancel tests: `process` expires unpaid quotes (tenant told), late approval after expiry refunded, tenant withdraw of unpaid request, tenant cancel ≥ 24 h before window → refund, < 24 h → `too_late`, staff cancel with reason → refund + tenant and mover told, in `backend/tests/test_moving_cancel.py`
- [X] T043 [P] [US3] API tests: own moves only, `mover` null until booked, no commission/payout fields, `can_pay`/`can_cancel` flags, pagination, in `backend/tests/test_moving_api.py`

### Implementation for US3

- [X] T044 [US3] Models `MovingSettings` (single row: `commission_percent` 10 range 0–30, `offer_window_hours` 24 ≥ 1, `cancel_cutoff_hours` 24, `max_days_ahead` 30, `max_helpers` 4), `MoverPartner` (`sizes` ArrayField subset of `kirikuu|canter`, wallet provider + phone, E.164 in `clean()`), `MoveRequest` (fields/statuses per data-model.md; `window_start`/`window_end` properties in EAT), `MovePayment` (one pending collect / refund per move) + migration in `backend/moving/models.py`
- [X] T045 [US3] sw/en templates `move_quoted`, `move_booked` (tenant, with mover name/phone), `move_job` (mover, Swahili, Google Maps links for both points), `move_cancelled` (tenant + mover variants), `move_expired` in `backend/moving/messages.py`
- [X] T046 [US3] Append `moving.services` to `PAYMENT_RESULT_HANDLERS` in `backend/deposits/views.py`. Services `defaults_for(user)`, `create_request`, `send_quote(move, staff, mover, price_tsh)`, `start_payment`, `apply_result` (`UnknownAttempt`; late rule as in deals), `withdraw_by_tenant`, `cancel_by_tenant`, `cancel_by_staff(move, staff, reason)`, `process` (expire quotes) in `backend/moving/services.py` (R6)
- [X] T047 [US3] Serializers (`MoveSerializer` per contract with point dicts, `window_start/end`, `can_pay`, `can_cancel`, masked payment phone; create/pay input) in `backend/moving/serializers.py`
- [X] T048 [US3] Views + urls `/me/moves/defaults/`, `/me/moves/` (list/create), `/me/moves/<id>/`, `/pay/`, `/cancel/` with error codes from contracts/api.md in `backend/moving/views.py`, `backend/moving/urls.py`
- [X] T049 [US3] Admin minimum for the story: `MoveRequest` list/filters and a "Send quote" view (mover choices filtered to active + size; price), "Cancel move" action with reason form; `MoverPartner` and `MovingSettings` admins in `backend/moving/admin.py`
- [X] T050 [US3] Extend `simulate_payment` for `MovePayment` in `backend/deposits/management/commands/simulate_payment.py`
- [X] T051 [P] [US3] Mobile models + `MovingRepository` + providers (`moveDefaultsProvider`, `movesProvider` paged, `movePollProvider` 3 s) in `mobile/lib/features/moving/models.dart`, `moving_repository.dart`, `moving_providers.dart`
- [X] T052 [US3] `MoveRequestScreen` (`/services/moves/new`): size cards (Kirikuu / Canter with short descriptions), date picker (tomorrow…+30), window chips, pickup and destination via `core/widgets/pin_picker.dart` (destination pre-filled from defaults), notes, helpers stepper 0–4, submit, in `mobile/lib/features/moving/move_request_screen.dart`
- [X] T053 [US3] `MovesScreen` (`/services/moves`) and `MoveDetailScreen` (`/services/moves/:id`: status chip, details, quote with expiry countdown and Pay via wallet sheet, waiting state polling, booked with mover name and call button, cancel when `can_cancel`, withdraw when unpaid) + routes; enable the Moving tile in `ServicesScreen`, in `mobile/lib/features/moving/`, `mobile/lib/router.dart`, `mobile/lib/features/services/services_screen.dart`; strings in both ARB files (the mover row has a copy-number button rather than a dial button: the app has no `url_launcher` dependency yet)
- [X] T054 [P] [US3] Widget tests with `FakeMovingRepository` (+ `moveJson`): form validation and pre-filled destination, quote → pay → booked, cancel hidden within cut-off, expired state, in `mobile/test/moving_test.dart`
- [X] T055 [US3] Run `pytest tests/test_moving_*.py` and `flutter test` (M5 gate)

---

## Phase 7: User Story 4 - Staff run moves and partner movers (P2)

**Goal**: Completion pays the mover; staff tools and audit.

**Independent Test**: spec US4 Independent Test; quickstart §4 step 4.

- [X] T056 [P] [US4] Payout tests: `complete` only for `booked`, creates `MovePayout` of `mover_share_tsh` and one attempt via locmem payouts with the mover's wallet copied; success → `paid_out` + mover SMS; failure → `failed`, `retry_payout` makes a new attempt; never a second succeeded payout; changed default commission doesn't affect an existing quote; callback routing for `MovePayoutAttempt`, in `backend/tests/test_moving_payout.py`
- [X] T057 [US4] Models `MovePayout` (OneToOne move) and `MovePayoutAttempt` (field names as `deals.PayoutAttempt`; one pending per payout) + migration in `backend/moving/models.py`
- [X] T058 [US4] Services `complete(move, staff)`, `send_payout`, `retry_payout`, payout branch of `apply_result`, `mover_payout` message, in `backend/moving/services.py` and `backend/moving/messages.py`
- [X] T059 [US4] Admin: "Mark completed" and "Retry payout" actions, payments + payout attempts inlines, read-only snapshots (price, commission %, share), who/when/why fields; `MovePayoutAttempt` admin with retry and console-only simulate, in `backend/moving/admin.py`
- [X] T060 [US4] Extend `simulate_payment` for `MovePayoutAttempt` in `backend/deposits/management/commands/simulate_payment.py`
- [X] T061 [US4] Run `pytest tests/test_moving_*.py` (M6 gate)

---

## Phase 8: User Story 5 - Tenant splits their advance rent with a partner lender (P3)

**Goal**: Consented application → signed decision → accept → lender funds through the deal payment path.

**Independent Test**: quickstart §6 and §7.

### Tests for US5

- [X] T062 [P] [US5] Deals tests for the lender method: `start_lender_funding` requires `tenant_signed` and an open offer, creates a `lender` collect with no phone and no gateway call; exact approve → deal `paid` and `deal_paid` signal sent with the payment; wrong amount / late / deal not payable → a pending `lender` refund (not sent to the gateway); `mark_refunded_manually` accepts lender refunds; `cancel_deal` after lender funding refunds to the lender; `deal_ended` sent on cancel and on offer expiry; serializer `funded_by`/`lender_name`, in `backend/tests/test_deals_lender.py`
- [X] T063 [P] [US5] Apply tests: availability rules (inactive, other tenant's deal, wrong status, expired offer, already paid), `consent_required` (missing or stale `consent_version`), one open application per deal, consent record stored (text, language, time), lender payload contains only the listed fields (no landlord, no location, no deal reference), `lender_unavailable` saves nothing, in `backend/tests/test_financing_apply.py`
- [X] T064 [P] [US5] Callback tests: bad signature 403, unknown ref 404, approved without full plan 400, approve/decline applied once (`duplicate`), decision after withdraw → `ignored`, tenant told (`finance_decided`), in `backend/tests/test_financing_callback.py`
- [X] T065 [P] [US5] Funding tests: accept requires `approved` and tenant signed (`not_signed`), creates the lender collect and calls `request_funding` on commit; funding approve → application `funded`, `ReferralCommission` owed = half-up(amount × 3%), `finance_funded` message; tenant pays by wallet first → open application `withdrawn` and later lender funding refunded to lender; withdraw closes a pending lender collect; `process` expires `sent` after 48 h and closes applications whose deal expired; deal cancelled after funding → commission `voided`, in `backend/tests/test_financing_funding.py`
- [X] T066 [P] [US5] API tests: own deals only, `available` flag, application shape without commission/consent/NIDA, `can_accept`/`can_withdraw`, in `backend/tests/test_financing_api.py`

### Implementation for US5

- [X] T067 [US5] Add `DealPayment.Method.LENDER = "lender"` and `DealPayment.payer_name = CharField(max_length=80, blank=True)` (the lender's name on lender collects/refunds) + migration in `backend/deals/models.py`
- [X] T068 [US5] Create `deal_paid = Signal()` (args `deal`, `payment`) and `deal_ended = Signal()` (args `deal`, `status`) in `backend/deals/signals.py`; send `deal_paid` on commit from `_mark_paid` (pass the succeeded collect; `None` for a zero total) and `deal_ended` on commit from `cancel_deal` and `process_deadlines` expiry, in `backend/deals/services.py`
- [X] T069 [US5] In `backend/deals/services.py`: `start_lender_funding(deal, lender_name, now=None)` (sets `payer_name`; checks as `start_payment`; a pending lender collect is replaceable at any time; pending tenant wallet collect younger than 5 min → `PaymentInProgress`); `_refund` copies `payer_name` and leaves `lender` refunds pending (no gateway); `mark_refunded_manually` accepts `bank` and `lender`; `retry_refund` stays wallet-only (R7)
- [X] T070 [US5] Add `funded_by` (`tenant`/`lender`/`null`, from the succeeded collect's `method`) and `lender_name` (that collect's `payer_name`, `""` otherwise) to the tenant deal serializers in `backend/deals/serializers.py`; allow "Mark refunded manually" for lender refunds in `backend/deals/admin.py`
- [X] T071 [US5] Models `FinancingSettings` (single row: `active` False, `lender_name`, `commission_percent` 3 range 0–10, `decision_timeout_hours` 48, `consent_text_sw`/`consent_text_en` with `{lender}`), `FinancingApplication` (fields/statuses per data-model.md; one open per deal partial unique constraint), `ReferralCommission` + migration in `backend/financing/models.py`
- [X] T072 [US5] `LenderBackend` (`submit(application, payload) -> lender_ref`, `request_funding(application, request_id, amount_tsh)`), `LenderUnavailable`, `ConsoleLenderBackend` (logs `[Lender submit …]` / `[Lender funding request … request=<id>]`), `LocmemLenderBackend` (`submitted`, `funding_requests`, `fail_next`, `reset()`), `get_backend()` in `backend/financing/lender.py` (R8) (backend classes already written in M1 for the conftest fixture; check them against this task when US5 starts)
- [X] T073 [US5] sw/en templates `finance_decided` (approved with plan / declined) and `finance_funded`, every one stating the lender is not Digital Dalali, in `backend/financing/messages.py`
- [X] T074 [US5] Services `availability(deal, user)`, `consent_for(lang)` (text + sha256 version), `apply(deal, user, income_band, income_source, employer, consent_version, language)` (builds the minimal payload from user + tenant `LeaseSignature.verified_name` + masked NIDA), `apply_decision(ref, decision, plan, lender_ref, reason)`, `accept_offer(application, user)` (calls `deals.services.start_lender_funding`, links `funding_payment`, `request_funding` on commit), `withdraw`, `process(now)` in `backend/financing/services.py`
- [X] T075 [US5] Receivers for `deal_paid` (lender collect → application `funded` + `ReferralCommission`; other method → open applications `withdrawn`) and `deal_ended` (open → `withdrawn`/`expired`; owed commission → `voided`), connected in `FinancingConfig.ready()`, in `backend/financing/receivers.py` and `backend/financing/apps.py`
- [X] T076 [US5] Serializers, views and urls: `GET /me/deals/<id>/financing/`, `POST …/financing/apply/`, `POST /me/financing/<id>/accept/`, `/withdraw/`, `POST /financing/callback/` (HMAC with `LENDER_CALLBACK_SECRET` over the raw body, no JWT) in `backend/financing/serializers.py`, `views.py`, `urls.py`
- [X] T077 [US5] `simulate_lender <application_ref> approve|decline [--instalments 6]` (console backend or `--force`; builds a signed body and posts it through the same service) in `backend/financing/management/commands/simulate_lender.py`
- [X] T078 [P] [US5] Mobile models + `FinancingRepository` + `financingProvider(dealId)` in `mobile/lib/features/financing/models.dart`, `financing_repository.dart`, `financing_providers.dart`
- [X] T079 [US5] `FinancingPanel` (hidden unless `available` or an application exists; states: apply button, sent/waiting, approved plan card labelled as the lender's offer with Accept/Decline (Accept prompts to sign first when the deal is `offered`), accepted/waiting for funds, declined/expired with "pay normally" text, funded) and `financing_apply_sheet.dart` (income band, source, employer, consent text + checkbox; submit disabled until ticked); override `dealPaymentExtraProvider` in `mobile/lib/main.dart`; show "Paid by <lender>" on paid deals in `deal_screen.dart` from `funded_by`; strings in both ARB files
- [X] T080 [P] [US5] Widget tests with `FakeFinancingRepository` (+ `financingJson`): panel hidden when unavailable, consent checkbox gates submit, approved plan shows the not-the-lender disclaimer, accept on an `offered` deal asks to sign, funded state, in `mobile/test/financing_test.dart`

---

## Phase 9: User Story 6 - Staff track lender referrals (P3)

**Goal**: Staff see applications and settle referral commissions.

**Independent Test**: spec US6 Independent Test.

- [X] T081 [P] [US6] Admin tests: status filter, consent record visible read-only, "Mark commission received" requires a reference and records who/when, refused for voided, rate snapshot unaffected by settings change, in `backend/tests/test_financing_admin.py`
- [X] T082 [US6] Service `mark_commission_received(commission, staff, reference)` in `backend/financing/services.py`
- [X] T083 [US6] Admin: `FinancingApplication` (filters, read-only consent/plan/refs, inline commission), `ReferralCommission` with the action, `FinancingSettings` single-row admin in `backend/financing/admin.py`
- [X] T084 [US6] Run `pytest tests/test_financing_*.py tests/test_deals_*.py` and `flutter test` (M7–M8 gate)

---

## Phase 10: Polish & Cross-Cutting

- [x] T085 [P] Extend `backend/tests/test_privacy.py`: every bills/moving/financing serializer has no landlord fields, no listing id/location (move destination only as the request's own point), mover `move_job` SMS and lender submit payload contain no landlord data; deal serializers still hide landlord data with `funded_by`
- [x] T086 [P] Test `process_addons --now` runs all three processors and is idempotent, in `backend/tests/test_process_addons.py`
- [x] T087 Seed: `BillSettings`/`MovingSettings`/`FinancingSettings` (active, "Demo Lender", consent texts), two partner movers (Kirikuu; Kirikuu + Canter) with M-Pesa wallets, a saved LUKU meter "Nyumbani" for the demo tenant and a second offered deal (no credit) so quickstart §6.5 and §6.6 each have a deal; `--reset` deletes financing applications and commissions first; update `backend/tests/test_seed_demo.py`, in `backend/listings/management/commands/seed_demo.py`
- [x] T088 [P] l10n check: every new key exists in both ARB files (`mobile/test/l10n_test.dart` passes), `flutter gen-l10n` clean
- [x] T089 Update `specs/007-add-on-services/contracts/api.md` for any shape that changed during implementation
- [x] T090 Update `CLAUDE.md` architecture sections for `bills/`, `moving/`, `financing/`, the callback handler list, `NotificationLog.subject`, deals signals and lender method, mobile `features/services|bills|moving|financing`, new test fakes, and the phase status line
- [x] T091 Run full `docker compose run --rm api pytest`, `flutter analyze`, `flutter test`
- [x] T092 Walk through quickstart §2, §4, §6 (API + admin) and record results in quickstart.md ("Results (2026-12-17)")
- [x] T093 Walk through quickstart §3, §5, §7 on the emulator and record results in quickstart.md
- [x] T094 Run `/speckit-analyze` again and fix any drift between spec, plan, contracts and code (2026-12-17: no critical issues; F1/F2 text drift fixed; C1 = T093 still open)

---

## Dependencies

- Phase 1 → Phase 2 → all stories.
- US1 → US2 (US2 acts on purchases US1 creates). US7 needs US1's routes; its Moving tile is enabled in T053.
- US3 → US4 (completion needs booked moves).
- US5 → US6. US5 depends only on Phase 5 deals, not on US1–US4.
- Bills, moving and financing pairs are independent of each other after Phase 2 and can be built in any order or in parallel.
- Polish after the stories it touches.

## Parallel examples

- After T016: T017–T020 (bill tests) with T028 (mobile bill models); T040–T043 with T051 if a second person starts moving; T062–T066 with T078 for financing.
- Within US5: T067–T070 (deals changes) before T074–T076; T071–T073 can run alongside T067–T070.

## Implementation strategy

1. MVP: Phases 1–5 (T001–T039). Bill pay works end to end from the Services hub; stop and validate quickstart §2–§3.
2. Add moving (T040–T061); validate quickstart §4–§5.
3. Add financing (T062–T084); validate quickstart §6–§7.
4. Polish (T085–T094).
