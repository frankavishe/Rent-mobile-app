# Quickstart: Refundable Commitment Deposit

Proves Phase 4 end to end. Contracts are in [contracts/api.md](./contracts/api.md) and the model is in [data-model.md](./data-model.md).

## 1. Backend
```bash
# .env: MOBILE_MONEY_BACKEND=deposits.gateway.ConsoleMobileMoneyBackend, PAYMENT_CALLBACK_SECRET=dev-secret
docker compose up -d --build              # the scheduler now runs every 60 s and includes process_deposits
docker compose exec api python manage.py migrate
docker compose exec api python manage.py seed_demo --reset
docker compose run --rm api pytest        # all green, including tests/test_deposits_*.py
```

## 2. API smoke test (curl)
1. Log in as the tenant `+255700000098` (OTP from `docker compose logs api`) and set a full name, as in Phase 3.
2. `POST /api/v1/viewings/` with a free slot, `"provider": "mpesa"`, `"payer_phone": "0754123456"` → 201, `status=awaiting_payment`, deposit `awaiting_payment`, `hold_expires_at` ≈ now + 10 min. The logs show `[MobileMoney collect TSh 5,000 from +255754123456 via mpesa request=<id>]` and **no** landlord alert.
3. `GET /api/v1/listings/{id}/viewing-slots/` → that slot is not offered. Booking another slot → 409 `payment_in_progress`.
4. `docker compose exec api python manage.py simulate_payment <request id> approve` (the `request=` value in the log line, also shown under **Payment attempts** in the admin) → `GET /me/viewings/{id}/` shows `confirmed`, deposit `held`; the logs now show the landlord/caretaker alert and the tenant confirmation mentioning the deposit.
5. Book a second slot on another listing and run `simulate_payment <id> decline` → `expired`, deposit `payment_failed`, slot offered again, a `payment_failed` SMS to the tenant, no landlord alert.
6. Book a third slot and wait over 10 minutes (or set the payment window to 1 minute in the admin) → the scheduler expires it. Then `simulate_payment <id> approve` → the deposit is refunded automatically (`[MobileMoney refund …]` in the logs).
7. Cancel the confirmed booking from step 4 → `cancelled_tenant`, deposit `refund_in_progress`; approve the refund attempt with `simulate_payment <refund id> approve` → `refunded` and a `refunded` SMS.
8. A callback with a wrong `X-Dalali-Signature` → 403 `bad_signature`; posting the same valid callback twice → second reply `{"result": "duplicate"}`, deposit unchanged.
9. `GET /api/v1/me/deposits/` lists all of the above, newest first, with masked phones and `credit_total_tsh`.

## 3. Admin
- **Deposit settings**: amount 5,000 and window 10 by default; changing the amount affects only new bookings.
- **Viewing bookings** (past, with a held deposit): "Mark attended" → deposit refund pending; "Mark attended – taking the room" → `credited` and a rent credit; "Mark no-show" → `forfeited` and a `forfeited` SMS.
- **Deposits**: "Reverse to refund" on a forfeited one (reason required) → refund pending; "Not as advertised" on a held one → refund and the listing's report count goes up; decline a refund with `simulate_payment` → `refund_failed`, then "Retry refund" → a new attempt.
- **Payment attempts**: "Simulate approve/decline" works only while the console backend is active.

## Results (2026-12-04)

Sections 1–3 were run against the Docker stack (console gateway, `seed_demo --reset`) with a script that called the API over HTTP on `localhost:8000`, ran `simulate_payment`/`process_deposits` and drove the admin actions with a logged-in staff session. Deviations: the tenant's token was minted directly instead of going through OTP (proven in Phase 1); in step 6 the hold was moved into the past and `process_deposits` run instead of waiting 10 minutes.

- Section 1: migrations applied, `seed_demo --reset` OK (adds demo tenant `+255700000097` with a held and a credited deposit), `pytest` 306 passed.
- Section 2: steps 2–9 all pass: 201 `awaiting_payment` with a ~10-minute hold and no landlord alert; the held slot is hidden and a second booking gets 409 `payment_in_progress`; approve → `confirmed`/`held` with alert + confirmation; decline → `expired`/`payment_failed`, slot freed, tenant SMS only; stale hold expired, late payment refunded automatically; cancel → `refund_in_progress` → `refunded` with SMS; bad signature → 403 `bad_signature`; replayed callback → `duplicate`; `/me/deposits/` newest first with masked phones and `credit_total_tsh`. Log lines: `[MobileMoney collect TSh 5,000 from +255754123456 via mpesa request=…]` and `[MobileMoney refund TSh 5,000 to +255754123456 via mpesa request=…]`.
- Section 3: all admin pages render; Mark attended → refund pending; taking the room → credited + rent credit (credit total 5,000); no-show → forfeited + SMS; Reverse to refund → refund pending; Not as advertised → refund + listing listed under the "Has reports" filter; declined refund → `refund_failed` → Retry refund → new attempt; simulate actions are offered with the console backend.
- Section 4 (emulator) is left to the maintainer.

## 4. Mobile
```bash
cd mobile
flutter gen-l10n && flutter analyze && flutter test
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```
Emulator walk-through:
1. Open a listing → **Book a viewing** → pick a slot → **Confirm**: the pay sheet shows TSh 5,000, the rules line, the wallet chips (pre-selected from the login number's prefix) and the phone.
2. **Pay** → the waiting screen with a countdown. Run `simulate_payment <id> approve` → the screen moves to the viewing, now Confirmed with "Deposit held".
3. Book another listing and decline it → the waiting screen shows the failure and **Pick another time** returns to the picker.
4. My viewings shows the deposit chip on each booking; Cancel on a confirmed one shows "Refund in progress", and "Refunded" after the refund is approved.
5. Settings → **Deposits** lists every deposit and the rent-credit total (after staff mark one "taking the room").
6. Switch to Kiswahili: the pay sheet, waiting screen, chips and Deposits screen are translated.
