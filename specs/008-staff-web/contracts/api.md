# Staff API Contract (Phase 8)

Base: `/api/v1/staff/`. JSON unless noted. Only the staff web's BFF calls this API (contracts/web-routes.md).

## Common rules

- **Auth**: `Authorization: Bearer <staff access token>`, where the token has the claim `scope=staff`. A missing, expired or invalid token gets 401 `{"detail", "code": "not_authenticated" | "token_not_valid"}`. A valid token that isn't staff-scoped, or a user who is not active `is_staff`, gets 403 `{"detail", "code": "not_staff"}`. Only the `auth/otp/*` and `auth/token/refresh/` endpoints are open.
- **Errors**: `{"detail": str, "code": str}`, plus `field_errors` `{field: [msg]}` on 400 validation errors. The codes used across endpoints:
  - `reason_required` (400)
  - `invalid_phone`, `invalid_amount`, `invalid_location` (400)
  - `conflict` (409, adds `"status": <current status>`)
  - `not_found` (404)
  - `simulate_unavailable` (403)
  - domain codes passed through from the services (e.g. `nida_not_found`, `nida_name_mismatch`, `not_scout`, `not_eligible`, `action_refused`), each with the HTTP status from `staff/errors.py`.
- **Lists**: `?page=`, `?page_size=` (default 20, max 100), `?search=`, `?ordering=` (fields named per list; `-` for descending), plus the list's filters. The response is `{"count", "next", "previous", "results": [...]}`.
- **Actions**: `POST <resource>/<id>/<action>/`. The response is 200 with the object's fresh detail serialization and an optional `"warnings": [str]`. Every successful mutation writes one `StaffAction`; the response header `X-Staff-Action: <id>` names it.
- **Reasons**: where an action is marked **R**, the body needs a non-blank `reason` (≤ 500 chars). **N** means a `note` and **Ref** a `reference`.
- **Money** is integer TSh. **Times** are ISO 8601 with offset (`+03:00`). **Dates** are `YYYY-MM-DD`.
- **Simulate** (marked **Sim**): body `{"outcome": "approve" | "decline"}`. Allowed only when the matching `meta.console` flag is true.

## Auth

| Method | Path | Body → Response |
|---|---|---|
| POST | `auth/otp/request/` | `{phone}` → 200 `{"sent": true}` for any valid phone; a code is sent only to existing active staff. 400 `invalid_phone`, 429 `otp_rate_limited` |
| POST | `auth/otp/verify/` | `{phone, code}` → 200 `{access, refresh, user: {id, phone, full_name, role, is_superuser}}`. 400 `invalid_code` (also for non-staff phones), `code_expired`, `too_many_attempts`. Never creates a user |
| POST | `auth/token/refresh/` | `{refresh}` (staff-scoped) → 200 `{access, refresh}` (rotated). 401 if the token is invalid or the user is no longer staff |
| GET | `me/` | → the signed-in staff `user` |

## Meta and dashboard

| Method | Path | Response |
|---|---|---|
| GET | `meta/` | `{"console": {"mobile_money", "bank", "payouts", "lender", "bill_pay"}: bool, "languages": ["en","sw"], "public_base_url"}` |
| GET | `dashboard/` | `{"listings_draft", "visits_submitted", "requests_new", "viewings_today", "deals_requested", "deals_awaiting_landlord", "payouts_failed", "payouts_needs_details", "refunds_failed", "rent_overdue", "moves_to_quote", "financing_awaiting_decision", "commissions_owed"}`: int each. `refunds_failed` and `payouts_failed` sum all apps, with a breakdown in `"by_app"` |

## People

| Method | Path | Notes |
|---|---|---|
| GET | `people/users/` | filters `role`, `is_staff`, `is_active`; search phone or name; ordering `date_joined`, `full_name`. Rows `{id, phone, full_name, role, is_staff, is_active, date_joined}`. Live since US2 (the scout select uses `?role=scout&is_active=true`) |
| GET | `people/users/<id>/` | |
| PATCH | `people/users/<id>/` | `{role?, is_staff?, is_active?, full_name?}`. Removing the scout role releases assignments (existing signal). A staff member can't remove their own staff access (400 `action_refused`). Audited `people.update` with changes |
| POST | `people/users/` | `{phone, full_name, role, is_staff}` creates a user (as the admin "add" did; it never happens through login). 400 `invalid_phone`, 409 `conflict` if the phone exists |
| GET | `people/otp-codes/` | read-only; filters `purpose`, `phone`; shows created, expires, attempts and consumed; the code hash is never shown |

## Listings

