# Quickstart: Deal Closing

These steps prove Phase 5 end to end. The contracts are in [contracts/api.md](./contracts/api.md), the model is in [data-model.md](./data-model.md), and the design decisions are in [research.md](./research.md).

## 1. Backend
```bash
# .env additions (see .env.example):
#   BANK_TRANSFER_BACKEND=deals.bank.ConsoleBankTransferBackend
#   PAYOUT_BACKEND=deals.payouts.ConsolePayoutBackend
#   IDENTITY_BACKEND=deals.identity.ConsoleIdentityBackend
#   PLATFORM_BANK_NAME / PLATFORM_BANK_ACCOUNT_NAME / PLATFORM_BANK_ACCOUNT_NUMBER, PUBLIC_BASE_URL=http://localhost:8000
docker compose up -d --build              # the scheduler loop now also runs process_deals
docker compose exec api python manage.py migrate
docker compose exec api python manage.py seed_demo --reset
docker compose run --rm api pytest        # all green, including tests/test_deals_*.py
```
`seed_demo` gives the demo landlord an M-Pesa payout account. It also gives the demo tenant `+255700000097` an **offered** deal on the listing where they hold the credited TSh 5,000 deposit.

## 2. API smoke test (curl)
1. Log in as the demo tenant `+255700000097`, taking the OTP from `docker compose logs api`. Then `GET /api/v1/me/deals/` shows one deal in `offered`. In its detail, `total_tsh = rent × months + commission − 5,000`, `credit_tsh` is 5,000, and both lease bodies are filled. The response contains no landlord phone, NIDA number or payout fields.
2. `POST /me/deals/{id}/pay/` before signing gives 409 `not_signed`.
3. `POST /me/deals/{id}/sign/start/` with a 20-digit NIDA number gives 200 with `verified_name`, and the logs show `[NIDA lookup …]` and `[SMS to +255700000097]` with a lease code. A number starting with `0000` gives 404 `nida_not_found`. A login OTP used in `sign/` gives 400 `invalid_code`.
4. `POST /me/deals/{id}/sign/` with the code gives `tenant_signed`. `GET /lease/<token>/` (the `lease.url` value) shows both languages and the tenant signature with a masked NIDA number.
5. Pay by wallet:
   - `POST /me/deals/{id}/pay/` with `{"method": "mpesa", "payer_phone": "0754123456"}` gives 202. The logs show `[MobileMoney collect TSh … request=<id>]`.
   - Run `simulate_payment <id> approve`. The deal becomes `paid`, `landlord_sign_by` is about now + 3 days, the tenant gets a `payment_received` SMS, and `/me/deposits/` no longer counts the credit.
6. Pay by bank: on a second deal, pay with `{"method": "bank"}`. The response shows the platform account and a `DD-…` reference. `simulate_payment <id> approve` makes the deal `paid`.
7. Replaying a payment callback answers `{"result": "duplicate"}` and the deal is unchanged. A callback with the wrong amount does not mark the deal paid and starts a refund.

## 3. Admin
- **Deals → requested deal** (created with `POST /me/deals/` from an attended booking):
  - "Issue offer" with a move-in date, 6 months and the listing rent makes the deal `offered`. The tenant gets an `offer_issued` SMS.
  - Change **Deal settings** to flat TSh 30,000. Only offers issued after the change use it.
- **Deals → the paid deal → Landlord signature**:
  1. Enter a NIDA number and click "Send code". The landlord's own phone receives an SMS code; the caretaker's does not.
  2. Enter the code. The result:
     - the deal is `closed` with payout `pending`;
     - the listing no longer appears in `GET /api/v1/listings/`;
     - other tenants' upcoming bookings on it are cancelled with their deposits refunded;
     - both parties get `lease_signed` messages with the link;
     - the logs show `[Payout TSh <rent × months> to mpesa +255… request=…]`.
- **Payouts**:
  - `simulate_payment <payout request> decline` makes the payout `failed`. "Retry payout" sends a new attempt.
  - `approve` makes it `paid_out`, and the landlord gets `payout_sent` with the amount and the tenant's name but no tenant phone.
