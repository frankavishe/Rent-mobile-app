# Research: Viewing Scheduler + Notifications

All open questions from the Technical Context are resolved below. The spec's one clarification (exact location on the viewing day) is in spec.md.

## R1. Where slots come from
- **Decision**: Slots are computed on request from `VisitingWindow` rows (weekday + local start/end time) minus `BlockedDate`s, past/too-soon times, times beyond the horizon, and confirmed bookings. Only booked slots are stored, as `ViewingBooking`.
- **Rationale**: Windows change rarely and the horizon is 14 days × a few windows, so computing on read is cheap and can't go stale when staff edit windows.
- **Alternatives**: A materialised `Slot` table, rejected because it needs regenerating on every window or settings edit and goes stale.

## R2. Stopping double booking
- **Decision**:
  - A partial unique constraint on `(listing, starts_at)` where `status = confirmed`.
  - `create_booking` runs in `transaction.atomic()`. It locks the tenant's `User` row with `select_for_update()`, re-checks the tenant rules (overlap, same listing, max upcoming), and inserts inside a savepoint. An `IntegrityError` there becomes `SlotTaken`.
- **Rationale**: The database guarantees one confirmed booking per slot across tenants, and the row lock serialises one tenant's parallel requests so their own rules can't be raced.
- **Alternatives**:
  - Locking the listing row: it serialises all bookings for a popular listing, and the constraint already covers the cross-tenant case.
  - An exclusion constraint on the time range: windows all share one slot length, so equal `starts_at` is enough, and it avoids needing the `btree_gist` extension.

## R3. Messaging gateway
- **Decision**: `viewings/messaging.py` exposes `send(channel, phone, text)` for `sms` and `whatsapp`.
  - SMS goes through the existing `accounts.sms.send_sms`, so it keeps `SMS_BACKEND` and the test outbox.
  - WhatsApp gets its own `WHATSAPP_BACKEND` setting with `ConsoleWhatsAppBackend` (logs `[WhatsApp to +255…]`) and `LocmemWhatsAppBackend`.
  - Every attempt is written to `NotificationLog`. Exceptions are caught and logged, never raised.
- **Rationale**: Constitution VI. Login and consent codes stay untouched (spec assumption), and a later real provider only swaps a backend class.
- **Alternatives**: Rewriting `accounts.sms` into a generic gateway, rejected for this phase because it means churn in OTP code and tests for no gain.

## R4. Message language and content
- **Decision**: Templates live in `viewings/messages.py`, as a dict keyed by kind and language (`sw`, `en`).
  - Landlord and caretaker language comes from the new `Landlord.language` and `Landlord.caretaker_language` fields (default `sw`). The tenant's comes from `User.preferred_language`.
  - Times are formatted in Africa/Dar_es_Salaam, e.g. `Jumamosi 6 Des, 10:00` / `Sat 6 Dec, 10:00`, using hand-written weekday and month names so the server doesn't depend on its locale.
- **Rationale**: The project doesn't use gettext. Messages are short and few, and a dict is easy to test.

## R5. Reminders
- **Decision**: The management command `send_viewing_reminders` calls `services.send_due_reminders(now)`. That picks confirmed bookings with `reminder_sent_at IS NULL` and `starts_at - lead <= now < starts_at`, claims each one with a conditional `UPDATE … WHERE reminder_sent_at IS NULL`, and only the claimer sends. A `scheduler` service in docker-compose runs the command every 5 minutes in a `while true; …; sleep 300` loop.
- **Rationale**: No new dependency (no celery or beat). The conditional update makes double runs harmless (spec edge case). Five minutes is fine against a 2-hour lead.
- **Alternatives**: Celery beat or django-q, which add a broker for one periodic job; host cron, which isn't portable across dev machines.

## R6. Revealing the exact pin on the viewing day
- **Decision**: The tenant's booking detail adds `exact_lat` and `exact_lng` (6 decimals) and `location_revealed: true` only when the booking is confirmed and `localdate(starts_at) == localdate(now)`; otherwise they are `null`/`false`. The reminder SMS includes `https://www.openstreetmap.org/?mlat=…&mlon=…#map=18/…/…` only under the same condition. List items never carry the exact pin.
- **Rationale**: This is the clarified rule. The list stays private, so one call can't harvest pins.

## R7. Contact preferences
- **Decision**: Add `channel`, `language`, `caretaker_channel` and `caretaker_language` to `listings.Landlord` (choices sms|whatsapp and sw|en, defaults sms and sw). The alert goes to the caretaker if `caretaker_phone` is set, otherwise the landlord. Phones are normalised with `accounts.phone.normalize_tz_phone` at send time; a phone that fails to normalise gives a failed log entry.
- **Rationale**: The `Landlord` model already holds the private contacts and is already excluded from every tenant serializer.

## R8. Cascades from listing status
- **Decision**: `Listing.mark_rented()` and `unpublish()` stay unchanged. The listing admin actions, and saving blocked dates in the listing admin, call `viewings.services.upcoming_for_listing()` and show a warning that lists those bookings. Nothing is cancelled automatically (spec story 4, scenarios 2 and 6).
- **Rationale**: Staff decide, and a cancellation always notifies people.

## R9. Mobile time display
- **Decision**: Tanzania is fixed at UTC+3 with no DST. `core/formatters.dart` gets `toEat(DateTime)` (= `toUtc().add(3h)`) plus `formatSlotTime` and `formatSlotDay` built on `intl` `DateFormat`. The picker sends back the server's `starts_at` string unchanged.
- **Rationale**: Times show correctly whatever the phone's timezone (spec edge case), with no `timezone` package.

## R10. Detail-screen hook
- **Decision**: Add `detailBottomActionProvider = Provider<Widget Function(ListingDetail)?>` in `features/listings/detail_screen.dart`, rendered as `Scaffold.bottomNavigationBar` once data loads. `main.dart` overrides it with `BookViewingButton`.
- **Rationale**: Same plug-in pattern as favourites and the request FAB, so `features/listings` never imports viewings.
