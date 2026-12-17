# API Contract v1: Phase 7 additions

All paths are under `/api/v1/` unless noted. Every `/me/**` endpoint needs a JWT and returns only the caller's own data; another user's ids return 404. Errors keep the `{"detail": "...", "code": "..."}` shape from `config/exceptions.py`. Amounts are integer TSh. Dates are `YYYY-MM-DD` (Dar es Salaam); times are ISO 8601 with the Dar es Salaam offset. Lists are paginated (20 per page), newest first.

Common payment errors (all pay endpoints):

| Status | code | When |
|---|---|---|
| 400 | `invalid_provider` | `provider` not `mpesa|airtel|mixx` |
| 400 | `invalid_phone` | `payer_phone` not a Tanzanian mobile number |
| 409 | `payment_pending` | a collect for this item is pending and younger than 5 minutes |
| 503 | `payment_unavailable` | the mobile-money provider could not be reached; nothing saved |

A body that fails field validation (missing field, a bill `kind`, `income_band` or `income_source` outside its choices) is the standard DRF **400** with per-field errors.

## Bill pay

### GET /me/bills/settings/
→ **200** `{"fee_tsh": 500, "luku_min_tsh": 1000, "luku_max_tsh": 500000, "dawasa_min_tsh": 1000}`

### POST /me/bills/lookup/
Body: `{"kind": "luku", "number": "01234567890"}`

→ **200** `{"kind": "luku", "number": "01234567890", "customer_name": "DEMO CUSTOMER 7890", "outstanding_tsh": null}`
(`outstanding_tsh` is set for `dawasa`.)

| Status | code | When |
|---|---|---|
| 400 | `invalid_number` | wrong format for the kind |
| 404 | `account_not_found` | the provider does not know the meter/account |
| 503 | `provider_unavailable` | the bill-pay provider could not be reached |

### POST /me/bills/purchases/
Creates a purchase and starts the wallet collect in one step (the lookup is repeated server-side).

Body: `{"kind": "luku", "number": "01234567890", "amount_tsh": 10000, "provider": "mpesa", "payer_phone": "+255712345678"}`

→ **201** `BillPurchase`:
```json
{"id": 12, "kind": "luku", "number": "01234567890", "customer_name": "DEMO CUSTOMER 7890",
 "amount_tsh": 10000, "fee_tsh": 500, "total_tsh": 10500,
 "status": "awaiting_payment", "token": "", "units": "", "receipt": "",
 "payer_phone_masked": "+255 7•• ••• 678", "provider": "mpesa",
 "created_at": "2026-12-08T10:00:00+03:00", "delivered_at": null, "refunded_at": null}
```
- `status` (tenant view): `awaiting_payment` | `payment_failed` | `processing` (paid or delivery_failed) | `delivered` | `refund_in_progress` (refund_pending, refund_failed) | `refunded`.
- `token`/`units`/`receipt` are filled only when `delivered`.

| Status | code | When |
|---|---|---|
| 400 | `amount_out_of_range` | below min, above max, or above the DAWASA outstanding bill |
| 400 | `nothing_to_pay` | DAWASA outstanding is 0 |
| 404 / 503 | `account_not_found` / `provider_unavailable` | as lookup |

### POST /me/bills/purchases/{id}/pay/
Retry the collect for a purchase in `payment_failed` (or replace a pending one older than 5 minutes). Body: `{"provider": "...", "payer_phone": "..."}` → **200** `BillPurchase`. 409 `not_payable` for any other status.

### GET /me/bills/purchases/ · GET /me/bills/purchases/{id}/
Paginated list / one `BillPurchase`. The detail is what the wait screen polls.

### GET /me/bills/accounts/ · POST /me/bills/accounts/ · PATCH|DELETE /me/bills/accounts/{id}/
`SavedAccount`: `{"id": 3, "kind": "luku", "number": "01234567890", "nickname": "Nyumbani", "customer_name": "DEMO CUSTOMER 7890"}`. POST body: `kind`, `number`, `nickname` (the server looks the number up and stores the name). PATCH: `nickname` only. Not paginated (max 10). 400 `limit_reached` past 10; 400 `duplicate` for the same kind + number.

## Moving

