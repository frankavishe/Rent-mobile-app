# Research: Deal Closing

All open questions from the Technical Context are resolved below. The spec's two clarifications are recorded in spec.md: the landlord signs with staff assisting, and the order is tenant signs → tenant pays → landlord signs within 3 days, or the tenant is refunded.

## R1. A new `deals` app
- **Decision**: a new Django app `deals` with these models:
  - `Deal`;
  - `DealPayment` (each collect or refund request, keyed by a UUID `request_id`);
  - `Lease` and `LeaseSignature`;
  - `LandlordPayoutAccount` (one per `Landlord`);
  - `Payout` and `PayoutAttempt`;
  - the single-row `DealSettings`.

  Every status change goes through `deals/services.py`. Views, admin actions, callbacks and commands call it and never set statuses directly. This follows the same rule as `deposits`, `viewings` and `scouting`.
- **Rationale**: Deals have their own lifecycle, money flows and documents. Putting them in `deposits` would turn that app into a general "payments" app and blur the clean Phase 4 boundary.
- **Alternatives**: A generic `payments` app shared by deposits and deals, rejected for now. It would mean migrating Phase 4 tables for no user-visible gain. Section R3 gets the one shared piece (the callback) without that move.

## R2. Collecting the payment
- **Decision**:
  - **Mobile money (M-Pesa, Airtel Money, Mixx by Yas)** reuses `deposits.gateway.get_backend()` unchanged. `DealPayment` exposes the attributes the backends use: `provider`, `phone` (the payer phone), `amount_tsh` and `request_id`. The console backend logs `[MobileMoney collect TSh … request=…]` as before.
  - **Bank transfer** goes behind a new `deals/bank.py`:
    - `BankTransferBackend.instructions(payment) -> {"bank", "account_name", "account_number", "reference"}`. The reference is `DD-<deal id>-<4 chars of request_id>` and identifies the payment.
    - Confirmation arrives later through the same callback as R3.
    - `ConsoleBankTransferBackend` logs `[BankTransfer expect TSh … ref=… request=…]`, and staff settle it with `simulate_payment`. `LocmemBankTransferBackend` records into an `outbox`.
    - The platform's account details come from `PLATFORM_BANK_NAME`, `PLATFORM_BANK_ACCOUNT_NAME` and `PLATFORM_BANK_ACCOUNT_NUMBER` in `.env`.
  - **The pay call**: `start_payment(deal, method, payer_phone)` (atomic, deal row locked):
    - The deal must be `tenant_signed`, its offer not expired, and it must have no pending collect.
    - The service creates a `DealPayment(direction=collect, amount=deal.total_tsh)` and, for mobile money, calls `collect` inside the transaction, as Phase 4 R4 does. If that raises `GatewayUnavailable`, the request fails with 503 `payment_unavailable` and nothing is saved.
    - If the total is 0 (the credit covers everything, which is theoretical), the deal is marked paid with no gateway call.
- **Rationale**: Constitution VI. Reusing the gateway keeps one mobile-money integration. A bank transfer is a push from the tenant's own banking app, so the platform only shows instructions and waits for the bank's notice.
- **Alternatives**: Card payments, rejected: not asked for and rarely used for rent in Dar es Salaam. Letting the tenant upload a bank slip for staff to confirm, rejected: it is unverifiable and slower than a bank notification. The console fake still lets staff confirm by hand.

## R3. One payment callback
- **Decision**: `POST /api/v1/payments/callback/` keeps its body format and its `X-Dalali-Signature` HMAC check.
  - The view first calls `deposits.services.apply_result`. On `UnknownAttempt` it calls `deals.services.apply_result`, which looks the `request_id` up in `DealPayment`, then in `PayoutAttempt`. If neither has it, the answer is 404.
  - `deals.services.apply_result` locks in the order deal → payment (or payout → attempt). It ignores results for attempts that are already final, increments `duplicate_results` and returns `"duplicate"`.
  - `simulate_payment <request_id> approve|decline` uses the same router, so one command settles deposit, deal and payout attempts.
