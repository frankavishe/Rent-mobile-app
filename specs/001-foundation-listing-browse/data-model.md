# Data Model: Foundation & Verified-Listing Browsing

All timestamps are timezone-aware (`Africa/Dar_es_Salaam`). Money is integer TSh.

## accounts.User (custom, `AUTH_USER_MODEL`)
| Field | Type | Rules |
|-------|------|-------|
| id | bigint PK | |
| phone | varchar(16) unique | E.164, Tanzanian mobile (`+2556…`/`+2557…`); `USERNAME_FIELD` |
| full_name | varchar(120) | optional |
| role | enum `tenant`/`landlord`/`scout`/`staff` | default `tenant` |
| preferred_language | enum `sw`/`en` | default `sw` |
| is_staff, is_active, is_superuser, date_joined, password | Django standard | tenants have unusable password |

## accounts.OTPCode
| Field | Type | Rules |
|-------|------|-------|
| phone | varchar(16) indexed | normalized |
| code_hash | char(64) | SHA-256 of 6-digit code |
| created_at | datetime | |
| expires_at | datetime | created_at + 5 min |
| attempts | smallint | max 5, then invalid |
| consumed_at | datetime null | set on success |

Rate limit: reject request if a code was created for the phone < 60 s ago or ≥ 5 in the last hour.

## listings.Neighborhood
| Field | Type | Rules |
|-------|------|-------|
| name | varchar(80) | e.g., "Sinza Mori" |
| slug | slug unique | e.g., `sinza-mori` |
| ward | varchar(80) | e.g., "Sinza" |
| district | varchar(80) | e.g., "Ubungo" |
| center | Point(4326) | |

## listings.Landlord (private)
| Field | Type | Rules |
|-------|------|-------|
| full_name | varchar(120) | required |
| phone | varchar(16) | E.164 |
| caretaker_name / caretaker_phone | varchar, optional | mlinzi on site |
| notes | text | |
| created_at | datetime | |

## listings.Listing
| Field | Type | Rules |
|-------|------|-------|
| title | varchar(120) | |
| description | text | optional |
| listing_type | enum `single_room`/`master`/`self_contained`/`house` | |
| rent_tsh | positive int | 10,000 – 10,000,000 |
| advance_months | smallint | 1 – 12, default 6 |
| neighborhood | FK Neighborhood (PROTECT) | |
| landlord | FK Landlord (PROTECT) | never serialized to tenants |
| location | Point(4326) | exact, private |
| landmark | varchar(160) | e.g., "3 mins from Shekilango Rd" |
| amenities | array<varchar> | codes: `tiles`, `gypsum`, `fence`, `parking`, `private_toilet`, `kitchen`, `wardrobe`, `ac`, `ceiling_fan`, `security_guard` |
| luku_meter | enum `own`/`shared`/`none` | |
| dawasa_water | bool | |
| water_tank | bool | |
| status | enum `draft`/`verified`/`rented` | default `draft` |
| verified_by | FK User null | staff |
| verified_at | datetime null | |
| created_at / updated_at | datetime | |

Derived: `approx_lat`, `approx_lng` = location rounded to 3 decimals.

**State transitions**: `draft → verified` (requires ≥1 media; sets verified_by/at) · `verified → rented` ·
`rented → verified` (re-listing; re-stamps verified_at) · `verified → draft` (unpublish). Tenant visibility:
`verified` only.

## listings.ListingMedia
| Field | Type | Rules |
|-------|------|-------|
| listing | FK Listing (CASCADE) | |
| kind | enum `video`/`photo` | |
| file | file | photo: jpg/png/webp ≤ 10 MB; video: mp4 ≤ 200 MB |
| thumbnail | image | auto for photos; required for videos |
| order | smallint | ascending display order |

## listings.Favourite
| Field | Type | Rules |
|-------|------|-------|
| user | FK User (CASCADE) | |
| listing | FK Listing (CASCADE) | |
| created_at | datetime | |
Unique (user, listing).
