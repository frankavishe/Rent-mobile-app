# Feature Specification: Landlord Request + Scout Mode

**Feature Branch**: `002-landlord-request-scout-mode`

**Created**: 2026-12-04

**Status**: Draft

**Input**: User description: "Phase 2 — Landlord request + Scout Mode (see docs/roadmap.md row 2, docs/source-of-truth.md §1A). One-tap 'Nina Chumba / Nyumba' request (location pin + phone), role-gated Scout Mode in the same app, staff assignment of requests to scouts, GPS-locked live video capture, LUKU/DAWASA checklist producing a draft listing, landlord consent by SMS code, staff approval that verifies the listing, and a per-listing scout payout ledger with a scout earnings screen. No real payouts, viewing scheduler, masked calls, WhatsApp bot, deposits or QR signs."

## Clarifications

### Session 2026-12-04

- Q: If the landlord's phone can't receive the SMS consent code, how should the scout record consent? → A: Fallback is a photo of a signed paper consent slip; the visit is flagged "manual consent" and staff must confirm the photo before approving.
- Q: How far can the scout's recorded GPS position be from the request pin before the visit is flagged as a location mismatch? → A: 150 metres (fixed).
- Q: If the scout has no mobile data at the house, how much of the visit should still work offline? → A: Capture offline, upload later: assignments are cached while online; video, checklist and manual-consent slip photo work with no data and queue for upload; SMS consent needs a connection.
- Q: Should the scout payout be one flat amount per approved listing, or should it depend on the room type? → A: One flat rate for all listings, default TSh 4,000, editable by staff.
- Q: Where in the app should the "Nina Chumba / Nyumba" button go? → A: A floating button on the feed screen; "My requests" lives under Settings.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Landlord sends a "Nina Chumba / Nyumba" request (Priority: P1)

A landlord (or caretaker acting for one) who has a room to let opens the app, taps one prominent "Nina Chumba / Nyumba" (I have a room) button, drops a pin on where the house is, confirms the phone number the platform should call, and optionally picks a room type and adds a short note. They get a confirmation that a scout will contact them. They can see their own past requests and each one's status.

**Why this priority**: This is the supply engine. Without requests there is nothing for scouts to verify, and it is useful on its own: staff can work the requests by phone even before scouts use the app.

**Independent Test**: Log in as an ordinary user, submit a request with a pin and phone, and confirm that it appears in the user's "My requests" list with status "New" and in the staff back-office, and never in any tenant-facing listing result.

**Acceptance Scenarios**:

1. **Given** a logged-in user on the feed screen, **When** they tap the floating "Nina Chumba / Nyumba" button, place a pin and submit with their own phone pre-filled, **Then** a request is created with status "New" and they see a bilingual confirmation.
2. **Given** a logged-out user, **When** they tap "Nina Chumba / Nyumba", **Then** they are asked to log in and, after logging in, return to the request form.
3. **Given** a user enters a different contact phone (e.g. the caretaker's), **When** they submit, **Then** the request stores that number in normalized Tanzanian form, and an invalid number is rejected with a clear message.
4. **Given** a user has submitted requests, **When** they open "My requests" from Settings, **Then** they see each request with its status (New, Assigned, Visited, Submitted, Approved, Rejected) and no scout personal details.
5. **Given** any tenant browses listings, **When** results load, **Then** no request data (pin, phone, note) appears anywhere.

---

### User Story 2 - Scout receives assignments and records a verified visit (Priority: P1)

Staff mark a user as a scout in the back-office. That user now sees a "Scout" tab. Staff assign a landlord request to the scout. The scout sees the assignment (area, landlord contact phone, room type, note), visits the house, and in the app: records a live walkthrough video using the in-app camera (no uploads from the gallery), with the device location and time captured at recording; fills in the LUKU/DAWASA checklist and listing basics (rent, room type, neighbourhood, amenities); and submits the visit for staff review.

**Why this priority**: This is how listings become trustworthy. The GPS-locked, unedited capture is the platform's core promise (Constitution I).

**Independent Test**: With a scout user and an assigned request, record a video at (or simulated at) the pin location, complete the checklist, submit, and confirm a draft listing exists linked to the request, the request status is "Submitted", and the draft is not visible to tenants.

**Acceptance Scenarios**:

1. **Given** a user who is not a scout, **When** they use the app, **Then** they never see the Scout tab, and any attempt to reach scout functions is refused.
2. **Given** a scout with assigned requests, **When** they open the Scout tab, **Then** they see only their own assignments, newest first, each with approximate area, landlord contact phone and status.
3. **Given** a scout on an assignment, **When** they record a video, **Then** the app uses only the live camera, and the recording carries the device location and capture time.
4. **Given** the recorded location is farther than the allowed distance from the request pin, **When** the scout tries to submit, **Then** the visit is flagged "location mismatch" and cannot be submitted until the scout either re-records on site or adds a written explanation, which staff weigh on review (FR-014).
5. **Given** the device location is unavailable or permission is denied, **When** the scout tries to record, **Then** recording is blocked with a bilingual explanation of how to enable location.
6. **Given** the scout fills the checklist with LUKU (electricity meter: own prepaid / shared / none) and DAWASA (water: piped in-house / shared tap / none / other source), rent in whole TSh, room type, neighbourhood and amenities, **When** they submit, **Then** a draft listing is created with this data, the video attached, and the request moves to "Submitted".
7. **Given** a weak connection, **When** a video upload fails midway, **Then** the scout's captured video and checklist are kept on the device and the scout can retry without re-recording.
8. **Given** the scout opened the Scout tab while online and now has no data at the house, **When** they record the video, fill the checklist and record manual consent, **Then** the visit is saved as "Waiting to upload" and is submitted automatically or by tap once a connection returns.

---

### User Story 3 - Landlord consent by SMS code (Priority: P1)

Before submitting, the scout must capture the landlord's consent to list. The scout taps "Send consent code"; the landlord's phone receives an SMS with a short code and a bilingual message explaining what they agree to (the room will be listed on Digital Dalali, their phone and exact address stay private). The landlord reads the code to the scout, who enters it. Consent is recorded with the phone number and time.

**Why this priority**: Listing a house without the owner's consent breaks trust and privacy; staff must not approve without it.

**Independent Test**: From an assigned visit, send a consent code (visible in the dev SMS log), enter it, and confirm consent is recorded; enter a wrong code and confirm it is refused; confirm submission is blocked until consent exists.

**Acceptance Scenarios**:

1. **Given** a scout on an assignment, **When** they tap "Send consent code", **Then** an SMS with a code and consent text goes to the request's landlord phone.
2. **Given** the correct code, **When** the scout enters it before it expires, **Then** consent is recorded with time and phone and shown as "Consent received".
3. **Given** a wrong or expired code, **When** entered, **Then** consent is refused with a clear message and the scout can request a new code, subject to the same resend limits as login codes.
4. **Given** consent has not been recorded, **When** the scout tries to submit the visit, **Then** submission is blocked.
5. **Given** the landlord's phone cannot receive the SMS, **When** the scout chooses "Manual consent" and photographs a signed paper consent slip with the in-app camera, **Then** consent is recorded as "manual consent (pending staff check)" and the visit can be submitted, flagged for staff.

---

### User Story 4 - Staff approve or reject a submitted visit (Priority: P2)

Staff open submitted visits in the back-office, watch the video, see the capture location against the request pin, the checklist and the consent record, and either approve (the listing becomes verified and visible to tenants, with the scout, capture location and time recorded as verification metadata) or reject with a reason that the scout can see.

**Why this priority**: Closes the loop from request to live listing, but staff can already verify listings by hand from Phase 1, so it follows the capture stories.

**Independent Test**: Approve a submitted visit and confirm the listing shows in the tenant feed with approximate location only; reject another and confirm the scout sees the reason and the listing stays hidden.

**Acceptance Scenarios**:

1. **Given** a submitted visit with consent and media, **When** staff approve, **Then** the listing becomes verified, the request becomes "Approved", and verification metadata records the scout, capture location and capture time.
2. **Given** a submitted visit, **When** staff reject with a reason, **Then** the request becomes "Rejected", the draft stays hidden, and the scout sees the reason on the assignment.
3. **Given** a visit without consent or without video, **When** staff try to approve, **Then** approval is refused.
4. **Given** an approved listing, **When** tenants view it, **Then** landlord name, phone, exact location and the request pin are never exposed; only the rounded approximate location is shown.

---

### User Story 5 - Scout payout ledger and earnings screen (Priority: P3)

When staff approve a scout's visit, a payout entry is recorded for that scout and listing at the current per-listing rate. Staff mark entries as paid (manually, outside the app) in the back-office. Scouts see an "Earnings" screen in the Scout tab with pending and paid totals and the list of entries.

**Why this priority**: Scouts need to trust they'll be paid, but payment itself happens outside the app in this phase.

**Independent Test**: Approve a visit, confirm a pending entry with the configured rate appears for the scout; mark it paid in the back-office; confirm the scout's earnings screen totals update.

**Acceptance Scenarios**:

1. **Given** an approved visit, **When** approval completes, **Then** exactly one payout entry is created for that listing and scout, in whole TSh, status "Pending".
2. **Given** a Scout Mode listing that was unpublished, **When** staff approve its visit again, **Then** the listing is verified again and no second payout entry is created for the same listing.
3. **Given** a pending entry, **When** staff mark it paid, **Then** it records who marked it and when, and the scout's paid total increases.
4. **Given** a scout, **When** they open Earnings, **Then** they see pending total, paid total and entries (listing title, amount, status, date) for themselves only.
5. **Given** staff change the per-listing rate, **When** later visits are approved, **Then** new entries use the new rate and existing entries keep their original amount.

---

### Edge Cases

- A user submits a request within 50 metres of another open request from the last 30 days: it is accepted, but staff see it flagged as a possible duplicate.
- A request is reassigned from one scout to another: the first scout immediately loses access to it, including its landlord phone; any unsent local capture for it is discarded with a notice.
- A scout's queued offline visit tries to upload after the request was reassigned or closed: the upload is refused, the scout is told why, and the local copy is discarded.
- A scout is un-flagged as scout while holding assignments: the Scout tab disappears on next refresh and their assignments return to "New" for reassignment; existing payout entries stay.
- The landlord's phone cannot receive SMS: the scout records manual consent by photographing a signed paper consent slip (FR-020a); staff must confirm the photo before approval, or reject if it is unreadable or unsigned.
- The video is too long or too large for the connection: recordings are capped in length (see Assumptions) and the app warns before the cap.
- The scout's device clock is wrong: capture time is taken from the device at recording but the server also records upload time; staff see both.
- A rejected visit: the scout can re-record and resubmit the same assignment; the request goes back to "Submitted".
- A request whose landlord asks to withdraw: staff close it as "Rejected" with reason "Withdrawn by landlord"; any draft listing is removed from review.
- Tenant-facing endpoints are queried for a draft listing created by a scout: they return "not found", exactly as for Phase 1 drafts.

## Requirements *(mandatory)*

### Functional Requirements

**Landlord requests**

- **FR-000**: The request entry point MUST be a floating "Nina Chumba / Nyumba" button on the feed screen, visible to everyone (logged-out users are sent to log in first); "My requests" MUST be reachable from Settings for logged-in users.
- **FR-001**: Any logged-in user MUST be able to create a landlord request with a location pin (required), a contact phone (required, defaulting to their login phone), an optional room type and an optional note of up to 300 characters.
- **FR-002**: Contact phones MUST be validated and stored in normalized Tanzanian international form; invalid numbers MUST be rejected with a localized message.
- **FR-003**: Request status MUST follow New → Assigned → Visited → Submitted → Approved or Rejected; Rejected visits MAY return to Submitted on resubmission; staff MAY close any non-approved request as Rejected. *Visited* is set when the scout sends an SMS consent code; a visit with manual consent MAY go from *Assigned* straight to *Submitted*.
- **FR-004**: Users MUST be able to list their own requests (from "My requests" in Settings) with status; they MUST NOT see which scout is assigned beyond the status.
- **FR-005**: Request data (pin, phone, note, status) MUST NOT appear in any tenant-facing response.
- **FR-006**: The system MUST limit request creation to at most 5 requests per user per 24 hours to deter spam.

**Scout role and assignments**

- **FR-007**: Staff MUST be able to grant and revoke the scout role for a user in the back-office.
- **FR-008**: Only users with the scout role MUST see the Scout section in the app; every scout function MUST refuse non-scouts with a "not permitted" error. Scout functions are for the scout role only; staff work through the back-office.
- **FR-009**: Staff MUST be able to assign and reassign a request to a scout; assignment moves the request to Assigned.
- **FR-010**: A scout MUST see only requests currently assigned to them, including the landlord contact phone, room type, note, pin and status; a scout MUST NOT access any other request.

**Visit capture**

- **FR-011**: Walkthrough video MUST be recorded through the in-app live camera only; picking existing files from the device MUST NOT be offered.
- **FR-012**: Each recording MUST carry the device location (latitude, longitude, accuracy) and capture time taken at recording; recording MUST be blocked when location is unavailable. When the reported accuracy is worse than 100 metres, the app MUST ask the scout to wait for a better fix and offer "record anyway"; the accuracy is stored and shown to staff, and the server does not block on it.
- **FR-013**: The system MUST compute the distance between the capture location and the request pin and flag captures more than 150 metres away (a fixed threshold) as "location mismatch"; exactly 150 metres is not a mismatch.
- **FR-014**: A visit with a location mismatch MUST NOT be submittable unless the scout adds a written explanation; staff see the flag and explanation on review.
- **FR-015**: The scout MUST complete a checklist: LUKU (own prepaid meter / shared meter / none), DAWASA (piped in-house / shared tap / none / other source), rent in whole TSh between 10,000 and 10,000,000 (the existing listing limits), room type, neighbourhood (from the existing neighbourhood list), amenities, and a title/description. Photos are optional.
- **FR-016**: Submitting a visit MUST create (or update, on resubmission) a draft listing linked to the request with the checklist data and captured media, store the exact capture location privately, and move the request to Submitted.
- **FR-017**: Captured media and checklist entries MUST survive a failed upload and app restart so the scout can retry without re-recording.
- **FR-017a**: The scout's assignments (including pin and landlord contact phone) MUST be kept on the device after the last successful load so they can be opened offline. Video recording, the checklist, the location-mismatch check and manual consent MUST work with no connection; the finished visit MUST queue as "Waiting to upload" and submit when a connection returns. SMS consent (sending and checking the code) requires a connection. Cached data for an assignment MUST be removed from the device once it is submitted, reassigned or the scout role is revoked.

**Landlord consent**

- **FR-018**: The scout MUST be able to send a consent code by SMS to the request's contact phone, with bilingual consent text stating the room will be listed and the landlord's phone and exact address stay private.
- **FR-019**: Consent codes MUST expire and be rate-limited with the same rules as login codes; wrong codes MUST be refused.
- **FR-020**: A correct code MUST record consent with phone, time and the scout who collected it; a visit MUST NOT be submittable without recorded consent (SMS or manual).
- **FR-020a**: When SMS consent is not possible, the scout MUST be able to record manual consent by photographing a signed paper consent slip with the in-app camera (no gallery picks); the visit MUST be flagged "manual consent", the slip photo MUST be stored privately (never tenant-visible), and staff MUST explicitly confirm the slip before approval is allowed.

**Staff review**

- **FR-021**: Staff MUST be able to review a submitted visit: video, photos, capture location vs pin and distance, mismatch explanation, checklist, consent record, and both device capture time and server receipt time.
- **FR-022**: Staff approval MUST verify the listing using the existing verification rule (media required) and record the scout, capture location and capture time as verification metadata; approval MUST be refused without consent or video, and for manual consent until staff have confirmed the slip. Listings created through Scout Mode MUST only be verified through visit approval, never through the direct listing "Mark verified" action. Re-publishing an unpublished Scout Mode listing goes through visit approval again (allowed when the visit is approved and the listing is back to draft), re-running these checks.
- **FR-023**: Staff rejection MUST require a reason, keep the listing hidden, and show the reason to the assigned scout.

**Payout ledger**

- **FR-024**: Approval MUST create exactly one payout entry per listing for the scout who captured it, in whole TSh, at the single flat per-listing rate in effect at approval time (the same for every room type); the rate MUST be editable by staff (default TSh 4,000), and the amount is stored on the entry so later rate changes never alter it.
- **FR-025**: Staff MUST be able to mark payout entries paid, recording who marked it and when; paid entries MUST NOT be edited back to pending except by staff with a reason.
- **FR-026**: Scouts MUST see an Earnings screen with pending total, paid total and their own entries only.

**Cross-cutting**

- **FR-027**: All new user-facing text MUST be available in Swahili and English.
- **FR-028**: All new lists (my requests, assignments, earnings entries) MUST be paginated.
- **FR-029**: Tenant-facing listing responses MUST continue to exclude landlord identity, exact location, request data and scout data; automated privacy checks MUST cover every new serializer that could reach tenants.

### Key Entities

- **Landlord Request**: A "Nina Chumba / Nyumba" submission. Requester (user), contact phone, pin (exact, private), optional room type and note, status, assigned scout, timestamps, possible-duplicate flag, rejection reason.
- **Scout role**: A permission on a user that unlocks Scout Mode; granted and revoked by staff.
- **Scout Visit**: One scout's capture for a request. Scout, request, checklist answers (LUKU, DAWASA, listing basics), capture location and accuracy, device capture time, server receipt time, distance to pin, mismatch flag and explanation, linked draft listing, status.
- **Landlord Consent**: Proof the landlord agreed to listing. Request/visit, method (SMS code / manual slip), phone, time, collecting scout, consent text version; for manual: slip photo, staff confirmer and confirmation time.
- **Listing (existing)**: Gains a link to the visit/request it came from and verification metadata (verified by scout, capture location, capture time) on approval.
- **Scout Payout Entry**: Ledger line. Scout, listing (unique), amount in whole TSh, status (Pending/Paid), created time, paid time, paid-by staff.
- **Payout Rate setting**: One flat per-listing rate in whole TSh (same for all room types), editable by staff.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A landlord can send a request in under 60 seconds and with no more than 3 inputs beyond the pin (phone confirmation, optional room type, optional note).
- **SC-002**: A scout can complete a visit (video, checklist, consent, submit) on site in under 10 minutes on a typical mobile connection.
- **SC-003**: 100% of listings approved through Scout Mode carry a live-captured video, a capture location, capture time, scout identity and a consent record.
- **SC-004**: 0 tenant-facing responses expose landlord phone, exact location, request pin or scout data, as confirmed by automated privacy checks on every relevant response.
- **SC-005**: 100% of approved scout listings have exactly one payout entry, and a scout's earnings totals always equal the sum of their entries.
- **SC-006**: Non-scout users are refused on 100% of scout functions.
- **SC-007**: A failed upload on a poor connection loses no captured data: the scout can retry and submit without re-recording.
- **SC-008**: A scout with no mobile data at the house can complete a visit using manual consent, and it submits without re-entry once a connection returns.

## Assumptions

- Scout Mode lives in the same app, gated by the scout role; there is no separate scout app.
- Staff assign requests manually in the back-office; no automatic assignment or routing in this phase.
- Location-match threshold is 150 metres (GPS in dense Sinza/Kinondoni streets can drift); staff can still reject on review.
- Walkthrough videos are capped at 3 minutes per recording; up to 2 videos and 10 photos per visit.
- Consent codes reuse the login code rules (length, expiry, resend limits) and the existing SMS provider abstraction with its console/in-memory fakes.
- Default payout rate is TSh 4,000 per approved listing (within the TSh 3,000–5,000 range in the source of truth); actual money transfer happens outside the app in this phase.
- The requester of a landlord request does not need to be the landlord; landlord identity details (name) are recorded by the scout into the existing private landlord record.
- Staff continue to use the Django back-office for assignment, review, approval and payouts; no dedicated staff app.
- Out of scope (later phases): viewing scheduler, notifications to landlords/caretakers beyond the consent SMS, masked calls, WhatsApp bot, deposits and payments, real mobile-money payouts, QR gate signs.
