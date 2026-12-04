# API Contract v1: Phase 3 additions

Base `/api/v1/`, JSON. Errors are `{"detail": "...", "code": "..."}` or field errors. Times are ISO 8601 with the `+03:00` offset. Phase 1 and 2 endpoints are unchanged.

## Viewing slots (public)

### GET /listings/{id}/viewing-slots/
Query: `from` (date, default today), `to` (date, default `from` + horizon − 1). The range is clipped to `[today, today + horizon_days − 1]`.

→ **200**
```json
{"slot_minutes": 30,
 "days": [
   {"date": "2026-12-05",
    "slots": [{"starts_at": "2026-12-05T09:00:00+03:00", "ends_at": "2026-12-05T09:30:00+03:00"}]}
 ]}
```
- Only days with at least one free slot are listed.
- A listing with no windows returns `"days": []`.
- 404 if the listing isn't verified.
- 400 field errors for bad dates.

## Bookings (auth)

### POST /viewings/
Body: `{"listing": 7, "starts_at": "2026-12-05T09:00:00+03:00"}`

→ **201** `MyViewing` (below). The landlord/caretaker alert and the tenant confirmation are sent after commit.

| Status | code | When |
|---|---|---|
| 401 | `not_authenticated` | anonymous |
| 404 | `not_found` | listing not verified |
| 400 | `name_required` | user has no `full_name` (set it with `PATCH /me/`) |
| 400 | `slot_unavailable` | not a free slot: outside windows, blocked, too soon, beyond horizon |
| 409 | `slot_taken` | another tenant holds it |
| 409 | `overlapping_booking` | tenant already has a confirmed booking overlapping this time |
| 409 | `listing_already_booked` | tenant already has an upcoming confirmed booking for this listing |
| 409 | `too_many_bookings` | tenant already holds `max_upcoming` upcoming bookings |

### GET /me/viewings/?scope=upcoming|past
- `upcoming` (default): `status=confirmed` and `starts_at >= now`, soonest first.
- `past`: everything else, newest first.
- → **200**, paginated `MyViewing`. `exact_lat`, `exact_lng` and `location_revealed` are always `null`/`false` in lists.

### GET /me/viewings/{id}/
→ **200** `MyViewing` · **404** if it isn't the caller's booking.

```json
{"id": 31, "status": "confirmed",
 "starts_at": "2026-12-05T09:00:00+03:00", "ends_at": "2026-12-05T09:30:00+03:00",
 "listing": {"id": 7, "title": "Master room near Shekilango", "neighborhood": {"slug": "sinza-mori", "name": "Sinza Mori"},
             "landmark": "Near Shekilango Rd", "thumbnail_url": "http://.../t.jpg"},
 "can_cancel": true,
 "location_revealed": false, "exact_lat": null, "exact_lng": null,
 "created_at": "..."}
```
- `status` is one of `confirmed`, `cancelled_tenant`, `cancelled_staff`, `attended`, `no_show`.
- `location_revealed`, `exact_lat` and `exact_lng` (6 decimals) are filled only when the status is `confirmed` and the viewing date is today in Dar es Salaam time.
- The response never contains the landlord, the caretaker, the staff `cancel_reason` or other tenants.

### POST /me/viewings/{id}/cancel/
→ **200** `MyViewing` with `status=cancelled_tenant`. The landlord/caretaker gets a cancellation message.
- 404 if it isn't the caller's booking.
- 409 `not_cancellable` if it isn't confirmed.
- 409 `cancel_cutoff_passed` if within `cancel_cutoff_minutes` of the start (or already started).

## Back-office (Django admin, staff)
- **Listing change page:** inlines for visiting windows and blocked dates. Saving a blocked date that has confirmed bookings, and the "Mark rented"/"Unpublish" actions, show a warning listing the upcoming bookings.
- **Viewing bookings:** filters by status, date and listing. Actions: cancel with a reason (notifies the tenant and the landlord/caretaker), mark attended, mark no-show (past bookings only). There's a notifications inline.
- **Notification logs:** a resend action.
- **Landlord:** channel and language fields for the landlord and the caretaker.
- **Viewing settings:** a singleton.

## Messages (sent through the gateway, sw or en)
| kind | to | contains |
|---|---|---|
| `alert` | caretaker, otherwise landlord, on their channel | tenant full name, listing title + landmark, day + time, "phone-verified via Digital Dalali"; **never the tenant phone** |
| `confirmation` | tenant (SMS) | listing title, neighbourhood, landmark, day + time |
| `reminder` | tenant (SMS), once, `reminder_lead_minutes` before | as confirmation, plus an OSM link to the exact pin when the viewing is today |
| `cancellation` | landlord/caretaker always; tenant too when staff cancel | listing, day + time |
