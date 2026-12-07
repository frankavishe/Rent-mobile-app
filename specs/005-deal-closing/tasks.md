---

description: "Task list for Phase 5: Deal Closing"
---

# Tasks: Deal Closing

**Input**: Design documents from `specs/005-deal-closing/`

**Prerequisites**: plan.md, spec.md, research.md (R1–R16), data-model.md, contracts/api.md, quickstart.md

**Tests**: Included. Constitution Principle V requires pytest coverage (contracts, permissions, privacy) and `flutter test`.

**Organization**: Grouped by user story.
- **MVP**: US1, US2 and US3 (all P1). The order is checkout first, then signing, then payout.
- **To complete the phase**: US4 and US5 (both P2).

The payment endpoint requires `tenant_signed` (FR-004a). US1 tests therefore reach that state with the `signed_by_tenant` fixture, which writes the signature rows directly. US2 then adds the real NIDA and OTP flow.

## Milestones

Each milestone ends with its verification passing and its tasks marked `[X]`. The maintainer makes every commit and push.

| Milestone | Tasks | Deliverable | Verification |
|-----------|-------|-------------|--------------|
| M1 | T001–T016 | App, settings, models + migrations, provider backends, lease rendering, messages, callback routing, fixtures, mobile foundations | migrate, existing pytest green, `flutter analyze` |
| M2 | T017–T028 | US1 take the room → offer → pay (wallet and bank) | pytest offer/pay, `flutter test` |
| M3 | T029–T037 | US2 tenant and landlord signatures, lease page, signing window | pytest sign + privacy, `flutter test` |
| M4 | T038–T042 | US3 landlord payout, retries, payout accounts | pytest payout |
| M5 | T043–T047 | US4 closing side effects, My home | pytest close, `flutter test` |
| M6 | T048–T053 | US5 staff back-office | pytest admin |
| M7 | T054–T062 | Polish, seed, privacy, docs, quickstart | full pytest, analyze, flutter test |

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: User story from spec.md (US1–US5)

---

## Phase 1: Setup

- [ ] T001 Create app `backend/deals/`: `__init__.py`, `apps.py` (`DealsConfig`, name `deals`), `urls.py`, `migrations/__init__.py`, `management/__init__.py`, `management/commands/__init__.py`, `templates/deals/`.
  - In `backend/config/settings.py`:
    - add `"deals"` to `INSTALLED_APPS` after `"deposits"`;
    - add `environ.Env` defaults `BANK_TRANSFER_BACKEND=(str, "deals.bank.ConsoleBankTransferBackend")`, `PAYOUT_BACKEND=(str, "deals.payouts.ConsolePayoutBackend")` and `IDENTITY_BACKEND=(str, "deals.identity.ConsoleIdentityBackend")`;
    - read them into settings, together with `PLATFORM_BANK_NAME` (default `"CRDB Bank"`), `PLATFORM_BANK_ACCOUNT_NAME` (default `"Digital Dalali Ltd"`), `PLATFORM_BANK_ACCOUNT_NUMBER` (default `"0150000000000"`) and `PUBLIC_BASE_URL` (default `"http://localhost:8000"`).
  - Add all eight variables to `.env.example`.
- [ ] T002 In `backend/config/urls.py`, mount `deals.urls` under `api/v1/`. Add `path("lease/<uuid:token>/", deals.views.lease_page, name="lease-page")`, which is filled in by T033; until then use a stub view that returns 404.
- [ ] T003 [P] Change the `scheduler` command in `docker-compose.yml` to `sh -c "while true; do python manage.py send_viewing_reminders; python manage.py process_deposits; python manage.py process_deals; sleep 60; done"` (research R8).

---

## Phase 2: Foundational (blocks all stories)

