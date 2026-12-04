# Feature Specification: Viewing Scheduler + Notifications

**Feature Branch**: `003-viewing-scheduler`

**Created**: 2026-12-04

**Status**: Draft

## Clarifications

### Session 2026-12-04

- Q: Should a confirmed booking reveal the exact location to that tenant? → A: Only on the day of the viewing, while the booking is still confirmed: the pin shows in My viewings and the reminder includes a map link. Before that the tenant sees neighbourhood and landmark only.

**Input**: User description: "Phase 3 – Viewing scheduler + notifications. A logged-in tenant can book an in-person viewing of a verified listing by picking a slot. Staff set each listing's weekly visiting windows (and blocked dates) in Django admin, and the windows are split into bookable slots in Africa/Dar_es_Salaam time. A slot can't be double-booked, and a tenant can't hold overlapping bookings. When a booking is made, the landlord, or an optional on-site caretaker/mlinzi contact stored privately on the listing, gets an automated SMS and/or WhatsApp alert with the tenant's verified name and arrival time, in Swahili or English. The alert goes through a messaging gateway interface with console and in-memory fakes. The tenant gets a confirmation and a reminder before the viewing. Tenants can see and cancel their upcoming and past viewings in the app ("My viewings"), and cancelling notifies the landlord. Staff see bookings in admin and can cancel them or mark them attended or no-show. Privacy: the landlord's and caretaker's phone numbers and the exact location are never exposed to tenants. Masked call relay and the refundable deposit are deferred to later phases. Mobile: a "Book a viewing" action on listing detail (login required), a slot picker, the My viewings screen, and en and sw strings."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Tenant books a viewing slot (Priority: P1)

A tenant who has watched a listing's verified walkthrough video and wants to see the room in person taps "Book a viewing" on the listing detail screen. They see the next available days and, for each day, the free time slots. They pick one, confirm, and get an on-screen and SMS confirmation with the date, time and the listing's neighbourhood/landmark.

**Why this priority**: This is the core of the phase. It replaces the street dalali's paid viewing visit with a free, scheduled one, and it is the step every later phase (deposit, deal closing) builds on.

**Independent Test**: With a verified listing that has visiting windows set by staff, log in as a tenant, open the listing, book a slot, and confirm that the booking exists as "Confirmed", the slot no longer shows as free to any other tenant, and the tenant received a confirmation message.

**Acceptance Scenarios**:

1. **Given** a logged-in tenant on a verified listing that has visiting windows, **When** they tap "Book a viewing", **Then** they see the bookable days within the booking horizon and the free slots for the selected day, shown in Dar es Salaam local time.
2. **Given** a logged-out user, **When** they tap "Book a viewing", **Then** they are asked to log in and, after logging in, return to the slot picker for the same listing.
3. **Given** a tenant whose profile has no name, **When** they try to confirm a booking, **Then** they are asked to enter their full name first, because the landlord's alert must name who is coming.
4. **Given** a tenant picks a free slot, **When** they confirm, **Then** the booking is created as "Confirmed" and they see a bilingual confirmation with date, time, neighbourhood and landmark, and receive the same as an SMS.
5. **Given** two tenants try to book the same slot at nearly the same moment, **When** both confirm, **Then** exactly one booking succeeds and the other tenant is told the slot was just taken and is shown the refreshed free slots.
6. **Given** a tenant already holds a booking that overlaps the chosen time (on any listing), **When** they try to confirm, **Then** the booking is refused with a clear message.
7. **Given** a listing with no visiting windows, or with every slot in the horizon taken or blocked, **When** the tenant opens the slot picker, **Then** they see a bilingual "no viewing times available" message and no booking can be made.
8. **Given** a listing that is not verified (draft or rented), **When** anyone tries to book it, **Then** the request is refused as not found.

---

### User Story 2 - Landlord or caretaker is alerted (Priority: P1)

As soon as a tenant books, the person who will open the door, the listing's on-site caretaker/mlinzi if one is recorded, otherwise the landlord, gets an automated message on their preferred channel (SMS or WhatsApp) in their language: which room, the tenant's name, the date and arrival time, and that the tenant was verified by phone through Digital Dalali. They get another message if the viewing is cancelled. The landlord does not need the app.

**Why this priority**: Without the alert, a booking is just a note in the app. The source-of-truth promise is that busy, non-tech-savvy landlords get vetted visitors with zero effort.

**Independent Test**: With the in-memory message gateway, book a slot on a listing whose landlord has a caretaker contact and confirm that one message was sent to the caretaker (not the landlord) containing the tenant's name and the slot time in the recipient's language, and that no message reveals the tenant's phone number.

**Acceptance Scenarios**:

