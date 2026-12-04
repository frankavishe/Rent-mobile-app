# Research: Foundation & Verified-Listing Browsing

## R1. Running GeoDjango on a Windows dev machine
- **Decision**: Run the Django API in a Docker container (`python:3.13-slim` + `gdal-bin`, `libgeos`, `libproj`)
  alongside the PostGIS container; dependencies are declared in `backend/pyproject.toml` and installed with `uv` in
  the image. Tests run with `docker compose run --rm api pytest`.
- **Rationale**: GDAL/GEOS native binaries are the main pain point of GeoDjango on Windows; the container gives an
  identical Linux environment for dev, CI and production.
- **Alternatives**: OSGeo4W native install (fragile PATH/DLL setup); plain lat/lng decimals without PostGIS (loses
  distance queries needed in later phases).

## R2. Authentication
- **Decision**: Custom `User` model with `phone` (E.164) as `USERNAME_FIELD`, unusable passwords for tenants; OTP
  request/verify endpoints; on verify issue SimpleJWT access (30 min) + refresh (30 days) tokens. Staff log into
  Django admin with password (created via `createsuperuser`).
- **Rationale**: Phone-first is the norm in Tanzania; JWT suits a mobile client.
- **OTP storage**: store SHA-256 hash of the code, `expires_at` (+5 min), `attempts` (max 5), `consumed_at`.
  Rate limits enforced from OTP rows (1 per 60 s, 5 per hour per phone) → HTTP 429.

## R3. Phone normalization
- **Decision**: `phonenumbers` library, region `TZ`; accept only mobile numbers; store `+2557XXXXXXXX` /
  `+2556XXXXXXXX`.

## R4. SMS provider abstraction
- **Decision**: `accounts/sms.py` defines `send_sms(phone, message)` dispatching to a class named by
  `SMS_BACKEND` setting; Phase 1 ships `ConsoleSmsBackend` (logs) and `LocmemSmsBackend` (tests). Real provider
  (e.g., Beem / Africa's Talking) deferred to Phase 3.

## R5. Approximate location
- **Decision**: Store exact `location` (PointField, SRID 4326, private). Tenant APIs expose `approx_lat/approx_lng`
  rounded to 3 decimals (~110 m grid) and the app draws a 300 m radius circle, satisfying "approximately 300 m"
  without revealing the house.

## R6. Media
- **Decision**: `ListingMedia` with `kind` (video/photo), `file`, `thumbnail` (image), `order`. Photos get an
  auto-generated 480 px thumbnail with Pillow on save; videos require a staff-uploaded thumbnail (poster frame) —
  server-side video transcoding deferred. Media served by Django in dev (`/media/`).
- **Alternatives**: ffmpeg poster extraction (adds heavy dependency; defer).

## R7. Filtering & pagination
- **Decision**: django-filter `ListingFilter` with `neighborhood` (comma-separated slugs), `type` (comma-separated),
  `min_rent`, `max_rent`; `PageNumberPagination` page size 20; ordering `-verified_at`.

## R8. Mobile architecture
- **Decision**: Riverpod (`flutter_riverpod`) providers + repositories over a single dio client with JWT interceptor
  (refresh on 401); go_router with bottom navigation (Feed, Favourites, Settings); `video_player` for walkthroughs;
  `flutter_map` + OSM tiles for the approximate-area map (no API key); `flutter_secure_storage` for tokens,
  `shared_preferences` for locale.
- **API base URL**: `--dart-define=API_BASE_URL=...`, default `http://10.0.2.2:8000` (Android emulator → host).
- **Alternatives**: Google Maps (requires API key & billing — defer); bloc (heavier boilerplate).

## R9. Localization
- **Decision**: `flutter_localizations` + `gen-l10n` with `app_en.arb` / `app_sw.arb`; default Swahili when device
  locale is neither en nor sw. Server-side labels (room types) are sent as codes and translated in the app.
