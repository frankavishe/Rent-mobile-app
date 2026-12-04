# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Git rules (no commits/pushes, no attribution) live in `.claude/CLAUDE.md`.

## What this is

**Digital Dalali**: an Android app that acts as the only digital broker between landlords and tenants in Dar es Salaam. The repo has two parts:

- `backend/`: Django 5 + DRF + GeoDjango API on PostgreSQL 16/PostGIS, managed with `uv`, Python 3.13
- `mobile/`: Flutter app (package `dalali`, Android first) using Riverpod, dio, go_router, and ARB localization (en, sw)

Product intent is in `docs/source-of-truth.md` and the phase order is in `docs/roadmap.md`. The binding rules are in `.specify/memory/constitution.md`. Read it before you change behaviour.

## Commands

Backend: Docker Compose runs `db` (PostGIS), `api` on :8000 and `scheduler` (runs `send_viewing_reminders` and `process_deposits` every 60 seconds). `./backend` is bind-mounted, so code edits apply live.
```bash
cp .env.example .env
docker compose up -d --build
docker compose exec api python manage.py migrate
docker compose exec api python manage.py makemigrations
docker compose run --rm api pytest                                   # all backend tests
docker compose run --rm api pytest tests/test_privacy.py             # one file
docker compose run --rm api pytest tests/test_listings.py -k "filter" # one test by name
docker compose logs api        # dev OTP codes and viewing alerts show up here as "[SMS to +255...]" / "[WhatsApp to +255...]"
docker compose exec api python manage.py send_viewing_reminders   # send due reminders now
docker compose exec api python manage.py process_deposits         # expire unpaid booking holds now
docker compose exec api python manage.py simulate_payment <request_id> approve|decline   # console gateway only; request id is in the "[MobileMoney ...]" log line
```
`pytest.ini` sets `DJANGO_SETTINGS_MODULE=config.settings` and `testpaths = tests`. Tests need PostGIS, so run them in the container, or locally with `DATABASE_URL` pointing at the compose db on `localhost:5432`.

Mobile (run from `mobile/`):
```bash
flutter pub get
flutter gen-l10n                          # regenerate lib/l10n/app_localizations*.dart after editing ARB files
flutter analyze                           # must be clean
flutter test                              # all
flutter test test/feed_screen_test.dart   # one file
flutter test --plain-name "filter"        # tests matching a name
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000   # 10.0.2.2 is the emulator's alias for the host
```

## Architecture

### Backend (`backend/`)
- `config/`: settings come from the root `.env` through django-environ. All API routes are under `/api/v1/` (`accounts.urls`, `listings.urls`, `scouting.urls`, `viewings.urls` and `deposits.urls`). DRF defaults: JWT auth (simplejwt), `AllowAny`, DjangoFilterBackend, page-number pagination with 20 per page. `config/exceptions.py` adds a machine-readable `code` next to `detail` in error responses, and the mobile `ApiException.fromDio` relies on that shape.
- `accounts/`: a custom `User` keyed by phone number (E.164 `+255…`, normalized in `phone.py`). End users log in with phone + OTP and have no passwords. SMS goes through a backend abstraction in `sms.py`, selected by the `SMS_BACKEND` setting: `ConsoleSmsBackend` in dev, `LocmemSmsBackend` in tests (autouse fixture in `tests/conftest.py`). `User.role` is `tenant|scout|staff`. OTP codes carry a `purpose` (`login` or `consent`, plus `subject_id`). `otp.check_code` scopes expiry, attempts and rate limits to (phone, purpose), so a consent code can never log anyone in.
- `listings/`: `Neighborhood`, the private `Landlord`, `Listing` (status draft → verified → rented; exact `location` PointField), `ListingMedia` (photo thumbnails generated on save; videos need an uploaded poster), and `Favourite`.
  - Tenant-facing querysets must use `Listing.verified` (the manager that filters to `status=verified`), never `Listing.objects`. Drafts and rented listings return 404.
  - Serializers must never expose `landlord` or exact `location`. They expose only `approx_lat`/`approx_lng`, rounded to 3 decimals. `tests/test_privacy.py` checks this for every listing serializer.
  - Status changes go through `mark_verified(user)` (requires media; stamps `verified_by` and `verified_at`), `mark_rented()`, and `unpublish()`.
