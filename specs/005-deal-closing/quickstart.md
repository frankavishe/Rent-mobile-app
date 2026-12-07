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
