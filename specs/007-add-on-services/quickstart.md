# Quickstart: Phase 7 validation

These steps prove the phase works from end to end. Endpoint shapes are in [contracts/api.md](./contracts/api.md) and field rules in [data-model.md](./data-model.md).

## 0. Prerequisites
```bash
cp .env.example .env            # new keys: BILL_PAY_BACKEND, LENDER_BACKEND, LENDER_CALLBACK_SECRET
docker compose up -d --build
docker compose exec api python manage.py migrate
docker compose exec api python manage.py seed_demo --reset
```
`seed_demo` adds bill and moving settings, two active partner movers (one Kirikuu, one Kirikuu + Canter), enables financing with "Demo Lender", gives the demo tenant `+255700000097` a saved LUKU meter, and keeps the Phase 5 `offered` deal on the credited listing (usable for financing) and the Phase 6 closed deal (used for the move destination).

## 1. Automated checks
```bash
docker compose run --rm api pytest                       # all green, incl. test_bills_*, test_moving_*, test_financing_*
cd mobile && flutter analyze && flutter test             # clean, all green
```

## 2. Bill pay (API + admin)
1. `POST /api/v1/me/bills/lookup/` with a LUKU number starting `0000` → 404 `account_not_found`; with any other 11-digit number → the demo customer name.
2. Create a purchase of TSh 10,000 by M-Pesa. Logs show `[MobileMoney collect TSh 10,500 …]`. Run `simulate_payment <request_id> approve`: logs show `[BillPay deliver …]` and `[SMS to +255700000097]` with a 20-digit token; the purchase is `delivered`.
3. Approve the same request again: `duplicate`, no second delivery.
4. Buy for a meter ending `9999` (the console backend fails the first delivery attempt for these) and approve: the purchase is `delivery_failed`. Within 10 minutes run the admin action "Retry delivery": delivered, no refund. Buy again for the same meter, approve, and instead run `process_addons --now <+11 minutes>`: a `[MobileMoney refund TSh 10,500 …]` line, then `simulate_payment <refund request_id> approve` → `refunded`, tenant SMS sent.
5. DAWASA: lookup shows TSh 23,500 outstanding; paying 30,000 → 400 `amount_out_of_range`; paying 20,000 works and returns a `DW-` receipt.

## 3. Bill pay in the app (emulator)
```bash
cd mobile && flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```
Log in as `+255700000097`. Settings → Services → Bill pay. Pick the saved meter, enter 5,000, see fee 500 and total 5,500, pay with M-Pesa, approve with `simulate_payment`: the wait screen shows the token with a copy button; it appears in history. Switch the app to English and back: every string is translated.

## 4. Moving (API + admin)
1. `GET /api/v1/me/moves/defaults/` as the demo tenant returns a destination (their closed deal's home) and no listing or landlord fields. As a tenant without a closed deal it returns `null`.
2. Request a Kirikuu move for tomorrow morning. In `/admin/` → Moves → "Send quote": only active movers with Kirikuu are offered. Quote TSh 60,000. Logs: tenant SMS with price and expiry.
3. Pay by M-Pesa and approve: move is `booked`; logs show the tenant confirmation (mover name + phone) and `[SMS to <mover phone>]` job sheet with map links, window, helpers and tenant first name + phone, and nothing about the landlord.
4. "Mark completed": logs show `[Payout TSh 54,000 to mpesa <mover phone> …]` (10% commission). Approve the payout; "Retry payout" is now refused.
5. A second request: quote it, then `process_addons --now <after expiry>` → `quote_expired`, tenant told; approving the old collect afterwards is refunded.
6. A booked move more than 24 h away: tenant cancel → refund line. Within 24 h: 409 `too_late`. Staff "Cancel move" with a reason: refund + messages to tenant and mover.

## 5. Moving in the app (emulator)
Services → Moving → pick Kirikuu, a date, a window, drop the pickup pin; the destination is pre-filled. Submit: "Waiting for a quote". Quote in admin; pull to refresh shows the price and expiry; Pay → approve → "Booked" with the mover's name and a call button.

## 6. Rent-split financing (API + admin)
1. As the demo tenant, `GET /api/v1/me/deals/<offered deal>/financing/` → `available: true`, lender "Demo Lender", consent text and version.
2. Apply without `consent: true` → 400 `consent_required`. Apply with consent: logs `[Lender submit …]` with tenant name, phone, amount and income fields, and no landlord or location. The admin shows the consent record.
3. Deliver a decision: `docker compose exec api python manage.py simulate_lender <application_ref> approve`. A body with a bad signature posted to `/api/v1/financing/callback/` → 403.
4. Accept before signing → 409 `not_signed`. Sign the lease (Phase 5 flow), accept again: logs `[Lender funding request … request=<id>]`. Run `simulate_payment <id> approve`: the deal is `paid`, `funded_by: "lender"`, the landlord-signing window has started, and Financing → the application is `funded` with a referral commission of 3% of the deal total.
5. Cancel the deal from the Deal admin: a pending `lender` refund appears under Deal payments; "Mark refunded manually" with a reference completes it; the commission is `voided`. The tenant got no wallet refund.
6. On another offered deal, approve then pay normally by M-Pesa: the application becomes `withdrawn`.

## 7. Financing in the app (emulator)
Open My home → the offered deal. Under the payment options tap "Split my advance rent", fill the form, tick consent, submit: "Waiting for the lender". Run `simulate_lender … approve`, pull to refresh: the plan shows with "Offer from Demo Lender, not Digital Dalali". Sign if needed, Accept, approve the funding with `simulate_payment`: the deal shows paid, funded by Demo Lender.
