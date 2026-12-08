# Research: QR Gate Signs + Landlord Rent-Collection Management

Every open question from the Technical Context is answered below. The spec's four clarifications are recorded in spec.md:
- billing is monthly;
- the landlord gets one overdue notice at +7 days;
- staff choose what happens to open months when management ends;
- signs are per listing.

## R1. Sign codes and links
- **Decision**: a new `signs` app with `GateSign`.
  - `code` is 8 characters drawn with `secrets.choice` from `ABCDEFGHJKLMNPQRSTUVWXYZ23456789`, which leaves out 0/O and 1/I. It is unique, and a collision is retried.
  - A partial unique constraint allows one `active` sign per listing.
  - The link is `{PUBLIC_BASE_URL}/s/<code>`. The code is printed on the sign as `ABCD-EFGH` for typing; input is case-insensitive and ignores the dash.
- **Rationale**: 32⁸ ≈ 10¹² codes cannot be guessed or enumerated, and the code does not reveal the listing id (FR-002). Eight characters stay readable on a gate.
- **Alternatives**: The listing id or slug in the URL, rejected because it is enumerable and survives revocation. A UUID, rejected as too long to type from a sign.

## R2. Opening the app from a scan (App Links)
- **Decision**:
  - **Manifest**: `AndroidManifest.xml` gets a second intent-filter with `android:autoVerify="true"` on `VIEW`, categories `DEFAULT` and `BROWSABLE`, the scheme/host from `manifestPlaceholders` (`signScheme`, `signHost`, set in `build.gradle` per build type) and `pathPrefix="/s/"`.
  - **Verification**: the backend serves `/.well-known/assetlinks.json`, built from `ANDROID_APP_PACKAGE` and `ANDROID_CERT_SHA256` in settings.
  - **Routing**: Flutter's default deep linking passes the path to go_router. A new top-level route `/s/:code` shows `SignScreen`. It calls `GET /api/v1/signs/<code>/?scan=1`. When the state is `available`, it replaces itself with `/listing/<id>`; otherwise it shows the unavailable, revoked or not-found view.
  - **Dev builds**: `signScheme=http` and `signHost=10.0.2.2`, unverified. The quickstart drives this with `adb shell am start -d`, because an unverified link shows a chooser.
- **Rationale**: App Links open the app directly from the camera, with no chooser in production, and fall back to the browser when the app is not installed (FR-005). go_router already owns navigation, so no new package is needed.
- **Alternatives**: The `app_links` or `uni_links` packages, rejected because Flutter's built-in handler is enough. Custom-scheme `dalali://` links, rejected because a QR with a custom scheme does nothing without the app. Firebase Dynamic Links has been shut down.

## R3. The public sign page
- **Decision**: `GET /s/<code>/` is a Django view outside `/api/`, like `deals.views.lease_page`, rendering `signs/sign_page.html`.
  - **Rendering**: server-side only, with inline CSS and no JavaScript beyond a native `<video controls preload="none" poster=…>`.
  - **Language**: sw by default, with `?lang=en` (links switch between the two).
  - **States**:
    - **available**: the listing is verified. The page shows the title, type, neighbourhood, landmark, rent, the poster and video (or up to 4 photo thumbnails) and an "Open in the app / Get the app" button (`PLAY_STORE_URL`). It has no map, only the neighbourhood name.
    - **unavailable**: the listing is rented, a draft or unpublished. The page shows the message and up to 3 `Listing.verified` cards from the same `Neighborhood`, newest first. Each card shows the title, rent, neighbourhood and thumbnail and links to the Play Store; there are no public pages per listing in this phase. If there are no suggestions, it shows a "browse" button to the Play Store.
    - **revoked**: a message with the Play Store button.
    - **not found**: a 404 with the same layout.
  - The page sets `Cache-Control: no-store` so that a scan is counted and a status change shows immediately, and `X-Robots-Tag: noindex`.
- **Rationale**: Low bandwidth (Principle III), with no app needed to see the tour. The page reuses only fields already public in `ListingDetailSerializer`, so privacy holds by construction (FR-007).
- **Alternatives**: A Flutter web build, rejected as heavy on 3G. Per-listing public pages for suggestions, rejected because it would be a new public surface that the spec does not ask for.