- **Landlord without a payout account**: signing makes the deal `signed` with payout `needs_details`. Add the account inline on the landlord, then "Send payout" makes the deal `closed`.
- **Signing window**: set a paid deal's `landlord_sign_by` in the past and run `python manage.py process_deals`. The deal becomes `cancelled`, the full payment is refunded (`[MobileMoney refund …]`), the credit is restored, the lease is void, and the tenant is told.
- **Cancel deal** on a deal whose payout is pending is refused. On a paid, unsigned deal it refunds the tenant. For a bank-paid deal, "Mark refunded manually" asks for a reference.
- **Offer expiry**: set `offer_expires_at` in the past and run `process_deals`. The deal becomes `expired` and the credit is released.

## Results (2026-12-07)

Sections 1–3 were run against the Docker stack (console SMS, mobile-money, bank, payout and identity backends; `seed_demo --reset`). A host script called the API over HTTP on `localhost:8000`, read codes and request ids from `docker compose logs api`, ran `simulate_payment`/`process_deals`, and drove the admin views and actions with a logged-in staff session. 46/46 checks passed.

Deviations:
- The tenant's token was minted directly instead of going through the login OTP (proven in Phase 1).
- The extra deals were started from attended bookings created directly in the database rather than through a real viewing.
- The script signs five deals for one tenant, so earlier OTP rows were aged before each new code to stay under the 60 s / 5-per-hour limits.
- Deadlines (`landlord_sign_by`, `offer_expires_at`) were moved into the past instead of waiting.

Results:
- **Section 1**: `makemigrations --check` found no changes and migrations were applied. `seed_demo --reset` gives the demo tenant an `offered` deal (TSh 1,587,500 including the −5,000 credit), and `pytest` passed (379 tests).
- **Section 2**:
  - Steps 1–2: the offered deal's total is rent × months + commission − 5,000 with `credit_tsh` 5,000, and no landlord or caretaker phone, payout field or NIDA number is in the JSON. Paying before signing gives 409 `not_signed`.
  - Steps 3–4: a `0000…` NIDA gives 404 `nida_not_found`. `sign/start` gives 200 and logs `[NIDA lookup …]` and the lease SMS. A login OTP gives 400 `invalid_code`. The lease code gives `tenant_signed`, and the lease page shows both languages with `•••• 0123`.
  - Step 5: M-Pesa pay gives 202 and logs `[MobileMoney collect …]`. Approving makes the deal `paid` with `landlord_sign_by` about 72 h ahead, sends the `deal_paid` SMS, and `/me/deposits/` `credit_total_tsh` becomes 0.
  - Step 6: bank pay shows the platform account and a `DD-…` reference and logs `[BankTransfer …]`. Approving makes the deal `paid`.
  - Step 7: a replayed callback gives `duplicate` and the deal is unchanged. An unknown id gives 404. A short amount does not mark the deal paid and starts a refund.
- **Section 3**:
  - Offers: "Issue offer" makes a deal `offered` and sends an SMS. Flat TSh 30,000 applies only to offers issued after the change.
  - Landlord signature: the code goes to the landlord's phone and not the caretaker's. Signing makes the deal `closed` with payout `pending`, and the listing becomes `rented` and leaves `/listings/`. Another tenant's confirmed booking is cancelled with its deposit refunding. `lease_signed` goes to both parties and `[Payout …]` is logged.
  - Cancel and payouts: cancel is refused while the payout is pending. A declined payout becomes `failed`, "Retry payout" sends a new attempt, and approving gives `paid_out` with a `payout_sent` message (amount and tenant name, no tenant phone).
  - No payout account: the deal is `signed`/`needs_details`; after the account is added, "Send payout" makes it `closed`/`pending`.
  - Deadlines: when the signing window passes, the deal is `cancelled` with a full refund and a void lease. When the offer expires, the deal is `expired`.
  - Bank refund: cancelling a bank-paid deal starts a refund, and "Mark refunded manually" records it as `manual` with the reference.
  - All deal admin pages render.