- `scouting/` (Phase 2): `LandlordRequest` (private pin and contact phone; `new → assigned → visited → submitted → approved|rejected`, plus `closed`), `ScoutVisit` (one per request, idempotent on `client_visit_id`, distance and mismatch against the pin), `LandlordConsent` (`sms` or `manual` with a slip photo), `ScoutPayout` (one per listing) and the single-row `ScoutSettings` (payout rate).
  - Every status change goes through `services.py`: `create_request`, `close_as_rejected`, `submit_visit`, `send_consent_code`/`verify_consent_code`, `approve_visit`/`reject_visit`, `confirm_manual_consent`, `mark_paid`/`revert_payout`, `release_assignments`. Admin actions and views call these and never set statuses directly.
  - `/scout/**` views use `IsScout` (`permissions.py`), which returns 403 with `code=not_scout`, staff included. `signals.py` puts open assignments back to `new` when a user loses the scout role.
  - Consent slips live in `storage.private_storage` (`PRIVATE_MEDIA_ROOT`, which has no URL). Staff see them only through the admin slip view.
  - Approval sets `Listing.verified_scout`, `verified_location` and `verified_captured_at`. These are private, like `location`. The listing admin's "Mark verified" refuses listings that came from a scout visit.
- `viewings/` (Phase 3): `VisitingWindow` (weekly, local time) and `BlockedDate` per listing (inlines on the listing admin), `ViewingBooking` (`confirmed → cancelled_tenant|cancelled_staff|attended|no_show`), `NotificationLog` (every message attempt; staff resend) and the single-row `ViewingSettings` (slot length, notice, horizon, max upcoming, reminder lead, cancel cut-off).
  - Slots are computed on read (`services.free_slots`), never stored. A partial unique constraint (one confirmed booking per listing + start) plus a lock on the tenant row in `create_booking` stop double booking.
  - Every status change and message goes through `services.py`: `create_booking`, `cancel_by_tenant`, `cancel_by_staff`, `mark_attended`/`mark_no_show`, `send_due_reminders`, `resend`. Messages are sent on commit; a failed send is logged and never undoes a booking.
  - `messaging.py` is the gateway: `send(channel, phone, text)` with SMS (the `accounts.sms` backend) and WhatsApp (`WHATSAPP_BACKEND`: console in dev, `LocmemWhatsAppBackend` in tests). Templates are sw/en in `messages.py`. Alerts go to the landlord's caretaker if `caretaker_phone` is set, else the landlord, on their `channel`/`language` fields; they never contain the tenant's phone.
  - The booking's own tenant gets `exact_lat`/`exact_lng` only from `GET /me/viewings/<id>/` on the viewing day while it is confirmed; lists never carry them. `Landlord` stays private.
