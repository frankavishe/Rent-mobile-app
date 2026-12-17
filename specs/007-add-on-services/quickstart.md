# Quickstart: Phase 7 validation

These steps prove the phase works from end to end. Endpoint shapes are in [contracts/api.md](./contracts/api.md) and field rules in [data-model.md](./data-model.md).

## 0. Prerequisites
```bash
cp .env.example .env            # new keys: BILL_PAY_BACKEND, LENDER_BACKEND, LENDER_CALLBACK_SECRET
docker compose up -d --build
docker compose exec api python manage.py migrate
docker compose exec api python manage.py seed_demo --reset
```
`seed_demo` adds bill and moving settings, two active partner movers (one Kirikuu, one Kirikuu + Canter), enables financing with "Demo Lender", gives the demo tenant `+255700000097` a saved LUKU meter, keeps the Phase 5 `offered` deal on the credited listing and the Phase 6 closed deal (used for the move destination), and adds a second `offered` deal (no credit), so §6.5 and §6.6 each have their own deal. Both offers expire 48 h after seeding: reseed before §6 if they have.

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
Services → Moving → pick Kirikuu, a date, a window, drop the pickup pin; the destination is pre-filled. Submit: "Waiting for a quote". Quote in admin; pull to refresh shows the price and expiry; Pay → approve → "Booked" with the mover's name, phone and a copy-number button.

## 6. Rent-split financing (API + admin)
1. As the demo tenant, `GET /api/v1/me/deals/<offered deal>/financing/` → `available: true`, lender "Demo Lender", consent text and version.
2. Apply without `consent: true` → 400 `consent_required`. Apply with consent: logs `[Lender submit …]` with tenant name, phone, amount and income fields, and no landlord or location. The admin shows the consent record.
3. Deliver a decision: `docker compose exec api python manage.py simulate_lender <application_ref> approve`. A body with a bad signature posted to `/api/v1/financing/callback/` → 403.
4. Accept before signing → 409 `not_signed`. Sign the lease (Phase 5 flow), accept again: logs `[Lender funding request … request=<id>]`. Run `simulate_payment <id> approve`: the deal is `paid`, `funded_by: "lender"`, the landlord-signing window has started, and Financing → the application is `funded` with a referral commission of 3% of the deal total.
5. Cancel the deal from the Deal admin: a pending `lender` refund appears under Deal payments; "Mark refunded manually" with a reference completes it; the commission is `voided`. The tenant got no wallet refund.
6. On the second seeded offered deal, apply, approve with `simulate_lender`, sign, then pay normally by M-Pesa (`POST /me/deals/<id>/pay/`, approve with `simulate_payment`): the application becomes `withdrawn`.

## 7. Financing in the app (emulator)
Open My home → the offered deal. Under the payment options tap "Split my advance rent", fill the form, tick consent, submit: "Waiting for the lender". Run `simulate_lender … approve`, pull to refresh: the plan shows with "Offer from Demo Lender, not Digital Dalali". Sign if needed, Accept, approve the funding with `simulate_payment`: the deal shows paid, funded by Demo Lender.

## Results (2026-12-17)

Run against the Docker stack with the console backends after `migrate` and `seed_demo --reset`. Tenant calls went over HTTP as `+255700000097`. Staff steps went through the real admin views (Django test `Client` logged in as a superuser). `simulate_payment`, `simulate_lender` and `process_addons` are shown with their own output, because the deliver, refund and SMS lines they trigger are logged by that command, not by the api container.

- **Section 0**: `seed_demo --reset` ran twice without errors. It reported bill and moving settings, 2 partner movers, financing with Demo Lender, the "Nyumbani" meter and a second offered deal, plus a warning that both offers expire in 48 h.
- **Section 1**: backend pytest green; `flutter analyze` clean; `flutter test` 193 passed.
- **Section 2**:
  - A LUKU number starting `0000` gave 404 `account_not_found`. `01712345678` gave "DEMO CUSTOMER 5678".
  - A TSh 10,000 purchase was created as `awaiting_payment` with a total of 10,500 and logged `[MobileMoney collect TSh 10,500 …]`. Approving it logged `[BillPay deliver luku … token=… receipt=LK-…]` and the tenant SMS with the token in groups of four (20 digits). The purchase showed `delivered` with the token.
  - Approving again answered `duplicate`, with no second delivery.
  - Meter `…9999`: approving gave `delivery_failed` (tenant view `processing`). "Retry delivery" made it `delivered` with no refund. A second purchase for the same meter, after `process_addons --now <+11 min>` (`bills: 1`), logged `[MobileMoney refund TSh 10,500 …]`. Approving that refund made it `refunded` and sent the refund SMS.
  - DAWASA `4455667`: the lookup showed TSh 23,500 outstanding. Paying 30,000 gave 400 `amount_out_of_range`. Paying 20,000 was delivered with receipt `DW-000006`.
