# Research: Add-on Services (Phase 7)

All decisions below resolve the Technical Context of [plan.md](./plan.md). There are no open NEEDS CLARIFICATION items.

## R1. Three apps, one shape

**Decision**: Three new Django apps, `bills`, `moving` and `financing`. Each has `models.py`, `services.py` (every status change), `messages.py` (sw/en), serializers, views, urls and admin, as `rent` does. `bills` and `moving` depend on `accounts`, `viewings` (messaging), `deposits` (gateway) and `deals` (payouts, wallets list). `financing` depends on `deals`. Nothing in Phases 1–6 imports the new apps except function-level imports in the shared payment callback and `simulate_payment` (R4), as Phase 6 did for `rent`.

**Rationale**: Matches the per-phase app pattern; each service can ship and be tested alone (spec user stories are independent).

**Alternatives considered**: One `addons` app with all models. Rejected: three unrelated state machines in one `services.py`, and it hides which code serves which story.

## R2. Bill-pay provider interface

**Decision**: `bills/provider.py` with `BillPayBackend`:
- `lookup(kind, number) -> Lookup(customer_name, outstanding_tsh | None)`; raises `AccountNotFound` or `ProviderUnavailable`.
- `deliver(purchase) -> Delivery(token, units, receipt)`; raises `ProviderUnavailable` or `DeliveryRejected`.

Chosen by `BILL_PAY_BACKEND`. `ConsoleBillPayBackend` (dev): meter/account numbers starting `0000` are not found; LUKU lookup returns "DEMO CUSTOMER <last 4>"; DAWASA returns an outstanding bill of TSh 23,500; numbers ending `9999` fail their first delivery attempt (`ProviderUnavailable`) so the retry window can be exercised; delivery logs `[BillPay deliver …]` and returns a 20-digit token made from the purchase id and `units = amount // 350` (display only), or a `DW-` receipt. `LocmemBillPayBackend` (tests): `outbox`, `fail_next`, `not_found`, `outstanding`.

Delivery is **synchronous** and runs on commit after the payment result is applied (outside the payment lock), because LUKU/DAWASA aggregator APIs answer the vend call directly.

**Rationale**: Constitution VI; mirrors `deals.identity`, which is also synchronous.

**Alternatives considered**: Asynchronous delivery via a callback. Rejected for now: no provider chosen needs it, and it adds a second callback. If a real provider is asynchronous, the backend can poll and the purchase already has a `processing` state.

## R3. Bill purchase states and the refund window

**Decision**: `awaiting_payment → payment_failed` or `paid → delivered`. A failed delivery goes to `delivery_failed` with `refund_due_at = now + BillSettings.delivery_retry_minutes` (default 10). In that window staff can "Retry delivery". `process_addons` turns every `delivery_failed` purchase past `refund_due_at` into `refund_pending` and sends a full refund (amount + fee) by mobile money, then `refunded` or `refund_failed` (staff retry or record a manual refund). A wrong amount from the payment provider refunds what was received at once. Delivery and refund are guarded by the purchase row lock, so a purchase is never both (SC-002).

**Rationale**: Provider blips are short; one retry window avoids refunding and then the tenant buying again, while still guaranteeing an automatic refund (FR-007).

**Alternatives considered**: Refund immediately on failure (no staff retry, contradicts US2-3); retry automatically N times (hides problems from staff, more moving parts).

## R4. Payment collection, refunds and the shared callback

**Decision**:
- `BillPayment` and `MovePayment` mirror `rent.RentPayment`: `direction` collect/refund, wallet `provider`, `payer_phone`, UUID `request_id`, `amount_tsh`, `received_amount_tsh`, `status` pending/succeeded/failed/manual, `duplicate_results`. Collect goes through `deposits.gateway.get_backend().collect` inside the purchase/move transaction (gateway down → 503 `payment_unavailable`, nothing saved). Refunds run on commit. Wallet only (no bank transfer, spec Assumptions).
- One pending collect per purchase/move (partial unique constraint); a new collect replaces a pending one older than 5 minutes (`REPLACEABLE_AFTER`, as in deals and rent).
- `POST /payments/callback/` keeps one URL. The nested fallbacks in `deposits/views.py` become a list of handler paths tried in order — `deposits`, `deals`, `rent`, `bills`, `moving` — each `apply_result` raising its own `UnknownAttempt`. Results: `applied|duplicate|refunded`.
- `simulate_payment` looks up `BillPayment`, `MovePayment` and `MovePayoutAttempt` too.

