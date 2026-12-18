# Quickstart: Staff Web (Phase 8)

Validation guide. Endpoints are in [contracts/api.md](./contracts/api.md), pages in [contracts/web-routes.md](./contracts/web-routes.md), and records in [data-model.md](./data-model.md).

## 1. Setup

```bash
cp .env.example .env                       # console backends (dev)
docker compose up -d --build               # db, api, scheduler, web (:3000)
docker compose exec api python manage.py migrate
docker compose exec api python manage.py seed_demo --reset
```

Open http://localhost:3000. You land on `/en/login`. Sign in as the demo staff member **+255711000001**: request a code, then read it from `docker compose logs api | grep "SMS to +255711000001"`.

Automated checks:

```bash
docker compose run --rm api pytest tests/test_staff_*.py tests/test_privacy.py
docker compose run --rm api pytest                       # the full suite still passes
cd web && npm ci && npm run lint && npm run typecheck && npm test && npm run build
uv run --no-project --with pytest --with requests pytest e2e/   # includes e2e/test_staff_*.py
cd web && npx playwright test                            # smoke run against the stack
```

## 2. Security (FR-001–FR-006, FR-016, SC-002)

| # | Step | Expected |
|---|---|---|
| 2.1 | Request a code for the demo tenant `+255700000097` | The same "code sent" screen appears, but no SMS shows in the logs; entering any code says the code is wrong; no user is created |
| 2.2 | Request a code for an unknown number | As 2.1; `User` count unchanged |
| 2.3 | Get an app token for a staff member (`POST /api/v1/auth/otp/verify/`) and call `GET /api/v1/staff/dashboard/` with it | 403 `not_staff` |
| 2.4 | `curl http://localhost:8000/api/v1/staff/dashboard/` with no token | 401 |
| 2.5 | Signed in, copy a consent-slip address, open it in a private window | Sent to sign-in; no image |
| 2.6 | In the browser dev tools, check `document.cookie` | No `dd_staff_*` cookie visible |
| 2.7 | Remove the staff flag from a second staff user while they are signed in, then have them click anything | Their next action fails and they are sent to sign-in |
| 2.8 | Visit `/admin/` as a staff (non-superuser) member | Refused; a superuser still gets in |

## 3. US1: dashboard and listings

1. The dashboard shows counts. Click **Draft listings**; the list total equals the card.
2. **New listing**: fill in the fields, drop the pin on the map, save the draft. Upload two photos (thumbnails appear) and a video without a poster (refused), then with a poster (accepted).
3. Add windows Mon 09:00–12:00 and Mon 11:00–13:00 → refused (overlap). Fix and save. Add a blocked date.
4. **Mark verified** → status verified; the listing shows in the mobile feed (`GET /api/v1/listings/`) without landlord or exact location.
5. Try **Mark verified** on a listing that came from a scout visit → refused with the reason.
6. **Create gate sign** → the sign appears; **Print** opens an A4 page; scan the QR with a phone → `/s/<code>`.
7. **Audit** shows `listings.create`, `listings.media_add`, `listings.windows`, `listings.mark_verified` and `listings.create_sign` with you as the actor.

## 4. US2: scouting

1. Submit a visit for the seeded assigned request as the demo scout `+255711000002` (API, as in Phase 2 quickstart §3).
2. Dashboard → **Visits to review** → open it: media, pin vs capture on the map, distance, checklist. Open the consent slip.
3. **Reject** with no reason → refused; with a reason → the scout sees it. Resubmit, then **Approve** → the listing is verified with the scout's details; a payout is pending.
4. **Scout payouts**: select it → **Mark paid**; **Revert** without a reason → refused.
5. **Landlord requests**: assign a new request to the demo scout; assigning to a tenant is refused.

## 5. US3: viewings, deposits and messages