1. **Given** a listing with a caretaker contact, **When** a booking is confirmed, **Then** the caretaker receives the alert and the landlord does not.
2. **Given** a listing with no caretaker contact, **When** a booking is confirmed, **Then** the landlord receives the alert.
3. **Given** the recipient's preferred channel is WhatsApp, **When** the alert is sent, **Then** it goes through the WhatsApp channel; otherwise it goes by SMS.
4. **Given** the recipient's language is English, **When** the alert is sent, **Then** it is in English; otherwise it is in Swahili (the default).
5. **Given** the alert content, **When** it is inspected, **Then** it contains the tenant's name, the listing title/landmark, and the date and arrival time, and does not contain the tenant's phone number.
6. **Given** the message provider fails to send, **When** the booking is confirmed, **Then** the booking still stands, the failure is recorded against the booking, and staff can see it and resend from the back-office.
7. **Given** a confirmed booking is cancelled by the tenant or by staff, **When** the cancellation is saved, **Then** the same recipient gets a cancellation message.

---

### User Story 3 - Tenant manages "My viewings" (Priority: P2)

A tenant opens "My viewings" and sees their upcoming viewings first (soonest first) and then past ones, each with the listing, date, time and status. They can open the listing from a viewing, and cancel an upcoming viewing they can no longer make. They get a reminder message before each upcoming viewing.

**Why this priority**: Cancelling frees the slot for others and tells the landlord not to wait, which protects landlord trust. The reminder cuts no-shows before the Phase 4 deposit exists.

**Independent Test**: Book two slots as a tenant, open My viewings and see both, cancel one, and confirm that its status is "Cancelled", its slot is free again for other tenants, and the landlord/caretaker got a cancellation message.

**Acceptance Scenarios**:

1. **Given** a tenant with bookings, **When** they open My viewings, **Then** they see "Upcoming" (soonest first) and "Past" (most recent first) sections with listing title, neighbourhood, date, time and status (Confirmed, Cancelled, Attended, No-show).
2. **Given** an upcoming confirmed viewing more than the cancellation cut-off away, **When** the tenant cancels and confirms the prompt, **Then** the status becomes "Cancelled", the slot becomes free, and the landlord/caretaker is notified.
3. **Given** an upcoming viewing inside the cancellation cut-off, **When** the tenant looks at it, **Then** the cancel action is not offered and the screen explains that late changes go through support.
4. **Given** an upcoming confirmed viewing, **When** the reminder time is reached, **Then** the tenant receives exactly one reminder message with a map link to the exact location, and no reminder is sent for cancelled viewings.
5. **Given** a confirmed viewing today, **When** the tenant opens it in My viewings, **Then** they see the exact location on a map; for a viewing on a later day, or one that is cancelled, they see only neighbourhood and landmark.
6. **Given** a tenant who is not logged in, **When** they open My viewings, **Then** they are asked to log in.
7. **Given** another tenant's booking, **When** a tenant tries to view or cancel it, **Then** they are refused.

---

### User Story 4 - Staff set visiting windows and oversee bookings (Priority: P2)

Staff, in the back-office, set each listing's weekly visiting windows (e.g. Monday–Saturday 09:00–12:00 and 15:00–18:00) and block specific dates (e.g. a public holiday or the caretaker's day off). They see all bookings with filters by date, listing and status, can cancel a booking (with the landlord and tenant notified), mark past bookings "Attended" or "No-show", see whether alerts were delivered, and resend a failed alert. They can record the caretaker's contact and each contact's preferred channel and language.

**Why this priority**: Landlords don't use the app, so staff are how availability gets in. Attended/no-show records are the evidence the Phase 4 deposit rules will need.

**Independent Test**: In the back-office, add windows and one blocked date to a listing, then confirm the tenant slot picker shows slots only inside those windows and none on the blocked date; cancel a booking and mark another as no-show and confirm the statuses and notifications.

**Acceptance Scenarios**:

1. **Given** staff add a weekly window to a listing, **When** a tenant opens the slot picker, **Then** slots of the standard length appear inside that window on that weekday only.
2. **Given** staff block a date, **When** a tenant opens the slot picker, **Then** no slots are offered on that date, and existing bookings on that date are listed for staff to handle (they are not silently cancelled).
3. **Given** staff edit or remove a window, **When** they save, **Then** existing confirmed bookings are kept and only future free slots change.
4. **Given** a confirmed booking, **When** staff cancel it with a reason, **Then** the status becomes "Cancelled by staff", and both the tenant and the landlord/caretaker are notified.
5. **Given** a booking whose time has passed, **When** staff mark it "Attended" or "No-show", **Then** the status is saved with who marked it and when; a booking in the future cannot be marked either way.
6. **Given** a listing is marked rented or unpublished, **When** it has upcoming confirmed bookings, **Then** staff are warned and the bookings stay until staff cancel them, which notifies the tenants.

