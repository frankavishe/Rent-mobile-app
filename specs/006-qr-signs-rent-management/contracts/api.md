# API Contract v1: Phase 6 additions

All paths are under `/api/v1/` unless noted. Errors keep the `{"detail": "...", "code": "..."}` shape from `config/exceptions.py`. Amounts are integer TSh. Dates are `YYYY-MM-DD` (Dar es Salaam), and times are ISO 8601 with the Dar es Salaam offset.

## Gate signs

### GET /signs/{code}/
`AllowAny`. `code` is case-insensitive, and dashes are ignored. The optional `?scan=1` counts one app scan (R4).

→ **200**
```json
{"code": "ABCD-EFGH",
 "state": "available",
 "listing_id": 7,
 "suggestions": []}
```
- `state`: `available` | `unavailable` | `revoked`.
- `listing_id`: set only when `available`; `null` otherwise.
- `suggestions`: when `unavailable`, up to 3 `ListingCard` items (the same shape as `GET /listings/`) from `Listing.verified` in the same neighbourhood. Otherwise it is empty.
- The response never contains landlord fields, phones, `location` or verification data.

| Status | code | When |
|---|---|---|
| 404 | `sign_not_found` | no sign has this code |

## Rent (tenant)

Every `/me/rent/**` endpoint needs a JWT and only returns the caller's own data. Another tenant's ids return 404.

### GET /me/rent/
Paginated (20 per page). Returns the caller's managed tenancies, newest first, excluding `pending_confirmation`.
```json
{"count": 1, "next": null, "previous": null,
 "results": [
  {"id": 3,
   "deal_id": 9,
   "deal_reference": "DL-2026-000009",
   "listing": {"id": 7, "title": "...", "neighborhood": {"slug": "...", "name": "..."}, "landmark": "...", "thumbnail_url": "..."},
   "status": "active",
   "rent_tsh": 250000,
   "next_month": {"id": 41, "due_date": "2027-03-01", "amount_tsh": 250000, "status": "open",
                  "display_status": "due", "paid_at": null, "method": "",
                  "days_left": 2, "days_late": 0, "payable": true},
   "ended_at": null}
]}
```
- `status`: `active` | `paused` | `ended`.
- `next_month`: the oldest open month, or `null`.
- `payable`: `true` only when the month can be paid now (the R9 rules): the month is open, the tenancy is `active` (or `ended` with the month kept open), it is the oldest open month, and it is due no later than one month from today.
- `listing` is the same shape as in `/me/viewings/` (`ViewingListingSerializer`).
- The fee percent and landlord share are not shown to the tenant, because they are a matter between the landlord and the platform.

### GET /me/rent/{tenancy_id}/months/
Paginated (20 per page), newest due date first.
```json
{"id": 40, "due_date": "2027-02-01", "amount_tsh": 250000,
 "status": "paid", "display_status": "paid",
 "paid_at": "2027-01-30T10:12:00+03:00", "method": "mpesa",
 "days_left": 0, "days_late": 0, "payable": false}
```
- `status`: `open` | `paid` | `paid_outside` | `cancelled`.
- `display_status`: one of those, or `upcoming` (due in more than 3 days) | `due` (0–3 days) | `overdue` for open months.
- `method`: `mpesa` | `airtel` | `mixx` | `bank` | `outside` once settled; empty while open.
- `days_left` and `days_late` are 0 for settled months.

### POST /me/rent/months/{id}/pay/
Body: `{"method": "mpesa", "payer_phone": "+255712345678"}`
- `method`: `mpesa` | `airtel` | `mixx` | `bank`.
- `payer_phone` is required for wallets and ignored for `bank`.

→ **201** `RentPayment`:
```json
{"id": 55, "month_id": 41, "status": "pending", "month_status": "open", "method": "bank",
 "amount_tsh": 250000, "payer_phone_masked": null,
 "bank": {"bank_name": "...", "account_name": "...", "account_number": "...", "reference": "RM-41-9F2C"},
 "created_at": "..."}
```
For a wallet payment, `bank` is `null` and `payer_phone_masked` is `"+255 7•• ••• 678"`.

| Status | code | When |
|---|---|---|
| 400 | `invalid_provider` | the method is not one of the four |
| 400 | `invalid_phone` | the payer phone is not a Tanzanian mobile number |
| 409 | `management_paused` | the tenancy is paused |
| 409 | `not_payable` | the month is not open (paid, paid outside or cancelled); months kept open after management ends stay payable |
| 409 | `not_oldest` | an older month is still open |
| 409 | `too_early` | the month is due more than one month after today |
| 409 | `payment_pending` | a wallet collect for this month started less than 5 minutes ago and is still pending (a pending bank transfer or an older wallet collect is closed and replaced) |
| 503 | `payment_unavailable` | the mobile-money gateway is down; nothing was saved |

### GET /me/rent/payments/{id}/
Returns the `RentPayment` above with its current `status` (`pending` | `succeeded` | `failed` | `closed`) and `month_status` (`open` | `paid` | `paid_outside` | `cancelled`). Only collect payments are returned; another tenant's id is 404. The mobile app polls this every 3 s on `/rent/pay/:paymentId` and treats `succeeded` with `month_status=paid` as paid, and anything else that is not `pending` as failed (a success that was refunded shows as failed).

## Payment callback (changed routing only)
`POST /payments/callback/`: the body, signature and responses are unchanged. Unknown deposit and deal ids now fall through to rent payments and rent payout attempts (R10). Only an id unknown to all of them gives **404**. Rent results answer `{"result": "applied" | "duplicate" | "refunded"}`.

## Public pages (outside `/api/`)

### GET /s/{code} and /s/{code}/
An HTML page (R3); the printed link has no trailing slash and both forms answer without a redirect. Swahili by default, `?lang=en` for English. It returns 200 for the available, unavailable and revoked states and 404 for an unknown code. It sends `Cache-Control: no-store` and `X-Robots-Tag: noindex`. It sets a `dd_s_<code>` cookie (10 minutes) when it counts a scan. It never contains the landlord's name, any phone number, coordinates or a street address.

### GET /.well-known/assetlinks.json
A JSON Digital Asset Links statement for `ANDROID_APP_PACKAGE` with `ANDROID_CERT_SHA256` (a comma-separated list is allowed). It returns an empty list when these are unset.

## Staff (Django admin, not part of the public API)
- `admin/signs/gatesign/<id>/print/`: the printable A4 sign.
- Listing admin: the "Create gate sign" action and the signs inline.
- GateSign admin: the "Revoke" and "Reissue" actions (reason required).
- ManagedTenancy admin:
  - the "Start management" form (from a closed deal);
  - "Confirm management" (code entry) and "Resend code";
  - the pause, resume and end actions (reason required; end has "Cancel open months").
- RentMonth admin: the "Overdue" filter and "Record off-platform payment" (note required).
- RentPayment admin: simulate approve/decline (console backend only) and "Retry refund".
- RentPayoutAttempt admin: "Retry payout" and simulate.

## Management commands
- `process_rent`: reminders, the overdue notice and schedule extension (R11). It runs every 60 s in `scheduler`. `--today YYYY-MM-DD` (DEBUG only) runs it as of another Dar es Salaam date, for the quickstart.
- `simulate_payment <request_id> approve|decline`: now also settles rent payments and rent payout attempts.