- [ ] T004 In `backend/accounts/models.py`, add `LEASE = "lease", "Lease signature"` to `OTPCode.Purpose` and update the `subject_id` comment: for lease codes it is the `Lease.id`. Generate the accounts migration (R6).
- [ ] T005 Create the models in `backend/deals/models.py` exactly per data-model.md, then generate the migration:
  - **`DealSettings`**: a singleton (`save()` forces pk=1; `current()` returns `get_or_create(pk=1)[0]`).
    - Fields: `commission_mode` "char: `percent` | `flat`" (default `percent`); `commission_percent` default 25 with validators "25–30"; `commission_flat_tsh` default 30000 with validators "20,000–50,000"; `offer_window_hours` default 48 "≥ 1"; `landlord_sign_days` default 3 "≥ 1".
    - `commission_for(rent_tsh)`: percent mode returns `(rent_tsh * commission_percent + 50) // 100`, flat mode returns `commission_flat_tsh`.
  - **`Deal`**:
    - Links: `tenant` FK User PROTECT related `deals`; `listing` FK Listing PROTECT related `deals`; `booking` FK ViewingBooking PROTECT related `deals`.
    - `status` "char(16), indexed", choices `requested|offered|tenant_signed|paid|signed|closed|expired|cancelled`, default `requested`.
    - `payout_status` "char(16)", choices `not_due|needs_details|pending|paid_out|failed`, default `not_due`.
    - Offer snapshot: `move_in_date` date null; `rent_tsh` PositiveInteger null; `advance_months` PositiveSmallInteger null "1–12"; `commission_tsh` null; `credit_tsh` default 0; `total_tsh` null.
    - Offer: `offered_at`; `offered_by` (FK User null SET_NULL related `+`); `offer_expires_at`.
    - Milestones: `paid_at`, `landlord_sign_by`, `signed_at`, `closed_at`.
    - Cancellation: `cancelled_at`; `cancelled_by` (FK null SET_NULL); `cancel_reason` "char(300) blank".
    - Timestamps.
    - Properties: `landlord_payout_tsh = rent_tsh * advance_months` and `reference = f"DL-{created_at:%Y}-{id:06d}"`.
    - `UniqueConstraint(tenant, listing, condition=Q(status__in=["requested","offered","tenant_signed","paid","signed"]), name="one_open_deal_per_tenant_listing")`; indexes `(status, created_at)` and `(tenant, created_at)`.
  - **`DealPayment`**:
    - `deal` FK CASCADE related `payments`.
    - `direction` "`collect` | `refund`".
    - `method` "`mpesa`, `airtel`, `mixx`, `bank`".
    - `payer_phone` char(16) blank; `bank_reference` char(32) blank.
    - `request_id` UUID unique default uuid4 editable=False.
    - `provider_ref` char(64) blank; `amount_tsh` "≥ 1"; `received_amount_tsh` null.
    - `status` "`pending`, `succeeded`, `failed`, `manual`".
    - `error` char(300) blank; `duplicate_results` default 0; `created_at`; `resolved_at` null.
    - Properties `provider` (returns `method`) and `phone` (returns `payer_phone`).
    - `UniqueConstraint(deal, condition=Q(direction="collect", status="pending"), name="one_pending_collect_per_deal")` and `UniqueConstraint(deal, condition=Q(direction="refund", status="pending"), name="one_pending_deal_refund")`.
  - **`Lease`**:
    - `deal` OneToOne CASCADE related `lease`.
    - `body_sw` and `body_en` text; `terms_hash` char(64); `share_token` UUID unique default uuid4.
    - `status` "`draft`, `tenant_signed`, `signed`, `void`".
    - `created_at`; `locked_at` null; `voided_at` null.
  - **`LeaseSignature`**:
    - `lease` FK CASCADE related `signatures`; `role` "`tenant` | `landlord`".
    - `verified_name` char(120); `nida_number` char(20); `phone` char(16); `terms_hash` char(64).
    - `assisted_by` FK User null SET_NULL; `code_sent_at`; `signed_at` null.
    - `UniqueConstraint(lease, role, condition=Q(signed_at__isnull=False), name="one_signature_per_role")`.
  - **`LandlordPayoutAccount`**:
    - `landlord` OneToOne `listings.Landlord` CASCADE related `payout_account`; `kind` "`wallet` | `bank`".
    - Wallet fields: `wallet_provider` (`mpesa|airtel|mixx`, blank); `wallet_phone` char(16) blank.
    - Bank fields: `bank_name`, `account_name`, `account_number` (char, blank).
    - `updated_at`; `updated_by` FK null.
    - `clean()` requires the fields of the chosen kind and normalises `wallet_phone` with `accounts.phone.normalize_tz_phone`.
    - `masked()` returns `"mpesa •••• 456"` or `"CRDB •••• 1234"`.
  - **`Payout`**: `deal` OneToOne CASCADE related `payout`; `amount_tsh`; `created_at`.
  - **`PayoutAttempt`**:
    - `payout` FK CASCADE related `attempts`; `request_id` UUID unique; `amount_tsh`.
    - Destination snapshots: `destination_kind`, `destination_provider`, `destination_phone`, `destination_bank`, `destination_account_name`, `destination_account_number`.
    - `provider_ref`; `status` "`pending`, `succeeded`, `failed`"; `error`; `duplicate_results`; `created_at`; `resolved_at`; `created_by` FK null.
    - `UniqueConstraint(payout, condition=Q(status="pending"), name="one_pending_payout_attempt")`.
- [ ] T006 Change `backend/deposits/models.py`: `RentCredit` gains `deal = FK("deals.Deal", null=True, blank=True, on_delete=SET_NULL, related_name="credits")` and `used_at = DateTimeField(null=True, blank=True)`. Generate the migration. In `backend/deposits/services.py`:
  - add `available_credits(tenant, listing)`: `RentCredit` rows with `voided_at IS NULL AND deal IS NULL`;
  - change `credit_total` to count only `used_at IS NULL AND voided_at IS NULL`;
  - make `reverse` and `_void_credit` raise `DepositActionRefused` with the message "Credit is reserved or used by a deal." (code `credit_in_use`) when the deposit's credit has `deal` set (R9).
- [ ] T007 [P] Implement `backend/deals/identity.py` (R5):
  - `IdentityNotFound` and `IdentityUnavailable`;
  - `normalize_nida(raw)`: strips spaces and dashes; raises `ValueError` unless exactly 20 digits;
  - `IdentityBackend.lookup(nida_number, expected_name="") -> str`;
  - `ConsoleIdentityBackend`: logs `[NIDA lookup …<last4>]` on logger `dalali.identity`; raises `IdentityNotFound` for numbers starting with `0000`; otherwise returns `expected_name or "Demo Person"`;
  - `LocmemIdentityBackend`: class-level `registry: dict[str, str]` and `unavailable: bool`, plus `reset()`;
  - `get_backend()` from `settings.IDENTITY_BACKEND`;
  - `name_matches(verified, expected)`: the first and last whitespace tokens are equal, case-insensitive and accent-folded with `unicodedata`;
  - `mask_nida(n)` returns `"•••• " + n[-4:]`.
- [ ] T008 [P] Implement `backend/deals/bank.py` (R2):
  - `BankTransferBackend.instructions(payment) -> dict`, with the keys `bank_name`, `account_name`, `account_number` (from the `PLATFORM_BANK_*` settings) and `reference`;
  - `make_reference(payment)` returns `f"DD-{payment.deal_id}-{payment.request_id.hex[:4].upper()}"`;
  - `ConsoleBankTransferBackend` logs `[BankTransfer expect TSh {amount:,} ref={reference} request={request_id}]`;
  - `LocmemBankTransferBackend` has a class-level `outbox` and `reset()`;
  - `get_backend()`.
- [ ] T009 [P] Implement `backend/deals/payouts.py` (R4):
  - `PayoutBackend.send(attempt) -> str | None`;
  - `ConsolePayoutBackend` logs `[Payout TSh {amount:,} to {provider} {phone} request={id}]` or `[Payout TSh {amount:,} to bank {bank} …{last4} request={id}]` and returns None;
  - `LocmemPayoutBackend` has `outbox`, `fail_next` (raises `deposits.gateway.GatewayUnavailable` once) and `reset()`;
  - `get_backend()`, and `is_console()`.
- [ ] T010 [P] Implement `backend/deals/lease.py` and the templates `backend/deals/templates/deals/lease_sw.txt` and `lease_en.txt` (R7).
  - The templates contain the same numbered clauses:
    1. parties (the tenant's `full_name`, the landlord's `full_name`);
    2. premises (listing title, type, neighbourhood, landmark);
    3. term: move-in date and prepaid months, with the end date computed as move-in + `advance_months` months using `dateutil`-free month arithmetic;
    4. rent and advance (formatted `TSh 250,000`);
    5. LUKU/DAWASA arrangement from the listing fields;
    6. the platform's role as broker and the dispute contact;
    7. signatures through NIDA and SMS code.
  - `render(deal, lang)` renders through `django.template.loader.render_to_string` with `autoescape` off.
  - `build_lease(deal)` returns `(body_sw, body_en, terms_hash)`, where `terms_hash` is the sha256 of `body_sw + "\n---\n" + body_en`.
  - `lease_url(lease)` returns `f"{settings.PUBLIC_BASE_URL}/lease/{lease.share_token}/"`.
