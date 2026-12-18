# Feature Specification: Staff Web (Back-Office Replacing the Django Admin)

**Feature Branch**: `feature/staff-web`

**Created**: 2026-12-18

**Status**: Draft

## Clarifications

### Session 2026-12-18

- Q: What should the first staff web cover? → A: A full replacement. Every back-office screen and action that staff use today is rebuilt in the staff web, and the old admin is retired once parity is proven.
- Q: How do staff sign in? → A: Phone number + one-time SMS code, as in the app, with no passwords. Only people who are already staff members can sign in, and signing in never creates an account.
- Q: How is the work run? → A: As Phase 8 in Spec Kit, after the constitution amendment (v1.1.0) that names the staff web as the staff tool.
- Q: What happens to the old admin during the phase? → A: It stays available only to superusers as a fallback until the parity checklist passes, and is retired after that.

**Input**: User description: "I want the admin to have a Next.js web." Refined in planning: a dedicated staff web that replaces the Django admin entirely, with staff sign-in by phone + OTP limited to existing staff, an audit trail of every staff change, and parity with every admin screen and action across listings, scouting, viewings, deposits, deals, gate signs, rent management, bill pay, moving and financing.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Staff sign in, see what needs attention and publish listings (Priority: P1)

A staff member opens the staff web on a laptop or phone, enters their phone number and the six-digit code they receive by SMS, and lands on a dashboard. The dashboard shows the queues that need attention today: draft listings waiting for verification, scout visits waiting for review, today's viewings, deals waiting for an offer or a landlord signature, failed refunds and payouts, overdue rent, moves waiting for a quote and financing applications waiting for a lender decision. Each count opens the matching filtered list. From Listings they create a listing for a landlord (title, rent, neighbourhood, exact pin on a map, photos, walkthrough video with poster), set its weekly visiting windows and blocked dates, and mark it verified so it appears to tenants. They can also mark a listing rented, unpublish it, or create a QR gate sign for it. They manage neighbourhoods and landlords (including the landlord's payout account) in the same place.

**Why this priority**: Listing creation and verification is the first thing staff do every day, and nothing else in the app works without verified listings. Sign-in and the dashboard are needed by every other story.

**Independent Test**: Seed the demo data. Sign in as the demo staff member with the code from the development SMS log, open the draft-listings queue from the dashboard, add a photo to a draft listing, mark it verified, and confirm that it now appears in the tenant feed and that the change is in the audit log. Try to sign in with a tenant's phone number and confirm the attempt is refused and no account is created.

**Acceptance Scenarios**:

1. **Given** a phone number that belongs to an existing staff member, **When** they request a code and enter it correctly, **Then** they are signed in and see the dashboard.
2. **Given** a phone number that is not a staff member (a tenant, a scout or an unknown number), **When** a code is requested or entered, **Then** sign-in is refused with the same neutral message as a wrong code, no code is sent to a non-staff number and no account is created.
3. **Given** a signed-in staff member, **When** their session expires or they sign out, **Then** every staff page sends them back to sign-in, and the page they were on opens again after they sign in.
4. **Given** the dashboard, **When** a staff member taps a queue count, **Then** they see the matching list, filtered, with a total equal to the count shown.
5. **Given** a draft listing with at least one photo or a video with poster, **When** a staff member marks it verified, **Then** it becomes visible to tenants and records who verified it and when.
6. **Given** a draft listing without media, or a listing that came from a scout visit, **When** a staff member tries to mark it verified, **Then** the action is refused with a clear reason and nothing changes.
7. **Given** a listing form, **When** staff place the exact pin on the map and upload media, **Then** photo thumbnails are shown, a video without a poster is refused, and the exact pin is never shown to tenants.
8. **Given** a verified listing, **When** staff set visiting windows or blocked dates, mark it rented, unpublish it or create a gate sign, **Then** the result matches what the old admin did for the same action.

---

### User Story 2 - Staff run scouting: requests, visit review and scout payouts (Priority: P2)

