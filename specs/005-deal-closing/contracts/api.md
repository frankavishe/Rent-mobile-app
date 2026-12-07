# API Contract v1: Phase 5 additions

All paths are under `/api/v1/` unless noted. Errors keep the `{"detail": "...", "code": "..."}` shape from `config/exceptions.py`. Amounts are integer TSh; times are ISO 8601 with the Dar es Salaam offset. Every `/me/deals/**` endpoint needs a JWT and only ever returns the caller's own deals: another tenant's deal returns 404.

## Viewings (changed)

### MyViewing
Gains two fields:
```json
{"...": "Phase 3/4 fields unchanged",
 "can_take_room": true,
 "deal_id": null}
```
- `can_take_room`: `true` when the booking is `attended`, the listing is still verified, and the tenant has no open deal on that listing.
- `deal_id`: the tenant's most recent deal created from this booking, or `null`.

## Deals

### POST /me/deals/
"Take this room". Body: `{"booking": 31}`

→ **201** `Deal` with `status=requested`. Staff are shown the request in the admin.

| Status | code | When |
|---|---|---|
| 400 | `not_attended` | the booking isn't the caller's, isn't `attended`, or the listing isn't verified |
| 409 | `deal_exists` | the caller already has an open deal on that listing |

### GET /me/deals/
Paginated (20 per page) and newest first. Returns `DealSummary` items (`total_tsh` is `null` while `requested`):
```json
{"id": 9, "reference": "DL-2026-000009", "status": "offered",
 "listing": {"id": 7, "title": "...", "neighborhood": {...}, "landmark": "...", "thumbnail_url": "..."},
 "total_tsh": 1525000, "offer_expires_at": "...", "created_at": "..."}
```

### GET /me/deals/{id}/
Returns `Deal`:
```json
{"id": 9, "reference": "DL-2026-000009", "status": "tenant_signed",
 "listing": {"id": 7, "title": "...", "neighborhood": {...}, "landmark": "...", "thumbnail_url": "..."},
 "move_in_date": "2027-01-01",
 "rent_tsh": 250000, "advance_months": 6,
 "commission_tsh": 62500, "credit_tsh": 5000, "total_tsh": 1557500,
 "offer_expires_at": "2026-12-09T10:00:00+03:00",
 "landlord_sign_by": null,
 "lease": {"status": "tenant_signed", "body_sw": "...", "body_en": "...",
           "url": "https://…/lease/7f3c…/",
           "signatures": [{"role": "tenant", "verified_name": "Asha Juma",
                           "nida_masked": "•••• 1234", "signed_at": "..."}]},
 "payment": {"status": "pending", "method": "mpesa", "payer_phone_masked": "•••• 456",
             "bank": null, "amount_tsh": 1557500},
 "refund": null,
 "cancel_reason": null,
 "created_at": "..."}
```
- `status`: `requested`, `offered`, `tenant_signed`, `paid`, `signed`, `closed`, `expired` or `cancelled`.
- Amounts, `move_in_date` and `lease` are `null` while the deal is `requested`.
- `lease.body_*` contain the landlord's name and the property address: this is the only tenant-facing place they appear (spec FR-024). The response never includes the landlord's phone, NIDA number, payout account, or the exact location.
- `payment`: the latest collect, or `null`. `payment.status` is `pending`, `succeeded` or `failed`; a pending collect the tenant replaced (a new `pay` call) shows as `failed`. `payer_phone_masked` is `null` for a bank transfer. For a bank transfer, `bank` is `{"bank_name", "account_name", "account_number", "reference"}`, which is the platform's account, not the landlord's.
- `refund`: the latest refund as `{"status": "in_progress|refunded", "amount_tsh"}`, otherwise `null`. A refund appears when a paid deal is cancelled, and also when a payment arrives with the wrong amount or after the offer expired (that money is sent back automatically).
- `cancel_reason`: the staff reason, or the automatic one ("Landlord did not sign in time", "Room taken"), for `cancelled` deals; otherwise `null`.
- `credit_tsh` is the Phase 4 rent credit reserved for this deal (`0` if none); it is released if the offer expires and restored if the deal is cancelled.
- The tenant never sees the payout status.