- [ ] T011 [P] Implement `backend/deals/messages.py` (R14) with sw and en templates rendered by `render(kind, lang, **ctx)`, reusing `viewings.messages.format_tsh`.
  - Tenant kinds: `offer_issued` (listing, total, expiry), `payment_received` (amount, reference), `lease_signed` (link), `offer_expired`, `deal_cancelled` (reason; refund line when paid), `room_taken`.
  - Landlord kinds: `lease_code` (contains `{code}` for `accounts.otp.issue_code`), `lease_signed` (tenant name, move-in date, link), `payout_sent` (amount, tenant name).
  - No template may take a tenant phone or a NIDA number.
  - Add the new `viewings.NotificationLog.Kind` values the deals service logs: `deal_offer`, `deal_paid`, `lease_signed`, `deal_expired`, `deal_cancelled`, `room_taken` and `payout_sent`. Check the field's max_length and widen it with a migration if needed.
- [ ] T012 Route payment callbacks (R3):
  - In `backend/deposits/views.py`, `PaymentCallbackView` calls `deposits.services.apply_result`. On `UnknownAttempt` it calls `deals.services.apply_result` (function-level import). On `deals.services.UnknownAttempt` it raises `NotFound`.
  - In `backend/deposits/management/commands/simulate_payment.py`, apply the same fallback. The console check passes when any of `deposits.gateway.is_console()`, `deals.payouts.is_console()` or the bank console backend is active.
  - Until US1 lands, `deals/services.py` has an `apply_result` that only raises `UnknownAttempt`.
- [ ] T013 Extend `backend/tests/conftest.py`:
  - **Autouse fixture**: sets `BANK_TRANSFER_BACKEND`, `PAYOUT_BACKEND` and `IDENTITY_BACKEND` to the locmem classes, `PUBLIC_BASE_URL="http://testserver"`, and resets their outboxes, registry and flags.
  - **Fixtures**:
    - `attended_booking`: a confirmed booking with a held deposit (Phase 4 `paid_booking`), marked attended taking the room, so a `RentCredit` of 5,000 exists;
    - `requested_deal`;
    - `offered_deal`: via `deals.services.issue_offer` with a staff user, move-in in 14 days, 6 months, the listing rent;
    - `signed_by_tenant`: writes a tenant `LeaseSignature` with `signed_at`, sets lease `tenant_signed` and deal `tenant_signed`;
    - `paid_deal`.
  - **Helpers**:
    - `settle_deal(payment, ok=True, amount=None)` calls `deals.services.apply_result(payment.request_id, ...)`;
    - `deal_payment(deal)` returns the latest collect.
- [ ] T014 [P] Extend `backend/viewings/serializers.py`: `MyViewingSerializer` gains `can_take_room` and `deal_id` through `deals.services.can_take_room(booking)` and `deals.services.deal_for_booking(booking)` (function-level import; add both helpers to `deals/services.py` now).
  - `can_take_room`: the booking is the caller's and `attended`, the listing status is `verified`, and the tenant has no open deal on that listing.
  - Update `backend/tests/test_viewings_my.py` for the two fields.
- [ ] T015 [P] Mobile foundations in `mobile/lib/features/deals/`:
  - **`models.dart`**:
    - `DealStatus` enum (`requested`, `offered`, `tenantSigned`, `paid`, `signed`, `closed`, `expired`, `cancelled`), parsed from API strings and falling back to `cancelled`;
    - `DealMethod` (`mpesa`, `airtel`, `mixx`, `bank`);
    - `BankInstructions`, `DealPaymentInfo` (`status`, `method`, `payerPhoneMasked`, `bank`, `amountTsh`), `LeaseSignatureInfo`, `LeaseInfo` (`status`, `bodySw`, `bodyEn`, `url`, `signatures`), `DealRefund`;
    - `DealSummary` and `Deal`, with every contracts/api.md field and nullable amounts while `requested`.
  - **`deals_repository.dart`**, a dio repository plus provider: `list(page)`, `get(id)`, `create(bookingId)`, `signStart(id, nida)`, `sign(id, code)`, `pay(id, method, payerPhone)`. It throws `ApiException`.
  - **`deals_providers.dart`**:
    - `dealsListProvider`, a paging notifier;
    - `dealProvider(id)`, an autoDispose family;
    - `dealPollProvider(id)`, which polls every 3 s while `payment.status == pending` or the status is `paid`/`requested`;
    - `dealActionsProvider`, a notifier wrapping create, sign and pay that invalidates `dealProvider`.
- [ ] T016 Mobile wiring:
  - In `mobile/lib/features/viewings/viewing_detail_screen.dart`, add `final viewingDetailActionProvider = Provider<Widget? Function(MyViewing)?>((ref) => null);` and render it under the details. Do not import `deals`.
  - `MyViewing` in `mobile/lib/features/viewings/models.dart` gains `canTakeRoom` and `dealId`.
  - Add routes `/deal/:id`, `/deal/:id/pay` and `/my-home` to `mobile/lib/router.dart`, with placeholder screens until their tasks land.
  - Add en/sw keys for every Phase 5 string to `mobile/lib/l10n/app_en.arb` and `app_sw.arb`, then run `flutter gen-l10n`.
  - In `mobile/test/helpers.dart`, add `FakeDealsRepository` (in-memory deals; `settle(id, ok:)`; `nidaRegistry`; accepts code `123456`) and `dealJson({...})`. Extend `viewingJson` with `canTakeRoom`/`dealId`.

**Checkpoint M1**: migrations apply, the existing pytest suite is green, and `flutter analyze` is clean.

---

## Phase 3: User Story 1 - Tenant takes the room and pays through the app (P1) 🎯 MVP

**Goal**: An attended tenant requests the room, staff issue an offer, and the tenant (once signed) pays the exact total by wallet or bank transfer.

**Independent test**: With the locmem gateway, take an attended booking that has a rent credit. Request a deal, issue an offer, sign through the fixture, pay, and approve. Check:
- the charge is rent × months + commission − credit;
- the credit is used once;
- the deal is `paid`.