---

### Edge Cases

- A slot in the past, or starting sooner than the minimum notice, is never offered and is refused if submitted directly.
- A slot outside the listing's windows, on a blocked date, or beyond the booking horizon is refused if submitted directly.
- A tenant who already holds the maximum number of upcoming bookings is told to cancel one before booking another.
- A tenant books the same listing twice for different upcoming slots: refused; they must cancel or wait until the first viewing has passed.
- A staff member or scout account books a viewing: allowed like any logged-in user (they are also people looking for rooms), but scouts and staff gain no extra visibility.
- The listing becomes rented between the tenant opening the picker and confirming: booking refused as not found.
- The landlord's or caretaker's stored phone is invalid or missing: booking still succeeds, the alert is recorded as failed and shows in the staff failed-alerts view.
- Daylight saving does not apply in Tanzania, but all times are stored and compared unambiguously and shown in Dar es Salaam time regardless of the phone's timezone setting.
- Reminder job runs late or twice: each booking gets at most one reminder, and no reminder is sent after the viewing has started.
- A tenant's session expires while on the slot picker: they are sent to log in and back, and the slot is re-checked on confirm.

## Requirements *(mandatory)*

### Functional Requirements

**Availability**

- **FR-001**: Staff MUST be able to define, per listing, any number of weekly visiting windows, each with a weekday, start time and end time, in Dar es Salaam local time.
- **FR-002**: Staff MUST be able to block specific dates per listing; blocked dates offer no slots.
- **FR-003**: The system MUST split each window into consecutive slots of a standard length (default 30 minutes) and offer only slots that start at least the minimum notice ahead (default 2 hours) and no further ahead than the booking horizon (default 14 days).
- **FR-004**: The system MUST let anyone list the free slots of a verified listing for a date range within the horizon; drafts and rented listings MUST return not found.

**Booking**

- **FR-005**: Only logged-in users with a non-empty full name MUST be able to book; the app MUST let a tenant add their name inline when it is missing.
- **FR-006**: A slot MUST hold at most one confirmed booking; concurrent attempts on the same slot MUST result in exactly one success.
- **FR-007**: A tenant MUST NOT hold two confirmed bookings whose times overlap, MUST NOT hold more than one upcoming confirmed booking for the same listing, and MUST NOT hold more than the maximum upcoming bookings (default 3).
- **FR-008**: A booking MUST record the tenant, the listing, the slot start and end, the status, and timestamps for creation and each status change.
- **FR-009**: Booking statuses MUST be: Confirmed, Cancelled by tenant, Cancelled by staff, Attended, No-show. Every status change MUST go through a single set of business rules shared by the tenant app and the back-office.
- **FR-010**: Bookings are confirmed immediately on creation (no landlord approval step), because availability is set by staff on the landlord's behalf.

**Notifications**

- **FR-011**: All outbound messages MUST go through a messaging gateway with an SMS channel and a WhatsApp channel, each with a console fake for development and an in-memory fake for tests; real providers are configured by environment only.
- **FR-012**: On confirmation, the system MUST alert the listing's caretaker contact if one is recorded, otherwise the landlord, on that contact's preferred channel (default SMS) and language (default Swahili). The alert MUST include the tenant's full name, listing title and landmark, date and arrival time, and a note that the tenant is phone-verified; it MUST NOT include the tenant's phone number.
- **FR-013**: On confirmation, the tenant MUST receive a confirmation SMS in their preferred language with the listing title, neighbourhood, landmark, date and time.
- **FR-014**: The tenant MUST receive one reminder before each confirmed viewing (default 2 hours before); cancelled or past bookings MUST NOT get reminders, and no booking may get more than one.
- **FR-015**: On cancellation (by tenant or staff), the alert recipient from FR-012 MUST be notified; on staff cancellation the tenant MUST be notified too.
- **FR-016**: Every message attempt MUST be logged against its booking with recipient role (not shown to tenants), channel, kind (alert, confirmation, reminder, cancellation), outcome and time. A failed send MUST NOT undo the booking, and staff MUST be able to resend it.

**Tenant app**

- **FR-017**: The listing detail screen MUST offer "Book a viewing" for verified listings; logged-out users are sent to login and returned to the picker.
- **FR-018**: The slot picker MUST show bookable days and the free slots per day in Dar es Salaam time, and show a clear empty state when none are available.
- **FR-019**: "My viewings" MUST list the tenant's own bookings split into Upcoming and Past, each opening the listing, and MUST be reachable from Settings and from the booking confirmation.
- **FR-020**: A tenant MUST be able to cancel their own confirmed booking until the cancellation cut-off (default 1 hour before start); after that the app explains that late changes go through support.
- **FR-021**: Every user-facing string MUST exist in English and Swahili.