- `deposits/` (Phase 4): a TSh 5,000 refundable deposit per booking. `Deposit` (one per booking; `awaiting_payment → held|payment_failed`, then `refund_pending → refunded|refund_failed`, `forfeited` or `credited`; `needs_review`, `not_as_advertised`), `PaymentAttempt` (every collect/refund request, keyed by a UUID `request_id`), `RentCredit` (for Phase 5 checkout; voidable) and the single-row `DepositSettings` (amount, payment window).
  - `gateway.py` is the mobile-money interface (`MOBILE_MONEY_BACKEND`: `ConsoleMobileMoneyBackend` in dev, logging `[MobileMoney ...]`; `LocmemMobileMoneyBackend` in tests with `outbox` and `fail_next`). Providers are `mpesa`, `airtel` and `mixx`. Results arrive asynchronously at `POST /payments/callback/`, signed with HMAC-SHA256 of the body using `PAYMENT_CALLBACK_SECRET` in `X-Dalali-Signature`; repeated results are counted and answer `duplicate`.
  - Every status change goes through `services.py`: `start_payment`, `apply_result`, `refund`, `forfeit`, `credit`, `retry_refund`, `reverse`, `report_not_as_advertised`. Lock order is booking → deposit → attempt. Collect runs inside the booking transaction (a gateway outage is 503 `payment_unavailable` and nothing is saved); refunds and messages run on commit.
  - Booking now starts as `awaiting_payment` with `hold_expires_at` (the slot is held, no landlord alert yet) and becomes `confirmed` on payment or `expired` on failure or timeout (`viewings.services.expire_holds`, run by `process_deposits`). A payment that arrives after expiry is refunded automatically. Outcomes: cancel (tenant or staff) and attended → refund; attended "taking the room" → credit; no-show → forfeit (the platform keeps it). Tenants see `refund_pending`/`refund_failed` as `refund_in_progress` and only a masked payer phone; landlord messages never mention the deposit.
  - Staff use the Deposit admin (retry refund, reverse to refund, not as advertised; reasons required), Payment attempts (simulate approve/decline only with the console backend), the booking action "Mark attended – taking the room" and the listing filter for not-as-advertised reports.
  - Tests: the conftest autouse fixture selects the locmem gateway and secret `test-secret`; use `book_viewing`, `collect_attempt`, `settle`, `book_and_pay`, `post_callback` and the `paid_booking` fixture.
- Rent is an integer number of TSh (`rent_tsh`); never use floats for money. The timezone is `Africa/Dar_es_Salaam`.
- Staff create and verify listings, set visiting windows, assign landlord requests to scouts, review scout visits, mark payouts paid and manage viewing bookings in the Django admin at `/admin/`.