### GET /me/moves/defaults/
→ **200** `{"destination": {"lat": -6.7712, "lng": 39.2201}, "sizes": ["kirikuu", "canter"], "windows": [{"key": "morning", "start": "08:00", "end": "11:00"}, …], "max_days_ahead": 30, "max_helpers": 4}`
- `destination` is the caller's newest `closed` deal home, or `null`. No listing id, landlord or deal data.

### POST /me/moves/
Body:
```json
{"size": "kirikuu", "move_date": "2026-12-12", "window": "morning",
 "pickup": {"lat": -6.79, "lng": 39.21}, "pickup_note": "Blue gate behind the mosque",
 "destination": {"lat": -6.77, "lng": 39.22}, "destination_note": "",
 "helpers": 2, "tenant_note": ""}
```
→ **201** `Move`:
```json
{"id": 4, "size": "kirikuu", "move_date": "2026-12-12", "window": "morning",
 "window_start": "2026-12-12T08:00:00+03:00", "window_end": "2026-12-12T11:00:00+03:00",
 "pickup": {"lat": -6.79, "lng": 39.21}, "pickup_note": "...",
 "destination": {"lat": -6.77, "lng": 39.22}, "destination_note": "",
 "helpers": 2, "tenant_note": "",
 "status": "requested", "price_tsh": null, "quote_expires_at": null,
 "mover": null, "can_pay": false, "can_cancel": false, "cancel_reason": "",
 "payment": null, "created_at": "..."}
```
- `status`: `requested` | `quoted` | `quote_expired` | `booked` | `completed` | `cancelled_tenant` | `cancelled_staff`.
- `mover`: `{"name": "...", "phone": "+255…"}` only when `booked` or `completed`; otherwise `null`.
- `payment`: latest collect `{"id", "status", "provider", "payer_phone_masked"}` or `null`. `status` is `pending`, `succeeded` or `failed` (a collect closed by a re-quote, withdrawal or expiry shows as `failed`); once a refund exists for the paid collect it shows `refund_in_progress`, then `refunded`.
- `can_pay`: `quoted` and before `quote_expires_at`. `can_cancel`: `booked` and at least `cancel_cutoff_hours` before `window_start` (unpaid `requested`/`quoted` moves can always be withdrawn through the same cancel endpoint).
- Never contains commission, mover share, payout data, or any landlord/listing field.

| Status | code | When |
|---|---|---|
| 400 | `invalid_date` | not tomorrow … today + max_days_ahead |
| 400 | `invalid_helpers` / `invalid_size` / `invalid_window` | out of range |
| 400 | `invalid_point` | `pickup` or `destination` is not a `{"lat", "lng"}` pair in range |

### GET /me/moves/ · GET /me/moves/{id}/
Paginated list / one `Move` (polled by the detail screen while paying).

### POST /me/moves/{id}/pay/
Body: `{"provider": "mpesa", "payer_phone": "+255712345678"}` → **200** `Move` (`payment.status` `pending`; the move stays `quoted` until the provider confirms, then becomes `booked`). 409 `not_payable` unless `quoted`; 409 `quote_expired` once `quote_expires_at` has passed or the quote was expired; plus the common payment errors.

### POST /me/moves/{id}/cancel/
→ **200** `Move` (`cancelled_tenant`, refund started). 409 `too_late` within `cancel_cutoff_hours` of `window_start`; 409 `not_cancellable` for other statuses. A `requested` or `quoted` (unpaid) move may also be cancelled by the tenant at any time, without refund.

## Rent-split financing

