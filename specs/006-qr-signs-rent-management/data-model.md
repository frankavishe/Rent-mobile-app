# Data Model: Phase 6 additions

Money is `PositiveIntegerField` TSh. Times are timezone-aware and dates are Dar es Salaam calendar dates. "Staff" fields are FKs to `accounts.User`, null, with `on_delete=PROTECT`.

## signs.GateSign
| Field | Type | Notes |
|---|---|---|
| listing | FK `listings.Listing`, PROTECT, related `signs` | must be `verified` at creation |
| code | Char(8), unique | R1 alphabet, uppercase |
| status | `active` \| `revoked` | default `active` |
| scan_count | PositiveInteger, default 0 | updated with `F()` |
| last_scan_at | DateTime, null | |
| created_at / created_by | DateTime / staff | |
| revoked_at / revoked_by / revoke_reason | DateTime null / staff / Char(300) | reason required to revoke |

Constraints: `UniqueConstraint(fields=["listing"], condition=Q(status="active"), name="one_active_sign_per_listing")`.
Derived: `link` = `PUBLIC_BASE_URL + "/s/" + code`; `display_code` = `ABCD-EFGH`.
States: `active → revoked` (final). Reissue = revoke + create in one transaction.

## signs.SignScan
| Field | Type | Notes |
|---|---|---|
| sign | FK GateSign, CASCADE, related `scans` | |
| at | DateTime, auto_now_add, indexed | |
| via | `web` \| `app` | |

No personal data (R4).

## rent.ManagementSettings (single row, `get()` like `DealSettings`)
| Field | Type | Default | Validation |
|---|---|---|---|
| fee_percent | PositiveSmallInteger | 5 | 1–20 |
| reminder_offsets | JSON list[int] | `[-3, 0, 3, 7]` | sorted, unique, −14…30 |
| landlord_notice_days | PositiveSmallInteger | 7 | 1–60 |
| horizon_months | PositiveSmallInteger | 2 | 1–12 (open-ended schedules) |

## rent.ManagedTenancy
| Field | Type | Notes |
|---|---|---|
| deal | OneToOne `deals.Deal`, PROTECT, related `management` | deal must be `closed` |
| status | `pending_confirmation` \| `active` \| `paused` \| `ended` | |
| fee_percent | PositiveSmallInteger | snapshot from settings at start (FR-014) |
| rent_tsh | PositiveInteger | snapshot of `deal.rent_tsh` |
| first_due_date | Date | default move-in + advance months (R7) |
| end_date | Date, null | optional |
| started_by / created_at | staff / DateTime | |
| code_sent_at / confirmed_at / confirmed_by | DateTime null / DateTime null / staff | landlord agreement (R8) |
| paused_at / paused_by / pause_reason | | last pause |
| resumed_at / resumed_by / resume_reason | | last resume |
| ended_at / ended_by / end_reason / cancelled_open_months | … / Bool | |

`OneToOne` means one tenancy per deal. Re-enrolling after `ended` is not supported in this phase: a new deal is needed.
Transitions (all in `rent.services`):
- `pending_confirmation → active` (confirm_management, correct code)
- `pending_confirmation → ended` (staff abandon)
- `active → paused` (pause, reason) / `paused → active` (resume)
- `active|paused → ended` (end, reason, cancel_open_months flag)

## rent.RentMonth
| Field | Type | Notes |
|---|---|---|
| tenancy | FK ManagedTenancy, CASCADE, related `months` | |
| period_index | PositiveSmallInteger | unique with tenancy |
| due_date | Date, indexed | R7 |
| amount_tsh | PositiveInteger (≥1) | = tenancy.rent_tsh |
| status | `open` \| `paid` \| `paid_outside` \| `cancelled` | |
| paid_at / method | DateTime null / `mpesa\|airtel\|mixx\|bank\|outside` | |
| fee_tsh / landlord_tsh | PositiveInteger null | set on platform payment; fee + landlord = amount |
| outside_note / outside_by | Char(300) / staff | required for `paid_outside` |
| cancelled_at / cancelled_by | | |
| reminders_sent | JSON list[int], default [] | offsets already handled (R11) |
| landlord_notice_sent_at | DateTime null | once (clarified) |

Display status (serializer, not stored): an open month is shown as `upcoming` if today < due − 3 days, `due` if today ≤ due, and `overdue` if today > due. `days_late` = max(0, today − due).
Schedule horizon (R7): open-ended tenancies get months up to `max(today, first_due_date) + horizon_months`, so a first due date far ahead still shows its first months.
Transitions: `open → paid` (apply_result), `open → paid_outside` (staff), `open → cancelled` (end with cancel, staff). All final.

## rent.RentPayment
The fields mirror `deals.DealPayment`.

| Field | Type | Notes |
|---|---|---|
| month | FK RentMonth, CASCADE, related `payments` | |
| direction | `collect` \| `refund` | |
| method | `mpesa` \| `airtel` \| `mixx` \| `bank` | refund uses the collect's method |
| payer_phone | Char(16) | E.164 |
| bank_reference | Char(32) | `RM-<month>-<4>` |
| request_id | UUID unique | |
| provider_ref | Char(64) | |
| amount_tsh / received_amount_tsh | PositiveInteger / null | |
| status | `pending` \| `succeeded` \| `failed` \| `closed` \| `manual` | `closed`: a pending collect replaced by a new one (a late success on it is refunded); `manual`: a bank refund staff completed by hand |
| error / duplicate_results | Char(300) / PositiveSmallInteger | |
| refund_of | FK self, null | for refunds |
| created_at / resolved_at | | |

The gateway adapter properties are `provider` (= method) and `phone` (= payer_phone).

## rent.RentPayout / rent.RentPayoutAttempt
- `RentPayout`: `month` (OneToOne RentMonth, related `payout`), `amount_tsh` (= month.landlord_tsh), `status` `needs_details|pending|paid_out|failed`, `created_at`.
- `RentPayoutAttempt`: `payout` FK, plus the same fields as `deals.PayoutAttempt`: `request_id`, `amount_tsh`, `destination_*`, `provider_ref`, `status` `pending|succeeded|failed`, `error`, `duplicate_results`, `created_at`, `resolved_at`, `created_by`.
- Invariant: at most one `succeeded` attempt per payout. A retry is allowed only when the payout is `failed` or `needs_details`.

## Changes to existing models
- `accounts.OtpCode.Purpose`: + `MANAGEMENT = "management"`. `purpose` max_length 10 already fits.
- `viewings.NotificationLog.Kind`: + `rent_started`, `rent_reminder`, `rent_paid`, `rent_overdue`, `rent_payout`, `rent_refunded`, `rent_paused`, `rent_resumed`, `rent_ended`.
- No changes to `Listing`, `Deal` or `Landlord`.
