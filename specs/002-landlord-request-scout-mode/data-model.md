# Data Model: Landlord Request + Scout Mode

Money is integer TSh. Points are SRID 4326. Times are timezone-aware (`Africa/Dar_es_Salaam`). Phones are E.164.

## New app `scouting`

### LandlordRequest

| Field | Type | Rules |
|---|---|---|
| requester | FK User (PROTECT) | the logged-in user who sent it |
| contact_phone | char(16) | normalized E.164, required |
| pin | Point | required, exact, **private** |
| listing_type | choice (Listing.ListingType) | optional |
| note | char(300) | optional |
| status | choice | `new`, `assigned`, `visited`, `submitted`, `approved`, `rejected`; indexed |
| assigned_scout | FK User null (SET_NULL) | must have role scout when set |
| assigned_at | datetime null | |
| rejection_reason | char(300) | required when status=rejected |
| possible_duplicate | bool | set on create (R11) |
| created_at / updated_at | datetime | |

State transitions:

```
new ──assign──▶ assigned ──consent code sent──▶ visited ──submit──▶ submitted ──approve──▶ approved
 ▲                │  ▲                            │                    │
 └─unassign/role──┘  └──────────reassign──────────┘                    └─reject──▶ rejected ──resubmit──▶ submitted
   revoked                                                     staff may close any non-approved request as rejected
```

- Submit is allowed from `assigned`, `visited` or `rejected` (resubmission; not if closed with reason "withdrawn"
  — closing sets `closed=true`).
- `visited` is set when an SMS consent code is sent; with manual consent a request goes `assigned → submitted`.
- Re-approval: a visit with status `approved` whose listing was unpublished (back to `draft`) can be approved again;
  checks re-run and the existing payout entry is reused.
- Reassignment keeps the status at `assigned` and moves `assigned_scout`; the previous scout loses access.
- Extra field `closed` (bool): staff closure; a closed request accepts no submissions (409 `request_closed`).

### ScoutVisit

One per request + scout capture; resubmission updates the same row (unique on `request`).

| Field | Type | Rules |
|---|---|---|
| request | OneToOne LandlordRequest | |
| scout | FK User (PROTECT) | |
| listing | OneToOne Listing (PROTECT) | the draft created on submit |
| client_visit_id | UUID | unique; idempotency key from the app |
| capture_point | Point | exact, private |
| capture_accuracy_m | positive int | |
| captured_at | datetime | device time at recording start |
| received_at | datetime | server time of the latest submission |
| is_mocked_location | bool | from the device |
| distance_m | positive int | server-computed distance to `request.pin` |
| location_mismatch | bool | `distance_m > 150` |
| mismatch_explanation | char(500) | required when `location_mismatch` |
| status | choice | `submitted`, `approved`, `rejected` |
| reviewed_by | FK User null | staff |
| reviewed_at | datetime null | |
| rejection_reason | char(300) | required on reject; shown to the scout |

### LandlordConsent

One per request (latest wins; unique on `request`).

| Field | Type | Rules |
|---|---|---|
| request | OneToOne LandlordRequest | |
| method | choice | `sms`, `manual` |
| phone | char(16) | contact phone the code went to (sms) |
| collected_by | FK User | the scout |
| collected_at | datetime | |
| consent_text_version | char(10) | e.g. `v1` |
| slip_photo | FileField (private storage) | required for `manual`; never served publicly |
| confirmed_by / confirmed_at | FK User null / datetime null | staff confirmation, required for `manual` before approval |

### ScoutPayout

| Field | Type | Rules |
|---|---|---|
| scout | FK User (PROTECT) | |
| listing | OneToOne Listing (PROTECT) | **unique** — one entry per listing |
| amount_tsh | positive int | copied from `ScoutSettings` at approval |
| status | choice | `pending`, `paid` |
| created_at | datetime | |
| paid_at / paid_by | datetime null / FK User null | set when marked paid |
| reverted_reason | char(300) | required if staff move paid → pending |

### ScoutSettings (single row)

| Field | Type | Rules |
|---|---|---|
| payout_rate_tsh | positive int | default 4000; one flat rate for all listing types |

## Changes to existing models

### accounts.OTPCode
- `purpose` choice `login` (default) | `consent`; rate limits and lookups are scoped by `(phone, purpose)`.
- `subject_id` positive int null: the `LandlordRequest` id for consent codes (a code for request A can't confirm B).

### listings.Listing
- `water_source` choice `piped_inside | shared_tap | none | other` (default `piped_inside`); `dawasa_water` derived
  on save (`piped_inside`/`shared_tap` → true).
- `verified_scout` FK User null (SET_NULL)
- `verified_location` Point null — capture location (private)
- `verified_captured_at` datetime null
- No change to `mark_verified`, `Listing.verified` or tenant serializers apart from exposing `water_source`.

### accounts.User
- No schema change. `role == scout` is the scout permission. Changing role away from scout returns open assignments to
  `new` (R2).

## Validation summary (maps to FRs)

- FR-001/002: pin required; phone normalized; note ≤ 300.
- FR-006: ≤ 5 requests per requester per rolling 24 h.
- FR-013/014: `distance_m > 150` ⇒ mismatch ⇒ explanation required.
- FR-015: luku_meter (`own|shared|none`), water_source, rent 10,000–10,000,000 TSh, listing_type, neighbourhood slug,
  amenities ⊆ Listing.Amenity, title ≤ 120, landlord name ≤ 120; ≤ 2 videos (≤ 3 min each), ≤ 10 photos.
- FR-020/020a/022: approval needs a consent row (sms, or manual + confirmed) and ≥ 1 video on the draft.
- FR-024/025: unique payout per listing; paid → pending only with `reverted_reason`.
