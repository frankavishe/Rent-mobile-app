# Data Model: Deal Closing

Money is `PositiveIntegerField` TSh throughout (Constitution III). Only `deals.services` changes deal, payment, lease and payout statuses. The `R` numbers refer to sections of [research.md](./research.md).

## Changed: `accounts.OTPCode`
| Change | Notes |
|---|---|
| `Purpose` + `LEASE = "lease"` | `subject_id` = `Lease.id`. Codes are issued and checked with `accounts.otp` (R6). |

## Changed: `deposits.RentCredit`
| Field | Type | Notes |
|---|---|---|
| `deal` | FK `deals.Deal`, null, SET_NULL, related `credits` | set when an offer reserves the credit; cleared when released |
| `used_at` | datetime null | set when the deal's payment succeeds; cleared if the deal is cancelled and refunded |

Available credit for (tenant, listing): `voided_at IS NULL AND deal IS NULL`. A credit with `deal` set cannot be voided or reversed (`credit_in_use`). The tenant's credit total on `/me/deposits/` counts only credits with `used_at IS NULL AND voided_at IS NULL`.

## `deals.DealSettings` (single row, pk=1)
| Field | Type | Default | Validation |
|---|---|---|---|
| `commission_mode` | char: `percent` \| `flat` | `percent` | |
| `commission_percent` | PositiveSmallInteger | 25 | 25–30 |
| `commission_flat_tsh` | PositiveInteger | 30,000 | 20,000–50,000 |
| `offer_window_hours` | PositiveSmallInteger | 48 | ≥ 1 |
| `landlord_sign_days` | PositiveSmallInteger | 3 | ≥ 1 |

`DealSettings.current()` and `commission_for(rent_tsh)` (percent: `(rent × pct + 50) // 100`).

## `deals.Deal`
| Field | Type | Notes |
|---|---|---|
| `tenant` | FK User, PROTECT, related `deals` | |
| `listing` | FK Listing, PROTECT, related `deals` | |
| `booking` | FK ViewingBooking, PROTECT, related `deals` | the attended booking it came from |
| `status` | char(16), indexed | see states below |
| `payout_status` | char(16) | `not_due` (default), `needs_details`, `pending`, `paid_out`, `failed` |
| `move_in_date` | date null | set by the offer |
| `rent_tsh` | PositiveInteger null | monthly rent snapshot |
| `advance_months` | PositiveSmallInteger null | 1–12 |
| `commission_tsh` | PositiveInteger null | platform fee snapshot |
| `credit_tsh` | PositiveInteger default 0 | reserved rent credit applied |
| `total_tsh` | PositiveInteger null | `rent × months + commission − credit`, ≥ 0 |
| `offered_at`, `offered_by` | datetime null, FK User null | staff who issued the offer |
| `offer_expires_at` | datetime null | `offered_at + offer_window_hours` |
| `paid_at` | datetime null | |
| `landlord_sign_by` | datetime null | `paid_at + landlord_sign_days` |
| `signed_at` | datetime null | when the landlord signed |
| `closed_at` | datetime null | when the payout was requested |
| `cancelled_at`, `cancelled_by`, `cancel_reason` | datetime null, FK User null, char(300) | `cancelled_by` is null when automatic |
| `created_at`, `updated_at` | auto | |

Derived: `landlord_payout_tsh = rent_tsh × advance_months`; `reference = f"DL-{created_at:%Y}-{id:06d}"`.

Constraints and indexes:
- `UniqueConstraint(tenant, listing, condition=Q(status__in=[requested, offered, tenant_signed, paid, signed]), name="one_open_deal_per_tenant_listing")`.
- Index `(status, created_at)`; index `(tenant, created_at)`.

### States
```
requested ──staff issue_offer──────────────────────────▶ offered
offered ──tenant signs (NIDA + code)───────────────────▶ tenant_signed
offered | tenant_signed ──offer_expires_at passed───────▶ expired           (credit released)
tenant_signed ──collect succeeded (exact total)────────▶ paid              (credit used; landlord_sign_by set)
paid ──landlord signs (staff-assisted)──────────────────▶ signed            (listing rented, others withdrawn)
signed ──payout requested (account on file)─────────────▶ closed
paid ──landlord_sign_by passed──────────────────────────▶ cancelled         (refund, credit restored, lease void)
requested | offered | tenant_signed | paid | signed ──staff cancel (reason)──▶ cancelled
                                                       (refused once a payout attempt is pending or succeeded)
```
Terminal: `closed`, `expired`, `cancelled`. Payout status moves on its own track after `signed`: `needs_details` until an account exists, then `pending → paid_out | failed`, and `failed → pending` on retry.

## `deals.DealPayment`
One collect or refund request. Staff only; tenants see a summary.

