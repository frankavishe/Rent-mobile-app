# API Contract v1 — Phase 2 additions

Base `/api/v1/`, JSON unless noted. Errors: `{"detail": "...", "code": "..."}` or field errors. Phase 1 endpoints are
unchanged except that `ListingDetail` gains `"water_source": "piped_inside"`. Lists are paginated (20 per page,
`{"count", "next", "previous", "results"}`).

## Landlord requests (auth)

### POST /landlord-requests/
Body:
```json
{"lat": -6.7761, "lng": 39.2264, "contact_phone": "0712 345 678",
 "listing_type": "master", "note": "Near Shekilango Rd"}
```
`listing_type`, `note` optional; `contact_phone` defaults to the user's phone when omitted.
→ **201** `MyRequest`
- 400 `code=invalid_phone`, field errors for lat/lng/note
- 401 when anonymous
- 429 `code=request_rate_limited` (more than 5 in 24 h)

### GET /me/landlord-requests/ → **200** paginated `MyRequest`
```json
{"id": 12, "status": "assigned", "listing_type": "master", "note": "...", "contact_phone": "+255712345678",
 "lat": -6.7761, "lng": 39.2264, "created_at": "...", "rejection_reason": ""}
```
Only the requester's own requests. Never includes the scout's identity.

## Scout (auth + role scout; everyone else, including staff, 403 `code=not_scout`)

### GET /scout/assignments/ → **200** paginated `Assignment`, newest first
```json
{"id": 12, "status": "assigned", "contact_phone": "+255712345678", "listing_type": "master",
 "note": "...", "pin_lat": -6.776123, "pin_lng": 39.226401, "area": "Sinza Mori",
 "consent": {"method": "sms", "collected_at": "..."} , "rejection_reason": "", "assigned_at": "..."}
```
`consent` is `null` until recorded. `area` = nearest neighbourhood name. Only requests where
`assigned_scout == me` and not closed.

### GET /scout/assignments/{id}/ → **200** `Assignment` · **404** if not assigned to me

### POST /scout/assignments/{id}/consent/sms/
Sends a consent code to `contact_phone`; moves `assigned → visited`.
→ **200** `{"phone": "+255712345678", "expires_in": 300, "resend_in": 60}`
Only an `assigned` request moves to `visited`; other statuses are left as they are.
- 429 `code=otp_rate_limited` · 404 not assigned · 409 `code=request_closed` · 409 `code=consent_recorded`
  (consent already exists)

### POST /scout/assignments/{id}/consent/sms/verify/
Body `{"code": "123456"}` → **200** `{"method": "sms", "collected_at": "..."}`. When consent is already recorded,
returns it with 200 (idempotent).
- 400 `code=invalid_code` · `code=code_expired` · `code=too_many_attempts` · 404 not assigned ·
  409 `code=request_closed`

### POST /scout/assignments/{id}/visit/   (multipart/form-data)
Fields:

| Field | Notes |
|---|---|
| `client_visit_id` | UUID, idempotency key |
| `capture_lat`, `capture_lng`, `capture_accuracy_m`, `captured_at` (ISO 8601), `is_mocked_location` | from the device at recording start |
| `mismatch_explanation` | required when the server finds distance > 150 m |
| `title`, `description`, `landlord_name` | |
| `listing_type`, `neighborhood` (slug), `rent_tsh` (int), `advance_months` | |
| `luku_meter` (`own\|shared\|none`), `water_source` (`piped_inside\|shared_tap\|none\|other`), `water_tank` (bool), `amenities` (repeatable), `landmark` | |
| `video` (repeatable, 1–2, mp4) + `video_poster` (repeatable, same count, jpg) | required |
| `photo` (repeatable, 0–10) | optional |
| `consent_slip` (jpg) | required only when no SMS consent exists; records `method=manual`. Ignored when SMS consent exists. A new slip on resubmission replaces the old one and needs staff confirmation again |

→ **201** `{"visit_id": 5, "status": "submitted", "distance_m": 42, "location_mismatch": false}`
→ **200** same body when `client_visit_id` was already processed (idempotent retry)
- 400 `code=consent_required` · `code=mismatch_explanation_required` · `code=video_required` · field errors
- 404 not assigned to me (incl. after reassignment) · 409 `code=request_closed` · `code=already_approved`

### GET /scout/earnings/ → **200**
```json
{"pending_total_tsh": 8000, "paid_total_tsh": 4000, "count": 3, "next": null, "previous": null,
 "results": [{"id": 1, "listing_title": "Master room, Sinza Mori", "amount_tsh": 4000,
              "status": "pending", "created_at": "...", "paid_at": null}]}
```
Only my entries. Totals cover all my entries, not just the page.

## Staff (Django admin, no public API)

Admin actions on `LandlordRequest` (assign scout, close with reason), `ScoutVisit` (approve, reject with reason,
confirm consent slip, view slip through a staff-only view), `ScoutPayout` (mark paid, revert with reason),
`ScoutSettings` (edit payout rate).

## Privacy invariants (tested)

- No tenant-facing response (`/listings/`, `/listings/{id}/`, `/me/favourites/`, `/neighborhoods/`) contains
  `landlord`, `location`, `verified_location`, `verified_scout`, request pin, contact phone, consent or visit data, or
  coordinates with more than 3 decimals.
- `/me/landlord-requests/` never contains scout identity.
- `/scout/**` returns a request's contact phone and pin only to its currently assigned scout.
- Consent slip files are not reachable under `/media/`.