A staff member opens Landlord requests, assigns new requests to a scout, or closes a request as rejected with a reason. In Scout visits they review a submitted visit: the media, the checklist, the distance from the landlord's pin and any location mismatch, and the landlord's consent (SMS-confirmed or a manual slip photo, which they can open only inside the staff web). They approve the visit, which publishes the listing, or reject it with a reason for the scout, or confirm a manual consent slip. In Scout payouts they mark payouts paid or revert one to pending with a reason, and in Scout settings they change the payout rate.

**Why this priority**: Scouts are the main source of new listings, and every visit waits on staff review before it earns the scout money and reaches tenants.

**Independent Test**: With the seeded assigned request, submit a visit as the demo scout through the API, then in the staff web open it from the dashboard queue, view the consent slip, approve it, and confirm the listing is verified with the scout's details, a payout is pending, and the audit log has the approval.

**Acceptance Scenarios**:

1. **Given** a new landlord request, **When** staff assign it to a scout, **Then** it appears in that scout's assignments; assigning to someone who is not a scout is refused.
2. **Given** a submitted visit, **When** staff approve it, **Then** the listing is published with the scout verification details and a payout is created at the current rate.
3. **Given** a submitted visit, **When** staff reject it without a reason, **Then** the action is refused; with a reason, the scout sees that reason.
4. **Given** a manual consent slip, **When** staff open it, **Then** it is shown only to signed-in staff and has no address that works outside the staff web.
5. **Given** a pending payout, **When** staff mark it paid or revert it with a reason, **Then** its status and the audit log reflect the change.

---

### User Story 3 - Staff manage viewings, deposits and messages (Priority: P3)

A staff member opens Viewing bookings to see upcoming and past viewings. They cancel a booking (the tenant and the landlord or caretaker are told), mark one attended (the deposit is refunded), attended with the tenant taking the room (the deposit becomes rent credit) or a no-show (the deposit is forfeited). In Deposits they retry a failed refund, reverse a forfeit or credit after an appeal (reason required), or record that a listing was not as advertised (refund and flag). In the message log they see every SMS and WhatsApp attempt and resend a failed one. In development, payment attempts can be simulated as approved or declined.

**Why this priority**: Viewings and deposits move tenant money every day, and failed refunds are a direct trust risk.

**Independent Test**: With a seeded held deposit, mark its booking attended in the staff web and confirm the deposit refund starts, the tenant message is logged, and the action is audited. Retry a refund the fake provider failed and confirm it succeeds.

**Acceptance Scenarios**:

1. **Given** a confirmed booking, **When** staff choose any of the four outcomes, **Then** the booking, deposit and messages end in the same state as with the old admin.
2. **Given** a forfeited or credited deposit, **When** staff reverse it, **Then** a reason is required and a refund starts; a credit already reserved by a deal cannot be reversed.
3. **Given** a failed message, **When** staff resend it, **Then** a new attempt is logged and the original stays in the log.
4. **Given** the live payment provider is in use, **When** staff look for "simulate" actions, **Then** none are shown and any attempt to use one is refused.

---

### User Story 4 - Staff close deals: offers, landlord signatures, payouts and refunds (Priority: P4)