- **Rationale**: Providers configure one callback URL per merchant. Our own UUID is globally unique across the three tables, so routing on it is safe.
- **Alternatives**: Separate callback URLs per kind, rejected: more provider configuration and three copies of the signature check.

## R4. Landlord payout (split disbursement)
- **Decision**: `deals/payouts.py`:
  - `PayoutBackend.send(attempt) -> provider_ref | None`. The attempt carries the destination snapshot (wallet provider and phone, or bank, account name and number) and the amount.
  - `ConsolePayoutBackend` logs `[Payout TSh … to mpesa +255… request=…]` or `[Payout TSh … to bank CRDB …1234 request=…]`.
  - `LocmemPayoutBackend` has an `outbox` and `fail_next`. It is chosen by `PAYOUT_BACKEND`.
  - Results arrive through R3.

  The payout amount is always `rent_tsh × advance_months` from the deal snapshot. `commission_tsh` is recorded on the deal as the platform fee. The rent credit reduces what the tenant pays, not what the landlord gets: the platform funds the credit from the deposit it already holds.

  One `Payout` per deal holds the status. Each send or retry is a `PayoutAttempt`. The destination is copied onto each attempt so later edits to the account don't rewrite history.
- **Rationale**: "Split" here means the platform receives the total, then pays out the landlord's share and keeps its fee. That is the only form a mobile-money B2C or bank-transfer flow supports without a marketplace provider. A real adapter can be swapped in later through `PAYOUT_BACKEND`.
- **Alternatives**: A provider-side split at collection time, rejected: not supported uniformly by the three wallets, and the money must be held until the landlord signs anyway.

## R5. NIDA identity check
- **Decision**: `deals/identity.py`:
  - `IdentityBackend.lookup(nida_number) -> str` returns the full name on record. It raises `IdentityNotFound` or `IdentityUnavailable`.
  - `ConsoleIdentityBackend`: accepts any 20-digit number; numbers starting with `0000` are not found. It returns the expected name passed as a hint, so dev flows always match, and logs `[NIDA lookup …1234]`.
  - `LocmemIdentityBackend`: a class-level `registry: dict[str, str]` and `unavailable` flag set by tests.
  - The backend is chosen by `IDENTITY_BACKEND`.
  - `name_matches(verified, expected)`: the first and last whitespace-separated tokens match, case-insensitive and with accents folded. Expected is the tenant's `full_name` or the landlord's `full_name`.
  - The input is normalised to 20 digits (dashes and spaces removed); otherwise 400 `invalid_nida`.
  - The full number is stored on `LeaseSignature.nida_number` (staff only) and shown masked as `•••• 1234` everywhere else.
- **Rationale**: The spec requires a NIDA check behind an interface with a fake. A real NIDA integration requires a licensed partner and is configured only by environment. Name matching on first and last name copes with middle names (spec edge case).
- **Alternatives**: Fingerprint or biometric NIDA verification, rejected: it needs hardware and a licence. Field-level encryption of the NIDA number, deferred: it needs a key-management decision. The field is never serialized outside the admin and is masked in admin lists.

## R6. Signing codes
- **Decision**:
  - Add `OTPCode.Purpose.LEASE = "lease"`. It fits the existing `max_length=10`; changing the choices needs a migration.
  - Codes are issued with `accounts.otp.issue_code(phone, purpose=LEASE, subject_id=lease.id, message=...)` and checked with `check_code(phone, code, LEASE, subject_id=lease.id)`. They keep the existing per-(phone, purpose) expiry, attempt and rate limits.
  - For the tenant, the phone is the tenant's login phone. For the landlord, it is `Landlord.phone`, never the caretaker's.
  - The issuing step requires a successful NIDA lookup and name match in the same request: the tenant's `sign/start` call, or the admin's "Send code" action. The verified name and number are kept on a pending signature record until the code is checked.
- **Rationale**: This reuses proven OTP code and gives the spec guarantee for free: login and consent codes can't sign, and a code for one lease can't sign another.
- **Alternatives**: A separate signing-code table, rejected as duplication.

