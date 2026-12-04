# Implementation Plan: Viewing Scheduler + Notifications

**Branch**: `003-viewing-scheduler` | **Date**: 2026-12-04 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/003-viewing-scheduler/spec.md`

## Summary

Tenants book free in-person viewings of verified listings. Staff set weekly visiting windows and blocked dates per listing in the Django admin. The server works out free slots from those windows each time it's asked (R1). A booking is confirmed straight away. A partial unique constraint plus a lock on the tenant's row guarantee one booking per slot and enforce the per-tenant rules (R2). After commit, a messaging gateway (SMS through the existing `accounts.sms` backend, plus a new WhatsApp backend, each with console and locmem fakes; R3) alerts the caretaker, or the landlord when there's no caretaker, in their language and on their channel. The tenant gets a confirmation. A management command, run every 5 minutes by a compose `scheduler` service, sends one reminder per booking (R5). Tenants see and cancel bookings in "My viewings". On the viewing day the booking reveals the exact pin to its tenant (R6). Staff cancel bookings, mark attended or no-show, and resend failed messages. On mobile, a new `features/viewings` plugs a "Book a viewing" bar into listing detail through a provider (R10). See [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.13 (backend container), Dart 3.12 / Flutter 3.44 (mobile)

**Primary Dependencies**: The existing stack (Django 5.2, DRF, simplejwt, django-filter, GeoDjango; flutter_riverpod, dio, go_router, intl, flutter_map, latlong2). No new dependencies on either side.

**Storage**: PostgreSQL 16 + PostGIS: new `viewings` tables plus 4 columns on `listings_landlord`.

**Testing**: pytest in the container (new `tests/test_viewings_*.py`, extended `test_privacy.py`, `test_seed_demo.py`). `flutter test` with `FakeViewingsRepository`; `flutter analyze` clean.

**Target Platform**: Linux containers (api plus a scheduler loop); Android 7.0+.

**Project Type**: mobile-app + API

**Performance Goals**: slots endpoint < 300 ms for a 14-day horizon at seed scale; alert attempt logged within 1 minute of booking (SC-003, sent on commit).

**Constraints**: exactly one confirmed booking per slot under concurrency; no landlord or caretaker data in tenant responses; exact pin only on the viewing day; integer minutes and Dar es Salaam local time; en and sw strings.

**Scale/Scope**: about 200 listings and a few hundred bookings a week in the launch ward. 3 new mobile screens (slot picker, My viewings, viewing detail) and a name dialog.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | How this plan complies | Status |
|-----------|------------------------|--------|
| I. Trust First | Booking and slots only for `Listing.verified`; drafts and rented listings give 404 | PASS |
| II. Landlord Privacy | Landlord and caretaker data stay on `Landlord`, never serialized to tenants. The exact pin goes only to the booking's own tenant on the viewing day, as the constitution allows ("approximate until a viewing is confirmed"). Alerts never carry the tenant's phone. No direct contact (masked relay deferred). Privacy tests extended. | PASS |
| III. Local-First | en and sw for every screen and message; Dar es Salaam time on server and app (fixed UTC+3); paginated lists; no money in this phase | PASS |
| IV. Small Vertical Phases | Model + API + admin + mobile + tests for Phase 3 only. No deposit, masked calls or tenant WhatsApp/push. | PASS |
| V. Test-Backed | pytest for slots, rules, concurrency, notifications, reminders, admin actions and privacy; flutter tests for booking, My viewings, cancel, name prompt and gating; quickstart walk-through | PASS |
| VI. Provider Abstraction | SMS and WhatsApp behind `viewings.messaging` with console and locmem backends chosen by settings | PASS |

Post-design re-check (after data-model and contracts): PASS.

## Project Structure

### Documentation (this feature)

```text
specs/003-viewing-scheduler/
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
docker-compose.yml                  # + scheduler service (send_viewing_reminders every 5 min)
.env.example                        # + WHATSAPP_BACKEND
backend/
├── config/settings.py, urls.py     # viewings app + urls, WHATSAPP_BACKEND
├── listings/
│   ├── models.py                   # Landlord channel/language fields (+ migration)
│   ├── admin.py                    # window/blocked-date inlines, booking warnings on rented/unpublish
│   └── management/commands/seed_demo.py   # windows + caretaker on WhatsApp
├── viewings/                       # NEW app
│   ├── models.py                   # VisitingWindow, BlockedDate, ViewingBooking, NotificationLog, ViewingSettings
│   ├── messaging.py                # gateway: sms (accounts.sms) + whatsapp backends
│   ├── messages.py                 # sw/en templates, EAT date formatting
│   ├── services.py                 # free_slots, create_booking, cancel_*, mark_*, send_due_reminders, resend
│   ├── serializers.py, views.py, urls.py
│   ├── admin.py                    # bookings, logs, settings, inlines
│   └── management/commands/send_viewing_reminders.py
└── tests/
    ├── conftest.py                 # locmem WhatsApp, window/booking fixtures
    ├── test_viewings_slots.py, test_viewings_booking.py, test_viewings_my.py
    ├── test_viewings_notifications.py, test_viewings_admin.py
    └── test_privacy.py (extended), test_seed_demo.py (extended)
mobile/
├── lib/
│   ├── main.dart                   # override detailBottomActionProvider
│   ├── router.dart                 # /listing/:id/book, /my-viewings, /viewing/:id
│   ├── core/formatters.dart        # toEat, formatSlotDay, formatSlotTime
│   ├── l10n/app_en.arb, app_sw.arb
│   └── features/
│       ├── listings/detail_screen.dart        # detailBottomActionProvider slot
│       ├── settings/settings_screen.dart      # "My viewings" tile
│       └── viewings/                          # models, repository, providers, book_button,
│                                              # name_dialog, slot_picker_screen,
│                                              # my_viewings_screen, viewing_detail_screen
└── test/
    ├── helpers.dart                # FakeViewingsRepository, viewingJson, slotsJson
    └── viewings_test.dart
```

**Structure Decision**: The same mobile + API monorepo. The backend gets one new app, `viewings`, which depends on `accounts` and `listings`; `listings/admin.py` imports its inlines. The mobile feature plugs into listing detail and Settings through providers and routes, so `features/listings` doesn't import it.

## Complexity Tracking

No constitution violations to justify.