## R4. Counting scans
- **Decision**:
  - **SignScan**: each counted open writes a `SignScan(sign, at, via=web|app)`. In the same transaction, `GateSign.scan_count` is incremented with `F()` and `last_scan_at` is set. Revoked signs count too (spec US2 AS4). Unknown codes count nothing.
  - **Web de-dup**: a cookie `dd_s_<code>=1` with `max_age=600`, `SameSite=Lax`. If it is present, the scan is not counted.
  - **App de-dup**: `SignScreen` sends `?scan=1` only when it was opened from an incoming link, not on rebuilds. The repository remembers codes counted in the last 10 minutes in memory.
  - No IP, user agent, phone or user id is stored.
- **Rationale**: This meets FR-010 with no personal data (spec assumption). A cookie is enough to keep refreshes from inflating the count.
- **Alternatives**: IP-based de-dup, rejected because it stores personal data and many phones share carrier NAT. Counting in the app only, rejected because it misses browser scans.

## R5. Generating and printing the QR
- **Decision**: add `segno` (pure Python, no native dependencies) with `uv add segno`.
  - `signs/codes.py:qr_svg(link)` returns an inline SVG with error-correction level `Q`, which survives weather and dirt. It uses a dark module colour and a quiet zone of 4.
  - The admin URL `admin/signs/gatesign/<id>/print/` (staff only) renders `signs/sign_print.html`, an A4 portrait page with `@page { size: A4 }`.
  - The print page shows the heading "Inapangishwa — Scan Kuona Ndani", "For Rent — Scan to View Inside" under it, the QR at about 12 cm, the code as `ABCD-EFGH`, "Digital Dalali" and the store hint. Staff print it to paper or PDF from the browser.
  - Revoked signs cannot be printed.
- **Rationale**: SVG prints sharp at any size, and a pure-Python library keeps the container image unchanged (FR-003).
- **Alternatives**: `qrcode` with Pillow, rejected because SVG output is clumsier and PNG is pixelated when scaled. A JavaScript QR library in the admin, rejected because the backend can't test it.

## R6. A new `rent` app
- **Decision**: a new Django app `rent`:
  - `ManagementSettings`: a single row.
  - `ManagedTenancy`: one-to-one with `deals.Deal`.
  - `RentMonth`.
  - `RentPayment`: each collect or refund, UUID `request_id`.
  - `RentPayout`: one-to-one with `RentMonth`.
  - `RentPayoutAttempt`: it keeps a copy of the destination with the same field names as `deals.PayoutAttempt` (`amount_tsh`, `request_id`, `destination_kind`, `destination_provider`, `destination_phone`, `destination_bank`, `destination_account_name`, `destination_account_number`), so the `deals.payouts` backends accept it unchanged.

  `RentPayment` exposes `provider`, `phone` (the payer phone), `amount_tsh` and `request_id` for the `deposits.gateway` backends. Every status change goes through `rent/services.py`.