| Field | Type | Notes |
|---|---|---|
| `deal` | FK Deal, CASCADE, related `payments` | |
| `direction` | char: `collect` \| `refund` | |
| `method` | char: `mpesa`, `airtel`, `mixx`, `bank` | refunds use the collect's method |
| `payer_phone` | char(16) blank | E.164 for wallets; refunds go here |
| `bank_reference` | char(32) blank | for `bank`: `DD-<deal>-<xxxx>` |
| `request_id` | UUID unique | idempotency key (R3) |
| `provider_ref` | char(64) blank | |
| `amount_tsh` | PositiveInteger ≥ 1 | |
| `received_amount_tsh` | PositiveInteger null | |
| `status` | char: `pending`, `succeeded`, `failed`, `manual` | `manual` = bank refund recorded by staff |
| `error` | char(300) blank | |
| `duplicate_results` | PositiveSmallInteger | |
| `created_at`, `resolved_at` | datetime | |

Properties `provider` (= `method` for wallets) and `phone` (= `payer_phone`) let the deposits gateway backends take a `DealPayment`.

Constraints: `UniqueConstraint(deal, condition=Q(direction="collect", status="pending"), name="one_pending_collect_per_deal")`; `UniqueConstraint(deal, condition=Q(direction="refund", status="pending"), name="one_pending_deal_refund")`.

Collect outcomes: success with `received == amount` → deal `paid` (or an automatic refund if the deal is no longer `tenant_signed`). Success with a different amount → not paid; `needs_review` is noted in `error` and the received amount is refunded. Failure → the deal stays `tenant_signed` and the tenant can retry until the offer expires.

## `deals.Lease`
| Field | Type | Notes |
|---|---|---|
| `deal` | OneToOne Deal, CASCADE, related `lease` | |
| `body_sw`, `body_en` | text | rendered once at the offer (R7) |
| `terms_hash` | char(64) | sha256 of both bodies |
| `share_token` | UUID unique | public read-only page `/lease/<token>/` |
| `status` | char: `draft`, `tenant_signed`, `signed`, `void` | |
| `created_at`, `locked_at`, `voided_at` | datetime | `locked_at` = the landlord's signature |

Re-issuing an offer (only possible before the tenant signs) re-renders the bodies and hash.

## `deals.LeaseSignature`
| Field | Type | Notes |
|---|---|---|
| `lease` | FK Lease, CASCADE, related `signatures` | |
| `role` | char: `tenant` \| `landlord` | unique together with `lease` for completed signatures |
| `verified_name` | char(120) | from the NIDA lookup |
| `nida_number` | char(20) | staff only; masked `•••• 1234` elsewhere |
| `phone` | char(16) | the phone the code was sent to |
| `terms_hash` | char(64) | copied from the lease at signing |
| `assisted_by` | FK User null | staff, for the landlord |
| `code_sent_at` | datetime | |
| `signed_at` | datetime null | null = verified and code sent, not yet signed |

Constraint: `UniqueConstraint(lease, role, condition=Q(signed_at__isnull=False), name="one_signature_per_role")`. A new `sign/start` replaces that role's unsigned row.

## `deals.LandlordPayoutAccount`
| Field | Type | Notes |
|---|---|---|
| `landlord` | OneToOne `listings.Landlord`, CASCADE, related `payout_account` | |
| `kind` | char: `wallet` \| `bank` | |
| `wallet_provider` | char: `mpesa`, `airtel`, `mixx`, blank | required for `wallet` |
| `wallet_phone` | char(16) blank | E.164; required for `wallet` |
| `bank_name`, `account_name`, `account_number` | char blank | required for `bank` |
| `updated_at`, `updated_by` | auto, FK User null | |

Staff only. Admin lists show `•••• 1234`.

## `deals.Payout` and `deals.PayoutAttempt`
`Payout`: `deal` (OneToOne, related `payout`), `amount_tsh`, `created_at`. The status lives on `Deal.payout_status`.

`PayoutAttempt`:

| Field | Type | Notes |
|---|---|---|
| `payout` | FK Payout, CASCADE, related `attempts` | |
| `request_id` | UUID unique | callback key (R3) |
| `amount_tsh` | PositiveInteger | |
| `destination_kind`, `destination_provider`, `destination_phone`, `destination_bank`, `destination_account_name`, `destination_account_number` | snapshots of the account | |
| `provider_ref`, `status` (`pending`, `succeeded`, `failed`), `error`, `duplicate_results`, `created_at`, `resolved_at`, `created_by` (FK User null) | | |

Constraint: `UniqueConstraint(payout, condition=Q(status="pending"), name="one_pending_payout_attempt")`. Success makes the payout status `paid_out` and sends the landlord `payout_sent`. Failure makes it `failed`, and the payout appears under the admin's "Failed payouts" filter.

## Changed: `viewings` serializer only
`MyViewing` gains `can_take_room` (attended booking on a verified listing, and no open deal) and `deal_id` (the tenant's latest deal from that booking, or null). There are no model changes.
