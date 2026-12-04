# Quickstart & Validation: Phase 1

## Prerequisites
Docker Desktop running; Flutter 3.44+ with Android SDK and an emulator (or device); `uv` optional (for lockfile).

## Backend
```bash
cp .env.example .env
docker compose up -d --build                 # db (PostGIS) + api on :8000
docker compose exec api python manage.py migrate
docker compose exec api python manage.py seed_demo      # neighborhoods + ~20 listings (+ drafts)
docker compose exec api python manage.py createsuperuser --phone +255700000001
docker compose run --rm api pytest            # all backend tests must pass
```

Validate (expected results):
1. `curl "http://localhost:8000/api/v1/listings/?neighborhood=sinza-mori&max_rent=150000"` → only verified Sinza
   Mori listings ≤ 150,000; no `landlord`/`location` keys (US1, FR-001/003/007).
2. `curl http://localhost:8000/api/v1/listings/<draft id>/` → 404 (US2-3).
3. `POST /api/v1/auth/otp/request/ {"phone":"0712345678"}` → code appears in `docker compose logs api`
   (`[SMS to +255712345678]`); verify returns tokens (US3).
4. Admin at http://localhost:8000/admin/: create listing → Draft; verify without media → error; add photo → verify →
   appears in feed; mark Rented → disappears (US4).

## Mobile
```bash
cd mobile
flutter pub get
flutter gen-l10n
flutter analyze        # no issues
flutter test           # all pass
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```
Validate on emulator: feed loads; filter sheet narrows results; detail plays video and shows approximate-area map;
heart → phone login → OTP from api logs → favourite saved and persists after restart; Settings → Kiswahili/English
switches all labels (US1–US5).

## Validation notes (2026-12-04)

| Step | Result |
|------|--------|
| `docker compose run --rm api pytest` | ✅ 74 passed |
| `makemigrations --check` | ✅ no changes |
| `seed_demo` | ✅ 5 neighborhoods, 4 landlords, 20 verified / 3 draft / 1 rented (re-run is a no-op; `--reset` recreates) |
| OTP request → code in `docker compose logs api` → verify | ✅ 200 with tokens, `created: true` |
| `GET /me/` with Bearer | ✅ 200 |
| `PUT /me/favourites/<id>/` → detail `is_favourite` → list → `DELETE` | ✅ 201 → `true` → 1 item `available: true` → 204 |
| Invalid phone | ✅ 400 `invalid_phone` |
| `/admin/` | ✅ redirects to login; admin actions covered by `tests/test_admin.py` |
| `flutter analyze` | ✅ no issues |
| `flutter test` | ✅ 33 passed |
| Emulator walk-through (Mobile → Validate on emulator) | ✅ see below |

### Emulator walk-through (2026-12-04, `sdk gphone16k x86 64`, Android 17 / API 37)

| Check | Result |
|-------|--------|
| Feed loads verified listings with thumbnails | ✅ |
| Filter sheet: Sinza Mori + max 150,000 → 1 result, badge "2" (matches API `count: 1`) | ✅ |
| Detail: gallery, amenities, LUKU/DAWASA, verified date, approximate-area map circle; payload has no `landlord`/`location` | ✅ |
| Walkthrough video plays (sample MP4 attached to listing 2 in dev DB; `seed_demo` creates photos only) | ✅ starts after ~10 s: Django dev server sends the whole file |
| Logged out → heart → "Log in to save rooms" → phone → OTP from `docker compose logs api` → returns to feed with heart filled | ✅ |
| Saved tab lists the favourite (with video badge) | ✅ |
| App force-stopped and relaunched → still logged in, favourite still saved, language still English | ✅ |
| Settings → Kiswahili/English switches all labels (tabs, feed, detail, login, settings) | ✅ |

Fix found during the walk-through: `ConsoleSmsBackend` both logged and printed each SMS, so every OTP appeared
twice in `docker compose logs api`. The `print` was removed; it now appears once. Re-run after the fix: pytest 74
passed, `flutter analyze` no issues, `flutter test` 33 passed.