### Mobile (`mobile/lib/`)
- `core/`: `AppConfig.apiBaseUrl` comes from `--dart-define`. `buildDio()` adds the `/api/v1/` prefix. `ApiException` is the error type that repositories throw. `LocationService` (geolocator) and `CaptureService` (camera: poster, video with a 3-minute auto-stop, photo) are interfaces behind providers.
- `features/<name>/`: each feature has `*_repository.dart` (dio calls, wrapped in a Riverpod provider), `*_providers.dart` (Notifier/AsyncNotifier state), `models.dart`, and screens. `FeedNotifier` watches `listingFilterProvider`, rebuilds from page 1 when the filter changes, and pages with `loadMore()`.
- `router.dart`: go_router with a `StatefulShellRoute` bottom-nav shell (feed, favourites, settings, and a fourth `/scout` branch shown only when `isScoutProvider`; non-scouts are redirected away from `/scout/**`) and top-level `/listing/:id`, `/listing/:id/book`, `/my-viewings`, `/viewing/:id`, `/viewing/:id/pay`, `/deposits`, `/login`, `/login/otp`, `/landlord-request`, `/my-requests` routes. Login screens pop with `true` on success, so callers can `await context.push<bool>('/login')`.
- Auth: `core/token_storage.dart` keeps the JWT pair in secure storage. `AuthInterceptor` in `api_client.dart` adds the bearer token and refreshes once on 401; if refresh fails it bumps `sessionExpiryProvider`, which `AuthNotifier` (`features/auth/auth_providers.dart`) listens to. `app.dart` refetches the feed when the user changes.
- Favourites plug into listings through `cardTrailingBuilderProvider` and `detailFavouriteActionProvider`, overridden in `main.dart`, so `features/listings` never imports favourites. Heart state is `favouriteOverridesProvider` (session changes) over the card's `is_favourite`. The "Nina Chumba / Nyumba" FAB plugs in the same way through `feedFabBuilderProvider` (`features/landlord_request/request_fab.dart`), and "Book a viewing" through `detailBottomActionProvider` (`features/viewings/book_button.dart`).
- `features/landlord_request/`: request form (pin picker, phone, type, note) and My requests (reached from Settings).
- `features/scout/`: assignments, consent panel (SMS code or manual slip), live-camera capture, checklist, earnings. `visit_queue.dart` keeps an assignment cache and one folder per draft visit behind a `QueueStore`. `submitPending()` uploads drafts when the Scout tab opens, when the app resumes, or on a tap. The cache and drafts are cleared on logout, on loss of the scout role, and for assignments that drop out of a refresh.
- `features/viewings/`: slot picker (`/listing/:id/book`), My viewings (`/my-viewings`, from Settings) and viewing detail (`/viewing/:id`, cancel, exact-pin map on the day). Booking needs a full name: `name_dialog.dart` asks for it and saves through `AuthNotifier.updateFullName`. Times are shown in Dar es Salaam time with `toEat`/`formatSlotDay`/`formatSlotTime` (`core/formatters.dart`). Phase 4 pay flow: the picker opens `pay_sheet.dart` (wallet chips guessed from the number's prefix by `wallets.dart`, phone check), books with `provider`/`payer_phone`, then `/viewing/:id/pay` (`payment_wait_screen.dart`) polls `paymentStatusProvider` every 3 s with a countdown until the booking is confirmed (opens the viewing) or expired (offers "Pick another time"). `DepositStatusChip` shows the deposit on My viewings and the detail screen.
- `features/deposits/`: the Deposits screen (`/deposits`, from Settings) lists the tenant's deposits and the rent-credit total from `GET /me/deposits/`.
- Every user-facing string goes in both `l10n/app_en.arb` (the template) and `l10n/app_sw.arb`. The `app_localizations*.dart` files are generated, so don't hand-edit them.
- Widget tests use `test/helpers.dart`: `testApp()` wraps the widget in a ProviderScope with localizations, `testRouterApp()` does the same around a GoRouter for screens that navigate. `FakeListingsRepository`, `FakeAuthRepository` (accepts code `123456`) and `FakeFavouritesRepository` replace the API through provider overrides, `MemoryTokenStorage` replaces secure storage, and `cardJson`/`detailJson` build fixtures. For Phase 2 there are also `FakeLandlordRequestRepository`, `FakeScoutRepository`, `FakeLocationService` (configurable fix or denied), `FakeCaptureService` (writes temp files) and `MemoryQueueStore` (from `visit_queue.dart`). For Phase 3: `FakeViewingsRepository`, `viewingJson`, `sampleSlots` and `namedUser`. For Phase 4: `FakeViewingsRepository.settle(id, ok:)`, its `payments` and `depositAmountTsh`, `depositSummaryJson`, `FakeDepositsRepository` and `depositJson`. The payment waiting screen ticks every second, so use `pump(duration)` there, not `pumpAndSettle`.

## Workflow (Spec Kit)

The work is split into numbered phases in `specs/NNN-*/` (`spec.md`, `plan.md`, `tasks.md`, `data-model.md`, `contracts/api.md`, `quickstart.md`). Each phase is a vertical slice: model, API, mobile UI, and tests. The `/speckit-*` skills drive the cycle: specify → clarify → plan → tasks → implement. Rules from the constitution:
- Keep `contracts/api.md` in sync with endpoint changes.
- Defer anything that belongs to a later roadmap phase. Don't stub it into the UI.
- External providers (SMS, payments, storage, maps) go behind an interface with a console or in-memory fake.
- A phase is done only when the steps in its `quickstart.md` pass.

Phase 1 (`specs/001-foundation-listing-browse`) is complete (T001–T035, including the emulator walk-through in its `quickstart.md`). Phase 2 (`specs/002-landlord-request-scout-mode`, Landlord request + Scout Mode) is complete (T001–T060, including the emulator walk-through in its `quickstart.md`). Phase 3 (`specs/003-viewing-scheduler`, Viewing scheduler + notifications) is implemented (T001–T045); its emulator walk-through (quickstart.md section 4) is still to be run. Phase 4 (`specs/004-refundable-deposit`, Refundable commitment deposit) is implemented (T001–T040, quickstart sections 1–3 recorded); its emulator walk-through (T041, quickstart.md section 4) is still to be run. Next is Phase 5 (per `docs/roadmap.md`). Dev data: `docker compose exec api python manage.py seed_demo` (`--reset` to recreate) adds listings (verified ones get viewing windows Mon–Sat 09:00–12:00 and 15:00–18:00), the demo scout `+255711000002`, 3 landlord requests (one assigned to the scout) and the demo tenant `+255700000097` with a held and a credited deposit.
