# API Contract v1: Phase 4 additions

All paths are under `/api/v1/`. Errors keep the `{"detail": "...", "code": "..."}` shape from `config/exceptions.py`. Amounts are integer TSh.

## Viewing slots (changed)

### GET /listings/{id}/viewing-slots/
The Phase 3 response gains `"deposit_amount_tsh": 5000` (from `DepositSettings`) so the app can show the amount before booking. A slot held by a live `awaiting_payment` booking is not offered.

## Bookings (changed)

### POST /viewings/
Body: `{"listing": 7, "starts_at": "2026-12-05T09:00:00+03:00", "provider": "mpesa", "payer_phone": "0754123456"}`

- `provider`: `mpesa` | `airtel` | `mixx`.
- `payer_phone`: any Tanzanian format; normalised to E.164.

→ **201** `MyViewing` with `status=awaiting_payment` and a `deposit` in `awaiting_payment`. The payment prompt has already been sent to the provider. No landlord message is sent until payment succeeds.

All Phase 3 errors still apply (a live hold counts as taken: `slot_taken`, `overlapping_booking`, `listing_already_booked`, `too_many_bookings`). New ones:

| Status | code | When |
|---|---|---|
| 400 | `invalid_provider` | provider missing or not one of the three |
| 400 | `invalid_phone` | payer phone doesn't normalise to a Tanzanian mobile number |
| 409 | `payment_in_progress` | the tenant already has a live `awaiting_payment` booking |
| 503 | `payment_unavailable` | the gateway refused or couldn't be reached; nothing was created |

### MyViewing (changed)
```json
{"id": 31, "status": "awaiting_payment",
 "starts_at": "...", "ends_at": "...",
 "listing": {"id": 7, "title": "...", "neighborhood": {...}, "landmark": "...", "thumbnail_url": "..."},
 "can_cancel": true,
 "location_revealed": false, "exact_lat": null, "exact_lng": null,
 "hold_expires_at": "2026-12-04T10:10:00+03:00",
 "deposit": {"id": 12, "status": "awaiting_payment", "amount_tsh": 5000,
             "provider": "mpesa", "payer_phone_masked": "•••• 456"},
 "created_at": "..."}
```
- `status` adds `awaiting_payment` and `expired`.
- `hold_expires_at` is set only while `awaiting_payment`; otherwise `null`.
- `deposit` is `null` for bookings made before Phase 4. `deposit.status` is the tenant label: `awaiting_payment`, `payment_failed`, `held`, `refund_in_progress`, `refunded`, `forfeited`, `credited`.
- `can_cancel` is `true` for `awaiting_payment` and keeps the Phase 3 rule for `confirmed`.

### GET /me/viewings/?scope=upcoming|past
- `upcoming`: `confirmed` with `starts_at >= now`, plus live `awaiting_payment` holds; soonest first.
- `past`: everything else (including `expired`), newest first.

### POST /me/viewings/{id}/cancel/
- On `awaiting_payment` → **200** with `status=expired`, deposit `payment_failed`. If the provider later reports success, the money is refunded automatically.
- On `confirmed` (Phase 3 rules) → **200** with `status=cancelled_tenant`, deposit `refund_in_progress`.

## Deposits (auth, tenant's own only)

### GET /me/deposits/
→ **200**, paginated, newest first:
```json
{"count": 3, "next": null, "previous": null,
 "credit_total_tsh": 5000,
 "results": [
   {"id": 12, "status": "credited", "amount_tsh": 5000, "provider": "mpesa",
    "payer_phone_masked": "•••• 456", "created_at": "...", "settled_at": "...",
    "viewing": {"id": 31, "starts_at": "...", "status": "attended"},
    "listing": {"id": 7, "title": "...", "neighborhood": {...}}}
 ]}
```
`credit_total_tsh` is the sum of the tenant's non-voided rent credits.

### GET /me/deposits/{id}/
→ **200** one item as above · **404** if it isn't the caller's.

Neither response contains the full payer phone, provider references, attempt logs, `staff_note`, `needs_review` or the landlord.

## Provider callback (server to server)

### POST /payments/callback/
Headers: `X-Dalali-Signature: <hex HMAC-SHA256 of the raw body, key PAYMENT_CALLBACK_SECRET>`

Body: `{"request_id": "6f1c…", "provider_ref": "MP241204ABC", "status": "succeeded", "amount_tsh": 5000, "error": ""}`

| Status | code | When |
|---|---|---|
| 200 | — | applied, or ignored because the attempt was already final (`{"result": "applied" | "duplicate"}`) |
| 400 | `invalid` | body malformed |
| 403 | `bad_signature` | missing or wrong signature |
| 404 | `not_found` | unknown `request_id` |

Applies to collect and refund attempts alike (R2, R4, R7).

## Back-office (Django admin, staff)
- **Deposits:** filters by status, provider, `needs_review`, `not_as_advertised`, date. Inline payment attempts. Actions: retry refund (`refund_failed`), reverse to refund (`forfeited`/`credited`, reason required), not as advertised (note required). Read-only otherwise.
- **Payment attempts:** read-only list; "Simulate approve" / "Simulate decline" on pending attempts while the console backend is active.
- **Viewing bookings:** new action "Mark attended – taking the room"; "Mark attended" now refunds, "Mark no-show" forfeits. Columns show the deposit status.
- **Listings:** "Not-as-advertised reports" column and filter.
- **Deposit settings:** singleton (amount, payment window).

## Management commands
- `process_deposits`: expire stale holds (run every 60 s by the compose `scheduler`).
- `simulate_payment <request_id> approve|decline [--amount N]`: dev only; settles a pending attempt through `apply_result`.

## Messages to the tenant (SMS, sw or en)
| kind | when | contains |
|---|---|---|
| `confirmation` (changed) | payment succeeded | Phase 3 content + "Deposit of TSh 5,000 received." |
| `payment_failed` | payment failed, declined or the hold expired | listing, day + time, "booking not confirmed, no money taken" |
| `refunded` | the provider confirmed the refund | amount, wallet, listing |
| `forfeited` | no-show | amount, listing, how to contact support |
| `credited` | attended, taking the room | amount, listing, "will count toward your rent" |

Landlord/caretaker messages are unchanged and never mention deposits.
