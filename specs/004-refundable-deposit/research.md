# Research: Refundable Commitment Deposit

All open questions from the Technical Context are resolved below. The spec's three clarifications (one deposit per booking; Attended refunds unless "taking the room"; forfeits kept by the platform) are in spec.md.

## R1. Mobile-money gateway
- **Decision**: `deposits/gateway.py` defines `MobileMoneyBackend` with `collect(attempt) -> str | None` and `refund(attempt) -> str | None`. Each takes a `PaymentAttempt` (provider, phone, amount, `request_id`) and returns the provider's reference, or raises `GatewayUnavailable` / `GatewayRejected`. Outcomes always arrive later, through `services.apply_result`. The backend class is chosen by `MOBILE_MONEY_BACKEND` (env):
  - `ConsoleMobileMoneyBackend` (dev default) logs `[MobileMoney collect TSh 5,000 from +255… via mpesa request=…]` and leaves the attempt pending. Developers settle it with `python manage.py simulate_payment <request_id> approve|decline`, or with the admin action "Simulate approve/decline" on pending attempts (shown only while the console backend is active).
  - `LocmemMobileMoneyBackend` (tests) appends to a module-level `outbox`; tests settle attempts by calling `apply_result` directly or by posting a signed callback. A `fail_next` switch lets tests simulate the provider being down.
- **Rationale**: Constitution VI. It is the same shape as `accounts.sms` and `viewings.messaging` (backend class from a setting, console + locmem fakes, autouse fixture in `tests/conftest.py`). One interface covers the three wallets because each real provider (M-Pesa, Airtel Money, Mixx by Yas) offers the same two operations: a push collection and a B2C payout. A real adapter later is one class per provider, dispatched on `attempt.provider`.
- **Alternatives**: An aggregator SDK now (e.g. a Tanzanian payment aggregator), rejected: no real provider is needed to run the quickstart, and the choice of aggregator is a business decision for go-live.