| Method | Path | Notes |
|---|---|---|
| GET/POST | `listings/neighbourhoods/` | CRUD (`name`, `slug`, `ward`, `district`, `center: {lat, lng}`); rows carry `listing_count` |
| GET/PATCH | `listings/neighbourhoods/<id>/` | |
| GET/POST | `listings/landlords/` | search name or phone; `{full_name, phone, channel, language, caretaker_name?, caretaker_phone?, caretaker_channel?, caretaker_language?, notes?}` (the `Landlord` field names) |
| GET/PATCH | `listings/landlords/<id>/` | includes `payout_account` |
| PUT | `listings/landlords/<id>/payout-account/` | `{kind: wallet\|bank, wallet_provider?, wallet_phone?, bank_name?, account_name?, account_number?}` (deals `LandlordPayoutAccount` validation; the other kind's fields are cleared); returns the account with `masked` |
| GET | `listings/` | filters `status`, `neighbourhood`, `landlord`, `source` (`staff`/`scout`), `not_as_advertised` (bool), `has_media`; search title or landlord; ordering `created_at`, `rent_tsh`, `verified_at` |
| POST | `listings/` | `{title, description, listing_type, rent_tsh, neighbourhood, landlord, location: {lat, lng}, …listing fields}`; creates a draft |
| GET/PATCH | `listings/<id>/` | detail includes exact `location`, landlord, media, windows, blocked dates, signs, `verified_by/at`, `verified_scout`, `media_count`, `not_as_advertised_count`, `allowed_actions` (`mark_verified` unless verified or scout-sourced, `mark_rented` unless rented, `unpublish` unless draft, `create_sign` when verified with no active sign). Write field `neighbourhood` maps to `Listing.neighborhood` |
| POST | `listings/<id>/media/` | multipart `kind` (photo\|video), `file`, `thumbnail` (needed for video), `order`; photos JPEG/PNG/WebP ≤ 10 MB (the `ListingMedia` limit), videos MP4 ≤ 200 MB; `full_clean()`. Media `file_url`/`thumbnail_url` are relative (`/media/…`): the web serves them through its `/media/[...path]` route |
| PATCH/DELETE | `listings/<id>/media/<mid>/` | `{order}` / remove (400 `no_media` when it is the last item of a verified listing) |
| PUT | `listings/<id>/windows/` | `{"windows": [{weekday, start_time, end_time}]}` replaces all; 400 if any overlap (`viewings.services.replace_windows`) |
| PUT | `listings/<id>/blocked-dates/` | `{"dates": [{date, note?}]}` replaces all (the `BlockedDate.note` field); `warnings` lists upcoming bookings on those dates |
| POST | `listings/<id>/mark-verified/` | `Listing.mark_verified(staff)`; 400 `no_media`; 409 `scout_listing` for scout-sourced listings; 409 `conflict` with `status` when already verified |
| POST | `listings/<id>/mark-rented/` | `mark_rented()`; `warnings` lists upcoming bookings |
| POST | `listings/<id>/unpublish/` | `unpublish()`; `warnings` as above |
| POST | `listings/<id>/create-sign/` | `signs.services.create_sign`; 409 if an active sign exists or the listing is not verified |
| GET | `listings/favourites/` | read-only; filters `listing`, `user` |

## Scouting

| Method | Path | Notes |
|---|---|---|
| GET | `scouting/requests/` | filters `status`, `assigned_scout`, `possible_duplicate`, `closed`; search contact phone, requester phone, note; ordering `created_at`, `assigned_at` |
| GET | `scouting/requests/<id>/` | `pin {lat,lng}`, `requester {id, full_name, phone}`, `contact_phone`, `assigned_scout`, `visit_id`, `allowed_actions` (`assign`, `close_rejected`) |
| POST | `scouting/requests/<id>/assign/` | `{scout}` → `assign_scout`; 400 `not_scout` (not an active scout, or no such user); 409 `conflict` on a closed or past-`assigned` request |
| POST | `scouting/requests/<id>/close-rejected/` | **R** → `close_as_rejected`; 409 on an approved or already closed request |
| GET | `scouting/visits/` | filters `status`, `scout`, `mismatch`; search contact phone, scout phone, listing title; ordering `received_at`, `distance_m` |
| GET | `scouting/visits/<id>/` | `media`, `pin`, `capture_point`, `capture_accuracy_m`, `captured_at`, `distance_m`, `mismatch`/`location_mismatch`, `match_radius_m`, `mismatch_explanation`, `checklist` (the captured listing fields + landlord name), consent (`consent_id`, `method`, `collected_at`, `verified_at`, `slip_available`, `needs_confirmation`), `allowed_actions` (`approve`, `reject`, `confirm_consent`) |
| POST | `scouting/visits/<id>/approve/` | `approve_visit`; 409 if not submitted (or the consent slip is unconfirmed) |
| POST | `scouting/visits/<id>/reject/` | **R** → `reject_visit` |
| POST | `scouting/consents/<id>/confirm/` | `confirm_manual_consent`; audited on the consent; the response is the visit detail |
| GET | `scouting/consents/<id>/slip/` | streams the image; `Cache-Control: no-store, private`, `X-Content-Type-Options: nosniff`, `Content-Disposition: inline`; 404 if there is no slip |
| GET | `scouting/payouts/` | filters `status`, `scout`; search scout phone/name, listing title; ordering `created_at`, `paid_at`, `amount_tsh` |
| POST | `scouting/payouts/mark-paid/` | `{"ids": [..]}` (1–100) → `mark_paid(entries, staff)`; one audit row per payout that changed. → `{"updated": [payout…], "skipped": [ids not pending or not found]}`; `X-Staff-Action` lists the audit ids comma-separated |
| POST | `scouting/payouts/<id>/revert/` | **R** → `revert_payout`; 409 if not paid |

## Viewings

| Method | Path | Notes |
|---|---|---|
| GET | `viewings/bookings/` | filters `status`, `listing`, `date` (`today`, `upcoming`, `past`, or `YYYY-MM-DD`); search tenant phone or name |
| GET | `viewings/bookings/<id>/` | includes the deposit summary |
| POST | `viewings/bookings/<id>/cancel/` | **R** → `cancel_by_staff` |
| POST | `viewings/bookings/<id>/attended/` | `{taking_room: bool}` → `mark_attended` |
| POST | `viewings/bookings/<id>/no-show/` | `mark_no_show` |
| GET | `viewings/messages/` | NotificationLog; filters `status`, `channel`, `kind`, `booking`, `subject` |
| POST | `viewings/messages/<id>/resend/` | `resend(log)` |

## Deposits

| Method | Path | Notes |
|---|---|---|
| GET | `deposits/` | filters `status`, `needs_review`, `not_as_advertised`, `listing` |
| GET | `deposits/<id>/` | includes attempts and credit |
| POST | `deposits/<id>/retry-refund/` | `retry_refund` |
| POST | `deposits/<id>/reverse/` | **R** → `reverse`; 409 when the credit is reserved by a deal |
| POST | `deposits/<id>/not-as-advertised/` | **N** → `report_not_as_advertised` |
| GET | `deposits/attempts/` | PaymentAttempt; filters `kind`, `status` |
| POST | `deposits/attempts/<id>/simulate/` | **Sim** (`mobile_money`) |

## Deals

| Method | Path | Notes |
|---|---|---|
| GET | `deals/` | filters `status`, `payout_status`, `listing`, `funded_by`; search reference or tenant |
| GET | `deals/<id>/` | snapshot, lease (sw/en), signatures (full NIDA for staff), payments, payout, `allowed_actions` |
| POST | `deals/<id>/issue-offer/` | `{move_in_date, advance_months, rent_tsh}` → `issue_offer` |
| POST | `deals/<id>/landlord-signing/start/` | `{nida}` → `start_landlord_signing` (identity check, SMS code to the landlord's own phone); 400 `nida_not_found` / `nida_name_mismatch`; 409 `not_signed` |
| POST | `deals/<id>/landlord-signing/sign/` | `{code}` → `landlord_sign`; 400 `invalid_code` |
| POST | `deals/<id>/cancel/` | **R** → `cancel_deal(…, expect=<status seen>)`; 409 if the status has changed |
| POST | `deals/<id>/send-payout/` | `send_payout` (needs details) or `retry_payout` (failed); 400 `needs_details` without an account |
| GET | `deals/payments/` | DealPayment; filters `kind`, `method`, `status` |
| POST | `deals/payments/<id>/simulate/` | **Sim** (`mobile_money` or `bank` by method) |
| POST | `deals/payments/<id>/mark-refunded/` | **Ref** → `mark_refunded_manually` (bank and lender refunds) |
| POST | `deals/payments/<id>/retry-refund/` | `retry_refund` |
| GET | `deals/payout-attempts/` | filters `status` |
| POST | `deals/payout-attempts/<id>/retry/` | `retry_payout(deal)` |
| POST | `deals/payout-attempts/<id>/simulate/` | **Sim** (`payouts`) |

## Signs

| Method | Path | Notes |
|---|---|---|
| GET | `signs/` | filters `status`, `listing`; shows `display_code`, `link`, `scan_count`, `last_scan_at` |
| GET | `signs/<id>/` | includes scans per channel |
| GET | `signs/<id>/qr.svg` | `image/svg+xml` (`signs.codes.qr_svg`) |
| POST | `signs/<id>/revoke/` | **R** → `revoke_sign` |
| POST | `signs/<id>/reissue/` | **R** → `reissue_sign`; returns the new sign |

## Rent

| Method | Path | Notes |
|---|---|---|
| GET | `rent/eligible-deals/` | `eligible_deals()` with `suggested_first_due` |
| POST | `rent/tenancies/` | `{deal, first_due_date?, end_date?}` → `start_management`; 400 `not_eligible` |
| GET | `rent/tenancies/` | filters `status` |
| GET | `rent/tenancies/<id>/` | months, payments, payouts |
| POST | `rent/tenancies/<id>/confirm/` | `{code}` → `confirm_management` |
| POST | `rent/tenancies/<id>/resend-code/` | `resend_code` |
| POST | `rent/tenancies/<id>/pause/` | **R** → `pause` |
| POST | `rent/tenancies/<id>/resume/` | **R** → `resume` |
| POST | `rent/tenancies/<id>/end/` | **R** + `{cancel_open_months: bool}` → `end_management` |
| GET | `rent/months/` | filters `status`, `display_status` (`overdue` …), `payout_needs_details`, `tenancy` |
| POST | `rent/months/<id>/record-offline/` | **N** → `record_offline_payment` |
| POST | `rent/months/<id>/retry-payout/` | `send_payout` (needs details) or `retry_payout` (failed) |
| GET | `rent/payments/` | filters `kind`, `method`, `status` |
| POST | `rent/payments/<id>/simulate/` | **Sim** |
| POST | `rent/payments/<id>/retry-refund/` | `retry_refund` |
| POST | `rent/payments/<id>/mark-refunded/` | **Ref** → `mark_refunded_manually` |
| GET | `rent/payouts/` | read-only |
| GET | `rent/payout-attempts/` | filters `status` |
| POST | `rent/payout-attempts/<id>/retry/` | `retry_payout(month)` |
| POST | `rent/payout-attempts/<id>/simulate/` | **Sim** (`payouts`) |

## Bills

| Method | Path | Notes |
|---|---|---|
| GET | `bills/purchases/` | filters `kind`, `status`; search account number |
| GET | `bills/purchases/<id>/` | payments, delivery attempts |
| POST | `bills/purchases/<id>/retry-delivery/` | `retry_delivery` |
| POST | `bills/purchases/<id>/retry-refund/` | `retry_refund` |
| POST | `bills/purchases/<id>/manual-refund/` | **Ref** → `record_manual_refund` |
| POST | `bills/purchases/<id>/simulate/` | **Sim** (`mobile_money`); settles the latest collect |
| GET | `bills/saved-accounts/` | read-only |

## Moving

| Method | Path | Notes |
|---|---|---|
| GET | `moving/moves/` | filters `status`, `size`, `payout_status`, `move_date` |
| GET | `moving/moves/<id>/` | includes the eligible movers (`active` and offering the size) |
| POST | `moving/moves/<id>/quote/` | `{mover, price_tsh}` → `send_quote` |
| POST | `moving/moves/<id>/cancel/` | **R** → `cancel_by_staff` |
| POST | `moving/moves/<id>/complete/` | `complete` |
| POST | `moving/moves/<id>/retry-payout/` | `retry_payout` |
| POST | `moving/moves/<id>/simulate/` | **Sim** (`mobile_money`) |
| GET | `moving/payout-attempts/` | |
| POST | `moving/payout-attempts/<id>/retry/` | `retry_payout(move)` |
| POST | `moving/payout-attempts/<id>/simulate/` | **Sim** (`payouts`) |
| GET/POST | `moving/movers/` | MoverPartner CRUD (`name, phone, sizes, wallet_provider, wallet_phone, active`) |
| GET/PATCH | `moving/movers/<id>/` | |

## Financing

| Method | Path | Notes |
|---|---|---|
| GET | `financing/applications/` | filters `status`; read-only; includes the stored consent text, language and time |
| GET | `financing/applications/<id>/` | |
| POST | `financing/applications/<id>/simulate-decision/` | **Sim** (`lender`) `{decision: approved\|declined, plan?}` → `apply_decision` |
| GET | `financing/commissions/` | filters `status` |
| POST | `financing/commissions/<id>/mark-received/` | **Ref** → `mark_commission_received` |

## Settings

`GET`/`PATCH settings/<name>/` for `scouting`, `viewings`, `deposits`, `deals`, `rent`, `bills`, `moving`, `financing`. Each returns the single row's fields. `PATCH` runs the model's validators (400 with `field_errors`) and is audited as `settings.update` with `changes`.

## Audit

| Method | Path | Notes |
|---|---|---|
| GET | `audit/` | filters `actor`, `action`, `object_type`, `object_id`, `since`, `until`; ordering `-created_at` (default). Rows: `{id, actor: {id, full_name}, action, object_type, object_id, object_repr, reason, changes, created_at}` |