### POST /me/deals/{id}/sign/start/
Body: `{"nida_number": "19900101-12345-00001-23"}`. Spaces and dashes are allowed, and it is normalised to 20 digits.

The server looks up the NIDA number and checks the name against the tenant's `full_name`. On success it sends a lease signing code by SMS to the caller's login phone.

→ **200** `{"verified_name": "Asha Juma", "code_sent": true}`

| Status | code | When |
|---|---|---|
| 400 | `invalid_nida` | not 20 digits |
| 400 | `name_required` | the tenant has no full name on file |
| 404 | `nida_not_found` | lookup found nothing |
| 409 | `nida_name_mismatch` | the first or last name differs from the profile |
| 409 | `invalid_state` | the deal is not `offered` |
| 409 | `offer_expired` | the offer window has passed |
| 429 | `otp_rate_limited` | code requested too often |
| 503 | `identity_unavailable` | the identity service is down; nothing recorded |

### POST /me/deals/{id}/sign/
Body: `{"code": "123456"}`

→ **200** `Deal` with `status=tenant_signed`. After this the terms are frozen.

Errors: `invalid_code` (400), `code_expired` (400), `too_many_attempts` (429), `invalid_state` (409), `offer_expired` (409), and `not_verified` (409) if `sign/start` has not succeeded. A login code never signs a lease, and a lease code never logs in (OTP purpose `lease`).

### POST /me/deals/{id}/pay/
Body: `{"method": "mpesa", "payer_phone": "0754123456"}`. `method` is `mpesa`, `airtel`, `mixx` or `bank`. `payer_phone` is required for the wallets and ignored for `bank`.

→ **202** `Deal`, with `payment.status=pending`:
- for a wallet, the payment prompt has been sent to the phone;
- for `bank`, `payment.bank` holds the account and reference to pay to.

The app polls `GET /me/deals/{id}/` until `status` becomes `paid`, or `payment.status` becomes `failed`.

| Status | code | When |
|---|---|---|
| 400 | `invalid_provider` | unknown method |
| 400 | `invalid_phone` | payer phone isn't a Tanzanian mobile number |
| 409 | `not_signed` | the tenant hasn't signed yet |
| 409 | `offer_expired` | the offer window has passed |
| 409 | `payment_in_progress` | another of the tenant's deals has a pending collect, or a wallet collect for this deal was requested less than 5 minutes ago and is still pending (a pending bank transfer can be replaced at once) |
| 409 | `invalid_state` | the deal is no longer `tenant_signed` |
| 503 | `payment_unavailable` | the gateway couldn't be reached; nothing was created |

## Payment callback (changed routing, same contract)

### POST /payments/callback/
The Phase 4 body and the `X-Dalali-Signature` header are unchanged. `request_id` may now name a deposit attempt, a deal payment or a payout attempt. Responses:
- `{"result": "applied"}` or `{"result": "duplicate"}`;
- 404 for an unknown id;
- 403 `bad_signature` for an invalid signature.

A deal collect with `amount_tsh` different from the total is not applied as payment; the received amount is refunded.

## Lease page (outside `/api/`)

### GET /lease/{share_token}/
This page needs no login: the unguessable UUID token is the access key. It returns a read-only HTML page with:
- the reference;
- the Swahili and English text;
- each signature (role, verified name, masked NIDA, time);
- the status (`draft`, `signed by tenant`, `signed`, `void`).

It never shows phone numbers, full NIDA numbers or payout details. An unknown token returns 404.

## Back-office (Django admin, not part of the public API)
- **Deals**:
  - list and filters;
  - the "Issue offer" form (move-in date, advance months 1–12, monthly rent);
  - the "Landlord signature" view (NIDA → "Send code" → code);
  - the "Cancel deal" action (reason required);
  - the "Send payout" action.
- **Deal payments**: "Simulate approve/decline" (console backends only) and "Mark refunded manually" (bank transfers; reference required).
- **Payouts**: "Retry payout" on failed ones.
- **Landlords**: a payout account inline.
- **Deal settings**: commission mode, value, offer window and landlord signing window.

`python manage.py simulate_payment <request_id> approve|decline` settles deposit, deal and payout attempts, but only while the console backends are active. `python manage.py process_deals` handles expiries and overdue landlord signatures, and runs every 60 s in the scheduler.
