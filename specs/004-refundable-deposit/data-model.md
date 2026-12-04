# Data Model: Refundable Commitment Deposit

Money is `PositiveIntegerField` TSh throughout (Constitution III). Only `deposits.services` and `viewings.services` change statuses.

## Changed: `viewings.ViewingBooking`
| Change | Notes |
|---|---|
| `status` + `awaiting_payment`, `expired` | `create_booking` sets `awaiting_payment` explicitly; the field default stays `confirmed` so existing rows and staff-created rows keep their meaning |
| `hold_expires_at` datetime null | set on creation to `now + payment_window_minutes`; cleared when confirmed |

Constraint: `one_confirmed_booking_per_slot` is replaced by
`UniqueConstraint(listing, starts_at, condition=Q(status__in=["awaiting_payment", "confirmed"]), name="one_active_booking_per_slot")`.

A hold counts as live while `status == awaiting_payment and hold_expires_at > now`. `free_slots`, `is_free_slot`, overlap, same-listing and max-upcoming checks count live holds the same as confirmed bookings.

### States
```
awaiting_payment ──payment succeeded (exact amount)───▶ confirmed
awaiting_payment ──payment failed / declined / mismatch▶ expired
awaiting_payment ──hold_expires_at passed─────────────▶ expired
awaiting_payment ──tenant cancels──────────────────────▶ expired
confirmed ──(Phase 3 transitions unchanged)───────────▶ cancelled_tenant | cancelled_staff | attended | no_show
```
Terminal: `expired`, `cancelled_tenant`, `cancelled_staff`, `attended`, `no_show`.

## `deposits.Deposit`
| Field | Type | Notes |
|---|---|---|
| `booking` | OneToOne ViewingBooking, PROTECT, related `deposit` | one deposit per booking |
| `tenant` | FK User, PROTECT, related `deposits` | denormalised for listing and locking |
| `listing` | FK Listing, PROTECT, related `deposits` | |
| `amount_tsh` | PositiveInteger, ≥ 1 | copied from `DepositSettings` at creation; never changes |
| `provider` | char(10): `mpesa`, `airtel`, `mixx` | |
| `payer_phone` | char(16) | E.164; refunds go here; staff only, masked to tenants |
| `status` | char(16), indexed | see states below |
| `needs_review` | bool | set on an amount mismatch |
| `not_as_advertised` | bool | staff report (R8) |
| `staff_note` | char(300) blank | reason for reversal / not-as-advertised; never in the tenant API |
| `held_at`, `settled_at` | datetime null | `settled_at` = reached refunded/forfeited/credited |
| `settled_by` | FK User null, SET_NULL, related `+` | staff who caused the outcome (null when automatic) |
| `created_at`, `updated_at` | auto | |

Constraints and indexes:
- `UniqueConstraint(tenant, condition=Q(status="awaiting_payment"), name="one_pending_deposit_per_tenant")` (FR-009).
- Index on `(tenant, created_at)` for the tenant list; on `(status, created_at)` for admin filters.

### States
```
awaiting_payment ──collect succeeded──▶ held
awaiting_payment ──collect failed / hold expired / tenant cancelled──▶ payment_failed
payment_failed ──late collect success──▶ held ──▶ refund_pending   (immediately, FR-007)
held ──tenant cancel ≥ cut-off, staff cancel, attended, not as advertised──▶ refund_pending
held ──no-show──────────────────────────▶ forfeited
held ──attended, taking the room────────▶ credited (+ RentCredit)
refund_pending ──refund succeeded──▶ refunded
refund_pending ──refund failed─────▶ refund_failed ──staff retry──▶ refund_pending
forfeited | credited ──staff reversal or not as advertised (reason)──▶ refund_pending  (credit voided)
```
Final: `refunded`; `forfeited` and `credited` are final except for the staff reversal. Tenant-facing label: `refund_pending` and `refund_failed` both show "Refund in progress".

## `deposits.PaymentAttempt`
| Field | Type | Notes |
|---|---|---|
| `deposit` | FK Deposit, CASCADE, related `attempts` | |
| `direction` | char(7): `collect`, `refund` | |
| `request_id` | UUID, unique, default uuid4 | our idempotency key, sent to the provider and echoed in callbacks |
| `provider_ref` | char(64) blank | the provider's reference, when known |
| `amount_tsh` | PositiveInteger | requested amount |
| `received_amount_tsh` | PositiveInteger null | as reported by the provider |
| `status` | char(10): `pending`, `succeeded`, `failed` | |
| `error` | char(300) blank | |
| `duplicate_results` | PositiveSmallInteger, default 0 | repeated callbacks after the attempt was final |
| `created_at`, `resolved_at` | datetime | |

Constraints: `UniqueConstraint(deposit, condition=Q(direction="refund", status="pending"), name="one_pending_refund_per_deposit")`.

## `deposits.RentCredit`
| Field | Type | Notes |
|---|---|---|
| `deposit` | OneToOne Deposit, PROTECT, related `credit` | |
| `tenant` | FK User, PROTECT, related `rent_credits` | |
| `listing` | FK Listing, PROTECT, related `rent_credits` | |
| `amount_tsh` | PositiveInteger | = deposit amount |
| `created_at` | datetime | |
| `voided_at` | datetime null | set by a reversal |
| `voided_by` | FK User null, SET_NULL | |
| `void_reason` | char(300) blank | |

Tenant credit total = sum of `amount_tsh` where `voided_at IS NULL`. Phase 5 adds consumption.

## `deposits.DepositSettings` (singleton, pk=1, `current()`)
| Field | Default |
|---|---|
| `amount_tsh` | 5000 |
| `payment_window_minutes` | 10 |

Same pattern as `ViewingSettings`: `save()` forces pk=1, `current()` is `get_or_create(pk=1)`.

## Changed: `viewings.NotificationLog`
`kind` choices + `payment_failed`, `refunded`, `forfeited`, `credited` (all ≤ 15 characters; no column change).

## Derived (not stored)
- **Hold live**: `booking.status == awaiting_payment and booking.hold_expires_at > now`.
- **Tenant deposit label**: `refund_pending | refund_failed → refund_in_progress`; other statuses map 1:1.
- **Masked payer phone**: `"•••• " + last 3 digits`.
- **Cancel rule shown to tenant**: held and `can_cancel` → "cancel now for a full refund"; held and past the cut-off → "attend to get it back; a no-show loses it".