A staff member opens a requested deal, checks the snapshot (rent, months, commission, the tenant's rent credit) and issues the offer, which builds the bilingual lease. After the tenant has signed and paid, staff help the landlord sign: they enter the landlord's national ID number, which is checked against the identity service, and the landlord gives them the code sent by SMS to the landlord's own phone. When the landlord has signed, the payout is sent to the landlord's payout account, or the deal is marked as needing payout details. Staff can cancel a deal (what the tenant paid is refunded), send or retry a payout, retry a failed refund, or record a bank or lender refund done by hand with its reference.

**Why this priority**: Deals carry the platform's commission and the largest sums of money, but they depend on viewings and listings that the earlier stories cover.

**Independent Test**: With the seeded offered deal, sign and pay as the demo tenant through the API, then in the staff web collect the landlord signature with the console identity service and the code from the development SMS log, and confirm the listing is rented, the payout is sent and every step is audited.

**Acceptance Scenarios**:

1. **Given** a requested deal on an attended viewing, **When** staff issue the offer, **Then** the tenant sees the offer and lease in the app.
2. **Given** a paid deal, **When** staff enter a national ID number that is not found or whose name does not match, **Then** signing stops with that reason and nothing is signed.
3. **Given** a correct ID and code, **When** the landlord signs, **Then** the deal is signed, the listing is rented, other tenants' upcoming bookings are cancelled with refunds, and the payout is sent or marked as needing details.
4. **Given** a manual refund, **When** staff record it without a reference, **Then** it is refused.
5. **Given** a deal funded by the partner lender, **When** it is cancelled, **Then** staff see that the refund goes to the lender and must record it by hand.

---

### User Story 5 - Staff manage gate signs and rent collection (Priority: P5)

A staff member prints an A4 gate sign with its QR code and display code for a verified listing, revokes a sign, or reissues it with a new code (reason required), and sees how many times each sign was scanned. In Rent management they start management for a closed deal (a code goes to the landlord's own phone), confirm it with that code or resend it, and pause, resume or end a tenancy (optionally cancelling open months). For each rent month they see whether it is upcoming, due, overdue or paid, record a payment made outside the app with a note, retry a landlord payout, and handle failed refunds of rent payments.

**Why this priority**: Gate signs and rent management are newer, optional services that apply to fewer listings than the stories above.

**Independent Test**: In the staff web, print the seeded listing's gate sign and scan its QR code with a phone, then on the seeded managed tenancy record an off-platform payment for the overdue month and confirm the month shows paid outside with no fee and no payout.

**Acceptance Scenarios**:

1. **Given** a verified listing with no active sign, **When** staff create one, **Then** a printable page shows the QR code and display code; a second active sign for the same listing is refused.
2. **Given** an active sign, **When** staff revoke or reissue it without a reason, **Then** it is refused.
3. **Given** a closed deal whose landlord has a payout account, **When** staff start management, **Then** the landlord receives a code; deals that are not eligible are not offered.
4. **Given** an overdue rent month, **When** staff record an off-platform payment without a note, **Then** it is refused.

---

### User Story 6 - Staff run add-on services: bill pay, moving and financing (Priority: P6)

A staff member sees bill purchases, retries a failed delivery, retries a failed refund or records a manual refund. In Moves they send a quote to a tenant's move request using an active partner mover that has the requested truck size, cancel a move with a reason (paid moves are refunded), mark a move completed (which pays the mover's share) and retry a failed mover payout; they manage partner movers. In Financing they see applications and the lender's decisions and mark a referral commission received with the lender's reference.

**Why this priority**: The add-on services are mostly automated and need staff only for exceptions.

**Independent Test**: With the seeded movers, request a move as the demo tenant through the API, send a quote from the staff web, pay it, mark it completed and confirm the mover payout is sent and audited.

**Acceptance Scenarios**:

1. **Given** a requested move, **When** staff send a quote, **Then** only active movers with the requested truck size can be chosen.
2. **Given** a failed bill delivery that has not been refunded yet, **When** staff retry it, **Then** the token or receipt is delivered or the purchase stays failed.
3. **Given** an owed referral commission, **When** staff mark it received without the lender's reference, **Then** it is refused.

---

### User Story 7 - Staff manage settings, people and the audit trail (Priority: P7)

A staff member with the right permission changes the platform settings (deposit amount and payment window, viewing slot length and notice, deal commission and windows, scout payout rate, rent management fee and reminders, bill fees and limits, moving commission and windows, financing lender and consent texts). They manage users (role, staff access) and read the one-time-code log. Anyone with staff access can read the audit trail, filtered by person, object or action.

**Why this priority**: Settings change rarely and users are added rarely, but these screens are needed before the old admin can be retired.

**Independent Test**: Change the deposit amount in the staff web, book a viewing as a tenant and confirm the new amount is charged; then find the change in the audit trail with the old and new values.

**Acceptance Scenarios**:

1. **Given** a settings page, **When** staff enter a value outside the allowed range (for example a deal commission outside 25–30 % or outside TSh 20,000–50,000), **Then** it is refused with the allowed range.
2. **Given** a user, **When** staff remove their scout role, **Then** their open assignments return to unassigned, as today.
3. **Given** the audit trail, **When** staff filter by an object, **Then** they see every staff change to it in time order with who made it and the reason given.

---

### Edge Cases

- A phone number that is not staff: requesting or entering a code gives the same neutral refusal as a wrong code, so the staff web does not reveal who is staff. Rate limits for codes apply as in the app.
- A staff member loses staff access while signed in: their next action is refused and they are signed out.
- A session expires in the middle of a form: the entered values are not lost before the staff member is sent to sign in again.
- Two staff act on the same object at once (for example both approve the same visit, or one cancels a deal while the other sends its payout): one action succeeds, the other is refused with the object's current state, and money moves at most once.
- A refused action (verify a scout-sourced listing, retry a refund that has not failed, start management on an ineligible deal): the reason given by the rules is shown, and nothing changes.
- An action that needs a reason or reference is submitted without one: it is refused before anything changes.
- "Simulate" actions with a live provider: hidden and refused.
- Private material (consent slips, the full national ID number on signatures, landlord phone numbers and exact pins) is visible only inside the staff web to signed-in staff, never through a shareable address, and never appears in anything a tenant can see.
- A list with thousands of rows (messages, payment attempts): lists are paged and searchable, and open in a few seconds on mobile data.
- A payment result arrives while staff look at the object: the page shows the new state after refresh, and an action based on the old state is refused.

## Requirements *(mandatory)*

### Functional Requirements

**Access and sessions**

- **FR-001**: The staff web MUST be usable only by signed-in staff members; every staff page and every staff data request MUST be refused for anyone else, including tenants and scouts.
- **FR-002**: Staff MUST sign in with their phone number and a one-time code sent by SMS; there MUST be no passwords.
- **FR-003**: Sign-in MUST accept only phone numbers of existing staff members, MUST give non-staff numbers the same refusal as a wrong code, MUST NOT send a code to a non-staff number, and MUST NEVER create an account.
- **FR-004**: Staff sign-in codes MUST be usable only for staff sign-in, and app sign-in codes MUST NOT sign anyone in to the staff web.
- **FR-005**: Staff sessions MUST expire after a period of inactivity and MUST be ended at once when a person loses staff access; staff MUST be able to sign out.
- **FR-006**: Session credentials MUST NOT be readable by scripts running in the staff web's pages.

**Audit**

- **FR-007**: Every change made through the staff web MUST be recorded with who made it, what was done, which object, the reason or reference given (if any) and when.
- **FR-008**: The audit trail MUST be read-only and filterable by person, object type, object and action.

**Parity with the old admin**

- **FR-009**: Every list in the staff web MUST support paging, search and the filters the old admin offered for the same records.
- **FR-010**: Every action MUST apply the same rules as the existing back-office action of the same name. The staff web MUST NOT add, remove or change a business rule, and MUST show the rule's reason when an action is refused.
- **FR-011**: Actions that need a reason, note or reference (closing a request, rejecting a visit, reverting a payout, reversing a deposit, not-as-advertised, cancelling a deal or move, manual refunds, revoking or reissuing a sign, ending management, off-platform rent payment, marking a commission received) MUST be refused without one.
- **FR-012**: The staff web MUST cover every record and action in this inventory:
  - Dashboard: counts and links for the queues in User Story 1.
  - People: users (role, staff access), one-time-code log (read-only).
  - Listings: neighbourhoods; landlords with payout account and caretaker; listings with create and edit, exact pin, photo and video + poster upload, visiting windows, blocked dates; mark verified, mark rented, unpublish, create gate sign; favourites (read-only).
  - Scouting: landlord requests (assign, close as rejected); visits (approve, reject, confirm consent slip, view slip); payouts (mark paid, revert); scout settings.
  - Viewings: bookings (cancel, attended, attended taking the room, no-show); message log (resend); viewing settings.
  - Deposits: deposits (retry refund, reverse, not as advertised); payment attempts (simulate approve or decline in development); deposit settings.
  - Deals: deals (issue offer, landlord signature, cancel, send payout); deal payments (simulate in development, mark refunded manually, retry refund); payout attempts (retry, simulate in development); deal settings.
  - Gate signs: list with scan counts; revoke, reissue, print.
  - Rent: tenancies (start, confirm code, resend code, pause, resume, end with or without cancelling open months); months (overdue and needs-payout-details filters, record off-platform payment, retry payout); payments (simulate in development, retry refund, mark refunded manually); payouts and payout attempts (retry, simulate in development); management settings.
  - Bill pay: purchases (retry delivery, retry refund, record manual refund, simulate in development); saved accounts (read-only); bill settings.
  - Moving: moves (send quote, cancel, mark completed, retry mover payout, simulate in development); payout attempts (retry, simulate in development); partner movers; moving settings.
  - Financing: applications (read-only, with the stored consent); referral commissions (mark received); financing settings.
- **FR-013**: "Simulate" actions MUST be shown and accepted only while the development (fake) payment, payout and lender providers are in use.
- **FR-014**: The landlord signature MUST check the national ID with the identity service and then a code sent to the landlord's own phone, never the caretaker's.
- **FR-015**: Gate signs MUST be printable on A4 with a QR code that scanners read reliably and the human-readable display code.

**Privacy and safety**

- **FR-016**: Landlord details, exact pins, consent slips and full national ID numbers MAY be shown to signed-in staff and MUST NOT be reachable without a staff session, including by copying an address out of the staff web.
- **FR-017**: Nothing in this phase MAY change what tenants or scouts can see in the app; all tenant-facing privacy rules stay as they are.
- **FR-018**: When two staff act on the same object, actions that move money MUST take effect at most once, and the second action MUST be refused with the current state.

**Experience**

- **FR-019**: The staff web MUST be available in English and Swahili, with every staff-facing text in both.
- **FR-020**: The staff web MUST be usable on a phone-sized screen as well as on a desktop.
- **FR-021**: Money MUST be shown as whole Tanzanian shillings and times in East Africa Time.

**Transition**

- **FR-022**: While this phase is in progress, the old admin MUST remain available only to superusers as a fallback.
- **FR-023**: The old admin MUST be retired only after a parity checklist confirms every item of FR-012 works in the staff web.

### Key Entities

- **Staff member**: an existing user with staff access, identified by phone number. Has a role, may be a superuser, and may lose staff access at any time.
- **Staff session**: a signed-in period for one staff member, ending on sign-out, expiry or loss of staff access.
- **Staff action (audit entry)**: one change made through the staff web: who, the action, the object type and id, the reason or reference, a short before/after summary for settings and edits, and the time. Never edited or deleted.
- **Existing records**: all listings, scouting, viewing, deposit, deal, sign, rent, bill, moving and financing records from Phases 1–7. This phase adds no new business records.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100 % of the records and actions in FR-012 can be done in the staff web, confirmed by the parity checklist, before the old admin is retired.
- **SC-002**: 0 staff pages or staff data requests return data to anyone who is not a signed-in staff member (checked for anonymous visitors, tenants and scouts).
- **SC-003**: 100 % of staff changes appear in the audit trail with who, what, which object and when.
- **SC-004**: A staff member can sign in in under 1 minute and verify a draft listing that already has media in under 2 minutes from the dashboard.
- **SC-005**: A staff member can collect a landlord signature and send the payout for a paid deal in under 5 minutes.
- **SC-006**: Lists and dashboards open in under 3 seconds on a typical Dar es Salaam mobile data connection.
- **SC-007**: Every staff walk-through step in the Phase 2–7 quickstarts that used the old admin passes when done in the staff web.
- **SC-008**: 0 duplicate payouts or refunds occur when two staff act on the same object at once.

## Assumptions

- Staff use a modern browser on a laptop or an Android phone, with mobile data that can be slow.
- The demo seed gets a staff member with a phone number so the walk-throughs can sign in; the code arrives in the development SMS log.
- Existing business rules, messages and provider fakes from Phases 1–7 are reused unchanged; this phase changes only how staff reach them.
- Settings pages are open to every staff member, as in the old admin today; finer permissions per staff member are not part of this phase.
- English is the default staff language; Swahili is fully supported.
- The audit trail starts with this phase; earlier changes made in the old admin stay in its own history.

## Out of Scope

- A web app for tenants, landlords or scouts.
- New business rules, new services or new notifications.
- Real provider integrations (SMS, payments, identity, bill pay, lender) beyond the existing fakes and interfaces.
- Fine-grained per-person staff permissions, two-person approval of payouts, and reporting beyond the dashboard counts.
- Bulk import of listings.
