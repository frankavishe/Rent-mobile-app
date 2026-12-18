# Data Model: Staff Web (Phase 8)

Phase 8 adds one table and one enum value. Every other record belongs to Phases 1–7 and is unchanged. The staff API reads and changes those records only through their services (research R4/R4b).

## StaffAction (`staff_staffaction`), new

One change made through the staff web. Append-only.

| Field | Type | Notes |
|---|---|---|
| `id` | BigAutoField | |
| `actor` | FK `accounts.User`, `on_delete=PROTECT`, related `staff_actions` | The signed-in staff member |
| `action` | CharField(64) | Slug, `<domain>.<verb>`, e.g. `listings.mark_verified`, `deals.issue_offer`, `settings.update`, `people.update` |
| `object_type` | CharField(64) | `app_label.model`, e.g. `deals.deal` |
| `object_id` | CharField(64) | The primary key as a string (some objects have UUID keys) |
| `object_repr` | CharField(200) | A short label, e.g. `Deal DL-2026-000012`, `Listing #41 "Chumba Sinza"`. Never contains phone or NIDA numbers |
| `reason` | TextField, blank | The reason, note or reference the action required (FR-011), else empty |
| `changes` | JSONField, default `{}` | For edits and settings: `{field: [old, new]}` for the fields that changed. For actions: a small result summary, e.g. `{"status": ["paid", "signed"]}` |
| `created_at` | DateTimeField, `default=timezone.now`, indexed | |

**Indexes**: `(object_type, object_id, created_at)`, `(actor, created_at)`, `(action, created_at)`.

**Rules**:
- It is created only by `staff.audit.record`, inside the same transaction as the action it describes, so a failed action writes nothing (R5).
- It is never updated or deleted. There is no update or delete endpoint, and in the fallback admin it is read-only with delete refused.
- `changes` values are JSON-safe: dates as ISO strings, money as integer TSh, FKs as ids. Fields holding phone or NIDA numbers are recorded as `"changed"`, not as values.

## OTPCode (`accounts_otpcode`), changed

- `Purpose` gains `STAFF_LOGIN = "staff_login"`. `"staff_login"` is 11 characters, so migration `accounts/0005` also widens `purpose` from `max_length=10` to 16.
- Codes with this purpose are issued only for existing, active `is_staff` users and checked only by the staff verify endpoint. Expiry, attempt limits and rate limits are per (phone, purpose), as today, so they are separate from the app-login and consent limits.
- SMS text (sw/en): `Dalali Staff: msimbo wako wa kuingia ni {code}. Your staff sign-in code is {code}.`

## Staff tokens (no table)

| Claim | Value |
|---|---|
| `token_type` | `access` / `refresh` (simplejwt) |
| `user_id` | User id |
| `scope` | `"staff"`, required by `IsStaff` |
| `exp` | 15 min (access), 12 h (refresh, rotated) from `STAFF_ACCESS_TOKEN_LIFETIME` / `STAFF_REFRESH_TOKEN_LIFETIME` |

## Web session (no table)

These live in the BFF's cookies only:

| Cookie | Content | Flags |
|---|---|---|
| `dd_staff_access` | Staff access JWT | httpOnly, Secure*, SameSite=Strict, Path=/, Max-Age 15 min |
| `dd_staff_refresh` | Staff refresh JWT | httpOnly, Secure*, SameSite=Strict, Path=/api (the auth routes and the `/api/staff` proxy, never a page), Max-Age 12 h |
| `NEXT_LOCALE` | `en` / `sw` | SameSite=Lax |

\* Not set on `http://localhost` in development.

## Existing records that the staff web reads or changes

The views and serializers live in `backend/staff/`; the domain apps own the models and services.

| Domain | Models | Changed through |
|---|---|---|
| People | `User`, `OTPCode` (read-only) | serializer update (`role`, `is_staff`, `full_name`, `is_active`); a role change fires the existing `scouting.signals` release |
| Listings | `Neighborhood`, `Landlord` (+ `deals.LandlordPayoutAccount`), `Listing`, `ListingMedia`, `viewings.VisitingWindow`, `viewings.BlockedDate`, `Favourite` (read-only) | serializers for create and edit; `Listing.mark_verified/mark_rented/unpublish`; `viewings.services.replace_windows` (new, R4b); `signs.services.create_sign` |
| Scouting | `LandlordRequest`, `ScoutVisit`, `LandlordConsent`, `ScoutPayout`, `ScoutSettings` | `scouting.services.assign_scout` (new, R4b), `close_as_rejected`, `approve_visit`, `reject_visit`, `confirm_manual_consent`, `mark_paid`, `revert_payout` |
| Viewings | `ViewingBooking`, `NotificationLog`, `ViewingSettings` | `viewings.services.cancel_by_staff`, `mark_attended(taking_room=)`, `mark_no_show`, `resend` |
| Deposits | `Deposit`, `PaymentAttempt`, `RentCredit` (read-only), `DepositSettings` | `deposits.services.retry_refund`, `reverse`, `report_not_as_advertised`; simulate through `deposits.simulate.settle` (new, R8) |
| Deals | `Deal`, `DealPayment`, `Lease`, `LeaseSignature`, `Payout`, `PayoutAttempt`, `DealSettings` | `deals.services.issue_offer`, `start_landlord_signing`, `landlord_sign`, `cancel_deal`, `send_payout`, `retry_payout`, `retry_refund`, `mark_refunded_manually` |
| Signs | `GateSign`, `SignScan` (counts only) | `signs.services.create_sign`, `revoke_sign`, `reissue_sign` |
| Rent | `ManagedTenancy`, `RentMonth`, `RentPayment`, `RentPayout`, `RentPayoutAttempt`, `ManagementSettings` | `rent.services.start_management`, `resend_code`, `confirm_management`, `pause`, `resume`, `end_management`, `record_offline_payment`, `retry_payout`, `retry_refund`, `mark_refunded_manually` |
| Bills | `BillPurchase`, `BillPayment`, `SavedAccount` (read-only), `BillSettings` | `bills.services.retry_delivery`, `retry_refund`, `record_manual_refund` |
| Moving | `MoveRequest`, `MovePayment`, `MovePayout`, `MovePayoutAttempt`, `MoverPartner`, `MovingSettings` | `moving.services.send_quote`, `cancel_by_staff`, `complete`, `retry_payout`; partner create and edit |
| Financing | `FinancingApplication` (read-only), `ReferralCommission`, `FinancingSettings` | `financing.services.mark_commission_received`; simulate lender decision through `apply_decision` |
| Settings | the nine single-row settings models above | serializer update with the models' validators (e.g. deal commission 25–30 % or TSh 20,000–50,000) |

## Validation rules (from the spec)

- Actions listed in FR-011 need a non-blank `reason` (or `note`/`reference`, depending on the action) of at most 500 characters → 400 `reason_required`.
- Phones go through `normalize_tz_phone` → 400 `invalid_phone`.
- Money fields are positive integers → 400 `invalid_amount`.
- Exact pins need a valid latitude (−90…90) and longitude (−180…180) → 400 `invalid_location`. The admin has no area check, and adding one would be a new rule (FR-010); the map picker opens centred on Dar es Salaam (the admin's `DAR_MAP` centre).
- Media: photos JPEG/PNG/WebP ≤ 10 MB (the `ListingMedia` limit); videos MP4 ≤ 200 MB with a poster (`ListingMedia.clean`).