- **Rationale**: This is the same rule as `deposits` and `deals`. A month is the unit of collection, fee and payout, so payouts hang off the month rather than the deal.
- **Alternatives**: Generalising `deals.Payout`/`DealPayment` to point at either a deal or a month, rejected (see the plan's Complexity Tracking).

## R7. The monthly schedule
- **Decision**: `rent/schedule.py`.
  - `add_months(d, n, anchor_day)` uses integer year/month arithmetic and clamps to `calendar.monthrange`'s last day. It always clamps from the original anchor day, so 31 Jan → 28/29 Feb → 31 Mar.
  - The default `first_due_date` is `add_months(deal.move_in_date, deal.advance_months, move_in.day)`. Staff can override it before confirming.
  - `RentMonth.period_index` starts at 0, and `due_date = add_months(first_due, i, first_due.day)`. The amount is `deal.rent_tsh`.
  - **Horizon**: with an `end_date`, every month whose due date ≤ `end_date` is created at once. Open-ended tenancies keep months created up to `max(today, first_due_date) + 2 months`; `process_rent` extends them, idempotently through the unique (`tenancy`, `period_index`).
  - Paused tenancies still get months, which are just not reminded or payable. Ended tenancies get no new months.
- **Rationale**: This meets FR-013 and the month-end edge case with no new library, and the bounded horizon keeps open-ended tenancies finite.
- **Alternatives**: `python-dateutil.relativedelta`, rejected because it clamps relative to the previous date (31 Jan → 28 Feb → 28 Mar) unless it is used carefully, and it would be one more dependency. Storing no months and computing them on read, rejected because months carry payment, reminder and payout state.

## R8. Landlord agreement by code
- **Decision**:
  - **OTP purpose**: a new `OtpCode.Purpose.MANAGEMENT` (`management`), with a migration. The code is sent to `normalize(Landlord.phone)`, never the caretaker, with `subject_id = tenancy.pk` through the existing `accounts.otp` helpers. Expiry, attempts and rate limits are therefore scoped to (phone, purpose), and the code can't log anyone in or sign a lease (FR-012).
  - **Flow**:
    - The admin "Start management" form (deal, first due date, optional end date) creates the tenancy in `pending_confirmation` and sends the code.
    - The admin "Confirm management" view takes the code and calls `confirm_management`. That moves the tenancy to `active`, builds the months and tells both parties on commit.
    - "Resend code" issues a new code, and the old one stops working, as the per-purpose OTP rules already do.
  - **Preconditions**: the deal is `closed`, the landlord has a `LandlordPayoutAccount`, and the deal has no tenancy yet (one tenancy per deal; re-enrolling after `ended` is out of scope). Otherwise the error code is `not_eligible` with a reason.
- **Rationale**: This mirrors the Phase 5 staff-assisted landlord signature, so the landlord needs no app.
- **Alternatives**: A staff checkbox, rejected because it leaves no proof of the landlord's agreement. A landlord web page, rejected because the spec has no landlord portal.

## R9. Paying a month
- **Decision**: `start_payment(month, tenant, method, payer_phone)`, atomic, with the lock order tenancy → month.
  - **Checks**:
    - the month belongs to the caller's tenancy (404 otherwise);
    - the tenancy is `active`, or `ended` with the month kept open (else `management_paused`; an ended tenancy's cancelled month gives `not_payable`);
    - the month is `open` (else `not_payable`);
    - it is the oldest open month (else `not_oldest`);
    - its due date ≤ `add_months(today, 1)` (else `too_early`; the oldest-open rule already makes it the next open month, so the limit is taken from today);
    - there is no pending collect younger than 5 minutes (else `payment_pending`).
  - **Collecting**: mobile money calls `deposits.gateway.get_backend().collect` inside the transaction. `GatewayUnavailable` gives 503 `payment_unavailable` and nothing is saved. Bank transfer returns `deals.bank` instructions with a reference `RM-<month id>-<4 chars of request_id>`.
  - **On a successful result** (`apply_result`):
    - If the amount is exact and the month is `open`, the month becomes `paid`, `paid_at` and `method` are stamped, and the fee is split. `fee = (amount × pct + 50) // 100` (integer half-up) and `landlord = amount − fee`.
    - A `RentPayout` is created and `send_payout` runs on commit.
    - The tenant gets a receipt.
  - **When to refund in full**: a wrong amount, a month already paid (by a parallel payment or off-platform) or a month that is `cancelled`. A paused tenancy still accepts the result (spec edge case).
  - **Duplicates** count and answer `duplicate`.
- **Rationale**: Same patterns and error shape as Phase 4/5 (FR-017–FR-019, SC-007).

## R10. The shared callback
- **Decision**: in `deposits.views.PaymentCallbackView`, after `deals.services.UnknownAttempt`, try `rent.services.apply_result`. It looks up `RentPayment`, then `RentPayoutAttempt`, and returns 404 when neither exists. `simulate_payment` uses the same chain.
- **Rationale**: One merchant callback URL, and UUIDs are unique across tables (deals R3).

## R11. Reminders and the overdue notice
- **Decision**: a `process_rent` management command, added to the `scheduler` loop in `docker-compose.yml` after `process_deals`. It runs `rent.services.process(now)`:
  1. Extend open-ended schedules (R7).
  2. For each `open` month of an `active` tenancy, compute `today_eat − due_date` in days. For each offset in `settings.reminder_offsets` (default `[-3, 0, 3, 7]`) with `days ≥ offset` that is not yet in `reminders_sent`, and only the latest such offset (catch-up sends one message, not a burst), send the tenant reminder and add every passed offset to `reminders_sent`.
  3. If `days ≥ settings.landlord_notice_days` (7) and `landlord_notice_sent_at` is null, send the landlord overdue notice and stamp it.

  When management is confirmed after a month's due date has passed, `confirm_management` pre-records the offsets already passed on that month in `reminders_sent`, so only the reminder points still ahead are sent (spec edge case); the landlord notice is likewise stamped if its point has passed.
  Each month is handled under `select_for_update(skip_locked=True)` in its own transaction, so overlapping runs never double-send.
  - **Tenant messages** go to the tenant's phone and language.
  - **The overdue notice** goes to `viewings.services.recipient(listing)` (caretaker if set, else the landlord), as clarified.
  - **Receipts and payout messages** for the landlord go to the landlord's own phone and channel, like the Phase 5 `payout_sent`.
  - Every message is sent through `viewings.services._deliver` with `booking=deal.booking` and a new `NotificationLog.Kind`: `rent_started`, `rent_reminder`, `rent_paid`, `rent_overdue`, `rent_payout`, `rent_refunded`, `rent_paused`, `rent_resumed`, `rent_ended` (all ≤ 15 characters).
  - Templates are in `rent/messages.py` (sw/en), with amounts formatted as `TSh 250,000`.
- **Rationale**: FR-015, FR-020, FR-022 and SC-005. Catch-up on missed ticks never spams the tenant.
- **Alternatives**: Storing reminders as scheduled rows, rejected because reminders are derived from dates, the same way viewing reminders are.

## R12. Staff tools
- **Decision**:
  - **ManagedTenancy admin**: list filter by status, an inline of read-only months, the "Start management" form (from the Deal admin action and a link), "Confirm management"/"Resend code" views, and actions to pause, resume and end, each needing a reason. The end form has a "Cancel open months" checkbox: when checked, open months become `cancelled`; when not, they stay open and payable in the app but get no reminders (FR-015). Both parties are told about pause, resume and end.
  - **RentMonth admin**: an `OverdueFilter` (open and due date < today), columns for tenant, listing, amount and days late, and a "Record off-platform payment" action whose form needs a note. That action sets `paid_outside` with who, when and the note, with no fee and no payout.
  - **RentPayment admin**: simulate approve/decline (console only) and "Retry refund".
  - **RentPayoutAttempt admin**: "Retry payout", and simulate.
  - **Missing payout account at payout time**: the payout is `needs_details`, shown on the tenancy, and staff use "Send payout" once details exist.
  - Every action records `*_by`, `*_at` and `*_reason`.
- **Rationale**: FR-021 and US6. The Django admin is the staff tool (constitution).

## R13. Mobile
- **Decision**:
  - **`features/signs`**: `SignsRepository.resolve(code, {scan})` and `SignScreen`. While loading, it shows a spinner. When the state is available, it runs `context.go('/listing/$id')`. Unavailable shows a message plus suggestion cards reusing `ListingCard`. Revoked and not-found show a message plus a "Browse rooms" button that goes to `/`.
  - **`features/rent`**: `RentRepository` (`myRent()`, `pay(monthId, method, payerPhone)`, `payment(id)`), `rentProvider`, and `RentSection`. The section shows the next due date and amount, "in N days" or "N days late", the status chip (active/paused/ended), a Pay button (only for the payable month) and the history list. `RentPaySheet` reuses `wallets.dart` chips and the bank-instructions block from `deal_pay_sheet.dart`, extracted into a shared widget. `/rent/pay/:paymentId` (`RentPaymentWaitScreen`) polls every 3 s like `deal_payment_wait_screen.dart`.
  - **My home**: `MyHomeScreen` gains a `myHomeExtraProvider` slot (default empty), which `main.dart` overrides with `RentSection`, so `deals` does not import `rent`.
  - All strings go in `app_en.arb` and `app_sw.arb`.
- **Rationale**: This follows the existing plug-in pattern (favourites, take-room button) and the existing pay and wait UX.
