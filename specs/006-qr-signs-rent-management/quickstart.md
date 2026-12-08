# Quickstart: Phase 6 validation

These steps prove the phase works from end to end. Endpoint shapes are in [contracts/api.md](./contracts/api.md) and field rules in [data-model.md](./data-model.md).

## 0. Prerequisites
```bash
cp .env.example .env            # new keys: PLAY_STORE_URL, ANDROID_APP_PACKAGE, ANDROID_CERT_SHA256
docker compose up -d --build
docker compose exec api python manage.py migrate
docker compose exec api python manage.py seed_demo --reset
```
`seed_demo` adds an active gate sign on one verified listing. It also adds a closed demo deal that is already under management for the demo tenant `+255700000097`, with one month due today and one 8 days overdue.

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