### GET /me/deals/{deal_id}/financing/
Query: `lang=sw|en` (default: the user's language) picks the consent text; apply with the same `language`.
→ **200**
```json
{"available": true,
 "lender_name": "Demo Lender",
 "consent_text": "Ninakubali Digital Dalali kushiriki …",
 "consent_version": "9f2c…",
 "amount_tsh": 812500,
 "application": null}
```
- `available`: financing active, the caller owns the deal, deal `offered` or `tenant_signed`, offer not expired, total above zero, no succeeded collect.
- When `available` is false, `consent_text` and `consent_version` are `""`, and `lender_name` is `""` unless an application exists. Another tenant's deal is 404.
- `application`: the newest application on this deal or `null`:
```json
{"id": 9, "status": "approved", "lender_name": "Demo Lender", "amount_tsh": 812500,
 "plan": {"instalments": 6, "instalment_tsh": 152000, "total_repayable_tsh": 912000},
 "decision_reason": "", "created_at": "...", "decided_at": "...", "funded_at": null,
 "can_accept": true, "can_withdraw": true}
```
- `status`: `sent` | `approved` | `declined` | `accepted` | `funded` | `expired` | `withdrawn`.
- `can_accept`: `approved` and deal `tenant_signed` (else the screen asks the tenant to sign first).
- Never contains the commission, the consent record, NIDA or landlord fields.

### POST /me/deals/{deal_id}/financing/apply/
Body: `{"income_band": "300k_700k", "income_source": "salaried", "employer": "Shule ya Msingi Mori", "consent": true, "consent_version": "9f2c…", "language": "sw"}` → **201** application.

| Status | code | When |
|---|---|---|
| 400 | `consent_required` | `consent` not true or `consent_version` stale |
| 409 | `financing_unavailable` | `available` is false |
| 409 | `application_open` | an open application exists |
| 503 | `lender_unavailable` | the lender could not be reached; nothing saved |

### POST /me/financing/{id}/accept/
→ **200** application (`accepted`; a lender collect is created on the deal and funding is requested). 409 `not_signed` if the tenant has not signed the lease; 409 `not_acceptable` unless `approved`; 409 `offer_expired`; 409 `payment_pending` if a tenant wallet collect is pending and younger than 5 minutes.

### POST /me/financing/{id}/withdraw/
→ **200** application (`withdrawn`; a pending lender collect is closed). 409 `not_withdrawable` for final statuses.

### POST /financing/callback/
Server-to-server, no JWT. `X-Dalali-Signature` = hex HMAC-SHA256 of the raw body with `LENDER_CALLBACK_SECRET`.
```json
{"application_ref": "6d1f…", "decision": "approved",
 "plan": {"instalments": 6, "instalment_tsh": 152000, "total_repayable_tsh": 912000},
 "lender_ref": "LN-88812", "reason": ""}
```
→ **200** `{"result": "applied" | "duplicate" | "ignored"}` (`ignored`: the application is no longer `sent`). 403 `bad_signature`; 404 `not_found` for an unknown `application_ref`; 400 `invalid` when `approved` has no complete plan.

### Funding confirmation
The lender confirms funding through the existing `POST /payments/callback/` with the deal payment's `request_id` (sent to the lender in `request_funding`). Same body and signature as Phase 4.

## Changes to existing endpoints

- `POST /payments/callback/`: also resolves `BillPayment`, `MovePayment` and `MovePayoutAttempt` request ids (order: deposits → deals → rent → bills → moving). Deal payments with `method=lender` follow the normal deal rules; their refunds are recorded by staff.
- `GET /me/deals/` and `/me/deals/{id}/`: + `funded_by` (`"tenant"` | `"lender"` | `null` until paid) and `lender_name` (`""` unless lender-funded). Payment `method` may be `lender`. `refund` stays `null` when the refund goes to the lender (the tenant is owed nothing), and the tenant's cancellation SMS then carries no refund line.
- `POST /me/deals/{id}/pay/`: `method=lender` is refused with 400 `invalid_provider` (only the lender flow creates lender collects).
- No other Phase 1–6 response changes.

## Back-office (Django admin, staff only)

- **Bill purchases**: filters by kind/status; inline payments; actions "Retry delivery" (`delivery_failed` before refund), "Retry refund" (`refund_failed`), "Record manual refund" (reference required). **Saved accounts** read-only. **Bill settings**.
- **Moves**: filters by status/date/size; "Send quote" view (mover limited to active movers with the size, price); actions "Cancel move" (reason), "Mark completed", "Retry payout"; inline payments and payout attempts. **Mover partners**. **Moving settings**. **Move payout attempts** (retry, simulate with console backend).
- **Financing applications**: filters by status; read-only consent record and plan; "Mark commission received" (reference). Lender-funded deal refunds appear under **Deal payments** → "Mark refunded manually" (now bank or lender). **Financing settings**.
- **Notification log**: shows `subject` for add-on messages; resend works for them.
