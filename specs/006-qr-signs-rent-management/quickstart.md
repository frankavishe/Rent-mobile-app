# Quickstart: Phase 6 validation

These steps prove the phase works from end to end. Endpoint shapes are in [contracts/api.md](./contracts/api.md) and field rules in [data-model.md](./data-model.md).

## 0. Prerequisites
```bash
cp .env.example .env            # new keys: PLAY_STORE_URL, ANDROID_APP_PACKAGE, ANDROID_CERT_SHA256
docker compose up -d --build
docker compose exec api python manage.py migrate
docker compose exec api python manage.py seed_demo --reset
```
`seed_demo` adds an active gate sign on one verified listing. It also adds a closed demo deal that is already under management for the demo tenant `+255700000097`, with its oldest month 8 days overdue (months are monthly from that date, so the next is due about three weeks from today).

## 1. Automated checks
```bash
docker compose run --rm api pytest                       # all green, incl. test_signs_* and test_rent_*
cd mobile && flutter analyze && flutter test             # clean, all green
```

## 2. Gate signs (browser + admin)
1. In `/admin/`, open a verified listing and run "Create gate sign". The sign inline shows an 8-character code. Run it on a draft listing: it is refused.
2. Open the sign's print view. It shows an A4 page with "Inapangishwa — Scan Kuona Ndani", the QR code and the code as `ABCD-EFGH`. Scan the QR with a phone camera (pointed at the screen): it decodes to `<PUBLIC_BASE_URL>/s/<code>`.
3. Open `http://localhost:8000/s/<code>/` in a browser. You see the poster or video, the title, type, neighbourhood and rent, and a "Get the app" button. View the page source: it has no landlord name, no phone number and no coordinates. `?lang=en` switches the language.
4. In the admin, the sign shows scans = 1. Reload the page: it is still 1, because of the 10-minute cookie. Open it in a private window: 2.
5. Mark the listing rented (or unpublish it) and reload. The page says the room is no longer available and lists up to 3 other verified listings in the neighbourhood, with none of the old listing's rent or media.
6. Re-verify the listing, then run "Revoke" (with a reason) and reload. The page says the sign is not active. Run "Reissue": a new code works, and its count starts at 0. `/s/ZZZZZZZZ/` returns the "not found" page with status 404.

## 3. Opening the app from a sign (emulator)
```bash
cd mobile && flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
adb shell am start -a android.intent.action.VIEW -d "http://10.0.2.2:8000/s/<code>"
```
- Available sign: the app opens on that listing's detail screen, and the admin count rises with `via=app`.
- Rented listing: the app shows "no longer available" with suggestion cards, and tapping one opens it.
- Revoked or unknown code: a message with "Browse rooms".
- Without the app: uninstall it (`adb uninstall <package>`) and open the link in the emulator's browser: the public page shows. Reinstall with `flutter run` and send the link again: the app opens on the listing (spec US1 AS5).

## 4. Starting management
1. In the Deal admin, open a `closed` deal whose landlord has a payout account and run "Start management". The first due date defaults to move-in + advance months. Save it.
2. `docker compose logs api` shows `[SMS to <landlord phone>]` with a code. The caretaker gets nothing. Enter a wrong code: it is refused. Enter the right one: the tenancy is `active`, its months are listed, and the logs show the tenant and landlord messages. The landlord's message has the 5% fee and no tenant phone.
3. "Start management" on a deal that is not closed, on a landlord without a payout account, or on an already managed deal is refused with the reason.