- [ ] T017 [US1] In `backend/deals/services.py`, implement the errors and the start of a deal. Each error has a `code` matching contracts/api.md: `NotAttended`, `DealExists`, `InvalidState`, `OfferExpired`, `NotSigned`, `PaymentInProgress`, `PaymentUnavailable`, `InvalidProvider`, `InvalidPhone`, `UnknownAttempt`, `DealActionRefused`.
  - `request_deal(tenant, booking)` raises `NotAttended` unless the booking is the tenant's, `attended`, and its listing is `verified`. It raises `DealExists` on an open deal (catch the `IntegrityError` from `one_open_deal_per_tenant_listing`).
  - `issue_offer(deal, staff, *, move_in_date, advance_months, rent_tsh, now=None)`, R9/R10:
    - It is allowed while the deal is `requested` or `offered` with no tenant signature.
    - It locks the deal and validates `advance_months` 1–12.
    - It reserves the `available_credits`: sets `deal` on them, and `credit_tsh` is their sum capped at the gross amount.
    - It computes `commission_tsh` with `DealSettings.current().commission_for(rent_tsh)` and `total_tsh = max(0, rent_tsh*advance_months + commission_tsh - credit_tsh)`.
    - It sets `offered_at/by` and `offer_expires_at = now + offer_window_hours`.
    - It creates or re-renders the `Lease` (`lease.build_lease`, status `draft`).
    - Status becomes `offered`, and the tenant gets an `offer_issued` SMS on commit.
- [ ] T018 [US1] In `backend/deals/services.py`, implement payment (R2/R8):
  - **`start_payment(deal, method, payer_phone, now=None)`**:
    - It runs atomically and locks the tenant row, then the deal.
    - It requires `tenant_signed` (otherwise `NotSigned`, or `InvalidState` for other statuses) and `offer_expires_at > now` (otherwise `OfferExpired`).
    - It refuses `PaymentInProgress` when any pending collect exists for this tenant.
    - It validates the method and normalises the phone for wallets.
    - It creates the `DealPayment` for `total_tsh`. For wallets it calls `deposits.gateway.get_backend().collect(payment)` inside the transaction, and `GatewayUnavailable`/`GatewayRejected` become `PaymentUnavailable` (rolled back). For `bank` it sets `bank_reference` and calls `bank.get_backend().instructions(payment)`.
    - It stores `provider_ref`.
  - **`apply_result(request_id, ok, *, provider_ref="", amount_tsh=None, error="", now=None)`** returns `"applied"` or `"duplicate"`:
    - It looks up a `DealPayment` first. The payout branch is added in T039; until then a miss raises `UnknownAttempt`.
    - It locks the deal, then the payment. A payment that is already final counts a duplicate and returns `"duplicate"`.
    - A collect with `ok` and `amount_tsh == payment.amount_tsh`, while the deal is `tenant_signed`, makes the deal `paid`:
      - `paid_at` is set and `landlord_sign_by = paid_at + landlord_sign_days`;
      - reserved credits get `used_at`;
      - the tenant gets a `payment_received` SMS on commit.
    - A collect with `ok` on a deal that is no longer `tenant_signed` triggers an automatic refund (late payment).
    - A collect with `ok` and a different amount leaves the deal unpaid, sets the error `"amount mismatch"` and refunds the received amount.
    - A failed collect only resolves the payment.
    - A refund result sets the refund payment `succeeded` or `failed`.
  - **`_refund(deal, payment, amount)`**: for wallets it creates the refund `DealPayment` and calls `gateway.refund` on commit; for bank it creates a refund row with status `pending` for staff to complete manually (T051).
- [ ] T019 [US1] In `backend/deals/services.py`, implement `process_deadlines(now=None)`, which returns counts.
  - Deals in `offered`/`tenant_signed` with `offer_expires_at <= now` and no pending collect become `expired`.
  - Their reserved credits are released (`deal=None` where `used_at IS NULL`), their lease becomes `void`, and the tenant gets an `offer_expired` SMS on commit.
  - All of this uses conditional updates.
  - Add `backend/deals/management/commands/process_deals.py`, which prints "Expired N offer(s); cancelled M unsigned deal(s)." (the second count comes in T034).
- [ ] T020 [US1] Add serializers in `backend/deals/serializers.py` and the views and URLs in `backend/deals/views.py` and `urls.py`, matching contracts/api.md.
  - **Serializers**:
    - `DealSummarySerializer`.
    - `DealSerializer`:
      - the listing block is the same as `MyViewing`'s;
      - amounts are null while `requested`;
      - `lease` is null until `offered`, and its signatures carry `nida_masked`;
      - `payment` is the latest collect with `payer_phone_masked` from `deposits.services.mask_phone`, plus `bank` instructions for `bank`;
      - `refund` is `{status: in_progress|refunded, amount_tsh}`.
  - **Views**:
    - `POST me/deals/` takes `{"booking": id}` and returns 201.
    - `GET me/deals/` is paginated and newest first.
    - `GET me/deals/<pk>/` returns 404 unless the deal is the caller's.
    - `POST me/deals/<pk>/pay/` returns 202.
  - **Error statuses**: map the service errors to `not_attended` 400, `deal_exists` 409, `not_signed` 409, `offer_expired` 409, `invalid_state` 409, `payment_in_progress` 409, `invalid_provider` 400, `invalid_phone` 400 and `payment_unavailable` 503, using `config/exceptions.py`'s envelope.
- [ ] T021 [US1] Add a minimal Deal admin in `backend/deals/admin.py`:
  - `DealAdmin` is a list with status filters.
  - A custom view `<id>/offer/` with an `IssueOfferForm` (move-in date; advance months "1–12", initial `listing.advance_months`; rent, initial `listing.rent_tsh`) calls `issue_offer`, then redirects with a message.
  - A link to the view appears on the change page while the deal is `requested`/`offered`.
  - Register a `DealSettings` singleton admin (same pattern as `DepositSettingsAdmin`).
- [ ] T022 [P] [US1] Tests in `backend/tests/test_deals_offer.py`:
  - requesting from an attended booking returns 201; a non-attended, unverified or other tenant's booking returns 400 `not_attended`; a second open deal returns 409 `deal_exists`;
  - commission maths: 25% of 250,000 is 62,500; 25% of 250,001 is 62,500 (rounding half up checked on `(rent*pct+50)//100`); flat mode gives 30,000;
  - out-of-range `DealSettings` values fail `full_clean`;
  - the credit is reserved on the offer and the total subtracts it; a credit on another listing is ignored;
  - settings changes after the offer don't change it;
  - an expired offer releases the credit and voids the lease, and `process_deals` running twice is harmless;
  - the tenant gets an `offer_issued` SMS.
