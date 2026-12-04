# Quickstart: Viewing Scheduler + Notifications

Proves Phase 3 end to end. Contracts are in [contracts/api.md](./contracts/api.md) and the model is in [data-model.md](./data-model.md).

## 1. Backend
```bash
docker compose up -d --build              # db, api and the new scheduler service
docker compose exec api python manage.py migrate
docker compose exec api python manage.py seed_demo --reset
docker compose run --rm api pytest        # all green, including tests/test_viewings_*.py
```
`seed_demo` gives the verified listings windows of Mon–Sat 09:00–12:00 and 15:00–18:00. One demo landlord has a caretaker on WhatsApp.

## 2. API smoke test (curl)
1. Log in as the tenant `+255700000098`: `POST /api/v1/auth/otp/request/`, read the code from `docker compose logs api`, then `POST /api/v1/auth/otp/verify/` → access token.
2. `PATCH /api/v1/me/` `{"full_name": "Asha Demo"}`.
3. `GET /api/v1/listings/{id}/viewing-slots/` → days with slots, none sooner than 2 hours from now.
4. `POST /api/v1/viewings/` with the first slot → 201. `docker compose logs api` shows:
   - `[SMS to +255…]` or `[WhatsApp to +255…]` alert with "Asha Demo" and the time, without the tenant's phone
   - `[SMS to +255700000098]` confirmation
5. POST the same slot again → 409 `slot_taken`. Book another slot on the same listing → 409 `listing_already_booked`.
6. `GET /api/v1/me/viewings/` lists it. `POST /api/v1/me/viewings/{id}/cancel/` → `cancelled_tenant`, and the logs show a cancellation to the landlord/caretaker.
7. Reminders: book a slot about 2 hours ahead, then run `docker compose exec api python manage.py send_viewing_reminders` twice. One reminder is sent, with a map link.

## 3. Admin
- `/admin/` → a listing. Add a window and a blocked date. The slots endpoint no longer offers that date.
- **Viewing bookings**: cancel one with a reason. Both sides get messages.
- Mark a past booking no-show. Marking a future one is refused.
- **Notification logs**: resend creates a new log entry.

## 4. Mobile
```bash
cd mobile
flutter gen-l10n && flutter analyze && flutter test
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```
Emulator walk-through:
1. Open a listing → **Book a viewing**. If logged out, you're sent to log in and then come back to the slot picker.
2. With no name on the account, a name dialog appears first.
3. Pick a day and a slot → confirmation, then **My viewings** shows it under Upcoming.
4. Open the viewing. On a later day there's no exact pin; for a viewing booked today the map shows the exact pin.
5. Cancel → the status is Cancelled and the slot reappears in the picker.
6. Switch the language to Kiswahili: every viewing screen is translated.
7. Settings → **My viewings** appears only when logged in.

## Results (2026-12-04)
- Section 1:
  - `pytest`: 248 passed
  - `seed_demo --reset`: OK; the windows are seeded
  - the `scheduler` service logs "Sent 0 viewing reminder(s)." every 5 minutes
- Section 2, API smoke test with curl against the running stack:
  - 11 bookable days returned (today after hours and Sundays excluded)
  - booking → 201
  - landlord SMS alert in Swahili with "Asha Demo" and the time, without the tenant phone, plus the tenant confirmation SMS
  - caretaker listing → `[WhatsApp to +255715100001]` alert
  - same slot again → `slot_taken`; another slot on the same listing → `listing_already_booked`
  - cancel → `cancelled_tenant`, plus a cancellation SMS to the landlord
  - reminder command run twice → 1 reminder with an OSM link, then 0
- Section 3, admin: covered by `tests/test_viewings_admin.py`:
  - pages and inlines render
  - staff cancel notifies both
  - no-show is allowed for past viewings and refused for future ones
  - resend works
  - a warning appears for rented listings and for blocked dates

  Not clicked through in a browser.
- Section 4, mobile:
  - `flutter analyze`: clean
  - `flutter test`: 96 passed
  - The emulator walk-through is still to be run by the maintainer.