- **Section 4** (emulator): see below.

### Section 4 (2026-12-07, Pixel 10 Pro XL emulator)

`flutter gen-l10n`, `flutter analyze` (no issues) and `flutter test` (136 passed) ran first. Then the app ran with `API_BASE_URL=http://10.0.2.2:8000` against the Docker stack after `seed_demo --reset`. It was driven with `adb` input, and the demo tenant `+255700000097` logged in with the OTP from the logs.

Deviations:
- The attended "taking the room" viewing was created in the database, and `mark_attended` was called through the service (no real viewing).
- The offer and the landlord signature used the services behind the admin views (`issue_offer`, `start_landlord_signing`/`landlord_sign`), which section 3 already covered.
- The app has no deep-link intent filter, so another tenant's deal id cannot be opened in the app. `GET /me/deals/<id>/` for another tenant's deal returned 404 (200 for the tenant's own), and the widget test "another tenant's deal is not found" covers the screen.

Results:
1. **Take this room** on the attended viewing opened the deal as Requested with "Waiting for the offer". After the offer, the screen showed rent × months (630,000 × 6), the service fee (157,500), the −5,000 credit, a total of TSh 3,932,500, the move-in date and the sign-by deadline.
2. The lease showed the same terms in Kiswahili and English, and **Sign** enabled only after scrolling to the end. The NIDA check confirmed "Demo Tenant" and logged `[NIDA lookup …0123]`. The SMS code signed the lease, and the deal became "Signed by you" with **Pay**.
3. The pay sheet showed M-Pesa, Airtel Money, Mixx by Yas and Bank transfer. The pre-filled login number `+255700000097` pre-selected nothing (070 is not a wallet prefix), and `0754123456` pre-selected M-Pesa. Paying showed the waiting screen and logged `[MobileMoney collect TSh 3,932,500 …]`. `simulate_payment … approve` moved the deal to Paid, "Waiting for the landlord to sign", with the deadline (now + 3 days).
4. After the landlord signed, the deal showed Closed ("The room is yours"), the reference, "Paid: TSh 3,932,500" and **Open lease**. The backend had the deal `closed` with payout `pending`, the listing `rented`, `lease_signed` sent to both parties and `[Payout TSh 3,780,000 …]` logged. An open Paid screen does not refresh on its own; reopening it or pulling to refresh shows Closed.
5. Settings → **My home** listed the deal as Closed with its reference and total.
6. In Kiswahili, My home ("Nyumba yangu"), the deal screen ("Mkataba wangu"), the pay sheet ("Lipia chumba", "Uhamisho wa benki"), the lease ("Mkataba wa pango", Kiswahili tab first) and the sign sheet ("Saini mkataba", "Hakiki NIDA") were translated, and amounts showed whole TSh with separators.

## 4. Mobile
```bash
cd mobile
flutter gen-l10n && flutter analyze && flutter test
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```
Emulator walk-through:
1. As a tenant with an attended viewing, open it in **My viewings** and tap **Take this room**. The deal screen shows "Waiting for the offer". Issue the offer in the admin, and the screen shows the summary: rent × months, commission, credit and total.
2. **Read the lease**. Toggling Kiswahili/English shows the same terms. Tap **Sign**, enter a NIDA number and the SMS code. The screen moves to **Pay**.
3. **Pay** shows the wallet chips (pre-selected from the number's prefix) and Bank transfer. Pay by M-Pesa, and the waiting screen appears. Run `simulate_payment <id> approve` and the deal shows "Paid, waiting for the landlord to sign", with the deadline.
4. Sign as the landlord in the admin. The deal shows Closed with the receipt reference and a link to the signed lease.
5. Settings → **My home** lists the deal. Another tenant's deal id gives "not found".
6. Switch to Kiswahili: the deal screen, the sheets and My home are translated, and amounts show whole TSh with separators.
