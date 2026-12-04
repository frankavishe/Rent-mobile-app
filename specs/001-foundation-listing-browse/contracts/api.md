# API Contract v1 — Phase 1

Base: `/api/v1/`. JSON. Auth: `Authorization: Bearer <access>` where noted. Errors: `{"detail": "...", "code": "..."}`
or field errors `{"field": ["msg"]}`.

## Auth

### POST /auth/otp/request/
Body `{"phone": "0712 345 678"}` → **200** `{"phone": "+255712345678", "expires_in": 300, "resend_in": 60}`
- 400 `code=invalid_phone`; 429 `code=otp_rate_limited`

### POST /auth/otp/verify/
Body `{"phone": "+255712345678", "code": "123456"}` →
**200** `{"access": "...", "refresh": "...", "user": User, "created": true}`
- 400 `code=invalid_code` (attempt counted) · `code=code_expired` · `code=too_many_attempts`

### POST /auth/token/refresh/
Body `{"refresh": "..."}` → **200** `{"access": "...", "refresh": "..."}`

### GET /me/  (auth)
→ **200** User `{"id", "phone", "full_name", "role", "preferred_language"}`
### PATCH /me/  (auth) — `full_name`, `preferred_language`

## Neighborhoods

### GET /neighborhoods/
→ **200** `[{"slug", "name", "ward", "district", "lat", "lng", "verified_listing_count"}]` (unpaginated)

## Listings (public; verified only)

### GET /listings/
Query: `neighborhood=sinza-mori,kinondoni-studio` · `type=master,single_room` · `min_rent` · `max_rent` · `page`
→ **200**
```json
{"count": 42, "next": "...?page=2", "previous": null,
 "results": [ListingCard]}
```
ListingCard:
```json
{"id": 7, "title": "Master room, Sinza Mori", "listing_type": "master", "rent_tsh": 150000,
 "advance_months": 6, "neighborhood": {"slug": "sinza-mori", "name": "Sinza Mori"},
 "landmark": "3 mins from Shekilango Rd", "thumbnail_url": "http://.../thumb.jpg",
 "has_video": true, "verified_at": "2026-12-01T10:00:00+03:00", "is_favourite": false}
```
`is_favourite` is `false` for anonymous requests. 400 if `min_rent > max_rent`.

### GET /listings/{id}/
→ **200** ListingDetail = ListingCard + 
```json
{"description": "...", "amenities": ["tiles", "private_toilet"], "luku_meter": "own",
 "dawasa_water": true, "water_tank": false, "approx_lat": -6.776, "approx_lng": 39.226,
 "media": [{"id": 1, "kind": "video", "url": "...", "thumbnail_url": "...", "order": 0}]}
```
→ **404** for draft/rented/missing.

**Privacy invariant**: no tenant-facing response contains `landlord`, landlord name/phone, `location`, or
coordinates with more than 3 decimals.

## Favourites (auth)

### GET /me/favourites/ → **200** paginated
`{"results": [{"listing": ListingCard, "available": true, "created_at": "..."}]}` — `available=false` when the listing
is no longer verified (card still shown, no media URLs beyond thumbnail).
### PUT /me/favourites/{listing_id}/ → **201** created / **200** already present (404 if listing not verified)
Body (both): `{"listing_id": 7, "is_favourite": true}`
### DELETE /me/favourites/{listing_id}/ → **204** (also when it was not saved)