## R7. The lease document
- **Decision**:
  - `deals/lease.py` renders `templates/deals/lease_sw.txt` and `lease_en.txt` with Django's template engine. The context is: the parties' names; the property title, neighbourhood and landmark; the monthly rent, advance months and move-in date; the end of the prepaid period; the LUKU/DAWASA arrangement from the listing; the deal reference; and the platform's role and dispute contact.
  - Rendering happens in `issue_offer`. Both texts are stored on `Lease` with `terms_hash = sha256(sw + "\n---\n" + en)`.
  - A tenant signature freezes the terms: the offer can no longer be edited, and staff must cancel and re-offer.
  - Each `LeaseSignature` stores the `terms_hash` it signed.
  - The tenant signature is recorded before the landlord's name has been NIDA-verified. The landlord's verified name is shown on the lease page as an extra line and does not change the hashed text.
  - The reference is `DL-<year>-<deal id padded to 6>`.
  - A read-only page `GET /lease/<token>/` (UUID4 `share_token` on `Lease`, an HTML Django view outside `/api/`) shows both languages, the signatures (role, verified name, time, masked NIDA) and the status. It never shows phones or full NIDA numbers. This is the "SMS link" for both parties; `PUBLIC_BASE_URL` builds the absolute link.
- **Rationale**: Plain stored text plus a hash is easy to audit and to show on low-bandwidth phones. A link avoids sending a long lease over SMS.
- **Alternatives**: PDF generation, rejected: the spec does not require it and it would add a dependency. Re-rendering the lease on every view, rejected: the signed text must never change when the templates are edited.

## R8. States, deadlines and the scheduler
- **Decision**:
  - **Deal states**: `requested → offered → tenant_signed → paid → signed → closed`; the end states are `expired` and `cancelled`.
  - **Payout states** (on `Deal.payout_status`): `not_due → needs_details | pending → paid_out | failed`; `failed → pending` on retry.
  - **Deadlines**: `offer_expires_at = offered_at + offer_window_hours`. It applies while the deal is `offered` or `tenant_signed` (there is no pending collect, or the collect fails). `landlord_sign_by = paid_at + landlord_sign_days`.
  - **`process_deals` command** (`services.process_deadlines(now)`) runs in the compose scheduler loop with the reminders and deposits:
    - It expires overdue offers, releases their reserved credit and SMSes the tenant.
    - For `paid` deals past `landlord_sign_by`, it calls `cancel_deal(reason="landlord did not sign", automatic=True)`: refund, credit restored, lease voided, tenant told.
    - Both steps use conditional updates, so running them twice is harmless.
  - **Late payment**: a collect that succeeds after the deal expired or was cancelled is refunded automatically, as in Phase 4 R4.
  - **One collect at a time**: a partial unique constraint allows only one pending collect per deal, and a tenant can have at most one deal with a pending collect.
- **Rationale**: This matches the clarified order (sign → pay → landlord signs) and Phase 4's proven expiry pattern.
- **Alternatives**: Celery beat, rejected again (Phase 3 R5).

## R9. Rent credit reservation and use
- **Decision**:
  - `deposits.RentCredit` gains `deal` (FK, null, SET_NULL, related `credits`) and `used_at`.
  - `deposits.services.available_credits(tenant, listing)` returns the non-voided credits with `deal IS NULL` on that tenant and listing.
  - `issue_offer` reserves them: it sets `deal`, and `credit_tsh` is the sum, capped at the gross total.
  - A successful collect sets `used_at`.
  - Expiry or cancel without payment releases the reservation (`deal = NULL`). A cancel after payment refunds the cash paid and also releases the credit, so the tenant keeps it for a future deal on that listing.
  - `deposits.services.reverse` and voiding refuse a credit that is reserved or used, with code `credit_in_use`.
  - The Phase 4 `credit_total_tsh` on `/me/deposits/` counts only unused, non-voided credits.