**Privacy**

- **FR-022**: No tenant-facing response or screen MUST expose the landlord's or caretaker's name or phone number. The listing's exact location MUST stay hidden from tenants, except that on the calendar day of a viewing (Dar es Salaam time), while that booking is still Confirmed, the booking's own tenant MUST be able to see the exact pin in My viewings, and the reminder message MUST include a map link to it. Once the booking is cancelled or the day ends, it is hidden again.
- **FR-023**: A tenant MUST only see and act on their own bookings; tenant-facing booking responses MUST NOT reveal other tenants' identities, only whether a slot is free.
- **FR-024**: The landlord/caretaker alert MUST NOT include the tenant's phone number; direct contact between the parties is deferred to the masked-contact work of a later phase.

**Back-office**

- **FR-025**: Staff MUST be able to manage windows, blocked dates, caretaker contact and each contact's preferred channel and language in the back-office.
- **FR-026**: Staff MUST be able to list and filter bookings by date, listing and status, see each booking's message log, cancel with a reason, mark past bookings Attended or No-show, and resend failed messages.
- **FR-027**: When a listing with upcoming confirmed bookings is marked rented or unpublished, staff MUST see a warning listing those bookings.

### Key Entities

- **Visiting window**: a weekly recurring time range on one weekday for one listing, in local time.
- **Blocked date**: a calendar date on which a listing offers no viewings, with an optional staff note.
- **Viewing slot**: a derived, fixed-length start/end time inside a window; not stored unless booked.
- **Viewing booking**: one tenant's reservation of one slot on one listing, with status, status history timestamps, who changed it, and an optional staff reason.
- **Notification log entry**: one message attempt tied to a booking: kind, channel, recipient role, language, outcome, provider reference or error, time.
- **Contact preferences** (on the existing private landlord record): preferred channel and language for the landlord and for the caretaker.
- **Scheduling settings**: slot length, minimum notice, horizon, max upcoming bookings per tenant, reminder lead time and cancellation cut-off, editable by staff with the defaults above.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A logged-in tenant with a name on file can go from listing detail to a confirmed booking in under 1 minute and 4 taps or fewer after choosing a day.
- **SC-002**: In a test of 20 simultaneous attempts on the same slot, exactly 1 booking is confirmed and the other 19 get a "slot taken" response.
- **SC-003**: 100% of confirmed bookings have an alert attempt logged for the landlord or caretaker within 1 minute of confirmation, and the tenant's phone number appears in 0 landlord/caretaker messages.
- **SC-004**: 100% of confirmed bookings that are still confirmed at the reminder time get exactly one reminder; 0 reminders go to cancelled bookings.
- **SC-005**: Automated privacy checks find no landlord name or landlord/caretaker phone in any tenant-facing response, and the exact location only in the owning tenant's own confirmed booking on its viewing day.
- **SC-006**: Staff can set a listing's weekly windows and a blocked date in under 2 minutes in the back-office.
- **SC-007**: Every booking-related screen and message is available in both Swahili and English.

## Assumptions

- Defaults (all staff-editable): 30-minute slots, 2-hour minimum notice, 14-day horizon, 3 upcoming bookings per tenant, reminder 2 hours before, cancellation cut-off 1 hour before.
- "Verified profile" in this phase means a phone number confirmed by OTP plus a full name; national-ID (NIDA) verification arrives with deal closing (Phase 5).
- One booking per slot: viewings are one tenant at a time; group viewings are out of scope.
- Landlords and caretakers do not use the app and cannot reply to change a booking; they phone the platform and staff act in the back-office. Two-way SMS/WhatsApp replies are out of scope.
- The tenant's own messages (confirmation, reminder, cancellation) go by SMS; WhatsApp to tenants and in-app push notifications are out of scope for this phase.
- The existing SMS abstraction is generalised into the messaging gateway; login and consent codes keep working unchanged.
- Reminders are sent by a periodic background job; the exact scheduling mechanism is a planning decision.
- Out of scope (later phases): refundable commitment deposit and no-show penalties (Phase 4), masked calls/WhatsApp relay between tenant and landlord, deal closing and lease (Phase 5), QR signs (Phase 6), and real provider integrations unless needed to run the quickstart.
- Depends on Phase 1 (verified listings, phone+OTP login, user preferred language) and Phase 2 (scout-verified listings and the private landlord record with caretaker fields).