- **Section 4**:
  - `/me/moves/defaults/` gave the demo tenant's closed-deal home as a bare `{lat, lng}` (keys: destination, sizes, windows, max_days_ahead, max_helpers). A tenant with no closed deal got `null`.
  - A Kirikuu move for tomorrow morning: "Send quote" offered only active movers with Kirikuu (the two demo movers plus an active hand-made "Juma Movers"). A TSh 60,000 quote made the move `quoted`.
  - Paying by M-Pesa and approving made it `booked`. The tenant got the mover's name and phone. The mover's `KAZI` SMS had map links, the window, 2 helpers and the tenant's first name and phone, and nothing about the landlord. The tenant view showed `mover` with name and phone.
  - "Mark completed" sent `TSh 54,000` to the mover (10% commission). Approving the payout sent the `mover_payout` SMS. "Retry mover payout" was then refused ("Only failed mover payouts can be retried.").
  - A second move was quoted and a collect started. `process_addons --now <+25 h>` gave `moving: 1` (`quote_expired`), and the tenant was told. Approving the old collect afterwards answered `refunded` and logged a TSh 70,000 refund.
  - A booked move 3 days ahead: the tenant cancel returned `cancelled_tenant` with a refund in progress. A booked move for tomorrow morning (under 24 h away): 409 `too_late`. Staff "Cancel move" with a reason gave `cancelled_staff`, showed the reason to the tenant and started a refund.
- **Section 6**:
  - Both seeded offered deals returned `available: true`, lender "Demo Lender", a consent text and a version.
  - Applying without consent gave 400 `consent_required`. With consent it gave 201 `sent`. `[Lender submit …]` carried the tenant's name and phone, the amount, the months and the income fields. It had no landlord name or phone and no listing coordinates. The admin change page showed the consent record.
  - `simulate_lender <ref> approve` answered `applied` and sent the plan SMS ("These are Demo Lender's terms, not Digital Dalali's"). A callback with a bad signature gave 403 `bad_signature`.
  - Accepting before signing gave 409 `not_signed`. After NIDA + SMS-code signing, accepting gave `accepted` and logged `[Lender funding request … request=<id>]`. `simulate_payment <id> approve` made the deal `paid` with `funded_by: "lender"`, "Demo Lender" and the landlord window started. The application became `funded` with an `owed` commission of TSh 47,625 (3% of TSh 1,587,500).
  - "Cancel deal" created a pending `lender` refund under Deal payments. "Mark refunded manually" with a reference completed it, the commission became `voided`, and no wallet refund was sent.
  - The second offered deal: apply, approve, sign, then pay by M-Pesa and approve. The deal became `paid` and the application `withdrawn`.

Sections 3, 5 and 7 (in the app on the emulator) are recorded below (T093).

### Sections 3, 5 and 7 (emulator, Pixel 10 Pro XL, 2026-12-17)

Run after `seed_demo --reset`, as `+255700000097`, with `flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000`. Taps and screenshots went through adb; staff and provider steps used `simulate_payment`, `simulate_lender` and the admin quote view.

- **Section 3**: Settings → Services → LUKU and water bills. The saved meter "Nyumbani" filled in the number and looked up "DEMO CUSTOMER 5678". For 5,000 the screen showed fee 500 and total 5,500. Pay now stays disabled until a wallet is chosen. M-Pesa, then approve: the wait screen showed the token in groups of four, 14.3 units, receipt `LK-000007` and "Copy token" (snackbar "Token copied"), and History listed it first as Done. In Kiswahili every bill screen, button and date was translated ("Tokeni yako ya LUKU", "Nakili tokeni", "Alhamisi, 17 Des"). Cosmetic: the 20-digit token wraps onto two lines.
- **Section 5**: Moving truck: Kirikuu, Sat 19 Dec (today and earlier disabled), Morning, pickup pin and note, destination pre-filled at the demo tenant's closed-deal home ("Your new home is filled in"), 2 helpers → "Waiting for a quote". After the admin quote (TSh 60,000), pull to refresh showed the price, the expiry and "Accept and pay". M-Pesa, then approve → "Booked" with "Demo Kirikuu Movers", the mover's phone and a **Copy number** button. That's a copy button, not a call button, by design (T053: no `url_launcher` yet).
- **Section 7**: My home → DL-2026-000053 showed "Split your advance rent". The apply sheet showed the lender disclaimer and the consent text, and "Send application" stays disabled until "I agree" is ticked. After sending: "Your application was sent to Demo Lender". The plan, the sign-first prompt, NIDA + SMS signing, Accept → "Waiting for Demo Lender to pay", and the funding approval → **Paid**, "Paid by Demo Lender" all worked. Issues found:
  1. After `simulate_lender … approve`, **pull to refresh did not update the financing panel**. The deal screen refreshes only `dealProvider`, and `financingProvider` kept its cached value. The plan appeared only after leaving and reopening the deal. After signing, "Accept plan" still said "Sign the lease first" for the same reason: the new panel built for the new status inherited the cached value.
  2. On a **lender-funded** paid deal the card said "If they don't, you get all your money back" (`dealPaidBody`). Under FR-025 the refund goes to the lender.
  3. Minor: submitting the sign sheet with an empty code showed "Something went wrong" (400 field error).

  **Fixed and re-run** (DL-2026-000055 and a third offered deal, DL-2026-000056, made with the seed's steps):
  1. `FinancingPanel` reloads its financing whenever the deal screen passes it a new `Deal`, and on mount when it would inherit a cached value. Pull to refresh now shows the plan in place, and "Accept plan" right after signing went straight to "Waiting for Demo Lender to pay".
  2. New `dealPaidBodyLender` (en/sw). The paid card reads "If they don't, we return all the money to Demo Lender."
  3. "Sign the lease" stays disabled until 6 digits are entered.

  New widget tests in `financing_test.dart` cover each fix: lender versus tenant refund text, pull to refresh, and accepting after signing. The sign-first test fails without the on-mount reload. The 6-digit gate is checked in `deals_test.dart`. `flutter analyze` is clean, and `flutter test` passed 196 tests.