- **Rationale**: Reserving at the offer makes the offered total stable. The used flag gives the "consumed exactly once" guarantee (FR-007).
- **Alternatives**: Consuming the credit at the offer, rejected: expiry would need an un-consume step anyway. Applying the credit at payment time, rejected: the offered total could change under the tenant.

## R10. Commission
- **Decision**: the single-row `DealSettings` has:
  - `commission_mode`: `percent` or `flat`, default `percent`;
  - `commission_percent`: 25–30, default 25;
  - `commission_flat_tsh`: 20,000–50,000, default 30,000;
  - `offer_window_hours`: default 48;
  - `landlord_sign_days`: default 3.

  Validators enforce the ranges from the source of truth. For percent mode, `commission_tsh = (rent_tsh × percent + 50) // 100`, integer half-up. The offer snapshots `rent_tsh`, `advance_months`, `commission_tsh`, `credit_tsh` and `total_tsh = rent_tsh × advance_months + commission_tsh − credit_tsh` (never below 0). Later settings or listing edits don't change issued offers.
- **Rationale**: Constitution III (no floats). It is the same single-row pattern as `ViewingSettings`/`DepositSettings`.
- **Alternatives**: Commission per listing, rejected: the spec makes it a platform setting.

## R11. Landlord signature, closing and its side effects
- **Decision**: `landlord_sign(deal, code, staff)` does the following in one transaction, locking deal → listing:
  1. It records the signature with `assisted_by = staff`, and the deal becomes `signed` with the lease locked.
  2. The listing is marked rented (`listing.mark_rented()`).
  3. Every other `offered`/`tenant_signed`/`paid` deal on the listing is cancelled with the reason "room taken", and the paid ones are refunded.
  4. Every other upcoming `confirmed` or `awaiting_payment` booking on the listing is cancelled through `viewings.services.cancel_by_staff(..., reason="room taken")`, which refunds their deposits under Phase 4 rules.
  5. If the landlord has a `LandlordPayoutAccount`, a `Payout` and its first attempt are created, and the deal is `closed` with payout status `pending`. Otherwise the payout status is `needs_details` and the deal stays `signed` until staff add the account and run "Send payout".

  Gateway calls, the lease-signed messages and the payout send run on commit.

  This deliberately moves the spec's "closing marks the listing rented" (FR-018) to the landlord's signature. Without that, a landlord missing payout details would leave a taken room on the feed. spec.md is amended to match.

  `cancel_deal(deal, staff, reason)` is allowed until a payout attempt is pending or has succeeded. When cancelling:
  - a held payment is refunded;
  - the credit is released;
  - the lease is voided;
  - if the listing was rented by this deal, it goes back to `verified`;
  - an outstanding lease code is invalidated by consuming it.
- **Rationale**: The deal is final the moment both parties have signed and the money is in hand. The payout is an internal step that staff can fix.
- **Alternatives**: Waiting for the payout result before marking the listing rented, rejected: a failed payout says nothing about whether the room is taken.

## R12. Tenant API
- **Decision**: under `/api/v1/` (see contracts/api.md):
  - `POST /me/deals/` with `{booking}` creates the request. The booking must be the tenant's own, `attended`, on a verified listing, and the tenant must have no open deal on that listing.
  - `GET /me/deals/` and `GET /me/deals/{id}/`.
  - `POST /me/deals/{id}/sign/start/` with `{nida_number}`.
  - `POST /me/deals/{id}/sign/` with `{code}`.
  - `POST /me/deals/{id}/pay/` with `{method, payer_phone}`.
  - `MyViewing` gains `can_take_room` and `deal_id`.

  The deal detail returns the lease texts only from `offered` on. The app polls `GET /me/deals/{id}/` every 3 s while a collect is pending, as the deposit flow does.
- **Rationale**: These are the same shapes and error envelope as Phases 3–4, so the mobile `ApiException.fromDio` path works unchanged.

