# Data Model: Add-on Services (Phase 7)

Money is `PositiveIntegerField` TSh everywhere. Times are aware datetimes stored in UTC and shown in `Africa/Dar_es_Salaam`. Phones are E.164 (`+255…`). Wallets are `deals.models.WALLETS` (`mpesa|airtel|mixx`). See [research.md](./research.md) for the reasoning behind each rule.

## bills

### BillSettings (single row, `pk=1`, `current()`)
| Field | Type | Rule |
|---|---|---|
| fee_tsh | int | default 500, 0–5,000 |
| luku_min_tsh / luku_max_tsh | int | defaults 1,000 / 500,000; min < max |
| dawasa_min_tsh | int | default 1,000 |
| delivery_retry_minutes | int | default 10, ≥ 1 |

### SavedAccount
| Field | Type | Rule |
|---|---|---|
| user | FK User CASCADE, related `bill_accounts` | |
| kind | `luku|dawasa` | |
| number | char(20) | digits only; LUKU 11–13, DAWASA 6–12 |
| nickname | char(40) | required |
| customer_name | char(120) | last name seen at lookup |
| created_at / updated_at | datetime | |

Unique (`user`, `kind`, `number`). Max 10 per user.

### BillPurchase
| Field | Type | Rule |
|---|---|---|
| user | FK User PROTECT, related `bill_purchases` | |
| kind | `luku|dawasa` | |
| number | char(20) | |
| customer_name | char(120) | from lookup |
| outstanding_tsh | int null | DAWASA only, at lookup |
| amount_tsh | int ≥ 1 | LUKU min–max; DAWASA min–outstanding |
| fee_tsh | int | snapshot of `BillSettings.fee_tsh` |
| total_tsh | int | amount + fee |
| status | see below | indexed |
| token | char(32) | LUKU, staff + owner only |
| units | char(16) | LUKU display |
| receipt | char(40) | DAWASA receipt / LUKU provider ref |
| delivery_attempts | small int | |
| delivery_error | char(300) | |
| refund_due_at | datetime null | set on `delivery_failed` |
| paid_at / delivered_at / refunded_at | datetime null | |
| created_at | datetime | |

Status: `awaiting_payment → payment_failed` (final, tenant may start again on the same purchase) | `paid → delivered` | `paid → delivery_failed → delivered` (staff retry) | `delivery_failed → refund_pending → refunded | refund_failed → refund_pending | refunded (manual)`. A wrong received amount goes `awaiting_payment → refund_pending`. `delivered` and `refund_*` are mutually exclusive (row lock, R3).

### BillPayment
Same shape as `rent.RentPayment` minus bank fields: `purchase` FK CASCADE related `payments`, `direction` collect/refund, `provider` (wallet), `payer_phone`, `request_id` UUID unique, `provider_ref`, `amount_tsh`, `received_amount_tsh`, `status` pending/succeeded/failed/manual, `error`, `duplicate_results`, `created_at`, `resolved_at`, `created_by` (staff, refunds). Constraints: one pending collect per purchase; one pending refund per purchase.

## moving

### MovingSettings (single row)
`commission_percent` (default 10, 0–30), `offer_window_hours` (24, ≥1), `cancel_cutoff_hours` (24), `max_days_ahead` (30), `max_helpers` (4).

### MoverPartner
| Field | Type | Rule |
|---|---|---|
| name | char(120) | |
| phone | char(16) | E.164, normalized in `clean()` |
| sizes | ArrayField(char) | subset of `kirikuu|canter`, ≥1 |
| wallet_provider | wallet | required |
| wallet_phone | char(16) | E.164 |
| active | bool | default True |
| created_at | datetime | |

Staff only. Never in any tenant serializer except `name` and `phone` of the assigned mover once booked.

### MoveRequest
| Field | Type | Rule |
|---|---|---|
| user | FK User PROTECT, related `moves` | |
| size | `kirikuu|canter` | |
| move_date | date | tomorrow … today + `max_days_ahead` (EAT) |
| window | `morning|midday|afternoon` | 08–11 / 11–14 / 14–17 EAT |
| pickup / destination | PointField (4326) | |
| pickup_note / destination_note | char(200) | |
| helpers | small int | 0–`max_helpers` |
| tenant_note | char(300) | optional |
| status | see below | indexed |
| mover | FK MoverPartner PROTECT null | set on quote |
| price_tsh | int null | quote |
| commission_percent | small int null | snapshot at quote |
| commission_tsh / mover_share_tsh | int null | half-up split; sum = price |
| quoted_at / quoted_by | datetime / FK User null | |
| quote_expires_at | datetime null | min(quoted_at + window, window start) |
| booked_at / completed_at / completed_by | | |
| cancelled_at / cancelled_by / cancel_reason | | reason required for staff |
| payout_status | `not_due|pending|paid_out|failed` | |
| created_at / updated_at | | |