**Rationale**: Providers allow one callback URL; UUID request ids are globally unique. Flattening the chain avoids a fifth nesting level.

**Alternatives considered**: A generic `Payment` table for all phases. Rejected: it would migrate Phase 4–6 tables mid-roadmap.

## R5. Mover payouts reuse `deals.payouts`

**Decision**: `MovePayout` (one per completed move) and `MovePayoutAttempt` with the same destination fields as `deals.PayoutAttempt`, sent through `deals.payouts.get_backend().send(attempt)`. `MoverPartner` holds only a wallet (`provider` + `phone`); movers are not paid by bank. Commission rounding: `commission = round_half_up(price × pct / 100)`, `mover_share = price − commission` (reuse `rent.schedule.split_fee`, moved or imported). Payout failure leaves the move `completed` with `payout_status=failed`; staff "Retry payout". At most one pending attempt and never a second succeeded one (constraint + lock).

## R6. Move scheduling rules

**Decision**:
- Time windows are fixed: `morning` 08:00–11:00, `midday` 11:00–14:00, `afternoon` 14:00–17:00, Dar es Salaam time. Date: tomorrow … today + 30 days.
- Quote expiry `quote_expires_at = quoted_at + MovingSettings.offer_window_hours` (default 24), but never later than the start of the move window. `process_addons` expires unpaid quotes and closes their pending collects; a success that still arrives is refunded (`late` rule from deals).
- Tenant cancel allowed while `booked` and `now <= window_start − cancel_cutoff_hours` (default 24). Staff cancel any non-final move with a reason. Both refund the full collected amount.
- Destination pre-fill: `GET /me/moves/defaults/` returns the location of the caller's newest `closed` deal's listing (exact point — the tenant already sees it on the viewing day and lives there) or nothing. The request stores its own copy of both points; the listing id is not stored or returned.

**Rationale**: Fixed windows keep the staff job simple and the mover SMS clear.

## R7. Rent-split financing through the deal payment path

**Decision**: The lender's money enters as a normal deal collect.
- `deals.DealPayment.Method` gains `LENDER = "lender"` (fits `max_length=6`).
- `DealPayment` gains `payer_name` (char 80, blank) holding the lender's name, so deal serializers can show `lender_name` without importing `financing`.
- New `deals.services.start_lender_funding(deal, lender_name, now=None) -> DealPayment`: same checks as `start_payment` (tenant signed, offer open, pending rules; a pending lender collect is replaceable at any time, like bank), creates a collect with `method=lender`, no phone, no gateway call. `financing.services.accept_offer` calls it, then on commit asks the lender backend `request_funding(application, payment.request_id, amount)`.
- The lender confirms funding on the shared `POST /payments/callback/` with that `request_id`; `deals.services.apply_result` treats it like any collect: exact amount on a `tenant_signed` deal → paid; wrong amount, late or deal not payable → refund.
- Refunds with `method=lender` are not sent through the mobile-money gateway: like bank refunds they stay `pending` until staff record the return with the lender's reference ("Mark refunded manually", extended from bank to bank+lender). `retry_refund` stays wallet-only.
- `deals` gains `signals.py` with `deal_paid(deal, payment)` (sent from `_mark_paid`) and `deal_ended(deal, status)` (sent from `cancel_deal` and offer expiry). `financing/receivers.py` (connected in `FinancingConfig.ready`) sets the application `funded` and creates the `ReferralCommission` when the paying collect is `lender`, marks open applications `withdrawn` when the deal was paid another way, and voids an `owed` commission and closes open applications when the deal is cancelled or expires.
- Deal serializers gain `funded_by` (`"tenant"`/`"lender"`) and `lender_name`; the landlord flow, messages and payout are unchanged (SC-007).

**Rationale**: Reusing the deal collect keeps one source of truth for "the deal is paid", inherits duplicate handling, late-payment refunds, landlord window cancellation and refunds, and keeps `deals` free of imports from `financing` (signals invert the dependency).

**Alternatives considered**: A separate `LenderFunding` table and a `deals.services.mark_paid_externally()` call. Rejected: it duplicates the late/mismatch/refund rules and needs its own refund path on cancellation.

## R8. Lender interface and decision callback