1. Book and pay a viewing as the demo tenant (Phase 4 quickstart §2), using `simulate` in the staff web (**Deposits → Attempts → Simulate approve**).
2. **Viewings → booking → Mark attended** → the deposit refund starts; the message log shows the tenant SMS.
3. On the seeded credited deposit, **Reverse** → refused while the credit is reserved by the offered deal.
4. Make the fake refund fail (`fail_next` in the shell, or decline the refund attempt with Simulate), then **Retry refund** → refunded.
5. **Messages**: resend a failed message → a new log row appears.
6. With `MOBILE_MONEY_BACKEND` set to a non-console class, reload: Simulate buttons are gone, and `POST …/simulate/` → 403 `simulate_unavailable`.

## 6. US4: deals

1. On the second seeded `offered` deal, as the tenant, sign (NIDA, then code) and pay by wallet (Phase 5 quickstart §4); approve with Simulate.
2. **Deals → deal → Landlord signing**: NIDA `0000…` → "not found"; then the seeded landlord NIDA → code sent to the landlord's own phone (check the logs: not the caretaker). Enter the code → signed; the listing is rented; the payout is sent; Simulate the payout success.
3. Cancel the other offered deal with a reason → the tenant's credit is released.
4. On a lender-funded or bank payment, **Mark refunded** without a reference → refused.
5. Two browser windows on the same paid deal: click **Cancel** in one and **Send payout** in the other → one succeeds and the other shows "conflict" with the current status; only one money movement happens.

## 7. US5: signs and rent

1. **Signs**: revoke the seeded sign without a reason → refused; with a reason → `/s/<code>` shows revoked. **Reissue** → a new code and print page.
2. **Rent → tenancy (seeded, 8 days overdue)**: the months table shows overdue. **Record off-platform payment** without a note → refused; with a note → paid outside, no fee, no payout.
3. **Rent → Start**: only eligible deals are listed; start one → a code goes to the landlord; **Resend**, then **Confirm** → active with months built.
4. **Pause** → the tenant can't pay in the app; **Resume**; **End** with "cancel open months".

## 8. US6: add-on services

1. As the tenant, buy LUKU for a meter ending `9999` (the first delivery fails). In **Bills → purchase**, **Retry delivery** → delivered with a token.
2. As the tenant, request a Kirikuu move. **Moving → move → Quote**: only movers with Kirikuu are offered. Pay (Simulate), **Mark completed** → the mover payout is sent; Simulate its success.
3. **Financing**: on a sent application, **Simulate decision → approved**. After funding (Phase 7 quickstart §6), **Commissions → Mark received** without a reference → refused; with a reference → received.

## 9. US7: settings, people and audit

1. **Settings → Deals**: commission 35 % → refused with the allowed range. **Settings → Deposits**: amount 6000 → saved; a new booking charges TSh 6,000.
2. **People**: remove the scout role from the demo scout → their open assignment returns to new.
3. **Audit**: filter by the deposit settings object → one `settings.update` row with `amount_tsh: [5000, 6000]`.
4. Switch the language to Swahili: every label on the dashboard, a list, a detail page and a dialog is in Swahili.
5. On a phone (or 390 px wide dev tools): the dashboard, a list (cards) and an action dialog are usable.

## 10. Parity checklist (FR-023, SC-001)

Tick each row after doing it in the staff web. The admin is removed only when every row is ticked.