- [ ] T023 [P] [US1] Tests in `backend/tests/test_deals_pay.py`:
  - paying before signing returns 409 `not_signed`;
  - a wallet payment returns 202 with one collect in the gateway outbox for exactly `total_tsh`, and approving it makes the deal `paid`, sets `landlord_sign_by` about 3 days later, sets the credit's `used_at`, and sends a `payment_received` SMS;
  - a declined payment leaves `tenant_signed`, and paying again is allowed;
  - a second pay while one is pending returns 409 `payment_in_progress`;
  - `fail_next` returns 503 `payment_unavailable` and leaves no payment rows;
  - a bank payment returns 202 with `payment.bank.reference` matching `DD-<id>-XXXX`, and approving it makes the deal `paid`;
  - a duplicate callback through `post_callback` returns `duplicate` and changes nothing;
  - an amount mismatch leaves the deal unpaid and creates a refund;
  - a late success after expiry creates a refund;
  - an expired offer returns 409 `offer_expired`;
  - `/me/deposits/` `credit_total_tsh` drops by 5,000 after payment.
- [ ] T024 [P] [US1] Create `mobile/lib/features/deals/take_room_button.dart`: a `TakeRoomButton(viewing)`.
  - When `viewing.dealId != null` it shows "View my deal" and opens `/deal/<id>`.
  - When `canTakeRoom` it shows "Take this room", calls `create`, then pushes `/deal/<id>`.
  - Otherwise it shows nothing.
  - Override `viewingDetailActionProvider` in `mobile/lib/main.dart`.
- [ ] T025 [US1] Create `mobile/lib/features/deals/deal_screen.dart` (`/deal/:id`), which shows the deal by status:
  - `requested`: "Waiting for the offer".
  - `offered`: the summary rows (monthly rent, months, rent total, commission, credit as a negative line, total, all with `formatTsh`; move-in date; expiry) and a **Read and sign** button. The button is wired in T036.
  - `tenant_signed`: a **Pay** button opening the pay sheet.
  - `paid`: "Waiting for the landlord to sign, by <date>".
  - `signed`/`closed`: done, with the reference and the lease link.
  - `expired`/`cancelled`: the reason and the refund state.
  - Keys: `deal-total`, `deal-pay`, `deal-sign`.
- [ ] T026 [US1] Create the payment UI:
  - **`mobile/lib/features/deals/deal_pay_sheet.dart`**: `showDealPaySheet(context, {totalTsh, phone})` returns `(DealMethod, String?)?`. It has wallet `ChoiceChip`s pre-selected by `guessWallet` from `features/viewings/wallets.dart`, a `Bank transfer` chip, and an editable phone that is hidden for bank. Keys: `deal-pay-method-<m>`, `deal-pay-phone`, `deal-pay-submit`.
  - **`deal_payment_wait_screen.dart`** (`/deal/:id/pay`): watches `dealPollProvider`.
    - Wallet: "Check your phone and enter your PIN".
    - Bank: the account name, number and reference, with copy buttons.
    - `paid` replaces the route with `/deal/<id>`. A failed payment shows the error and **Try again** (`pop`).
  - Map the deal error codes to messages in a `dealErrorText` helper in `mobile/lib/features/deals/labels.dart`.
- [ ] T027 [P] [US1] Flutter tests in `mobile/test/deals_test.dart`:
  - the Take this room button shows only when `canTakeRoom`, creates a deal and navigates;
  - the deal screen shows the right section per status and the summary arithmetic;
  - the pay sheet pre-selects the wallet and hides the phone for bank;
  - the waiting screen moves to the deal on `settle(ok: true)` and shows Try again on failure (use `pump(duration)`, not `pumpAndSettle`);
  - the bank instructions show the reference.
- [ ] T028 [US1] Run `docker compose run --rm api pytest tests/test_deals_offer.py tests/test_deals_pay.py` and `flutter test test/deals_test.dart`. Both must be green.

**Checkpoint M2**: US1 works end to end with the fixture signature.

---

## Phase 4: User Story 2 - Both parties sign a bilingual lease (P1)

**Goal**: The tenant signs with NIDA and an SMS code before paying. Staff collect the landlord's signature with a NIDA check and a code sent to the landlord's phone. An unsigned landlord after 3 days means a refund.

**Independent test**: With the locmem identity and SMS backends, sign as the tenant, pay, and sign as the landlord through the admin view. Check that the lease is locked and that both signatures carry the verified name, time, phone and terms hash.

- [ ] T029 [US2] In `backend/deals/services.py`, implement tenant signing (R5/R6). New errors: `InvalidNida` (`invalid_nida`), `NameRequired` (`name_required`), `NidaNotFound` (`nida_not_found`), `NidaNameMismatch` (`nida_name_mismatch`), `IdentityUnavailable` (`identity_unavailable`), `NotVerified` (`not_verified`).
  - **`start_tenant_signing(deal, nida_raw, now=None)`**:
    - The deal must be `offered` with an unexpired offer, and the tenant must have a `full_name`.
    - It normalises the NIDA number, then calls the identity `lookup(nida, expected_name=tenant.full_name)` and `name_matches`.
    - It replaces any unsigned tenant `LeaseSignature` with a new one holding `verified_name`, `nida_number`, `phone=tenant.phone`, `terms_hash=lease.terms_hash` and `code_sent_at`.
    - It calls `accounts.otp.issue_code(tenant.phone, purpose=OTPCode.Purpose.LEASE, subject_id=lease.id, message=<sw/en lease code text>)`. `OtpRateLimited` propagates.
  - **`tenant_sign(deal, code, now=None)`**:
    - It locks the deal and requires the unsigned tenant signature row (`NotVerified`).
    - It calls `accounts.otp.check_code(tenant.phone, code, LEASE, subject_id=lease.id)`. Its errors propagate.
    - It sets `signed_at`, the lease becomes `tenant_signed`, and the deal becomes `tenant_signed`. The terms are now frozen: `issue_offer` refuses.
