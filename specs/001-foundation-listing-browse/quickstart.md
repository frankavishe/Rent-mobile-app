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
