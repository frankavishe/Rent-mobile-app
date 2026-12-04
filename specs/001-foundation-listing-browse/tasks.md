# Tasks: Foundation & Verified-Listing Browsing

**Input**: Design documents from `specs/001-foundation-listing-browse/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/api.md, quickstart.md

**Tests**: Included — Constitution Principle V requires pytest coverage (contracts, privacy, OTP) and `flutter test`.

**Organization**: Grouped by user story. US1/US2 (P1) form the MVP.

## Milestones (push points)

Each milestone ends with verification, tasks marked `[X]`, and one local commit `milestone(MN): ...`.
The maintainer pushes; automation never pushes.

| Milestone | Tasks | Deliverable | Verification |
|-----------|-------|-------------|--------------|
| M0 | — | Spec Kit, constitution, roadmap, spec/plan/tasks | docs reviewed |
| M1 | T001–T010 | Docker (PostGIS + API), Django skeleton, models + migrations, test fixtures, Flutter shell | compose build, migrate, pytest runs, flutter analyze |
| M2 | T011–T021 | MVP: listings API + Flutter feed/filter/detail | pytest US1/US2/privacy, flutter test |
| M3 | T022–T028 | Phone OTP login + favourites | pytest auth/favourites, flutter test |
| M4 | T029–T033 | Swahili/English, staff admin, seed data | pytest admin, l10n test, seed_demo |
| M5 | T034–T035 | README + full quickstart validation | quickstart results recorded |

## Format: `[ID] [P?] [Story] Description`

## Phase 1: Setup

- [X] T001 Create `docker-compose.yml` with `db` (`postgis/postgis:16-3.5`, volume `pgdata`, healthcheck) and `api` (build `backend/`, ports 8000, mounts `./backend:/app` and `media` volume, depends on healthy db) plus `.env.example` (DJANGO_SECRET_KEY, DJANGO_DEBUG, DATABASE_URL, ALLOWED_HOSTS, SMS_BACKEND)
- [X] T002 Create `backend/pyproject.toml` (django 5.2, djangorestframework, djangorestframework-simplejwt, django-filter, django-environ, psycopg[binary], pillow, phonenumbers; dev: pytest, pytest-django, model-bakery) and generate `backend/uv.lock` with `uv lock`
- [X] T003 Create `backend/Dockerfile` (python:3.13-slim, apt `gdal-bin libgdal-dev libgeos-dev libproj-dev`, install deps with uv into system env, `runserver 0.0.0.0:8000`) and `backend/.dockerignore`
- [X] T004 Create Django project `backend/config/` (settings.py using django-environ, `TIME_ZONE="Africa/Dar_es_Salaam"`, `django.contrib.gis`, PostGIS engine, DRF defaults: JWT auth, PageNumberPagination size 20, django-filter backend; MEDIA_ROOT/URL; `AUTH_USER_MODEL="accounts.User"`), `backend/manage.py`, `backend/config/urls.py` (admin, `/api/v1/`, media in DEBUG), `backend/pytest.ini`
- [X] T005 [P] Create Flutter app `mobile/` via `flutter create --org tz.dalali --project-name dalali --platforms android`, add deps (flutter_riverpod, dio, go_router, video_player, cached_network_image, flutter_secure_storage, shared_preferences, flutter_map, latlong2, intl, flutter_localizations) and `mobile/l10n.yaml`; add INTERNET permission and `usesCleartextTraffic` for dev in `mobile/android/app/src/main/AndroidManifest.xml`

## Phase 2: Foundational (blocks all stories)

- [X] T006 Create `backend/accounts/` app with custom `User` in `backend/accounts/models.py`: `phone` varchar(16) unique E.164 `USERNAME_FIELD`, `full_name` varchar(120) optional, `role` enum `tenant`/`landlord`/`scout`/`staff` default `tenant`, `preferred_language` enum `sw`/`en` default `sw`, `UserManager` (create_user with unusable password if none, create_superuser), plus `backend/accounts/phone.py` `normalize_tz_phone()` accepting only `+2556…`/`+2557…` mobiles
- [X] T007 Create `backend/listings/` app models in `backend/listings/models.py`: `Neighborhood` (name varchar(80), slug unique, ward varchar(80), district varchar(80), center Point 4326), `Landlord` (full_name varchar(120), phone varchar(16), caretaker_name/phone optional, notes, created_at), `Listing` (title varchar(120), description, listing_type enum `single_room`/`master`/`self_contained`/`house`, rent_tsh positive int 10,000–10,000,000, advance_months 1–12 default 6, neighborhood FK PROTECT, landlord FK PROTECT, location Point 4326, landmark varchar(160), amenities ArrayField of codes, luku_meter enum `own`/`shared`/`none`, dawasa_water bool, water_tank bool, status enum `draft`/`verified`/`rented` default `draft`, verified_by FK User null, verified_at null, created_at/updated_at; `approx_lat/approx_lng` properties rounded to 3 decimals; `mark_verified(user)` raising ValidationError without media; `VerifiedListingManager`), `ListingMedia` (listing FK CASCADE, kind `video`/`photo`, file, thumbnail, order; auto 480px thumbnail for photos), `Favourite` (user, listing, created_at, unique together)
- [X] T008 Generate and apply initial migrations `backend/accounts/migrations/0001_initial.py`, `backend/listings/migrations/0001_initial.py`
- [X] T009 [P] Create `backend/tests/conftest.py` with fixtures (api_client, tenant user, staff user, neighborhoods, verified/draft/rented listing factories with media) and test settings using `LocmemSmsBackend`
- [X] T010 [P] Create mobile core: `mobile/lib/core/config.dart` (API_BASE_URL dart-define, default `http://10.0.2.2:8000`), `mobile/lib/core/api_client.dart` (dio + Riverpod provider), `mobile/lib/core/formatters.dart` (TSh formatting "TSh 150,000"), `mobile/lib/l10n/app_en.arb` + `app_sw.arb`, `mobile/lib/app.dart` (MaterialApp.router with localizations), `mobile/lib/router.dart` (go_router shell with bottom nav Feed / Favourites / Settings), `mobile/lib/main.dart`