- [ ] T030 [US2] In `backend/deals/services.py`, implement landlord signing (R11 steps 1–2 here; the side effects come in US4).
  - **`start_landlord_signing(deal, nida_raw, staff, now=None)`**:
    - The deal must be `paid`. It looks up the NIDA number against `listing.landlord.full_name`; a mismatch raises `NidaNameMismatch` with no code sent.
    - It replaces any unsigned landlord signature, setting `assisted_by=staff` and `phone=landlord.phone` (never the caretaker's).
    - It issues a `LEASE` code to `landlord.phone` with the `lease_code` message in `landlord.language`.
  - **`landlord_sign(deal, code, staff, now=None)`**:
    - It locks the deal, checks the code for `landlord.phone`, and sets `signed_at` and `assisted_by`.
    - The lease becomes `signed` with `locked_at` set; the deal becomes `signed` with `signed_at` set.
    - On commit both parties get `lease_signed`: the tenant by SMS, the landlord on `channel`/`language`, through `viewings.messaging.send`, logged in `NotificationLog`.
    - It calls the hook `_after_landlord_signed(deal, staff, now)`, a no-op until T043.
- [ ] T031 [US2] Implement the landlord signing window in `process_deadlines`, and add `cancel_deal(deal, staff, reason, *, automatic=False, now=None)` (the basic version; T049 adds the staff guards):
  - The deal becomes `cancelled`, with `cancelled_at/by/reason` set.
  - A paid deal is refunded in full through `_refund`.
  - Its credits are released: `deal=None, used_at=None`.
  - The lease becomes `void` with `voided_at` set.
  - Outstanding lease codes are consumed: `OTPCode` with `purpose=lease, subject_id=lease.id, consumed_at=NULL` get `consumed_at` set to now.
  - The tenant gets a `deal_cancelled` SMS.

  In `process_deadlines`, `paid` deals with `landlord_sign_by <= now` call `cancel_deal(..., reason="Landlord did not sign in time", automatic=True)`.
- [ ] T032 [US2] Add views `POST me/deals/<pk>/sign/start/` (body `{"nida_number"}`, returns 200 `{"verified_name", "code_sent": true}`) and `POST me/deals/<pk>/sign/` (body `{"code"}`, returns 200 `Deal`) in `backend/deals/views.py` and `urls.py`. Map the errors to `invalid_nida` 400, `name_required` 400, `nida_not_found` 404, `nida_name_mismatch` 409, `identity_unavailable` 503, `not_verified` 409, `invalid_code`/`code_expired` 400, `too_many_attempts` 429 and `otp_rate_limited` 429.
- [ ] T033 [US2] Implement the public lease page `lease_page(request, token)` in `backend/deals/views.py`, with the template `backend/deals/templates/deals/lease_page.html` (R7).
  - The page shows the deal reference, the status label, `body_sw` and `body_en` in two sections, and the signatures (role, verified name, `mask_nida`, `signed_at` in Dar es Salaam time).
  - It never shows any phone number, any full NIDA number or payout fields.
  - An unknown token returns 404. A void lease shows a "void" banner.
  - Replace the stub from T002.
- [ ] T034 [US2] Add the admin landlord-signature view in `backend/deals/admin.py`: a custom view `<id>/landlord-sign/` with two forms.
  - `LandlordNidaForm` → `start_landlord_signing` shows the verified name, or the mismatch or not-found message.
  - `LandlordCodeForm` → `landlord_sign`.
  - The view is linked from the change page while the deal is `paid`.
  - Update `process_deals` output with the cancelled count.
- [ ] T035 [P] [US2] Tests in `backend/tests/test_deals_sign.py`:
  - `sign/start` with a registry hit sends one SMS with a lease code to the tenant's phone;
  - a `0000`-prefixed or unregistered number returns 404 `nida_not_found`; a name mismatch returns 409; a non-20-digit number returns 400 `invalid_nida`; an unavailable service returns 503 with nothing recorded; a tenant without a name returns 400 `name_required`;
  - a correct code makes the deal `tenant_signed`, and the signature has `verified_name`, the full `nida_number` (DB only), phone and `terms_hash`;
  - a login code used on `sign/` returns `invalid_code`, a lease code for another lease is refused, and a used lease code can't log in (`POST /auth/verify-otp/` fails);
  - `issue_offer` after the tenant signed is refused;
  - landlord signing sends the code to `landlord.phone` and not to the caretaker; the landlord signature records `assisted_by`; the lease is locked and `lease_signed` messages go to both parties without the tenant's phone;
  - the landlord window passing cancels the deal with a full refund, restores the credit, voids the lease, sends a `deal_cancelled` SMS, and stops the outstanding landlord code from working;
  - lease page: it shows both bodies and masked NIDAs, contains no `+255` phone and no full NIDA number, and an unknown token returns 404.
- [ ] T036 [US2] Create `mobile/lib/features/deals/lease_view.dart` and `sign_sheet.dart`, and wire them into `deal_screen.dart`.
  - `lease_view.dart`: a scrollable lease text with a `SegmentedButton` sw/en toggle that defaults to the app locale (key `lease-lang-toggle`). The **Sign** button is enabled after scrolling to the end, or immediately for short texts.
  - `sign_sheet.dart`: step 1 is a NIDA field (digits and dashes, key `sign-nida`) that calls `signStart` and shows the verified name; step 2 is a 6-digit code (key `sign-code`) that calls `sign`. Errors go through `dealErrorText`.
  - A successful sign refreshes the deal, which shows Pay.
- [ ] T037 [P] [US2] Flutter tests in `mobile/test/deals_test.dart`:
  - the lease toggle switches the text;
  - the sign sheet goes NIDA → code → `tenant_signed`, and the Pay button appears;
  - a NIDA not found or a name mismatch shows its message;
  - a wrong code shows `invalid_code`;
  - the `paid` state shows the landlord deadline.

**Checkpoint M3**: a deal goes offer → tenant signs → pays → landlord signs, both in the API and the app.

---

## Phase 5: User Story 3 - Money is split and paid out (P1)

**Goal**: The landlord receives rent × months to their wallet or bank account. The commission stays as the platform fee. Failures are visible and can be retried.

**Independent test**: With the locmem payout backend, sign as the landlord on a paid deal. Check:
- one payout of rent × months is requested;
- a failure makes it `failed`, and a retry sends a new attempt;
- a duplicate success is applied once;
- the landlord gets `payout_sent` without the tenant's phone.

- [ ] T038 [US3] In `backend/deals/services.py`, implement payout requests (R4):
  - **`send_payout(deal, staff=None, now=None)`**:
    - It requires `signed`/`closed` and `payout_status` in `not_due|needs_details|failed`.
    - With no `LandlordPayoutAccount`, `payout_status` becomes `needs_details` and nothing is sent.
    - Otherwise it gets or creates the `Payout` (`amount_tsh = deal.landlord_payout_tsh`) and creates a `PayoutAttempt` with the destination snapshot and `created_by=staff`.
    - `payout_status` becomes `pending`. A `signed` deal becomes `closed` with `closed_at` set.
    - It calls `payouts.get_backend().send(attempt)` on commit. `GatewayUnavailable` marks the attempt failed and `payout_status` `failed`.
  - **`retry_payout(deal, staff)`** is allowed only when `payout_status == failed`.
- [ ] T039 [US3] Extend `apply_result` in `backend/deals/services.py`: when the id isn't a `DealPayment`, look up a `PayoutAttempt` (lock payout → attempt), with the same duplicate handling.
  - Success makes the payout `paid_out`, and the landlord gets `payout_sent` (amount, the tenant's `full_name`) on `channel`/`language` on commit.
  - Failure makes it `failed` and stores the error.

  Call `send_payout` from `_after_landlord_signed`. Until T043 the deal stays `signed`, or becomes `closed` when the payout is requested.
- [ ] T040 [P] [US3] Add the `LandlordPayoutAccount` inline to `LandlordAdmin` in `backend/listings/admin.py` (via `deals.admin.LandlordPayoutAccountInline`, function-level reference to avoid an import cycle), with a "Payout account" column on the landlord list using `masked()`.
- [ ] T041 [US3] Add `PayoutAttemptAdmin` and the payout inline in `backend/deals/admin.py`.
  - The "Failed payouts" filter is `Deal.payout_status == failed`.
  - Actions: "Retry payout" calls `retry_payout`, and "Send payout" calls `send_payout` for `needs_details`.
  - "Simulate approve/decline" on pending payout attempts appears only when `payouts.is_console()`.
  - Every action reports refusals through `message_user`.
- [ ] T042 [P] [US3] Tests in `backend/tests/test_deals_payout_close.py` (payout part):
  - landlord signing creates one `PayoutAttempt` in the payout outbox for exactly rent × months (not the tenant's total), even when a credit was used;
  - `commission_tsh` is unchanged on the deal;
  - approve makes it `paid_out` and sends `payout_sent`, whose text has the amount and the tenant's name but no `+255` tenant phone;
  - decline makes it `failed`, and `retry_payout` creates a new attempt while the first stays failed;
  - a duplicate payout callback returns `duplicate`;
  - with no account the status is `needs_details` and nothing is sent; adding an account then `send_payout` makes it `pending` and the deal `closed`;
  - `fail_next` on send makes it `failed`.

**Checkpoint M4**: the MVP (US1–US3) is complete.

---

## Phase 6: User Story 4 - Deal closes and the listing is rented (P2)

**Goal**: The landlord's signature takes the room off the market. Other deals and bookings on it are withdrawn and refunded. The tenant sees their deals in My home.

**Independent test**: Close a deal on a listing where another tenant has a confirmed upcoming booking and an open offer. Check that the listing is gone from the feed, the other booking is cancelled with its deposit refunded, the other offer is cancelled and refunded if paid, and the tenant sees the deal in My home.

- [ ] T043 [US4] Implement the side effects of `_after_landlord_signed(deal, staff, now)` in `backend/deals/services.py` (R11):
  - lock the listing and call `listing.mark_rented()`;
  - for every other deal on the listing in `requested|offered|tenant_signed|paid`, call `cancel_deal(other, staff, "Room taken", automatic=True)` and send `room_taken` instead of `deal_cancelled`;
  - for every other upcoming `confirmed` or live `awaiting_payment` booking on the listing, call `viewings.services.cancel_by_staff(booking, staff, "Room taken")` (deposits refunded by Phase 4 rules; the `awaiting_payment` ones expire);
  - then call `send_payout(deal, staff)`.
- [ ] T044 [P] [US4] Tests in `backend/tests/test_deals_payout_close.py` (closing part):
  - after the landlord signs, `GET /api/v1/listings/` excludes the listing and its detail returns 404;
  - another tenant's confirmed booking is `cancelled_staff` with a refund attempt in the gateway outbox;
  - another tenant's paid deal is `cancelled` with a refund and a `room_taken` SMS; an `offered` one is `cancelled` with its credit released;
  - the closing tenant's deal is `closed`, or `signed` with `needs_details` when there is no account;
  - `MyViewing.can_take_room` is false for everyone on that listing afterwards.
- [ ] T045 [US4] Create `mobile/lib/features/deals/my_home_screen.dart` (`/my-home`): a paged list of `DealSummary` (key `my-home-list`) with listing, reference, a status chip (`DealStatusChip` in `labels.dart`) and total, opening `/deal/<id>`. It has an empty state.
  - Add a logged-in-only "My home" `ListTile` with key `settings-my-home` in `mobile/lib/features/settings/settings_screen.dart`.
  - In `deal_screen.dart`, the `closed`/`signed` section shows the receipt reference, the amounts paid and an **Open lease** button that launches `lease.url` with `url_launcher` if it is already a dependency; otherwise it shows the lease in `lease_view`.
- [ ] T046 [P] [US4] Flutter tests in `mobile/test/deals_test.dart`:
  - My home lists deals with status chips and opens a deal;
  - the Settings tile shows only when logged in;
  - the closed deal shows the reference and amounts;
  - a 404 for another tenant's deal shows "not found".
- [ ] T047 [US4] Run `pytest tests/test_deals_payout_close.py` and `flutter test test/deals_test.dart`.

---

## Phase 7: User Story 5 - Staff run deals in the back-office (P2)

**Goal**: Staff issue offers, see payments, signatures and payouts, cancel with a reason, set payout accounts and settings, and settle bank transfers.

**Independent test**: In the admin, issue an offer, change the commission and see only new offers use it, cancel a paid deal before payout and see the refund, and retry a failed payout. Each action records who did it and when.

- [ ] T048 [US5] Complete `DealAdmin` in `backend/deals/admin.py`:
  - list columns: reference, tenant, listing, status, payout status, total (`format_tsh`), offer expiry, landlord sign-by;
  - filters: status, payout status, created date;
  - search: tenant phone, listing title;
  - read-only fields;
  - read-only inlines for `DealPayment` (method, masked payer, amount, status, provider ref, error), `LeaseSignature` (role, verified name, `mask_nida`, phone, `assisted_by`, `signed_at`) and `PayoutAttempt` (masked destination);
  - no add or delete;
  - the change page links to the offer and landlord-signature views by status.
- [ ] T049 [US5] Add the staff rules to `cancel_deal` in `backend/deals/services.py`:
  - It refuses (`DealActionRefused`) when any `PayoutAttempt` is `pending` or `succeeded`, and when the deal is `closed|expired|cancelled`.
  - If this deal's landlord signature rented the listing, it sets `listing.status = verified`.
  - Add the admin action "Cancel deal" through `scouting.admin.reason_action` (reason required).
- [ ] T050 [P] [US5] Add the `DealSettings` admin help texts and validation messages in `backend/deals/admin.py` and `backend/deals/models.py`: "Percent of one month's rent (25–30)" and "Flat fee in TSh (20,000–50,000)". The mode chooses which one applies.
- [ ] T051 [US5] Add `DealPaymentAdmin` in `backend/deals/admin.py`:
  - list and filters by method, direction and status;
  - "Simulate approve/decline" on pending collects or refunds, shown only while the matching console backend is active (wallet: `deposits.gateway.is_console()`; bank: the console bank backend);
  - "Mark refunded manually" for `bank` refund rows in `pending`: a reason form taking the bank reference, which calls `services.mark_refunded_manually(payment, staff, reference)` and sets status `manual`, `provider_ref` and `resolved_at`.

  Implement `mark_refunded_manually` in `backend/deals/services.py`.
- [ ] T052 [P] [US5] Tests in `backend/tests/test_deals_admin.py`:
  - the offer view creates an offer with the listing defaults and validates months "1–12";
  - a commission change affects only new offers;
  - the landlord-signature view runs NIDA → code and records `assisted_by`;
  - cancel on a paid, unsigned deal refunds and records `cancelled_by` and the reason; cancel with a pending or succeeded payout is refused; cancel after signing puts the listing back to verified;
  - retry payout works;
  - "Mark refunded manually" requires a reference;
  - simulate actions are hidden with the locmem backends;
  - the admin list never renders a full NIDA number or account number.
- [ ] T053 [US5] Run `pytest tests/test_deals_admin.py`.

---

## Phase 8: Polish & Cross-Cutting

- [ ] T054 Extend `backend/listings/management/commands/seed_demo.py`:
  - the demo landlord gets an M-Pesa `LandlordPayoutAccount` on their own phone;
  - the demo tenant `+255700000097` gets an `offered` deal (via `issue_offer` with the demo staff user) on the listing where they hold the credited deposit;
  - `--reset` deletes payout attempts, payouts, lease signatures, leases, deal payments and deals, and clears `RentCredit.deal`, before Phase 4 rows.

  Update `backend/tests/test_seed_demo.py`.
- [ ] T055 [P] Extend `backend/tests/test_privacy.py`:
  - `DealSummarySerializer`, `DealSerializer`, `MyViewingSerializer` and the lease page never contain the landlord's phone or caretaker phone, payout account fields, any full NIDA number, exact `location` coordinates or `provider_ref`;
  - the lease text is present only for the deal's own tenant and only from `offered` on.
- [ ] T056 [P] Tests in `backend/tests/test_deals_api.py`:
  - every `/me/deals/**` endpoint needs auth (401);
  - another tenant's deal returns 404 for get, sign/start, sign and pay;
  - pagination and newest-first order;
  - the callback routes deposit, deal and payout ids, and an unknown id returns 404;
  - `simulate_payment` settles a deal payment and a payout attempt with the console backends.
- [ ] T057 [P] Sync `specs/005-deal-closing/contracts/api.md` with the final serializers and error codes.
- [ ] T058 [P] Update `CLAUDE.md`:
  - the `deals` app (models, `services.py` functions, the identity, bank and payout interfaces with their settings, `process_deals`, the lease page, the callback routing, the `RentCredit` reservation);
  - the mobile `features/deals` and the `viewingDetailActionProvider` plug;
  - the test helpers (`FakeDealsRepository`, `dealJson`, conftest fixtures);
  - the seed data;
  - the Phase 5 status line.
- [ ] T059 Run the full backend suite with `docker compose run --rm api pytest`. Everything must pass.
- [ ] T060 Run `flutter gen-l10n`, `flutter analyze` (must be clean) and `flutter test` (all must pass) in `mobile/`.
- [ ] T061 Run quickstart.md sections 1–3 (API and admin) against the Docker stack with the console backends, and record the results in quickstart.md.
- [ ] T062 Maintainer: run the quickstart.md section 4 emulator walk-through.

---

## Dependencies

- Setup (T001–T003) → Foundational (T004–T016) → stories.
- US1 (T017–T028) needs Foundational. Its pay tests use the `signed_by_tenant` fixture, so they don't wait for US2.
- US2 (T029–T037) needs US1 (offer, lease, payment). The landlord-window cancel (T031) uses `_refund` from T018.
- US3 (T038–T042) needs US2's `landlord_sign` hook (T030).
- US4 (T043–T047) needs US2 and US3 (`send_payout` is the last closing step).
- US5 (T048–T053) needs US1–US4; T049 refines `cancel_deal` from T031.
- Polish (T054–T062) comes after all stories.

## Parallel examples

- **Foundational**: T007, T008, T009, T010 and T011 together after T005, then T014, T015 and T016 alongside T012–T013.
- **US1**: T022, T023, T024 and T027 together once T017–T021 are in place.
- **US2**: T035 and T037 together after T029–T034 and T036.
- **US3**: T040 and T042 alongside T041.
- **US4**: T044 and T046 after T043 and T045.
- **US5**: T050 and T052 alongside T048–T051.
- **Polish**: T055, T056, T057 and T058 together.

## Implementation strategy

The MVP is M1–M4 (US1–US3): a tenant can take a room, sign, pay, have the landlord sign, and the landlord gets paid. M5 (closing side effects and My home) and M6 (complete staff tools) finish the phase, and M7 polishes and verifies. Each milestone is verified before the next, and tasks are marked `[X]` as they pass.