**Decision**: `financing/lender.py` with `LenderBackend`: `submit(application)` (send the consented data; returns lender reference), `request_funding(application, request_id, amount_tsh)`. Chosen by `LENDER_BACKEND`. Decisions arrive at `POST /api/v1/financing/callback/` with HMAC-SHA256 of the raw body in `X-Dalali-Signature` using `LENDER_CALLBACK_SECRET`; body `{application_ref, decision: approved|declined, plan: {instalments, instalment_tsh, total_repayable_tsh}, lender_ref, reason}`. Repeats count as `duplicate`. `ConsoleLenderBackend` logs `[Lender …]` and leaves the decision to `manage.py simulate_lender <application_ref> approve|decline` (DEBUG/console only), which also can confirm funding by calling the payment path (`simulate_payment <request_id> approve`). `LocmemLenderBackend` records `submitted`/`funding_requests` and supports `fail_next`.

Data sent to the lender (FR-021): tenant full name, phone, NIDA-verified name and masked NIDA from the tenant's `LeaseSignature` (when signed; otherwise name only), deal total, advance months, income band and source. Never landlord, listing location or deal reference beyond an opaque `application_ref`.

## R9. Consent record

**Decision**: `FinancingApplication` stores `consent_text` (the exact sw or en text shown, including the lender name), `consent_language`, `consented_at` and the user. The API requires `consent: true` and the text version id served by `GET /me/deals/<id>/financing/` (`consent_version` = sha256 of the text) to match, so the stored text is what the tenant saw.

## R10. Messages and notification log without a booking

**Decision**: `viewings.NotificationLog.booking` becomes nullable and gains `subject` (`CharField(32)`, e.g. `bill:12`, `move:4`, `finance:9`). `viewings.services._deliver(booking, …, subject="")` accepts `booking=None`; `resend` keeps working. New `Kind`s (≤15 chars): `bill_delivered`, `bill_refunded`, `move_quoted`, `move_booked`, `move_job`, `move_cancelled`, `move_expired`, `mover_payout`, `finance_decided`, `finance_funded`. Financing messages keep using the deal's booking (as rent does). Tenant messages go by SMS on `preferred_language`; mover messages by SMS in Swahili.

**Alternatives considered**: A new log table per app. Rejected: staff already resend from one NotificationLog admin.

## R11. Scheduler

**Decision**: One command `process_addons` (added to the compose scheduler loop) calls `bills.services.process` (refund due failed deliveries, close stale pending collects), `moving.services.process` (expire quotes) and `financing.services.process` (expire applications without a decision after `decision_timeout_hours`, default 48). Each is idempotent with `select_for_update` per row; `--now` for tests (DEBUG only), like `process_rent --today`.

## R12. Mobile structure

**Decision**:
- `features/services/` — `services_screen.dart` at `/services` (Settings tile and a My home button) with Bill pay and Moving tiles and recent items.
- `features/bills/` — `bill_pay_screen.dart` (`/services/bills`: LUKU/DAWASA segmented control, saved accounts chips, lookup, amount, totals), pay via the shared wallet chips (`features/viewings/wallets.dart`) in a sheet, `bill_wait_screen.dart` (`/services/bills/:id`, polls every 3 s, shows the token with copy), `bill_history_screen.dart`.
- `features/moving/` — `move_request_screen.dart` (`/services/moves/new`, reuses the pin picker extracted from `landlord_request/request_screen.dart` into `core/widgets/pin_picker.dart`), `moves_screen.dart` (`/services/moves`), `move_detail_screen.dart` (`/services/moves/:id`, quote → accept & pay → wait → booked, cancel when allowed).
- `features/financing/` — `FinancingPanel` plugged into `deal_screen.dart` through a new `dealPaymentExtraProvider` (in `deals_providers.dart`, overridden in `main.dart`), so `deals` never imports `financing`. Shows apply form + consent, waiting, approved plan (accept/decline), funded.
- Login gating: tiles call `context.push<bool>('/login')` first when logged out.

## R13. Defaults

`BillSettings`: `fee_tsh` 500, `luku_min_tsh` 1,000, `luku_max_tsh` 500,000, `dawasa_min_tsh` 1,000, `delivery_retry_minutes` 10. `MovingSettings`: `commission_percent` 10 (0–30), `offer_window_hours` 24, `cancel_cutoff_hours` 24, `max_days_ahead` 30, `max_helpers` 4. `FinancingSettings`: `lender_name` "Demo Lender", `active` False until staff enable it (the console fake makes it usable in dev via seed), `commission_percent` 3 (0–10), `decision_timeout_hours` 48, `consent_text_sw`/`consent_text_en`.