## Phase 3: User Story 1 — Browse and filter verified listings (P1) 🎯 MVP

**Goal**: Anonymous tenants see paginated verified listings, filterable by neighborhood/type/rent.
**Independent Test**: seed verified + draft listings; `GET /api/v1/listings/` and filters return only matching verified ones; app feed shows them.

- [X] T011 [P] [US1] Tests in `backend/tests/test_listings.py`: only verified listed; ordering `-verified_at`; filters `neighborhood` (comma slugs), `type` (comma), `min_rent`, `max_rent`; 400 when min>max; page size 20; neighborhoods endpoint with `verified_listing_count`
- [X] T012 [US1] `ListingFilter` in `backend/listings/filters.py`; `NeighborhoodSerializer`, `ListingCardSerializer` (whitelisted fields per contracts/api.md, `thumbnail_url`, `has_video`, `is_favourite`) in `backend/listings/serializers.py`
- [X] T013 [US1] `NeighborhoodListView` and `ListingViewSet.list` in `backend/listings/views.py`, routes in `backend/listings/urls.py` mounted at `/api/v1/`
- [X] T014 [P] [US1] Mobile models + repository: `mobile/lib/features/listings/models.dart` (ListingCard, ListingDetail, Media, Neighborhood, ListingFilter) and `mobile/lib/features/listings/listings_repository.dart`
- [X] T015 [US1] Providers `mobile/lib/features/listings/listings_providers.dart` (filter state, paginated feed notifier, neighborhoods)
- [X] T016 [US1] Feed UI `mobile/lib/features/listings/feed_screen.dart`, `listing_card.dart`, `filter_sheet.dart` (neighborhood chips, type chips, rent min/max with min≤max validation), empty / error-offline states with retry, infinite scroll
- [X] T017 [P] [US1] Mobile tests `mobile/test/formatters_test.dart`, `mobile/test/models_test.dart`, `mobile/test/feed_screen_test.dart` (fake repository)

## Phase 4: User Story 2 — Listing detail with walkthrough video (P1) 🎯 MVP

**Goal**: Detail with video, photos, amenities, LUKU/DAWASA, approximate map; no landlord data.
**Independent Test**: open verified listing (all fields, video plays); draft/rented → 404; privacy test passes.

- [X] T018 [P] [US2] Tests `backend/tests/test_privacy.py` (no `landlord`, landlord name/phone, `location`, or >3-decimal coords in list, detail, favourites responses) and detail tests in `backend/tests/test_listings.py` (404 for draft/rented, media ordered)
- [X] T019 [US2] `ListingDetailSerializer` + `MediaSerializer` in `backend/listings/serializers.py`; `ListingViewSet.retrieve` in `backend/listings/views.py`
- [X] T020 [US2] Detail UI `mobile/lib/features/listings/detail_screen.dart` with `video_player_widget.dart` (thumbnail poster, retry on failure), photo PageView, amenity/LUKU/DAWASA sections (localized codes), approx-area `flutter_map` with 300 m circle, "no longer available" on 404
- [X] T021 [P] [US2] Mobile test `mobile/test/detail_screen_test.dart` (renders fields, unavailable state)

## Phase 5: User Story 3 — Phone login and favourites (P2)

