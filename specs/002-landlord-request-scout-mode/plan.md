# Implementation Plan: Landlord Request + Scout Mode

**Branch**: `002-landlord-request-scout-mode` | **Date**: 2026-12-04 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/002-landlord-request-scout-mode/spec.md`

## Summary

Add the supply side of the platform. Any logged-in user sends a "Nina Chumba / Nyumba" request (pin + phone) from a
floating button on the feed. Staff turn users into scouts and assign requests in the Django admin. Scouts get a
role-gated Scout tab: assignments (cached for offline use), landlord consent by SMS code or a photographed paper slip,
live-camera walkthrough capture with the GPS fix at recording start, and a LUKU/DAWASA checklist; the whole visit
uploads as one idempotent multipart request, queued on the phone when there is no data. The server checks the 150 m
distance to the pin, creates a private draft listing, and staff approve (verifying the listing and recording scout,
location and time) or reject. Approval writes one payout entry per listing at a flat, staff-editable rate; scouts see
their earnings. See [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.13 (backend container), Dart 3.12 / Flutter 3.44 (mobile)

**Primary Dependencies**: Existing Phase 1 stack (Django 5.2, DRF, simplejwt, django-filter, GeoDjango, Pillow,
phonenumbers; flutter_riverpod, dio, go_router, video_player, flutter_map, latlong2, shared_preferences). New mobile:
`camera`, `geolocator`, `path_provider`, `uuid`. No new backend dependencies.

**Storage**: PostgreSQL 16 + PostGIS. Listing media on the existing local media volume; consent slips on a new private
storage root that is not served under `/media/` (R4). Mobile: app documents directory for the assignment cache and
queued visits (R7).

**Testing**: pytest + pytest-django in the container (new `tests/test_scouting_*.py`, extended `test_privacy.py`,
`test_auth.py` regression for login codes); `flutter test` with fake repositories, `FakeLocationService`,
`FakeCaptureService` and an in-memory `VisitQueue` store; `flutter analyze` clean.

**Target Platform**: Linux container for the API; Android 7.0+ (API 24) with camera and GPS.

**Project Type**: mobile-app + API

**Performance Goals**: request submit < 1 s server-side; visit upload of a 3-min 480p video (~20–40 MB) completes on
4G in a few minutes and resumes by retry on failure; scout list endpoints < 300 ms at seed scale.

**Constraints**: no request/visit/scout/landlord data in tenant responses; integer TSh; paginated lists; live camera only;
location required to record; offline capture with queued upload; one payout per listing.

**Scale/Scope**: 3–5 scouts, ~200 visits in the launch ward; ~7 new mobile screens (request form, my requests,
assignments, assignment detail/consent, capture, checklist, earnings).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How this plan complies | Status |
|-----------|------------------------|--------|
| I. Trust First | Drafts stay behind `Listing.verified`; live-camera-only capture; approval needs video + consent; verified listings store `verified_by`, `verified_scout`, `verified_location`, `verified_captured_at` | PASS |
| II. Landlord Privacy | Request pin, contact phone, consent and visit data live in `scouting`, never in tenant serializers; slips on private storage; `/scout/**` shows phone/pin only to the assigned scout; privacy tests extended | PASS |
| III. Local-First | All strings in en/sw ARB; TSh integers for rent and payouts; E.164 phones; paginated lists; 480p capture and offline queue for weak data | PASS |
| IV. Small Vertical Phases | Model + API + admin + mobile + tests for Phase 2 only; no viewing, masked calls, payments or QR UI | PASS |
| V. Test-Backed | pytest for contracts, permissions, consent, approval, payouts, privacy; flutter tests for gating, forms, queue, earnings; quickstart walkthrough | PASS |
| VI. Provider Abstraction | Consent SMS through the existing `accounts.sms` backend; media/slips through Django storage API; camera and GPS behind `CaptureService`/`LocationService` with fakes | PASS |

Post-design re-check (after data-model/contracts): PASS. Note: listings verified by staff in Phase 1 have no
capture location; the new fields are nullable for them, while every scout-approved listing has them (SC-003).

## Project Structure

### Documentation (this feature)

```text
specs/002-landlord-request-scout-mode/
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
backend/
├── config/settings.py, urls.py     # add scouting app + urls, PRIVATE_MEDIA_ROOT, SCOUT_* settings
├── accounts/
│   ├── models.py                   # OTPCode.purpose, subject_id
│   └── otp.py                      # issue_code(purpose=..), check_code(); verify_code uses it
├── listings/
│   ├── models.py                   # water_source, verified_scout/location/captured_at
│   └── serializers.py              # detail adds water_source
├── scouting/                       # NEW app
│   ├── models.py                   # LandlordRequest, ScoutVisit, LandlordConsent, ScoutPayout, ScoutSettings
│   ├── storage.py                  # private storage for consent slips
│   ├── permissions.py              # IsScout
│   ├── services.py                 # create_request, send/verify consent, submit_visit, approve/reject, mark_paid
│   ├── serializers.py, views.py, urls.py
│   ├── signals.py                  # role revoked → assignments back to new
│   └── admin.py                    # actions + staff-only slip view
└── tests/
    ├── test_scouting_requests.py, test_scouting_scout_api.py, test_scouting_consent.py
    ├── test_scouting_approval.py, test_scouting_payouts.py
    └── test_privacy.py (extended), test_auth.py (login regression)
mobile/
├── pubspec.yaml                    # camera, geolocator, path_provider, uuid
├── android/app/src/main/AndroidManifest.xml   # camera, audio, location permissions
├── lib/
│   ├── main.dart                   # override feedFabBuilderProvider
│   ├── router.dart                 # scout branch (role-gated), /landlord-request, /my-requests, scout sub-routes
│   ├── core/location_service.dart, capture_service.dart
│   ├── l10n/app_en.arb, app_sw.arb
│   └── features/
│       ├── listings/feed_screen.dart          # renders feedFabBuilderProvider
│       ├── settings/settings_screen.dart      # "My requests" tile
│       ├── landlord_request/                  # repository, providers, request_screen (pin picker), my_requests_screen
│       └── scout/                             # repository, providers, models, assignments_screen,
│                                              # assignment_screen (consent), capture_screen, checklist_screen,
│                                              # visit_queue.dart, earnings_screen
└── test/
    ├── helpers.dart                # FakeLandlordRequestRepository, FakeScoutRepository, fake services
    ├── landlord_request_test.dart, scout_gating_test.dart, scout_visit_test.dart
    └── visit_queue_test.dart, earnings_test.dart
```

**Structure Decision**: Same mobile + API monorepo as Phase 1. Backend gets one new app, `scouting`, that depends on
`accounts` and `listings`; mobile gets two feature folders that plug into existing screens through providers, so
`features/listings` does not import them.

## Complexity Tracking

No constitution violations to justify.