## R2. Provider callbacks
- **Decision**: `POST /api/v1/payments/callback/` (no JWT, CSRF-exempt, throttled) takes `{"request_id", "provider_ref", "status": "succeeded|failed", "amount_tsh", "error"}`. It is accepted only with header `X-Dalali-Signature: <hex HMAC-SHA256 of the raw body with PAYMENT_CALLBACK_SECRET>` (constant-time compare); otherwise 403 `bad_signature`. It calls `services.apply_result`, which locks the attempt row and does nothing if the attempt is already final (the repeat is logged on the attempt's `duplicate_results` counter). Unknown `request_id` → 404. The response is always small JSON so providers stop retrying.
- **Rationale**: FR-008 and FR-025. Our own `request_id` (a UUID we generate) is the idempotency key, so it works whether or not the provider echoes its own reference. Real adapters will verify the provider's native signature and translate to this payload, or call `apply_result` in-process.
- **Alternatives**: Polling providers for status, rejected as the primary path (slower and costlier); kept as a possible later addition to `process_deposits`.

## R3. Holding the slot while the tenant pays
- **Decision**: `ViewingBooking` gains statuses `awaiting_payment` (initial for new bookings) and `expired` (terminal: never paid), and a nullable `hold_expires_at`. The partial unique constraint becomes `one_active_booking_per_slot` on `(listing, starts_at)` where `status IN ('awaiting_payment', 'confirmed')`. `free_slots` and the tenant rules (overlap, same listing, max upcoming) count a hold as taken while `hold_expires_at > now`. Before inserting, `create_booking` expires any stale hold on that exact slot, and the tenant's own stale hold (which would otherwise trip `one_pending_deposit_per_tenant`), in the same transaction, so a lapsed hold never blocks the constraint for long.
- **Rationale**: The database keeps the one-booking-per-slot guarantee from Phase 3 (R2 there) across both live states. Expiring stale holds lazily at booking time means correctness doesn't depend on the scheduler; the scheduler only tidies up.
- **Alternatives**: A separate `SlotHold` table, rejected: two sources of truth for slot occupancy and a harder constraint. Confirming first and charging after, rejected: the landlord would be alerted for bookings that never pay (SC-004).

## R4. Booking and payment flow
- **Decision**:
  1. `POST /viewings/` with `provider` and `payer_phone`. `create_booking` (atomic, tenant row locked as in Phase 3) runs the Phase 3 checks, then refuses `payment_in_progress` if the tenant already has a live `awaiting_payment` booking, creates the booking (`awaiting_payment`, `hold_expires_at = now + payment_window`), a `Deposit` (`awaiting_payment`, amount from `DepositSettings.current()`), and a `collect` attempt. On commit it calls `gateway.collect`. If that raises `GatewayUnavailable`, the request fails with 503 `payment_unavailable` and the booking/deposit are rolled back: the collect call is made inside the transaction *after* all rows are written and before commit, so a provider outage leaves nothing behind (exception to "send on commit", justified because nothing has been promised yet).
  2. `apply_result(request_id, ok, provider_ref, amount_tsh, error)` locks the attempt and its deposit. On success with `amount_tsh == attempt.amount_tsh`: deposit → `held`; then `viewings.services.payment_settled(booking, ok=True)` confirms the booking and sends the Phase 3 alert and confirmation on commit. If the booking is no longer `awaiting_payment` (expired or cancelled meanwhile), the deposit goes `held` and is refunded at once (FR-007). On failure or amount mismatch: deposit → `payment_failed` (mismatch also sets `needs_review`), booking → `expired`, tenant gets a `payment_failed` SMS, no landlord message. A mismatched amount that was actually received is refunded.
  3. The app polls `GET /me/viewings/{id}/` until the status leaves `awaiting_payment`.
- **Rationale**: Making the collect call before commit is the only way to answer "payment service unavailable" synchronously (spec edge case) without leaving orphan holds. All later steps run after commit, as in Phase 3, so a slow provider callback never blocks a request.
- **Alternatives**: Calling `collect` after commit and expiring the booking if it raises, rejected: the tenant briefly sees a held slot that was never chargeable, and the error comes back as a poll result instead of the immediate response.

## R5. Expiring holds and housekeeping
- **Decision**: `services.expire_holds(now)` marks bookings `awaiting_payment` with `hold_expires_at <= now` as `expired` and their deposits `payment_failed` (with the pending collect attempt left pending; a late success is refunded by R4). The command `process_deposits` calls it. The compose `scheduler` loop becomes `while true; do python manage.py send_viewing_reminders; python manage.py process_deposits; sleep 60; done`.
- **Rationale**: The 10-minute window needs finer than 5-minute granularity for the My viewings state to be truthful. Both commands are idempotent (conditional updates), so running reminders every minute is harmless.
- **Alternatives**: Celery beat, rejected again (Phase 3 R5) for one more periodic job.

## R6. Deposit outcomes driven by booking outcomes
- **Decision**: Phase 3 services keep owning booking statuses and call `deposits.services` inside the same transaction; gateway refund calls happen on commit.

  | Booking event (viewings.services) | Deposit result |
  |---|---|
  | `cancel_by_tenant` on `confirmed` (only possible before the cut-off) | refund |
  | `cancel_by_tenant` on `awaiting_payment` | booking `expired`, deposit `payment_failed`; nothing charged (late success refunded) |
  | `cancel_by_staff` | refund |
  | `mark_attended(booking, staff, taking_room=False)` | refund |
  | `mark_attended(booking, staff, taking_room=True)` | credit → `RentCredit` |
  | `mark_no_show` | forfeit |

  Bookings with no deposit (made before this phase) skip the deposit step.
- **Rationale**: One place decides booking state and one place decides money state, and a booking outcome always moves both atomically.

## R7. Refunds
- **Decision**: `refund(deposit, reason, by=None)` moves the deposit to `refund_pending` and creates a `refund` attempt for the full `amount_tsh` to `payer_phone` on `provider`; on commit it calls `gateway.refund`. `apply_result` on a refund attempt → `refunded` or `refund_failed`. A `GatewayUnavailable` on commit is caught and the attempt is marked failed, which also lands in `refund_failed`. Staff "Retry refund" on `refund_failed` creates a new attempt. A deposit can have at most one pending refund attempt (partial unique constraint).
- **Rationale**: FR-013, FR-018. The tenant sees "Refund in progress" for both `refund_pending` and `refund_failed`; only staff see the difference (spec US2 scenario 7).

## R8. Not as advertised and reversals
- **Decision**: Admin action "Not as advertised" (with a note) on a deposit sets `not_as_advertised = True` and the note, then refunds if the deposit is `held` or `forfeited`, voids the credit and refunds if `credited`, and only records the flag if it is already refunded or pending. Admin action "Reverse to refund" (reason required) on `forfeited` or `credited` deposits refunds them (voiding the credit). The listing admin shows a "Not-as-advertised reports" count column and a filter, computed from the deposits.
- **Rationale**: FR-017, FR-018, without adding a field to `Listing`; the flag stays with the evidence (the booking and deposit).

## R9. Rent credit
- **Decision**: `RentCredit(tenant, listing, deposit 1:1, amount_tsh, created_at, voided_at, voided_by, void_reason)`. Created by `credit()`; voided by a reversal. Tenant credit total = sum of non-voided credits. Phase 5 will add `consumed_at` and use them at checkout.
- **Rationale**: Gives Phase 5 a clean ledger row to consume without re-reading deposit history.

## R10. Messages
- **Decision**: `viewings/messages.py` gains tenant SMS kinds `payment_failed`, `refunded`, `forfeited`, `credited` (sw and en, amounts as `TSh 5,000`); the Phase 3 `confirmation` text gains "Deposit of TSh 5,000 received." when the booking has a deposit. They go through the existing `_deliver` and `NotificationLog` (kind choices extended; all names fit the current 15-character column). Landlord/caretaker messages are unchanged and never mention deposits (FR-024).
- **Rationale**: Reuses the logging and staff resend from Phase 3.

## R11. Mobile
- **Decision**:
  - Slot picker "Confirm" opens a `PaySheet` bottom sheet: amount, one-line rules ("Refunded if you cancel in time or attend; credited to rent if you take the room; lost if you don't show up"), wallet choice chips (M-Pesa, Airtel Money, Mixx by Yas) and the payer phone, pre-filled with the login phone. The wallet is pre-selected from the number's prefix (074/075/076 → M-Pesa, 068/069/078 → Airtel Money, 065/067/071/077 → Mixx by Yas) and stays editable.
  - "Pay" calls `ViewingsRepository.book(listingId, startsAt, provider, payerPhone)` and goes to `/viewing/:id/pay`, a waiting screen that polls `GET /me/viewings/{id}/` every 3 s (stops on leaving the screen) and shows a countdown to `hold_expires_at`. Confirmed → replace with `/viewing/:id`; expired → the failure reason and a "Pick another time" button back to the picker.
  - `ViewingStatus` gains `awaitingPayment` and `expired`. Today `ViewingStatus.fromApi` falls back to `confirmed`, so without them an unpaid hold would display as confirmed; the fallback changes to the unknown-safe `expired`.
  - `MyViewing` gains an optional `deposit` summary; My viewings tiles and viewing detail show a deposit status chip and, on detail, the rule that applies now.
  - New `features/deposits/`: `DepositsRepository` (`GET /me/deposits/`), `DepositsNotifier` with paging, `DepositsScreen` at `/deposits` (credit total header, list), linked from Settings under My viewings.
  - Amounts use `formatTsh` (`core/formatters.dart`).
- **Rationale**: Payment is part of booking, so it lives in `features/viewings`; history is its own feature. Polling avoids push infrastructure, which is out of scope.
