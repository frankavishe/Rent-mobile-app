# Implementation Plan: Foundation & Verified-Listing Browsing

**Branch**: `001-foundation-listing-browse` | **Date**: 2026-12-04 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-foundation-listing-browse/spec.md`

## Summary

Stand up the platform foundation and the first tenant-facing slice: a Postgres/PostGIS database and Django REST
API (run in Docker) serving verified listings with filters, a privacy-safe detail view, phone + OTP login and
favourites; a Django admin for staff to create and verify listings with media; and a Flutter Android app (Swahili /
English) to browse, filter, watch walkthrough videos, log in and save favourites. See [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.13 (backend container), Dart 3.12 / Flutter 3.44 (mobile)

**Primary Dependencies**: Django 5.2, djangorestframework, djangorestframework-simplejwt, django-filter,
django-environ, GeoDjango (GDAL/GEOS in container), Pillow, phonenumbers; Flutter: flutter_riverpod, dio, go_router,
video_player, cached_network_image, flutter_secure_storage, shared_preferences, flutter_localizations + intl,
flutter_map (OpenStreetMap tiles)

**Storage**: PostgreSQL 16 + PostGIS 3 (Docker `postgis/postgis:16-3.5`); media files on a local volume via Django
storage API (swappable to S3-compatible later)

**Testing**: pytest + pytest-django (backend, run in container against PostGIS); `flutter test` + `flutter analyze`

**Target Platform**: Linux container for API; Android 7.0+ (API 24) for the app

**Project Type**: mobile-app + API

**Performance Goals**: listing feed page (20 items) served < 300 ms server-side at seed scale; first page visible in
< 2 s on 3G/4G (SC-002)

**Constraints**: no landlord data / exact coordinates in tenant responses; integer TSh; paginated responses;
thumbnails before full media; dev SMS via console fake

**Scale/Scope**: launch target ~200 listings, ~5 neighborhoods, low thousands of tenants; 6 app screens

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How this plan complies | Status |
|-----------|------------------------|--------|
| I. Trust First | Queryset for tenant endpoints filters `status=verified`; verify action requires media and stamps verifier/time | PASS |
| II. Landlord Privacy | Tenant serializers whitelist fields; `approx_location` rounded to 3 decimals; privacy tests on list + detail + favourites | PASS |
| III. Local-First | ARB en/sw, TSh `PositiveIntegerField`, `TIME_ZONE=Africa/Dar_es_Salaam`, E.164 normalization, page size 20, thumbnails | PASS |
| IV. Small Vertical Phases | Only Phase 1 scope; no scout/viewing/payment UI stubs | PASS |
| V. Test-Backed | pytest for contracts/privacy/OTP; flutter widget + provider tests; quickstart validation | PASS |
| VI. Provider Abstraction | `accounts.sms` backend interface with `ConsoleSmsBackend`; storage via Django storages API | PASS |

Post-design re-check (after data-model/contracts): PASS — no new violations.

## Project Structure

### Documentation (this feature)

```text
specs/001-foundation-listing-browse/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/api.md
├── checklists/requirements.md
└── tasks.md            # created by /speckit-tasks
```

### Source Code (repository root)

```text
docker-compose.yml          # db (PostGIS) + api (Django)
.env.example
backend/
├── Dockerfile
├── pyproject.toml / uv.lock
├── manage.py
├── config/                 # settings.py, urls.py, wsgi.py, asgi.py
├── accounts/               # User (phone), OTPCode, sms backends, auth API
├── listings/               # Neighborhood, Landlord, Listing, ListingMedia, Favourite; admin; API; seed_demo
└── tests/                  # test_auth.py, test_listings.py, test_privacy.py, test_favourites.py, test_admin.py
mobile/
├── pubspec.yaml, l10n.yaml
├── lib/
│   ├── main.dart, app.dart, router.dart
│   ├── core/               # api_client.dart, config.dart, formatters.dart, token_storage.dart
│   ├── l10n/               # app_en.arb, app_sw.arb
│   └── features/
│       ├── listings/       # models, repository, providers, feed_screen, filter_sheet, detail_screen, widgets
│       ├── auth/           # repository, providers, phone_screen, otp_screen
│       ├── favourites/     # repository, providers, favourites_screen
│       └── settings/       # locale provider, settings_screen
└── test/                   # formatters, models, widget tests with fake repositories
```

**Structure Decision**: Mobile + API monorepo: `backend/` (Django project `config` with apps `accounts`,
`listings`) and `mobile/` (feature-first Flutter layout). Docker Compose runs Postgres and the API together.

## Complexity Tracking

No constitution violations to justify.
