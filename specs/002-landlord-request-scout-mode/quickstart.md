# Quickstart: Landlord Request + Scout Mode

Proves Phase 2 end to end. Phase 2 is done only when every step below passes.

## Prerequisites

- Phase 1 stack running: `docker compose up -d --build`, then
  `docker compose exec api python manage.py migrate` and `docker compose exec api python manage.py seed_demo`.
- A superuser for the admin (`docker compose exec api python manage.py createsuperuser`).
- Android emulator with a camera (the emulated or virtual-scene camera is fine) and
  `flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000` from `mobile/`.
- Dev SMS codes appear in `docker compose logs api` as `[SMS to +255...]`.

## 1. Automated checks

```bash
docker compose run --rm api pytest                      # all backend tests, incl. test_scouting_*.py and test_privacy.py
cd mobile && flutter gen-l10n && flutter analyze && flutter test
```
Expected: all green, `flutter analyze` reports no issues.

## 2. Landlord request (Story 1)

1. In the app, log in as `0711 000 001`. On the feed, tap the **Nina Chumba / Nyumba** button.
2. Drop a pin in Sinza Mori, keep the pre-filled phone, pick "Master", submit.
   Expected: bilingual confirmation; **Settings → My requests** shows it as *New*.
3. Log out, tap the button again. Expected: login screen, then back to the request form.
4. Submit 5 more requests. Expected: the 6th is refused with the "too many requests" message.
5. Check the tenant feed and `GET /api/v1/listings/`: no request data anywhere.

## 3. Scout role and assignment (Story 2, part 1)

`seed_demo` already creates the demo scout `0711 000 002`, with one demo request assigned to them. To test the role
change, use a fresh number:

1. Log in in the app as `0711 000 003` (creates the user). Expected: no **Scout** tab.
2. Admin → Users → set that user's role to *Scout*. Pull to refresh / reopen the app.
   Expected: **Scout** tab appears.
3. Admin → Landlord requests → assign the request from step 2 to the scout.
   Expected: the request shows in the Scout tab with area, phone and pin; *My requests* for the requester shows *Assigned*.
4. `curl` `GET /api/v1/scout/assignments/` with the requester's token. Expected: 403 `not_scout`.

## 4. Consent by SMS (Story 3)

1. On the assignment, tap **Send consent code**. Expected: `[SMS to +255...]` consent text with a code in the logs;
   status becomes *Visited*.
2. Enter a wrong code. Expected: refused. Enter the logged code. Expected: *Consent received*.

## 5. Capture and submit (Story 2, part 2)

1. In the emulator's extended controls, set the location to the request pin.
2. Tap **Record walkthrough**, record ~20 s, stop. Expected: only the live camera is offered; a poster still is shown.
3. Fill the checklist (LUKU own, water piped inside, rent 150,000, Sinza Mori, amenities, landlord name). Submit.
   Expected: *Submitted*; admin shows a draft listing with the video and `distance_m` under 150; the draft is not in
   the tenant feed and `GET /api/v1/listings/{id}/` is 404.
4. Mismatch: on a second assigned request, set the emulator location ~1 km away and record. Expected: warning; submit
   is blocked until an explanation is entered; admin shows the mismatch flag and explanation.
5. Location off: deny location permission and try to record. Expected: recording blocked with the bilingual explanation.

## 6. Offline capture and manual consent

1. Assign a third request, open the Scout tab online, then turn on airplane mode.
2. Open the assignment, choose **Manual consent**, photograph a paper slip, record the video, fill the checklist, submit.
   Expected: *Waiting to upload*.
3. Kill and restart the app (still offline). Expected: the draft is still *Waiting to upload*.
4. Turn airplane mode off and open the Scout tab. Expected: the visit uploads once, status *Submitted*; admin shows
   `method=manual` and the slip opens only through the admin slip view (`/media/...` path returns 404).
5. Reassignment: queue another offline visit, reassign that request to another scout in admin, go online.
   Expected: the upload is refused, the scout sees why, and the local draft is gone.

## 7. Approve, reject, payouts (Stories 4 and 5)

1. Admin → Scout visits → approve the SMS-consent visit. Expected: listing appears in the tenant feed with approximate
   location only; admin listing shows verified scout, capture location and time; *My requests* shows *Approved*.
2. Try to approve the manual-consent visit before confirming the slip. Expected: refused. Confirm slip, approve.
   Expected: verified.
3. Reject the mismatch visit with a reason. Expected: scout sees the reason; listing stays hidden. Resubmit from the
   app. Expected: back to *Submitted*.
4. Scout tab → **Earnings**: 2 pending entries of TSh 4,000, pending total TSh 8,000.
5. Admin → Scout settings → set rate to 5,000; approve the resubmitted visit. Expected: new entry TSh 5,000; old ones
   unchanged.
6. Admin → mark one entry paid. Expected: earnings screen shows paid total TSh 4,000.
7. Unpublish and re-approve an approved listing. Expected: no second payout entry.

## 8. Role revocation

Admin → set the scout's role back to *Tenant*. Expected: the Scout tab disappears after refresh; their open
assignments return to *New*; payout entries remain.

## Notes: run of 2026-12-04

- §1 Automated: `pytest` (backend) all green, including the updated `test_seed_demo.py`. In `mobile/`,
  `flutter gen-l10n` ran, `flutter analyze` reported no issues, and `flutter test` passed (81 tests, including
  the `l10n_test.dart` ARB parity check).
- Stack: `migrate` had nothing to apply, `check` found no issues, and `seed_demo --reset` seeded 3 landlord requests,
  1 of them assigned to the demo scout `+255711000002`.
- API checks with curl (§2.4, §2.5, §3.4, §4.1–4.2):
  - Requests 1–5 returned 201 and the 6th returned 429 `request_rate_limited`. My requests listed only the user's
    own requests, with no scout fields.
  - The requester got 403 `not_scout` on `/scout/assignments/`. The demo scout saw their assignment with area,
    phone and pin.
  - Sending a consent code logged the bilingual consent SMS. A wrong code returned 400 `invalid_code`.
  - `GET /listings/` contained no request, visit, consent, scout or exact-location keys.
  - The test data was removed afterwards and the demo data reseeded.
- Still to do (emulator and admin): §2.1–2.3, §3.1–3.3, §4.2 entering the correct code, §5–§8.
