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

## Notes: run of 2026-12-04 (T060)

The run used the Pixel 10 Pro XL emulator (virtual-scene camera, `adb emu geo fix` for GPS, airplane mode through
`cmd connectivity`) with the app in Swahili. Admin steps ran the real admin forms and changelist actions as a staff user,
through Django's test client in `manage.py shell`, with no browser clicks. Role changes went through `user.save()`, so
the role signal fired. Every step passed.

- §1: backend `pytest` green. `flutter gen-l10n` ran and `flutter analyze` is clean. `flutter test` passes (83 tests,
  including the ARB parity check).
- §2:
  - Logged out, the FAB went to login, then straight back to the pre-filled form (2.3).
  - Request #18 was saved with the pin in Sinza Mori and showed as *Mpya* (New) in My requests.
  - The 6th request was refused with the "too many requests" message.
  - The tenant API leaks no request data.
  - #18 was flagged `possible_duplicate` because an earlier test request sits at the same point. That is correct.
- §3:
  - `0711 000 003` had no Scout tab. After the role change, the tab appeared on app resume.
  - The admin assignment set *assigned*.
  - The tab showed the area, phone and pin.
  - A non-scout got 403 `not_scout`.
- §4: the bilingual consent SMS was logged and the status became *Visited*. A wrong code was refused (400) and
  the right code recorded the consent.
- §5:
  - Only the live camera was offered. The 3-minute countdown worked.
  - Submit created a draft listing with the video and poster: `distance_m` 0, 404 for tenants, not in the feed.
  - The mismatch case (about 4 km) asked for an explanation and blocked an empty one. The server stored
    `location_mismatch` and the explanation.
  - With location denied, recording was blocked with the explanation.
- §6:
  - The manual slip, video and checklist all worked offline, and the visit showed *Waiting to upload*. It
    survived force-stop and restart.
  - Back online, it uploaded once with `method=manual`. The slip is 404 under `/media/`. The admin slip view
    gives 200 to staff and redirects anyone else.
  - Reassignment: the refresh dropped the queued draft and showed why. This happened before any upload, so the
    upload 404/409 refusal path wasn't reached in this run; `visit_queue_test.dart` covers it.
- §7:
  - Approving the SMS visit verified the listing with scout, capture point and time; the tenant API shows only
    3-decimal coordinates.
  - The manual-consent visit was refused until the slip was confirmed, then approved.
  - Reject took a reason. The scout saw the reason and the listing stayed hidden. The resubmission updated the
    same visit and listing.
  - Earnings showed TSh 8,000 pending. After the rate change to 5,000, the next approval created a TSh 5,000
    entry and left the old ones as they were.
  - After marking one entry paid, paid showed TSh 4,000.
  - Unpublish, then re-approval, kept a single payout entry. The listing admin's "Mark verified" refused the
    scouted listing.
- §8: the role changed back to tenant. The open assignment (#22) went back to *New* with no assignee, payouts
  remained, and the Scout tab disappeared on resume.

Fixes made during the run (with tests):
- The capture screen's video chips now show the poster still (§5.2).
- Reselecting the Scout tab now refreshes assignments and retries queued uploads (§6.4). Before, the
  indexed-stack shell built the screen only once, so the retry ran only the first time the tab opened.
  Regression test in `scout_gating_test.dart`.
- The earnings provider is now auto-disposed, so reopening the screen shows totals after staff mark entries paid
  (§7.6). Before, it kept the first load. Regression test in `earnings_test.dart`.

Seen in the run but not required by the spec, so left as is:
- The assignment detail screen shows no "Waiting to upload" label; the list badge does.
- A resubmission after rejection starts from an empty checklist.
- The offline banner appears only after a refresh has failed.
