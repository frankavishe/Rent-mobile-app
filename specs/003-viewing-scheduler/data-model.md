# Data Model: Viewing Scheduler + Notifications

New app `viewings` (backend). Times are stored timezone-aware (UTC in the database) and interpreted in `Africa/Dar_es_Salaam`.

## Changed: `listings.Landlord` (private)
| Field | Type | Notes |
|---|---|---|
| `channel` | char(10), choices `sms`, `whatsapp`, default `sms` | Landlord's preferred alert channel |
| `language` | char(2), choices `sw`, `en`, default `sw` | Landlord's alert language |
| `caretaker_channel` | same as `channel` | Used when `caretaker_phone` is set |
| `caretaker_language` | same as `language` | |

## `VisitingWindow`
| Field | Type | Notes |
|---|---|---|
| `listing` | FK Listing, CASCADE, related `visiting_windows` | |
| `weekday` | small int 0–6 (Mon=0) | choices with names |
| `start_time`, `end_time` | time | local time; `start_time < end_time`, checked in `clean()` |

Windows on the same weekday may not overlap (`clean()` via the admin inline formset). Ordered by weekday, start_time.

## `BlockedDate`
| Field | Type | Notes |
|---|---|---|
| `listing` | FK Listing, CASCADE, related `blocked_dates` | |
| `date` | date | unique together with listing |
| `note` | char(200), blank | staff only |

## `ViewingBooking`
| Field | Type | Notes |
|---|---|---|
| `tenant` | FK User, PROTECT, related `viewing_bookings` | |
| `listing` | FK Listing, PROTECT, related `viewing_bookings` | |
| `starts_at`, `ends_at` | datetime | `ends_at = starts_at + slot length` at booking time |
| `status` | char(20), indexed | see states below |
| `cancelled_at` | datetime null | |
| `cancelled_by` | FK User null, SET_NULL, related `+` | tenant or staff |
| `cancel_reason` | char(300) blank | staff reason; never sent to the tenant API |
| `marked_at` | datetime null | when attended/no-show was set |
| `marked_by` | FK User null, SET_NULL, related `+` | |
| `reminder_sent_at` | datetime null | claimed once by the reminder job |
| `created_at`, `updated_at` | auto | |

Constraints and indexes:
- `UniqueConstraint(listing, starts_at, condition=Q(status="confirmed"), name="one_confirmed_booking_per_slot")`
- Index on `(tenant, status, starts_at)`; index on `(status, starts_at)` for the reminder job.

### States
```
confirmed ──tenant cancels (≥ cut-off before start)──▶ cancelled_tenant
confirmed ──staff cancels (reason)───────────────────▶ cancelled_staff
confirmed ──staff, after start────────────────────────▶ attended | no_show
```
Terminal: `cancelled_tenant`, `cancelled_staff`, `attended`, `no_show`. Only `services.py` changes the status.

Booking rules, checked in `create_booking`:
- The listing is in `Listing.verified`.
- `tenant.full_name` is not blank → `name_required`.
- `starts_at` is one of the listing's current free slots (in a window, not blocked, ≥ min notice, ≤ horizon) → `slot_unavailable`.
- No confirmed booking already holds this slot → `slot_taken` (backstopped by the constraint).
- The tenant has no confirmed booking overlapping `[starts_at, ends_at)` → `overlapping_booking`.
- The tenant has no upcoming confirmed booking on the same listing → `listing_already_booked`.
- The tenant's upcoming confirmed bookings are fewer than `max_upcoming` → `too_many_bookings`.

## `NotificationLog`
| Field | Type | Notes |
|---|---|---|
| `booking` | FK ViewingBooking, CASCADE, related `notifications` | |
| `kind` | char(15): `alert`, `confirmation`, `reminder`, `cancellation` | |
| `recipient_role` | char(10): `landlord`, `caretaker`, `tenant` | |
| `channel` | char(10): `sms`, `whatsapp` | |
| `phone` | char(16) | E.164, or raw if it failed to normalise; staff only |
| `language` | char(2) | |
| `body` | text | the exact text sent (lets staff resend) |
| `ok` | bool | |
| `error` | char(300) blank | |
| `created_at` | datetime | |

Resend creates a new log row with the same kind, recipient, channel and body.

## `ViewingSettings` (singleton, pk=1, `current()`)
| Field | Default |
|---|---|
| `slot_minutes` | 30 |
| `min_notice_minutes` | 120 |
| `horizon_days` | 14 |
| `max_upcoming` | 3 |
| `reminder_lead_minutes` | 120 |
| `cancel_cutoff_minutes` | 60 |

## Derived (not stored)
- **Free slot**: `{starts_at, ends_at}` as produced by `services.free_slots(listing, from_date, to_date, now)`.
- **Location revealed**: `status == confirmed and localdate(starts_at) == localdate(now)`.
- **Can cancel**: `status == confirmed and now <= starts_at - cancel_cutoff`.