## 5. Reminders and the overdue notice
```bash
docker compose exec api python manage.py process_rent --today <due date − 3 days>
docker compose exec api python manage.py process_rent --today <due date − 3 days>   # nothing new
docker compose exec api python manage.py process_rent --today <due date + 7 days>
```
- The first run sends one tenant reminder (`[SMS to +255700000097]`, in the tenant's language). The second sends nothing.
- The `+7` run sends one tenant reminder (not three) and one landlord overdue notice, to the caretaker if set, with no tenant phone. Running it again sends nothing.
- Pause the tenancy and run it again: nothing is sent.

## 6. Paying rent in the app
1. Log in as `+255700000097` (code from the logs). Open Settings, then My home. The rent card shows the next due date, the amount and "N days late". Older months are listed.
2. Tap Pay, choose M-Pesa, enter the number and confirm. The wait screen polls. Run:
   ```bash
   docker compose exec api python manage.py simulate_payment <request_id> approve
   ```
   The month shows paid, and the logs show the tenant receipt and `[Payout TSh 237,500 …]` for rent 250,000 − 5%. Settle the payout with `simulate_payment <payout request_id> approve`. The landlord message shows collected, fee and sent amounts.
3. Repeat the approve call: the response is `duplicate`, with no second payout.
4. Pay the next month by bank transfer. You see the account details and an `RM-…` reference. Decline it with `simulate_payment`: the month stays open and can be retried.
5. Try paying a month two months ahead (`too_early`) and a newer month while an older one is open (`not_oldest`): both are refused.

## 7. Staff tools
- RentMonth admin with the "Overdue" filter shows the overdue demo month with its days late. "Record off-platform payment" without a note is refused; with a note, the month is `paid_outside`, there is no payout and reminders stop.
- Pause, then resume, a tenancy: the tenant's card shows "paused" and Pay is disabled while it is paused.
- End a tenancy with "Cancel open months" unchecked: open months stay payable in the app but get no reminders. End another with it checked: they are cancelled. Both parties are told.
- Make a payout fail (decline its attempt): "Retry payout" sends one new attempt, and the month is never paid out twice.

## Results (2026-12-08)

Sections 1, 2, 4, 5 and 7 were run against the Docker stack, with the console SMS, mobile-money, bank, payout and identity backends and `seed_demo --reset`. A host script did the following:
- drove the admin through a logged-in staff session (the listing, gate sign, tenancy, month, payment and payout-attempt actions and their reason and note forms);
- called the API and the public pages over HTTP on `localhost:8000`;
- read OTP codes and log lines from `docker compose logs api`;
- ran `process_rent --today …` and `simulate_payment`;
- checked the database state and `NotificationLog`.

59/59 checks passed. The API side of section 6 ran too, because section 7 needs paid months; the in-app walk-through of section 6 is still T072.

- **Section 1**: `makemigrations --check` found no changes, and migrations were up to date. `pytest` passed (550 tests). `flutter gen-l10n` ran, `flutter analyze` found no issues, and `flutter test` passed (157 tests).
- **Section 2**:
  - "Create gate sign" gave an 8-character code on a verified listing and was refused ("not verified") on a draft.
  - The print view showed "Inapangishwa", the QR SVG, the `ABCD-EFGH` code and the link. The QR encodes the sign link at error level Q (checked with `segno`; a real phone scan is still for the maintainer).
  - `/s/<code>/` returned 200 with the title and rent, `no-store` and `noindex`, and no landlord name, landlord or caretaker phone, or 3-decimal coordinates in the source. `?lang=en` switched the language.
  - Web scans counted 1, stayed 1 on reload (cookie) and reached 2 from a cookie-less browser. `?scan=1` on the API recorded a `via=app` scan.
  - After "Unpublish", the sign API gave `unavailable` with `listing_id: null` and up to 3 same-neighbourhood suggestions, without the old listing. After "Mark verified" it was available again.
  - "Revoke" without a reason re-showed the form; with one, the state became `revoked`. "Reissue" takes an active sign (a revoked one is refused as "already revoked"), so a new sign was created and then reissued. The old code was revoked, and the new one resolved as available with 0 scans.
  - `/s/ZZZZZZZZ/` returned 404, and the API returned 404 `sign_not_found`.
- **Section 4**:
  - The Start form listed the closed deal with the suggested first due date (move-in + advance) and did not offer the `offered` deal or the already managed one. Posting the offered deal was refused. `start_management` refused a landlord without a payout account and an already managed deal, with a reason code.
  - Start (first due date set to today + 10) created a `pending_confirmation` tenancy and redirected to Confirm. The code went by SMS to the landlord's own phone, and nothing went to the caretaker.
  - A wrong code gave "That code is not right." The right one made the tenancy `active` with its months. `rent_started` went to the tenant and the landlord, and the landlord's message had "5%" and no tenant phone.
- **Section 5**:
  - `process_rent --today <due − 3>` sent one tenant reminder, and a re-run sent nothing.
  - `--today <due + 7>` sent one reminder (not three) and one overdue notice to the caretaker, without the tenant's phone. A re-run sent nothing.
  - While paused, `--today <due + 10>` sent nothing.
- **Section 6 (API side)**:
  - `/me/rent/` showed the demo tenant's month 8 days late and payable.
  - An M-Pesa payment returned 201 `pending` with a masked phone and logged `[MobileMoney collect …]`. `simulate_payment … approve` marked the month paid (the poll showed `succeeded`/`paid`), split a 5% fee from the payout (rent − fee), and logged the `rent_paid` receipt. A second approve answered `duplicate`, with no second payout.
  - Paying a newer month while an older one was open gave `not_oldest`.
  - A bank transfer showed the platform account and an `RM-<month>-…` reference. When declined, the month stayed open and payable.
  - After the next month was paid by Airtel, a month due more than a month ahead gave `too_early`.
- **Section 7**:
  - The "Overdue" filter showed the demo month with 8 days late.
  - Pause made the tenant's card `paused` with `payable: false`, and paying returned 409 `management_paused`. Resume made the card active and payable again.
  - "Record off-platform payment" without a note re-showed the form. With a note, the month became `paid_outside` with no payout, and no reminders followed.
  - A declined payout attempt plus "Retry payout" created exactly one new attempt. After that attempt was approved (`paid_out`), "Retry payout" was refused, with no third attempt. The landlord's `rent_payout` message had no tenant or payer phone.
  - "End management" without "Cancel open months" kept the open months, told both parties and sent no more reminders. The kept-open month (due in 41 days) answered `too_early` today and is payable two days before its due date. Ending the demo tenancy with the box ticked cancelled its open months and told both parties.

Sections 3 and 6 (in the app on the emulator) are for the maintainer (T072).