**Goal**: OTP login (5 min expiry, 5 attempts, 1/60 s & 5/h limits) and server-side favourites.
**Independent Test**: login via code from SMS log; favourite/unfavourite; list persists.

- [X] T022 [P] [US3] Tests `backend/tests/test_auth.py` (normalization incl. "0712 345 678", invalid phone 400, rate limit 429, wrong code attempts, expiry, success creates user + tokens, refresh, `/me/`) and `backend/tests/test_favourites.py` (auth required, PUT 201/200, DELETE 204, unavailable flag, 404 for draft)
- [X] T023 [US3] `OTPCode` model (phone indexed, code_hash char(64), created_at, expires_at +5 min, attempts max 5, consumed_at) + migration in `backend/accounts/models.py`; `backend/accounts/sms.py` (`send_sms`, `ConsoleSmsBackend`, `LocmemSmsBackend`); `backend/accounts/otp.py` service (issue/verify, rate limits)
- [X] T024 [US3] Auth API `backend/accounts/serializers.py`, `backend/accounts/views.py` (otp request/verify, token refresh, me GET/PATCH), `backend/accounts/urls.py`
- [X] T025 [US3] Favourites API in `backend/listings/views.py` (`/me/favourites/` list, PUT/DELETE by listing id) and `is_favourite` annotation for authenticated feed/detail
- [X] T026 [US3] Mobile auth: `mobile/lib/core/token_storage.dart` (secure storage), dio JWT interceptor with refresh-on-401 in `mobile/lib/core/api_client.dart`, `mobile/lib/features/auth/auth_repository.dart`, `auth_providers.dart`, `phone_screen.dart`, `otp_screen.dart`
- [X] T027 [US3] Mobile favourites: `mobile/lib/features/favourites/favourites_repository.dart`, `favourites_providers.dart`, `favourites_screen.dart`; heart toggle on card/detail redirecting to login when anonymous
- [X] T028 [P] [US3] Mobile test `mobile/test/auth_flow_test.dart` (phone validation, OTP screen submit with fake repo)

## Phase 6: User Story 5 — Swahili / English (P2)

**Goal**: Full en/sw UI with persisted in-app switch; default sw when device locale is neither.
**Independent Test**: switch language → all labels change; persists after restart.

- [X] T029 [US5] `mobile/lib/features/settings/locale_provider.dart` (shared_preferences, device-locale fallback rule) and `settings_screen.dart` (language switch, logout); ensure all strings across screens come from ARB files with matching keys in `app_en.arb` / `app_sw.arb`
- [X] T030 [P] [US5] Mobile test `mobile/test/l10n_test.dart` (ARB key parity, locale fallback)

## Phase 7: User Story 4 — Staff manage and verify listings (P3)

**Goal**: Django admin to manage neighborhoods, landlords, listings, media; verify/rent actions.
**Independent Test**: create → draft; verify without media rejected; with media verified + stamped; rented hidden.

- [X] T031 [P] [US4] Tests `backend/tests/test_admin.py` (non-staff denied, verify action needs media, stamps verifier/time, rented hidden from API)
- [X] T032 [US4] Admin in `backend/listings/admin.py` (GIS map widgets, `ListingMediaInline` ordered, list filters by status/neighborhood/type, actions "Mark verified" / "Mark rented" / "Unpublish") and `backend/accounts/admin.py` (User admin by phone)
- [X] T033 [US4] `seed_demo` management command `backend/listings/management/commands/seed_demo.py` (Sinza Kijiweni/Mori/Palestina, Kinondoni Studio/Biafra; ~20 verified + 3 draft + 1 rented listings with generated placeholder photos)

## Phase 8: Polish & Cross-Cutting

- [X] T034 [P] Root `README.md` (architecture, how to run, Spec Kit workflow, phase roadmap link)
- [ ] T035 Run quickstart validation: `docker compose run --rm api pytest`, curl checks, `flutter analyze`, `flutter test`; record results in `specs/001-foundation-listing-browse/quickstart.md` notes

## Dependencies & Execution Order

- Setup (T001–T005) → Foundational (T006–T010) → stories.
- US1 → US2 (detail reuses card serializer/models). US3 needs US1 (favourite hearts on cards). US5 can follow any
  UI story. US4 depends only on Foundational (admin) but is scheduled after MVP; T033 seed data helps manual
  testing of all stories.

## Parallel Opportunities

- T005 (Flutter scaffold) ∥ T002–T004 (backend scaffold).
- Within each story: backend tests [P] ∥ mobile models/tests [P].
- T009 ∥ T010.

## Implementation Strategy

1. MVP = Setup + Foundational + US1 + US2 → browse and watch verified rooms.
2. Add US3 (login + favourites), US5 (language), US4 (admin polish + seed), then Polish.
3. Commit after each task group; validate with quickstart at the end.