## R13. Admin
- **Decision**:
  - **Deal admin**: filters for status, payout status and date; a list with tenant, listing, total and deadlines.
    - A custom "Issue offer" view (move-in date, advance months 1–12, monthly rent; defaults from the listing).
    - A custom "Landlord signature" view: step 1 enters the NIDA number and sends the code (it shows the lookup result and the name match); step 2 enters the code.
    - Actions: "Cancel deal" (reason required) and "Send payout" (payout status `needs_details` or `failed`).
    - Inlines are read-only: payments, signatures (masked NIDA) and payout attempts.
  - **Landlord admin** gains a `LandlordPayoutAccount` inline.
  - **Deal payments**: "Simulate approve/decline" while a console backend is active, and "Mark refunded manually" (reference required) for bank-transfer refunds.
  - **Deal settings**: a single row.

  Every action goes through `deals.services` and records who and when.
- **Rationale**: Landlords don't use the app (Phase 2 precedent: consent slip view, scout approval).

## R14. Messages
- **Decision**: `deals/messages.py` holds sw/en templates sent through `viewings.messaging.send`. The tenant's messages go by SMS in `preferred_language`. The landlord's go on `Landlord.channel`/`language`, except the signing code, which is always SMS through `accounts.otp`.
  - **Tenant**: `offer_issued`, `payment_received` (with the receipt reference), `lease_signed` (with the link), `offer_expired`, `deal_cancelled` (with refund wording when paid), `room_taken`.
  - **Landlord**: `lease_signed` (link, tenant name, move-in date) and `payout_sent` (amount).

  Every message attempt is logged in `viewings.NotificationLog`. Landlord texts never include the tenant's phone or NIDA number.
- **Rationale**: This reuses the Phase 3 gateway and logging, including staff resend.

## R15. Mobile
- **Decision**: a new `features/deals/`:
  - `models.dart` (`Deal`, `DealPaymentInfo`, `LeaseText`), `deals_repository.dart`, `deals_providers.dart` (`dealsListProvider`, `dealProvider(id)`, `dealPaymentStatusProvider` polling every 3 s);
  - `deal_screen.dart` at `/deal/:id`, driven by status:
    - `requested`: waiting for staff.
    - `offered`: the summary, the lease reader with an sw/en toggle, then "Sign".
    - `tenant_signed`: "Pay".
    - `paid`: waiting for the landlord, with the deadline.
    - `signed` or `closed`: done, with the receipt and lease link.
    - `expired` or `cancelled`: the reason, plus the refund state when paid.
  - `sign_sheet.dart`: NIDA field, then a code field.
  - `deal_pay_sheet.dart`: reuses the wallet chips and prefix guess from `viewings/wallets.dart`, plus a "Bank transfer" chip that shows the account and reference.
  - `deal_payment_wait_screen.dart` at `/deal/:id/pay`.
  - `my_home_screen.dart` at `/my-home`, reached from Settings.
  - `take_room_button.dart`, plugged into `viewing_detail_screen.dart` through a new `viewingDetailActionProvider`, overridden in `main.dart`, so `features/viewings` never imports `deals`.

  Amounts use `formatTsh` and every string goes in both ARB files. Tests use `FakeDealsRepository` and `dealJson` in `test/helpers.dart`, with `pump(duration)` on the polling screen.
- **Rationale**: This follows the plug-in provider pattern used for favourites, the request FAB and the book button.

## R16. Seed data and tests
- **Decision**:
  - `seed_demo`: the demo landlord gets a wallet payout account (mpesa, the landlord's own phone). The demo tenant `+255700000097` gets an `offered` deal on the listing where they hold the credited deposit, so the walk-through starts at the lease. `--reset` deletes deals before deposits and bookings.
  - `tests/conftest.py`: an autouse fixture selects `LocmemBankTransferBackend`, `LocmemPayoutBackend` and `LocmemIdentityBackend` and resets them. Fixtures and helpers: `attended_booking`, `offered_deal`, `signed_by_tenant`, `paid_deal`, `sign_as_landlord`, and `settle_deal(payment, ok)` (calls `apply_result`).
  - Privacy tests assert that deal serializers and the lease page never contain the landlord's phone, any NIDA number in full, payout account fields or the exact location.