Status: `requested → quoted → booked → completed`; `quoted → quote_expired` (tenant may request again: new row); `requested|quoted → cancelled_staff`; `booked → cancelled_tenant` (≥ cutoff before window) or `cancelled_staff`. Staff may re-quote a `quoted` move before it is paid (replaces price/mover/expiry; a pending collect is closed). Final: `completed`, `quote_expired`, `cancelled_*`.

Indexes: (`status`, `move_date`), (`user`, `created_at`).

### MovePayment
As `BillPayment`, FK `move` related `payments`. Collect amount = `price_tsh`.

### MovePayout / MovePayoutAttempt
`MovePayout`: OneToOne `move`, `amount_tsh` (= `mover_share_tsh`), `created_at`. `MovePayoutAttempt`: FK `payout` related `attempts`, `request_id` UUID, `amount_tsh`, `destination_kind="wallet"`, `destination_provider`, `destination_phone` (copied from the mover at send time), `provider_ref`, `status` pending/succeeded/failed, `error`, `duplicate_results`, `created_at`, `resolved_at`, `created_by`. One pending attempt per payout; no new attempt after a succeeded one. Field names match `deals.PayoutAttempt` so `deals.payouts` backends accept it unchanged.

## financing

### FinancingSettings (single row)
`active` (bool, default False), `lender_name` (char 80), `commission_percent` (default 3, 0–10), `decision_timeout_hours` (48), `consent_text_sw`, `consent_text_en` (text with `{lender}` placeholder).

### FinancingApplication
| Field | Type | Rule |
|---|---|---|
| deal | FK deals.Deal PROTECT, related `financing_applications` | |
| user | FK User PROTECT | = deal.tenant |
| ref | UUID unique | `application_ref` sent to the lender |
| lender_name | char(80) | snapshot |
| amount_tsh | int | deal.total_tsh at submit |
| income_band | `lt_300k|300k_700k|700k_1500k|gt_1500k` | |
| income_source | `salaried|business|casual|other` | |
| employer | char(120) | optional |
| consent_text / consent_language / consented_at | text / `sw|en` / datetime | required (R9) |
| commission_percent | small int | snapshot |
| status | see below | indexed |
| lender_ref | char(64) | |
| decision_reason | char(300) | |
| plan_instalments / plan_instalment_tsh / plan_total_tsh | int null | lender's, display only |
| decided_at / accepted_at / funded_at / closed_at | datetime null | |
| decision_duplicates | small int | |
| funding_payment | FK deals.DealPayment null | the lender collect |
| created_at | datetime | |

Status: `sent → approved → accepted → funded`; `sent → declined`; `sent|approved → expired` (no decision in timeout, or deal expired); `sent|approved|accepted → withdrawn` (tenant, deal paid another way, deal cancelled); `accepted → approved` if the lender collect fails or is replaced (tenant may accept again or pay normally). One open (`sent|approved|accepted`) application per deal (partial unique constraint). Final: `funded`, `declined`, `expired`, `withdrawn`.

### ReferralCommission
OneToOne `application`; `amount_tsh` = half-up(`funded amount × commission_percent / 100`); `status` `owed|received|voided`; `received_reference`, `received_at`, `received_by`; `voided_at`; `created_at`.

## Changes to existing tables

| Table | Change |
|---|---|
| `deals_dealpayment` | `method` + `lender`; + `payer_name` char(80) blank (lender name on lender collects and refunds) |
| `viewings_notificationlog` | `booking` nullable; + `subject` char(32); `kind` + `bill_delivered`, `bill_refunded`, `move_quoted`, `move_booked`, `move_job`, `move_cancelled`, `move_expired`, `mover_payout`, `finance_decided`, `finance_funded` |

New signals (no table): `deals.signals.deal_paid(deal, payment)`, `deals.signals.deal_ended(deal, status)` (sent when a deal expires or is cancelled).
