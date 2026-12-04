---

description: "Task list for Phase 4: Refundable Commitment Deposit"
---

# Tasks: Refundable Commitment Deposit

**Input**: Design documents from `specs/004-refundable-deposit/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/api.md, quickstart.md

**Tests**: Included. Constitution Principle V requires pytest coverage (contracts, permissions, privacy) and `flutter test`.

**Organization**: Grouped by user story. US1 + US2 (P1) are the MVP; US3 and US4 (P2) complete the phase.

## Milestones

Each milestone ends with its verification passing and its tasks marked `[X]`. The maintainer makes every commit and push.

| Milestone | Tasks | Deliverable | Verification |
|-----------|-------|-------------|--------------|
| M1 | T001–T009 | App, settings, models + migrations, gateway, messages, fixtures, Phase 3 tests adapted | migrate, existing pytest green |
| M2 | T010–T022 | US1 pay-to-book API, callback, hold expiry, mobile pay flow | pytest payment/callback, `flutter test` |
| M3 | T023–T026 | US2 refund / forfeit / credit rules | pytest outcomes, `flutter test` |
| M4 | T027–T030 | US3 Deposits history | pytest deposits API + privacy, `flutter test` |
| M5 | T031–T035 | US4 staff tools in the admin | pytest admin |
| M6 | T036–T041 | Polish, seed, docs, quickstart | full pytest, analyze, flutter test |

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: User story from spec.md (US1–US4)

---

## Phase 1: Setup

- [X] T001 Create app `backend/deposits/` (`__init__.py`, `apps.py`, `urls.py`, `migrations/__init__.py`, `management/commands/__init__.py`). In `backend/config/settings.py` add `"deposits"` to `INSTALLED_APPS`, `MOBILE_MONEY_BACKEND=(str, "deposits.gateway.ConsoleMobileMoneyBackend")` to the `environ.Env(...)` defaults, and `MOBILE_MONEY_BACKEND = env("MOBILE_MONEY_BACKEND")`, `PAYMENT_CALLBACK_SECRET = env("PAYMENT_CALLBACK_SECRET", default="dev-secret")`. Mount `deposits.urls` under `api/v1/` in `backend/config/urls.py`. Add both variables to `.env.example`
- [X] T002 [P] Change the `scheduler` command in `docker-compose.yml` to `sh -c "while true; do python manage.py send_viewing_reminders; python manage.py process_deposits; sleep 60; done"` (research R5)

---

## Phase 2: Foundational (blocks all stories)

- [X] T003 Create models in `backend/deposits/models.py` per data-model.md, then generate the migration:
  - `Deposit`: `booking` OneToOne ViewingBooking PROTECT related `deposit`; `tenant` FK User PROTECT related `deposits`; `listing` FK Listing PROTECT related `deposits`; `amount_tsh` PositiveInteger "≥ 1"; `provider` "char(10): `mpesa`, `airtel`, `mixx`"; `payer_phone` char(16) E.164; `status` "char(16), indexed" with choices `awaiting_payment|payment_failed|held|refund_pending|refunded|refund_failed|forfeited|credited`; `needs_review`, `not_as_advertised` bool; `staff_note` "char(300) blank"; `held_at`, `settled_at` null; `settled_by` FK User null SET_NULL related `+`; timestamps. `UniqueConstraint(tenant, condition=Q(status="awaiting_payment"), name="one_pending_deposit_per_tenant")`; indexes `(tenant, created_at)` and `(status, created_at)`
  - `PaymentAttempt`: `deposit` FK CASCADE related `attempts`; `direction` "char(7): `collect`, `refund`"; `request_id` "UUID, unique, default uuid4"; `provider_ref` "char(64) blank"; `amount_tsh`; `received_amount_tsh` null; `status` "char(10): `pending`, `succeeded`, `failed`"; `error` char(300) blank; `duplicate_results` PositiveSmallInteger default 0; `created_at`, `resolved_at` null. `UniqueConstraint(deposit, condition=Q(direction="refund", status="pending"), name="one_pending_refund_per_deposit")`
  - `RentCredit`: `deposit` OneToOne PROTECT related `credit`; `tenant` FK related `rent_credits`; `listing` FK related `rent_credits`; `amount_tsh`; `created_at`; `voided_at` null; `voided_by` FK null SET_NULL; `void_reason` char(300) blank
  - `DepositSettings` singleton (`save()` forces pk=1, `current()` = `get_or_create(pk=1)[0]`, as `ViewingSettings` in `backend/viewings/models.py:140-175`): `amount_tsh` default 5000 "≥ 1", `payment_window_minutes` default 10 "≥ 1"
- [X] T004 In `backend/viewings/models.py`: add `AWAITING_PAYMENT="awaiting_payment"` and `EXPIRED="expired"` to `ViewingBooking.Status` and make `AWAITING_PAYMENT` the default; add `hold_expires_at = DateTimeField(null=True, blank=True)`; replace `one_confirmed_booking_per_slot` with `UniqueConstraint(fields=["listing", "starts_at"], condition=Q(status__in=["awaiting_payment", "confirmed"]), name="one_active_booking_per_slot")`; add `NotificationLog.Kind` values `payment_failed`, `refunded`, `forfeited`, `credited` (fit the existing max_length 15). Generate the viewings migration (existing rows keep their status)
- [X] T005 [P] Implement `backend/deposits/gateway.py` (research R1): `GatewayUnavailable`, `GatewayRejected`; `MobileMoneyBackend` with `collect(attempt) -> str | None` and `refund(attempt) -> str | None`; `ConsoleMobileMoneyBackend` logging `[MobileMoney collect|refund TSh {amount:,} {from|to} {phone} via {provider} request={request_id}]` on logger `dalali.mobilemoney` and returning None; `LocmemMobileMoneyBackend` with class-level `outbox: list[tuple[str, PaymentAttempt]]` and class-level `fail_next: bool` (raises `GatewayUnavailable` once, then resets); `get_backend()` = `import_string(settings.MOBILE_MONEY_BACKEND)()`; `is_console()`
- [X] T006 [P] Extend `backend/viewings/messages.py`: `format_tsh(n)` → `"TSh 5,000"`; templates (sw and en) for `payment_failed` (listing, day + time, not confirmed, no money taken), `refunded` (amount, wallet name, listing), `forfeited` (amount, listing, support contact), `credited` (amount, listing, counts toward rent); `confirmation` gains an optional deposit line ("Deposit of TSh 5,000 received." / Swahili equivalent) rendered when `render(..., amount_tsh=...)` is given; wallet display names `M-Pesa`, `Airtel Money`, `Mixx by Yas`
- [X] T007 Extend `backend/tests/conftest.py`: the autouse `_test_settings` fixture sets `MOBILE_MONEY_BACKEND` to `deposits.gateway.LocmemMobileMoneyBackend`, `PAYMENT_CALLBACK_SECRET="test-secret"`, clears `outbox` and resets `fail_next`. New helpers/fixtures: `sign_callback(body_bytes)` → hex HMAC-SHA256; `post_callback(client, payload, *, secret="test-secret")`; `book(named_client, listing, starts_at, provider="mpesa", payer_phone="+255754123456")`; `paid_booking` (books on `bookable_listing` and approves the collect attempt through `deposits.services.apply_result`)
- [X] T008 [P] Register a `DepositSettings` singleton admin in `backend/deposits/admin.py` (same pattern as `ViewingSettingsAdmin` in `backend/viewings/admin.py`)
- [X] T009 Adapt Phase 3 tests that book through the API or `create_booking` (`backend/tests/test_viewings_booking.py`, `test_viewings_my.py`, `test_viewings_notifications.py`, `test_viewings_reminders.py`, `test_viewings_admin.py`, `test_privacy.py`) to use the `paid_booking`/`book` helpers or create bookings with `status="confirmed"` directly, so they keep testing Phase 3 behaviour. Run migrations and the whole suite in the container; everything is green once US1 lands (mark done at the end of M2 if needed)

---

## Phase 3: User Story 1 - Tenant pays the deposit to secure a viewing (P1) 🎯 MVP

**Goal**: Booking a slot holds it and asks for payment; only a confirmed payment confirms the booking and alerts the landlord.

**Independent test**: With the locmem gateway, book a slot, approve the payment, and confirm the deposit is `held`, the booking `confirmed`, the landlord alert sent only then, and the slot no longer free.

- [X] T010 [US1] Implement in `backend/deposits/services.py`:
  - `start_payment(booking, provider, payer_phone, now)`: creates `Deposit` (`awaiting_payment`, `amount_tsh = DepositSettings.current().amount_tsh`) and a `collect` `PaymentAttempt`, then calls `gateway.get_backend().collect(attempt)` inside the caller's transaction; stores `provider_ref`; lets `GatewayUnavailable`/`GatewayRejected` propagate so the caller rolls back (research R4)
  - `apply_result(request_id, ok, *, provider_ref="", amount_tsh=None, error="", now=None)` → `"applied" | "duplicate"`: `select_for_update` on the attempt and its deposit; final attempt → increment `duplicate_results`, return `"duplicate"`; collect success with matching amount → deposit `held` (`held_at`), then `viewings.services.payment_settled(booking, ok=True)` (function-level import); collect success with a different amount → `needs_review=True`, refund the received amount, booking expired; collect failure → deposit `payment_failed`, `payment_settled(booking, ok=False)`; collect success on a deposit already `payment_failed` (late) → `held` then refund immediately (FR-007). Raises `UnknownAttempt` for an unknown id
  - `expire_holds(now=None)` → count: bookings `awaiting_payment` with `hold_expires_at <= now` → `expired`, deposits → `payment_failed`, tenant `payment_failed` SMS on commit; conditional updates so double runs are harmless
  - `mask_phone(phone)` → `"•••• " + last 3 digits`; `tenant_status(deposit)` mapping `refund_pending|refund_failed → refund_in_progress`
- [X] T011 [US1] Update `backend/viewings/services.py`:
  - a helper `_live(qs, now)` = confirmed, or awaiting_payment with `hold_expires_at > now`; use it in `free_slots` (taken slots), `is_free_slot`, the `SlotTaken`, overlap, `ListingAlreadyBooked` and `TooManyBookings` checks, and `_upcoming`
  - new errors `InvalidProvider` (`invalid_provider`), `InvalidPhone` (`invalid_phone`), `PaymentInProgress` (`payment_in_progress`), `PaymentUnavailable` (`payment_unavailable`)
  - `create_booking(tenant, listing, starts_at, provider, payer_phone, now=None)`: validates provider and normalises the phone (`accounts.phone.normalize_tz_phone`); inside the existing atomic block with the tenant lock, first expires stale holds on that slot and the tenant's own stale hold (via `deposits.services.expire_holds`-style conditional update), refuses `PaymentInProgress` if the tenant still has a live hold, creates the booking with `status=awaiting_payment`, `hold_expires_at = now + payment_window_minutes`, then calls `deposits.services.start_payment`; gateway errors → `PaymentUnavailable` (transaction rolled back). No `on_commit` notification here any more
  - `payment_settled(booking, ok)`: locks the booking; if `awaiting_payment` and ok → `confirmed`, `hold_expires_at=None`, `on_commit(_notify_booked)`; if not ok → `expired` and `on_commit` tenant `payment_failed` SMS; if the booking already left `awaiting_payment` and ok → tell `deposits.services` to refund (late payment)
  - `_notify_booked` passes `amount_tsh` to the confirmation when the booking has a deposit
  - `cancel_by_tenant` on `awaiting_payment` → `expired`, deposit `payment_failed`, no messages; `can_cancel` is true for `awaiting_payment`
- [X] T012 [US1] Update `backend/viewings/serializers.py` and `views.py`: `BookingCreateSerializer` gains `provider` (choice `mpesa|airtel|mixx`) and `payer_phone` (char); `MyViewingSerializer` gains `hold_expires_at` (only while `awaiting_payment`) and `deposit` (`{id, status: tenant_status, amount_tsh, provider, payer_phone_masked}` or null); `ViewingSlotsView` adds `deposit_amount_tsh` from `DepositSettings.current()`; `ERROR_STATUS` adds `invalid_provider: 400`, `invalid_phone: 400`, `payment_unavailable: 503`; the `upcoming` scope includes live `awaiting_payment` holds, `past` includes `expired`
- [X] T013 [US1] Implement `PaymentCallbackView` in `backend/deposits/views.py` and route `payments/callback/` in `backend/deposits/urls.py` (contracts/api.md): `AllowAny`, no authentication classes, CSRF-exempt, scoped throttle; verify `X-Dalali-Signature` with `hmac.compare_digest` over `request.body` → 403 `bad_signature`; validate body → 400 `invalid`; `UnknownAttempt` → 404 `not_found`; success → `{"result": "applied"|"duplicate"}`
- [X] T014 [US1] Add management commands in `backend/deposits/management/commands/`: `process_deposits.py` (calls `expire_holds`, prints "Expired N hold(s).") and `simulate_payment.py` (`request_id`, `approve|decline`, `--amount`; refuses unless `gateway.is_console()` or `--force`; calls `apply_result`)
- [X] T015 [P] [US1] Tests in `backend/tests/test_deposits_payment.py`: book → 201 `awaiting_payment` with deposit and one collect in the outbox, no landlord alert; slot not in `viewing-slots` while held; second booking → 409 `payment_in_progress`; approve → `confirmed`, deposit `held`, alert + confirmation with "TSh 5,000"; decline → `expired`, `payment_failed`, slot free, `payment_failed` SMS, no alert; `fail_next` → 503 `payment_unavailable` and no booking/deposit rows; `expire_holds` after the window → expired, and a later approve → refund attempt; a stale hold on the slot doesn't block a new booking; invalid provider/phone → 400; `DepositSettings` amount change applies to new bookings only; tenant cancel of an awaiting booking → expired with no money moved
- [X] T016 [P] [US1] Tests in `backend/tests/test_deposits_callback.py`: valid signed callback applies; wrong/missing signature → 403; repeated callback → `duplicate` and `duplicate_results == 1`; unknown `request_id` → 404; malformed body → 400; amount mismatch → `needs_review` and refund of the received amount; refund attempt callbacks handled the same way (after US2)
- [X] T017 [P] [US1] Mobile models in `mobile/lib/features/viewings/models.dart`: `ViewingStatus` gains `awaitingPayment` (`awaiting_payment`) and `expired`; `fromApi` falls back to `expired` instead of `confirmed`; new `DepositStatus` enum (`awaiting_payment`, `payment_failed`, `held`, `refund_in_progress`, `refunded`, `forfeited`, `credited`) and `WalletProvider` enum (`mpesa`, `airtel`, `mixx`); `DepositSummary` (`id, status, amountTsh, provider, payerPhoneMasked`); `MyViewing` gains `holdExpiresAt` (nullable) and `deposit` (nullable). `ViewingsRepository.slots` returns the days plus `depositAmountTsh` (e.g. a `SlotsResult` record; update `slotsProvider` and the slot picker accordingly)
- [X] T018 [US1] In `mobile/lib/features/viewings/viewings_repository.dart` change `book` to `book({required int listingId, required String startsAt, required WalletProvider provider, required String payerPhone})`; in `viewings_providers.dart` pass them through `BookViewingNotifier.book` and add `paymentStatusProvider` (autoDispose family that polls `viewing(id)` every 3 s while `awaitingPayment` and the screen is mounted)
- [X] T019 [P] [US1] Create `mobile/lib/features/viewings/wallets.dart` (`guessWallet(phone)`: 074/075/076 → mpesa, 068/069/078 → airtel, 065/067/071/077 → mixx, accepting `0…`, `255…` and `+255…`; `walletLabel`) and `pay_sheet.dart` (`showPaySheet(context, {amountTsh, phone})` → `(WalletProvider, String)?`: amount via `formatTsh`, one-line rules, wallet `ChoiceChip`s pre-selected by `guessWallet`, editable phone, keys `pay-wallet-<provider>`, `pay-phone`, `pay-submit`)
- [X] T020 [US1] Create `mobile/lib/features/viewings/payment_wait_screen.dart` and route `/viewing/:id/pay` in `mobile/lib/router.dart`: watches `paymentStatusProvider`, shows "Check your phone and enter your PIN" and a countdown to `holdExpiresAt`; `confirmed` → `pushReplacement('/viewing/<id>')`; `expired` → failure text and **Pick another time** (`pop`). In `slot_picker_screen.dart` `_book()`: open the pay sheet with the amount from the slots response (`deposit_amount_tsh`, parsed into the slots model in T017/T018), call `book`, then push `/viewing/<id>/pay`; map `payment_in_progress`, `payment_unavailable`, `invalid_phone` in `viewingErrorText` (`labels.dart`)
- [X] T021 [US1] Add the en/sw strings to `mobile/lib/l10n/app_en.arb` and `app_sw.arb` (pay sheet title, rules line, wallet labels, phone label, Pay button, waiting text, countdown, payment failed, pick another time, new error texts, statuses "Awaiting payment"/"Not paid"), then `flutter gen-l10n`
- [X] T022 [US1] Update `mobile/test/helpers.dart` (`FakeViewingsRepository.book` records provider and phone and returns an `awaiting_payment` viewing with a deposit; a `settle(id, {bool ok})` helper flips it; `viewingJson` gains `deposit`/`holdExpiresAt` params) and add `mobile/test/viewings_payment_test.dart`: pay sheet pre-selects the wallet from the phone prefix; submit books with the chosen wallet; waiting screen moves to detail on confirm and shows the retry button on expiry; error snackbars; unknown status parses as expired

---

## Phase 4: User Story 2 - Refund, forfeit or credit by clear rules (P1)

**Goal**: Each held deposit ends in exactly one outcome driven by the booking's outcome.

**Independent test**: Drive held deposits through tenant cancel, staff cancel, no-show, attended and attended-taking-the-room and confirm the deposit state, the gateway refund request and the tenant SMS for each.

- [X] T023 [US2] Implement in `backend/deposits/services.py`: `refund(deposit, reason="", by=None)` (→ `refund_pending`, new `refund` attempt for the full `amount_tsh` to `payer_phone`/`provider`, gateway call on commit; `GatewayUnavailable` on commit marks the attempt failed → `refund_failed`); `forfeit(deposit, by)` (→ `forfeited`, `settled_at/by`, `forfeited` SMS on commit); `credit(deposit, by)` (→ `credited`, creates `RentCredit`, `credited` SMS on commit); `apply_result` for refund attempts (→ `refunded` + `refunded` SMS, or `refund_failed`). Each refuses a deposit not in `held` (raise `DepositActionRefused`); tenant SMS go through `viewings.services._deliver` with the booking
- [X] T024 [US2] Wire outcomes into `backend/viewings/services.py` (research R6): `cancel_by_tenant` on confirmed → `refund`; `cancel_by_staff` → `refund`; `mark_attended(booking, staff, now=None, *, taking_room=False)` → `refund` or `credit`; `mark_no_show` → `forfeit`. Skip when `booking.deposit` doesn't exist (pre-Phase-4 bookings)
- [X] T025 [P] [US2] Tests in `backend/tests/test_deposits_outcomes.py`: each booking event → expected deposit status, refund attempt in the outbox (amount, phone, provider) and SMS kind; refund approve → `refunded` + SMS; refund decline → `refund_failed` and the tenant sees `refund_in_progress`; outcomes are final (a second outcome raises); a legacy booking without a deposit still cancels/marks as in Phase 3; landlord/caretaker messages never mention the deposit (FR-024)
- [X] T026 [US2] Mobile: a `DepositStatusChip` in `mobile/lib/features/viewings/labels.dart`, shown on `ViewingTile` (`my_viewings_screen.dart`) and `viewing_detail_screen.dart`; detail also shows "Deposit held: TSh 5,000" and the rule that applies now (cancel for a full refund while `canCancel`, else attend to get it back). Add the en/sw strings and widget tests in `mobile/test/viewings_payment_test.dart`

---

## Phase 5: User Story 3 - Tenant sees deposit status and history (P2)

**Goal**: A Deposits screen lists every deposit and the rent-credit total.

**Independent test**: With deposits in each state for one tenant, the Deposits screen and My viewings show the right status and amount in sw and en, and another tenant's deposits are never shown.

- [X] T027 [US3] Add `DepositSerializer` in `backend/deposits/serializers.py` (`id, status (tenant label), amount_tsh, provider, payer_phone_masked, created_at, settled_at, viewing {id, starts_at, status}, listing {id, title, neighborhood}`) and views `GET me/deposits/` (paginated, newest first, response adds `credit_total_tsh` = sum of the tenant's non-voided `RentCredit`) and `GET me/deposits/<pk>/` (404 unless the caller's) in `backend/deposits/views.py` / `urls.py`
- [X] T028 [P] [US3] Tests in `backend/tests/test_deposits_api.py` (auth required, own only, ordering, credit total excludes voided, pagination) and extend `backend/tests/test_privacy.py`: no deposit or MyViewing response contains the full payer phone, `provider_ref`, attempts, `staff_note`, `needs_review`, landlord or caretaker data
- [X] T029 [US3] Create `mobile/lib/features/deposits/` (`models.dart`, `deposits_repository.dart` with provider, `deposits_providers.dart` with a paging `DepositsNotifier`, `deposits_screen.dart` with a credit-total header and list, key `deposits-list`), route `/deposits` in `mobile/lib/router.dart`, a logged-in-only `ListTile` with key `settings-deposits` in `mobile/lib/features/settings/settings_screen.dart`, and en/sw strings
- [X] T030 [P] [US3] Add `FakeDepositsRepository` and `depositJson` to `mobile/test/helpers.dart` and `mobile/test/deposits_test.dart`: list, statuses, credit total, empty state, Settings tile only when logged in

---

## Phase 6: User Story 4 - Staff oversee and resolve deposits (P2)

**Goal**: Staff record outcomes, retry refunds, reverse forfeits/credits and report "not as advertised".

**Independent test**: In the admin, mark an attended booking "taking the room", report another as not as advertised, retry a failed refund and reverse a forfeit; each records who and when.

- [X] T031 [US4] Implement in `backend/deposits/services.py`: `retry_refund(deposit, staff)` (only `refund_failed`); `reverse(deposit, staff, reason)` (only `forfeited`/`credited`; voids the credit with `voided_at/by/void_reason`; then `refund`); `report_not_as_advertised(deposit, staff, note)` (sets the flag and `staff_note`; `held`/`forfeited`/`credited` → refund as above; otherwise flag only). All record `settled_by`
- [X] T032 [US4] `DepositAdmin` and `PaymentAttemptAdmin` in `backend/deposits/admin.py`: read-only, no add/delete; list filters status, provider, `needs_review`, `not_as_advertised`, created date; `PaymentAttempt` inline; actions retry refund, reverse to refund and not as advertised (the last two via `scouting.admin.reason_action`); `PaymentAttemptAdmin` actions "Simulate approve"/"Simulate decline" available only when `gateway.is_console()`
- [X] T033 [US4] In `backend/viewings/admin.py`: add action "Mark attended – taking the room" (`mark_attended(..., taking_room=True)`), surface `DepositActionRefused` via `message_user`, and add a "Deposit" column (tenant status) to `ViewingBookingAdmin`
- [X] T034 [P] [US4] In `backend/listings/admin.py`: a "Not-as-advertised reports" column (annotated count of `deposits__not_as_advertised=True`) and a list filter "Has not-as-advertised reports"
- [X] T035 [P] [US4] Tests in `backend/tests/test_deposits_admin.py`: each action's effect and refusal messages; who/when recorded; simulate actions hidden with the locmem backend and working with the console one; listing column counts; booking admin action credits

---

## Phase 7: Polish & Cross-Cutting

- [X] T036 Extend `backend/listings/management/commands/seed_demo.py`: `--reset` deletes rent credits, payment attempts and deposits before bookings; seed one demo tenant booking with a held deposit and one credited deposit. Update `backend/tests/test_seed_demo.py`
- [X] T037 [P] Update `CLAUDE.md` (the `deposits` app, gateway and callback, `process_deposits`/`simulate_payment`, booking `awaiting_payment`/`expired`, the mobile pay flow and Deposits feature, test helpers, and the Phase 4 status line)
- [X] T038 Run the full backend suite: `docker compose run --rm api pytest`
- [X] T039 Run `flutter analyze` (clean) and `flutter test` (all pass) in `mobile/`
- [X] T040 Run quickstart.md sections 1–3 (API and admin) and record the results in quickstart.md; section 4 (the emulator walk-through) is done by the maintainer
- [ ] T041 Maintainer: run the quickstart.md section 4 emulator walk-through

---

## Dependencies

- Setup (T001–T002) → Foundational (T003–T009) → stories.
- US1 (T010–T022) is needed by US2–US4, because deposits only exist once booking takes payment.
- US2 (T023–T026) needs US1. T016's refund-callback cases need T023.
- US3 (T027–T030) needs US1; its statuses are richer once US2 is in.
- US4 (T031–T035) needs US2 (`refund`, `forfeit`, `credit`).
- Polish comes after all stories.

## Parallel examples

- Foundational: T005, T006 and T008 together after T003–T004.
- US1: T015, T016, T017 and T019 together once T010–T014 are in place (tests and mobile models don't touch backend services).
- US3: T028 and T030 together after T027 and T029.
- US4: T034 and T035 alongside T032–T033.

## Implementation strategy

MVP = M1–M3 (US1 + US2): bookings require a paid deposit and every deposit ends by a clear rule. Then US3 (tenant history) and US4 (staff tools), then polish. Each milestone is verified before the next.
