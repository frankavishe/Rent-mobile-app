---

description: "Task list for Phase 3: Viewing Scheduler + Notifications"
---

# Tasks: Viewing Scheduler + Notifications

**Input**: Design documents from `specs/003-viewing-scheduler/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/api.md, quickstart.md

**Tests**: Included. Constitution Principle V requires pytest coverage (contracts, permissions, privacy) and `flutter test`.

**Organization**: Grouped by user story. US1 + US2 (P1) are the MVP; US3 and US4 (P2) complete the phase.

## Milestones

Each milestone ends with its verification passing and its tasks marked `[X]`. The maintainer makes every commit and push.

| Milestone | Tasks | Deliverable | Verification |
|-----------|-------|-------------|--------------|
| M1 | T001–T010 | App, settings, models + migrations, gateway, messages, fixtures | migrate, existing pytest green |
| M2 | T011–T023 | US1 slots + booking API, mobile book flow | pytest slots/booking/privacy, `flutter test` |
| M3 | T024–T026 | US2 alerts + confirmation | pytest notifications |
| M4 | T027–T035 | US3 My viewings, cancel, reminders, exact pin | pytest my/reminders, `flutter test` |
| M5 | T036–T040 | US4 admin: windows, blocked dates, bookings, logs | pytest admin |
| M6 | T041–T045 | Polish, seed, docs, quickstart | full pytest, analyze, flutter test |

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: User story from spec.md (US1–US4)

---

## Phase 1: Setup

- [X] T001 Create app `backend/viewings/` (`__init__.py`, `apps.py`, `urls.py`, `migrations/__init__.py`), add `"viewings"` to `INSTALLED_APPS` and `WHATSAPP_BACKEND = env("WHATSAPP_BACKEND", default="viewings.messaging.ConsoleWhatsAppBackend")` in `backend/config/settings.py`, mount `viewings.urls` under `api/v1/` in `backend/config/urls.py`, and add `WHATSAPP_BACKEND` to `.env.example`
- [X] T002 [P] Add a `scheduler` service to `docker-compose.yml` (same build, env, volume and db dependency as `api`) running `sh -c "while true; do python manage.py send_viewing_reminders; sleep 300; done"`

---

## Phase 2: Foundational (blocks all stories)

- [X] T003 Add to `Landlord` in `backend/listings/models.py`: `channel`, `language`, `caretaker_channel`, `caretaker_language` ("char(10), choices `sms`, `whatsapp`, default `sms`" and "char(2), choices `sw`, `en`, default `sw`"), and generate the listings migration
- [X] T004 Create models in `backend/viewings/models.py` per data-model.md:
  - `VisitingWindow` ("weekday small int 0–6 (Mon=0)", `start_time < end_time` in `clean()`)
  - `BlockedDate` (`date` "unique together with listing", `note` char(200) blank)
  - `ViewingBooking` (Status `confirmed|cancelled_tenant|cancelled_staff|attended|no_show`; `cancel_reason` char(300) blank; `UniqueConstraint(listing, starts_at, condition=Q(status="confirmed"), name="one_confirmed_booking_per_slot")`; indexes `(tenant, status, starts_at)` and `(status, starts_at)`)
  - `NotificationLog` (kind `alert|confirmation|reminder|cancellation`, recipient_role `landlord|caretaker|tenant`, channel, phone char(16), language, body, ok, error char(300), created_at)
  - `ViewingSettings` singleton with `current()` (defaults 30/120/14/3/120/60)

  Then generate the migration.
- [X] T005 [P] Implement the gateway in `backend/viewings/messaging.py`:
  - `BaseWhatsAppBackend`, `ConsoleWhatsAppBackend` (logs `[WhatsApp to %s] %s` on `dalali.whatsapp`), `LocmemWhatsAppBackend` (class `outbox`)
  - `send(channel, phone, text)`: sms → `accounts.sms.send_sms`, whatsapp → the backend from `settings.WHATSAPP_BACKEND`
- [X] T006 [P] Implement `backend/viewings/messages.py`: sw/en weekday and month names, `format_when(dt, lang)` in Dar es Salaam time, and `render(kind, lang, **ctx)` for `alert`, `confirmation`, `reminder` (optional map link), `cancellation`
- [X] T007 Implement the notification helpers in `backend/viewings/services.py`:
  - `_recipient(listing)` → (role, phone, channel, lang): the caretaker if `caretaker_phone` is set, else the landlord
  - `_deliver(booking, kind, role, phone, channel, lang, body)`: normalises the phone with `accounts.phone.normalize_tz_phone`, calls `messaging.send`, catches every exception, and writes a `NotificationLog`
  - `resend(log)`
- [X] T008 Extend `backend/tests/conftest.py`:
  - the autouse fixture sets `WHATSAPP_BACKEND` to `LocmemWhatsAppBackend` and clears its outbox
  - new fixtures: `named_tenant` and its client, `make_window(listing, weekday, start, end)`, `bookable_listing` (verified listing with daily 09:00–18:00 windows), and a frozen-ish `now` helper using `django.utils.timezone`
- [X] T009 [P] Register a `ViewingSettings` singleton admin in `backend/viewings/admin.py` (the `ScoutSettings` admin pattern from `backend/scouting/admin.py`)
- [X] T010 Run migrations and the existing test suite in the container; everything is still green

---

## Phase 3: User Story 1 - Tenant books a viewing slot (P1) 🎯 MVP

**Goal**: A tenant sees free slots and books one; double booking is impossible.

**Independent test**: Book a slot via the API and the app; the slot disappears for others, and a second concurrent attempt gets `slot_taken`.

- [X] T011 [US1] Implement `free_slots(listing, from_date, to_date, now=None)` in `backend/viewings/services.py`: windows split by `slot_minutes`, minus blocked dates, slots earlier than `now + min_notice`, slots beyond the horizon, and confirmed bookings
- [X] T012 [US1] Implement `create_booking(tenant, listing, starts_at, now=None)` in `backend/viewings/services.py`. Exception classes carry `.code`: `NameRequired`, `SlotUnavailable`, `SlotTaken`, `OverlappingBooking`, `ListingAlreadyBooked`, `TooManyBookings`. Inside `transaction.atomic()` it locks the tenant row with `select_for_update`, checks the rules in data-model.md order, inserts in a nested atomic, and turns `IntegrityError` into `SlotTaken`
- [X] T013 [US1] Add serializers in `backend/viewings/serializers.py`: `SlotQuerySerializer` (`from`, `to` dates), `BookingCreateSerializer` (`listing`, `starts_at`), and `MyViewingSerializer` (listing mini fields: id, title, neighborhood, landmark, thumbnail_url; `can_cancel`, `location_revealed`, `exact_lat`, `exact_lng`, gated by a context flag `reveal`)
- [X] T014 [US1] Add views and urls in `backend/viewings/views.py` and `backend/viewings/urls.py`:
  - `GET listings/<int:pk>/viewing-slots/` (AllowAny, `Listing.verified`, days with slots)
  - `POST viewings/` (IsAuthenticated; maps the service errors to `APIException` subclasses with codes and statuses per contracts/api.md)
- [X] T015 [P] [US1] Tests in `backend/tests/test_viewings_slots.py`: windows → slots, blocked date, min notice, horizon, booked slot hidden, no windows → empty, draft/rented → 404
- [X] T016 [P] [US1] Tests in `backend/tests/test_viewings_booking.py`: 201 happy path, 401, `name_required`, `slot_unavailable`, `slot_taken`, `overlapping_booking`, `listing_already_booked`, `too_many_bookings`, rented → 404, and a threaded `transaction=True` test with 10 tenants on one slot where exactly 1 succeeds
- [X] T017 [US1] Extend `backend/tests/test_privacy.py`: the slots, POST viewings, me/viewings list and detail responses carry no landlord or caretaker data or exact coordinates (outside the viewing-day reveal)
- [X] T018 [P] [US1] Mobile models and repository: `mobile/lib/features/viewings/models.dart` (`ViewingStatus` enum with `fromApi`, `Slot`, `SlotDay`, `MyViewing`) and `viewings_repository.dart` (`slots`, `book`, `myViewings`, `viewing`, `cancel`, using the `_guard` → `ApiException` pattern from `features/landlord_request/landlord_request_repository.dart`)
- [X] T019 [P] [US1] Add `toEat`, `formatSlotDay` and `formatSlotTime` in `mobile/lib/core/formatters.dart`
- [X] T020 [US1] Add `slotsProvider` (autoDispose family) and `BookViewingNotifier` in `mobile/lib/features/viewings/viewings_providers.dart`; booking invalidates the slots and `myViewingsProvider`
- [X] T021 [US1] Detail and booking UI:
  - add `detailBottomActionProvider` in `mobile/lib/features/listings/detail_screen.dart` and render it as `bottomNavigationBar`
  - `features/viewings/book_button.dart`: login-then-continue as in `request_fab.dart`
  - `name_dialog.dart`: `AuthRepository.updateMe(fullName:)` then `refreshMe`
  - `slot_picker_screen.dart`: day chips and slot chips; `slot_taken` → snackbar and refresh; success → dialog with a "My viewings" link
  - override the provider in `mobile/lib/main.dart` and add the route `/listing/:id/book` in `mobile/lib/router.dart`
- [X] T022 [US1] Add en and sw ARB strings for the booking flow and booking error codes in `mobile/lib/l10n/app_en.arb` and `app_sw.arb`, then run `flutter gen-l10n`
- [X] T023 [US1] Add `FakeViewingsRepository`, `slotsJson` and `viewingJson` to `mobile/test/helpers.dart`, and in `mobile/test/viewings_test.dart` test: the button shows only when plugged in; logged out → login → picker; name prompt; slot pick → book; `slot_taken` handling; empty state

---

## Phase 4: User Story 2 - Landlord or caretaker is alerted (P1)

**Goal**: The person opening the door gets the alert; the tenant gets a confirmation.

**Independent test**: Book with the locmem gateway; exactly one alert goes to the caretaker (or the landlord), in their language and on their channel, without the tenant's phone.

- [X] T024 [US2] In `create_booking` (`backend/viewings/services.py`), register `transaction.on_commit` to send the `alert` to `_recipient(listing)` and the `confirmation` SMS to the tenant in `tenant.preferred_language`
- [X] T025 [P] [US2] Tests in `backend/tests/test_viewings_notifications.py`:
  - caretaker vs landlord recipient; WhatsApp vs SMS channel; en vs sw text
  - the alert contains the tenant name and time but not the tenant phone
  - a failing backend → booking kept, log `ok=False`; `resend` creates a new log
- [X] T026 [US2] Make sure Landlord admin shows the new channel and language fields (`backend/listings/admin.py` `LandlordAdmin` fieldsets)

---

## Phase 5: User Story 3 - Tenant manages "My viewings" (P2)

**Goal**: The tenant lists, opens and cancels their viewings, gets one reminder, and sees the exact pin on the day.

**Independent test**: Book two, cancel one; the status is `cancelled_tenant`, the slot is free again, and the landlord got a cancellation.

- [X] T027 [US3] Implement in `backend/viewings/services.py`:
  - `cancel_by_tenant(booking, now=None)`: `NotCancellable`, `CancelCutoffPassed`; locks the booking row; notifies the recipient on commit
  - `is_location_revealed(booking, now)`
  - `send_due_reminders(now=None)`: claims each booking with a conditional update on `reminder_sent_at`, then sends a reminder SMS with the map link when revealed
- [X] T028 [US3] Add views and urls in `backend/viewings/views.py` and `urls.py`: `GET me/viewings/?scope=`, `GET me/viewings/<pk>/` (reveal context), `POST me/viewings/<pk>/cancel/`
- [X] T029 [P] [US3] Add the management command `backend/viewings/management/commands/send_viewing_reminders.py`, which prints the count sent
- [X] T030 [P] [US3] Tests in `backend/tests/test_viewings_my.py`:
  - upcoming/past split and order; other tenant → 404
  - cancel ok, cut-off, not cancellable; slot freed; cancellation message
  - exact pin today vs another day vs cancelled; lists never reveal it
- [X] T031 [P] [US3] Tests in `backend/tests/test_viewings_reminders.py`: one reminder per booking across two runs; none for cancelled or out-of-window bookings; the map link only on the same day; the command runs
- [X] T032 [US3] Add `MyViewingsNotifier` (paged, empty when logged out) and `viewingDetailProvider` plus a cancel action in `mobile/lib/features/viewings/viewings_providers.dart`
- [X] T033 [US3] Add `my_viewings_screen.dart` (Upcoming and Past sections, status chip, pull to refresh) and `viewing_detail_screen.dart` (details, a cancel confirm dialog or a late-change note, and an exact-pin `MarkerLayer` map when revealed behind a `viewingMapTileLayerProvider`). Add the routes `/my-viewings` and `/viewing/:id` in `mobile/lib/router.dart`, and a "My viewings" tile in `mobile/lib/features/settings/settings_screen.dart` when logged in
- [X] T034 [US3] Add en and sw ARB strings for My viewings, statuses, cancel and the location reveal, then run `flutter gen-l10n`
- [X] T035 [US3] Widget tests in `mobile/test/viewings_test.dart`: the list shows sections and statuses; cancel flow; no cancel inside the cut-off; the pin map only when revealed; Settings tile gating; a Swahili string

---

## Phase 6: User Story 4 - Staff set windows and oversee bookings (P2)

**Goal**: Staff manage availability and bookings in the admin.

**Independent test**: Add windows and a blocked date in the admin and see the slots change; cancel a booking and mark one no-show; both are notified and saved.

- [X] T036 [US4] Implement `cancel_by_staff(booking, staff, reason)`, `mark_attended(booking, staff, now=None)`, `mark_no_show(...)` (refusing future bookings with `ReviewRefused`-style `BookingActionRefused`) and `upcoming_for_listing(listing, dates=None)` in `backend/viewings/services.py`
- [X] T037 [US4] Admin in `backend/viewings/admin.py`:
  - `VisitingWindowInline`, `BlockedDateInline`
  - `ViewingBookingAdmin` (list filters status/starts_at/listing, read-only, a `NotificationLog` inline, actions: cancel with a reason using `scouting.admin.reason_action`, mark attended, mark no-show)
  - `NotificationLogAdmin` (read-only, resend action)
- [X] T038 [US4] In `backend/listings/admin.py`:
  - add the inlines to `ListingAdmin`
  - in `save_formset`, warn about confirmed bookings on newly blocked dates
  - "Mark rented" and "Unpublish" warn and list upcoming bookings
- [X] T039 [P] [US4] Tests in `backend/tests/test_viewings_admin.py`: inlines render; blocked date → no slots and a warning; staff cancel notifies both; mark no-show past ok and future refused; resend action; rented warning
- [X] T040 [US4] Make sure the windows admin rejects `start_time >= end_time` and overlapping windows on the same weekday (formset clean), with a test in `backend/tests/test_viewings_admin.py`

---

## Phase 7: Polish & Cross-Cutting

- [X] T041 Extend `backend/listings/management/commands/seed_demo.py`: windows Mon–Sat 09:00–12:00 and 15:00–18:00 on the verified listings, a caretaker with `caretaker_channel=whatsapp` on one landlord, and `--reset` deletes bookings first. Update `backend/tests/test_seed_demo.py`
- [X] T042 [P] Update the `backend/accounts/sms.py` docstring, and `CLAUDE.md` (the viewings app, gateway, reminder scheduler, mobile feature, and the Phase 3 status line)
- [X] T043 Run the full backend suite: `docker compose run --rm api pytest`
- [X] T044 Run `flutter analyze` (clean) and `flutter test` (all pass) in `mobile/`
- [X] T045 Run quickstart.md sections 1–3 (API and admin) and record the results; section 4 (the emulator walk-through) is done by the maintainer (results in quickstart.md)
- [ ] T046 Maintainer: run the quickstart.md section 4 emulator walk-through

---

## Dependencies

- Setup (T001–T002) → Foundational (T003–T010) → stories.
- US1 (T011–T023) is needed by US2–US4, because they act on bookings.
- US2 (T024–T026) needs only US1.
- US3 (T027–T035) needs US1; its mobile part builds on US1's providers and models.
- US4 (T036–T040) needs US1, and US2's `_deliver` (T007 is foundational).
- Polish comes after all stories.

## Parallel examples

- Foundational: T005, T006 and T009 together after T004.
- US1: T015, T016, T018 and T019 together once T011–T014 are in place (tests and mobile models don't touch backend services).
- US3: T029, T030 and T031 together after T027–T028.

## Implementation strategy

MVP = M1–M3 (US1 + US2): tenants can book and landlords are alerted. Then US3 (tenant self-service, reminders) and US4 (staff tools), then polish. Each milestone is verified before the next.