| Area | Admin action / screen | Web | ✓ |
|---|---|---|---|
| People | Users add/edit (role, staff) | `people` | ☐ |
| People | OTP codes (read-only) | `people/otp-codes` | ☐ |
| Listings | Neighbourhoods CRUD | `listings/neighbourhoods` | ☐ |
| Listings | Landlords CRUD + payout account inline | `listings/landlords/[id]` | ☐ |
| Listings | Listing add/edit, location widget, media inline | `listings/[id]` | ☐ |
| Listings | Visiting windows / blocked dates inlines | `listings/[id]` | ☐ |
| Listings | Mark verified / Mark rented / Unpublish / Create gate sign | `listings/[id]` | ☐ |
| Listings | Favourites (read-only) | `listings/favourites` | ☐ |
| Scouting | Landlord requests: assign scout, Close as rejected | `scouting/requests/[id]` | ☐ |
| Scouting | Consent slip view, Confirm consent slip | `scouting/visits/[id]` | ☐ |
| Scouting | Visits: Approve / Reject | `scouting/visits/[id]` | ☐ |
| Scouting | Payouts: Mark paid / Revert | `scouting/payouts` | ☐ |
| Scouting | Scout settings | `settings/scouting` | ☐ |
| Viewings | Bookings: Cancel / Attended / Attended – taking the room / No-show | `viewings/[id]` | ☐ |
| Viewings | Notification log: Resend | `viewings/messages` | ☐ |
| Viewings | Viewing settings | `settings/viewings` | ☐ |
| Deposits | Retry refund / Reverse / Not as advertised | `deposits/[id]` | ☐ |
| Deposits | Payment attempts: Simulate approve/decline | `deposits/attempts` | ☐ |
| Deposits | Deposit settings | `settings/deposits` | ☐ |
| Deals | Issue offer | `deals/[id]` | ☐ |
| Deals | Landlord signature | `deals/[id]` | ☐ |
| Deals | Cancel deal / Send payout | `deals/[id]` | ☐ |
| Deals | Deal payments: Simulate / Mark refunded manually / Retry refund | `deals/payments` | ☐ |
| Deals | Payout attempts: Retry / Simulate | `deals/payout-attempts` | ☐ |
| Deals | Deal settings | `settings/deals` | ☐ |
| Signs | Revoke / Reissue / Print | `signs/[id]`, `print/signs/[id]` | ☐ |
| Rent | Start management / Confirm / Resend code | `rent/start`, `rent/[id]` | ☐ |
| Rent | Pause / Resume / End (cancel open months) | `rent/[id]` | ☐ |
| Rent | Months: Overdue + needs-details filters, Record off-platform payment, Retry payout | `rent/[id]`, `rent` | ☐ |
| Rent | Rent payments: Simulate / Retry refund / Mark refunded manually | `rent/payments` | ☐ |
| Rent | Payout attempts: Retry / Simulate; Payouts (read-only) | `rent/payout-attempts` | ☐ |
| Rent | Management settings | `settings/rent` | ☐ |
| Bills | Purchases: Retry delivery / Retry refund / Record manual refund / Simulate | `bills/[id]` | ☐ |
| Bills | Saved accounts (read-only); Bill settings | `bills/saved-accounts`, `settings/bills` | ☐ |
| Moving | Moves: Send quote / Cancel / Mark completed / Retry mover payout / Simulate | `moving/[id]` | ☐ |
| Moving | Payout attempts: Retry / Simulate | `moving/payout-attempts` | ☐ |
| Moving | Mover partners; Moving settings | `moving/movers`, `settings/moving` | ☐ |
| Financing | Applications (read-only) + simulate decision | `financing/[id]` | ☐ |
| Financing | Commissions: Mark received; Financing settings | `financing/commissions`, `settings/financing` | ☐ |

## Results

### 2026-12-18 — MVP (M1–M3: setup, foundation, US1), Claude Code, local docker compose

Automated: the full backend suite passes (`pytest`, including `test_staff_auth`, `_permissions`, `_audit`, `_meta`, `_dashboard`, `_listings`, `test_seed_demo`). Web: `npm run lint` (0 errors; 2 intended warnings for full-page navigation on sign-out and on a 401), `npm run typecheck`, `npm test` (10 files, 50 tests) and `npm run build` pass. `docker compose up -d --build web` serves on :3000.

§2 and §3 were driven over HTTP through the web's BFF (`curl` with a cookie jar and the web's `Origin`), the same path the browser takes:

| # | Result |
|---|---|
| 2.1 / 2.2 | Pass: a non-staff number gets `{"sent": true}` and no SMS is logged; verify answers `invalid_code` |
| 2.3 | Pass: an app token for the staff phone → 403 `not_staff` |
| 2.4 | Pass: 401 with no token; a page without a session → 307 to `/api/auth/refresh?next=…`, then login |
| 2.5 | Not run (consent slips belong to US2) |
| 2.6 | Pass by construction: both cookies are `HttpOnly; SameSite=strict` (access `Path=/`, refresh `Path=/api`); not checked in a browser's dev tools |
| 2.7 | Covered by `test_staff_permissions.py` (demoted token → 403); not run in a browser |
| 2.8 | Covered by `test_staff_permissions.py` (admin is superuser-only); not run in a browser |
| extra | Pass: a cross-origin `POST` through the proxy → 403 `bad_origin`; logout → 204 and the next call → 401 |
| 3.1 | Pass: the draft card (4) equals the draft list total (4) |
| 3.2 | Partly: a PNG upload streamed through the proxy → 201, the thumbnail is served at `/media/…` through the web (200 `image/jpeg`). The form, the map pin and the video/poster rules were checked in the web tests, not in a browser |
| 3.3 | Pass: overlapping Monday windows → 400 with the overlap message; fixed windows → 200; a blocked date saved (no bookings affected, so no warnings) |
| 3.4 | Pass: mark verified → `verified`, `X-Staff-Action` set; a second try → 409 `conflict` with `status`; `GET /api/v1/listings/747/` shows it with no `landlord` or `location` |
| 3.5 | Pass: a scout-sourced listing → 409 `scout_listing` with the reason |
| 3.6 | Partly: create gate sign → active sign `K96X-YWMS`. Printing and scanning the QR wait for the signs pages (US5) |
| 3.7 | Pass: the audit trail for the listing shows `listings.media_add`, `mark_verified`, `windows`, `blocked_dates` and `create_sign` with the demo staff user as the actor |

Still to do by hand in a browser: the §3 form walk-through (map pin, two photos, a video with and without a poster) on a desktop and a phone width.

### 2026-12-18 — US2 scouting (M4), Claude Code, local docker compose

Automated: the full backend suite passes, including the new `test_staff_scouting.py` (18 tests, with a `transaction=True` race where two approvals of one visit give 200 + 409, one payout and one audit row) and the `assign_scout` admin tests in `test_scouting_requests.py`. Web: `npm run lint` (0 errors, the same 2 intended warnings), `npm run typecheck`, `npm test` (12 files, 58 tests, adding `visit-review` and `scout-payouts`) and `npm run build` pass. `docker compose up -d --build web` serves the scouting pages.

§4 was driven over HTTP against the running stack (a script, with the API on :8000 and the web BFF on :3000 using the demo staff session cookies), on the dev database's request #112 (assigned to the demo scout):

| # | Result |
|---|---|
| 4.1 | Pass: the demo scout submitted a visit with a video, poster, photo and a paper consent slip |
| 4.2 | Pass: the visit detail has 2 media, the pin and capture point, 33 m (no mismatch) and the checklist. The slip streams with `no-store, private` from the API, 401 without a token, and through the web proxy (`/api/staff/scouting/consents/<id>/slip`), which is the `img` src on the rendered page. `/en` and `/sw` scouting pages render 200 |
| 4.3 | Pass: reject with no reason → 400 `reason_required`; with a reason → rejected and the scout's assignment shows it. After a resubmit (new slip), approve → 409 until **Confirm consent slip**, then approve → the listing is verified with the scout as `verified_scout`, and a pending payout exists |
| 4.4 | Pass: bulk mark paid → `updated` holds the payout; revert with no reason → 400 `reason_required` |
| 4.5 | Pass: assigning a new request to the demo tenant → 400 `not_scout`; to the demo scout → assigned |
| audit | Pass: the visit's history has `scouting.reject` and `scouting.approve` by the demo staff user |

Still to do by hand in a browser: the leaflet map with both markers, the media gallery and the dialogs on a desktop and a phone width (covered in the web tests with the map mocked).

