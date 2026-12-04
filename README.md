# Digital Dalali

An Android app that acts as a digital broker between landlords and tenants in Dar es Salaam. Staff visit and
verify every room, and tenants browse only verified listings. A tenant never sees the landlord's contact details
or the exact location.

- Product intent: [`docs/source-of-truth.md`](docs/source-of-truth.md)
- Phase roadmap: [`docs/roadmap.md`](docs/roadmap.md)
- Binding rules: [`.specify/memory/constitution.md`](.specify/memory/constitution.md)

## Architecture

| Part | Stack |
|------|-------|
| `backend/` | Django 5, DRF, GeoDjango on PostgreSQL 16 / PostGIS; JWT auth (simplejwt); Python 3.13 managed with `uv` |
| `mobile/` | Flutter (package `dalali`, Android first) with Riverpod, dio, go_router, and ARB localization (Kiswahili, English) |

The API is versioned under `/api/v1/`, and its contract lives in each phase's `contracts/api.md`. Phase 1 covers:

- **Listings**: public, verified-only feed with neighborhood/type/rent filters, and detail with video, photos and an
  approximate-area map. Exact coordinates and landlord data never leave the server.
- **Auth**: phone number + SMS one-time code, with no passwords. SMS goes through a pluggable backend, which prints
  to the API log in development.
- **Favourites**: server-side saved rooms for logged-in tenants.
- **Staff admin**: create listings, upload media, verify, mark as rented, or unpublish at `/admin/`.

Phase 2 adds landlord requests and Scout Mode:

- **Landlord request**: any logged-in user taps **Nina Chumba / Nyumba** on the feed, drops a pin and leaves a phone
  number. They follow the request under **Settings → My requests**.
- **Scout Mode**: users with the scout role get a **Scout** tab with their assignments. Scouts collect the landlord's
  consent by SMS code, or with a photographed paper slip when SMS isn't possible. They record a walkthrough with
  the live camera only, GPS-locked to the request pin, and fill in a checklist. Visits recorded offline wait in a
  queue and upload later.
- **Review**: staff approve or reject visits in the admin. Approval publishes the listing with the scout, the capture
  location and the capture time recorded.
- **Payouts**: each approved listing creates one payout entry at a flat rate. Staff mark entries paid, and scouts
  see their earnings in the app.

## Running it

Backend (Docker Desktop required):

```bash
cp .env.example .env
docker compose up -d --build                       # PostGIS + API on http://localhost:8000
docker compose exec api python manage.py migrate
docker compose exec api python manage.py seed_demo # demo listings, scout +255711000002, landlord requests
docker compose exec api python manage.py createsuperuser --phone +255700000001
docker compose run --rm api pytest                 # backend tests
docker compose logs -f api                         # dev OTP codes appear as "[SMS to +255…]"
```

Mobile (Flutter 3.44+, Android SDK):

```bash
cd mobile
flutter pub get
flutter gen-l10n
flutter analyze
flutter test
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000   # 10.0.2.2 = host machine from the emulator
```

On a physical phone, use your computer's LAN address instead, for example
`--dart-define=API_BASE_URL=http://192.168.1.10:8000`.

## Workflow

Work is split into numbered phases under `specs/NNN-*/` using [Spec Kit](https://github.com/github/spec-kit):
specify → clarify → plan → tasks → implement. Each phase is a vertical slice (model, API, mobile UI and tests),
and it is done only when the steps in its `quickstart.md` pass. Work that belongs to a later roadmap phase is not
stubbed into the UI.
