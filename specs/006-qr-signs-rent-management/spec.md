# Feature Specification: QR Gate Signs + Landlord Rent-Collection Management

**Feature Branch**: `006-qr-signs-rent-management`

**Created**: 2026-12-08

**Status**: Draft

## Clarifications

### Session 2026-12-08

- Q: How often is a managed tenant billed after the advance rent runs out? → A: Monthly.
- Q: Is the landlord told when managed rent is overdue? → A: Yes, once, when a month is 7 days overdue, with the month and amount and no tenant phone.
- Q: What happens to unpaid months when management ends? → A: Staff choose each time to cancel them or keep them open for collection.
- Q: Is a gate sign per listing or per property? → A: Per listing.
- Planning note (2026-12-08): months kept open when management ends stay payable in the app but get no reminders, per FR-015 (research R9, R12).

**Input**: User description: "Phase 6: QR gate signs + optional landlord rent-collection management (Digital Dalali, Dar es Salaam). Part A, QR gate signs: staff generate one unique, stable QR code per verified listing and print a weatherproof "Inapangishwa — Scan Kuona Ndani" (For Rent — Scan to View Inside) sign from the Django admin. Scanning opens the listing detail in the Android app if installed (deep link / App Link to /listing/:id); otherwise a public web page shows the verified walkthrough video, approximate area, rent and a Play Store download link. Scans are counted per sign. If the listing is rented or unpublished the page and the app show "no longer available" (and may suggest similar verified listings in the same neighbourhood) without exposing the landlord, phone numbers or the exact location. Staff can revoke and reissue a sign code. Part B, optional landlord management (5% fee): staff enrol a closed deal (signed lease) into rent-collection management with the landlord's agreement. The system builds a monthly rent schedule from the lease (after the advance-rent months already paid at deal closing). The tenant gets SMS/WhatsApp reminders before and after each due date (bilingual sw/en, existing messaging gateway, landlord messages never contain the tenant's phone), sees upcoming and paid rent in "My home", and pays rent in-app via mobile money (M-Pesa, Airtel Money, Mixx by Yas) or bank transfer. The platform keeps 5% of each collected payment and pays the rest to the landlord's payout account. Staff can pause or end management, record off-platform payments, and see overdue rent. Integer TSh only; timezone Africa/Dar_es_Salaam. Out of scope (Phase 7): moving trucks, LUKU/DAWASA bill pay, rent-split financing."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Passer-by scans a gate sign and sees the room (Priority: P1)

Someone walking past a house in Sinza sees a "Inapangishwa — Scan Kuona Ndani" sign on the gate and scans its QR code with their phone camera. If they have the Digital Dalali app, it opens straight on that listing's detail screen with the verified video tour. If they don't, their browser opens a light public page for the listing that shows the verified video tour (with a poster image first), the neighbourhood, listing type and monthly rent, and a clear "Get the app" button that leads to the Play Store. From there they can book a viewing in the app as in Phase 3.

**Why this priority**: The gate sign is the offline acquisition channel named in the source of truth: it lets a passer-by skip the street broker entirely. It is useful on its own even if no landlord ever opts into management.

**Independent Test**: Generate a sign for a verified listing, open the sign's link on a device with the app installed (it opens the listing detail) and in a plain browser (it shows the public page with video, rent, area and a Play Store link), and confirm the sign's scan count rose by one for each open.

**Acceptance Scenarios**:

1. **Given** a verified listing with an active sign, **When** someone opens the sign's link on an Android phone with the app installed, **Then** the app opens on that listing's detail screen.
2. **Given** the same link, **When** it is opened on a phone without the app (or in any browser), **Then** a public page shows the listing's verified video tour (poster image loads first), photos, neighbourhood, listing type, monthly rent in whole TSh, and a "Get the app" link to the Play Store, in Swahili by default with a switch to English.
3. **Given** any sign link or public page, **When** it is opened, **Then** it never shows the landlord's name, any phone number, the exact location or the street address; any map position is the same rounded approximate location the app shows.
4. **Given** a sign link is opened, **When** the open is recorded, **Then** the sign's scan count increases by one and staff can see total scans and the last scan time per sign.
5. **Given** a sign link was opened in the browser and the person later installs the app from the "Get the app" link, **When** they open the sign link again, **Then** the app opens on that listing.

---

### User Story 2 - Staff create, print and manage gate signs (Priority: P1)

A staff member opens a verified listing in the back-office and creates its gate sign. The sign gets a short, unique, hard-to-guess code. Staff open a print view that lays out the sign: the "Inapangishwa — Scan Kuona Ndani" heading, the QR code, the short code written out (so it can be typed in if the QR is damaged), and the Digital Dalali name. Staff can see each sign's scans, revoke a sign (for example if it was stolen or moved to another gate) and issue a new code for the same listing.

**Why this priority**: Without staff being able to produce and control signs, User Story 1 cannot happen; it ships together with it.

**Independent Test**: In the back-office, create a sign for a verified listing, open its print view and check the QR decodes to the sign link, revoke it and confirm the old link now shows "This sign is no longer active", reissue and confirm the new link works and its scan count starts at zero.

**Acceptance Scenarios**:

1. **Given** a verified listing with no active sign, **When** staff create a sign, **Then** it gets a unique code that does not reveal the listing number and the listing has exactly one active sign.
2. **Given** a draft listing, **When** staff try to create a sign, **Then** it is refused; signs are only for verified listings.
3. **Given** an active sign, **When** staff open its print view, **Then** they see a printable sign with the bilingual heading, the QR code for the sign link, the written short code and the platform name, sized for an A4 page.
4. **Given** an active sign, **When** staff revoke it, **Then** its link shows "This sign is no longer active" with a link to browse verified listings, scans on it are still counted, and the listing can be given a new sign with a new code.
5. **Given** a listing has had several signs, **When** staff look at the listing, **Then** they see every sign it has had, which one is active, and each sign's scan count.

---

### User Story 3 - The room is taken: the sign says so without leaking anything (Priority: P2)

The room behind a gate sign gets rented (through a Phase 5 deal) or unpublished by staff, but the sign is still on the gate. Anyone who scans it sees "This room is no longer available" and, where possible, up to a few other verified listings in the same neighbourhood, both in the app and on the public page.

**Why this priority**: Signs stay on gates long after a room is let. A dead end wastes a warm lead; a leak would break the landlord privacy promise. Important, but the channel works without the suggestions.

**Independent Test**: Mark a listing with an active sign as rented, open its sign link in the browser and in the app, and confirm both show "no longer available", list other verified listings in the same neighbourhood (or a link to browse if there are none), and show no rent, video, landlord detail or location for the rented listing.

**Acceptance Scenarios**:

1. **Given** a listing that is rented or unpublished, **When** its sign link is opened in a browser, **Then** the page says the room is no longer available, shows up to 3 other verified listings in the same neighbourhood (or a "browse verified rooms" link if there are none), and shows none of the old listing's media, rent, landlord or location details.
2. **Given** the same listing, **When** the sign link opens the app, **Then** the app shows the same "no longer available" message with the same suggestions instead of an error.
3. **Given** a rented listing is later re-verified for a new tenancy, **When** its existing active sign is scanned, **Then** the listing shows normally again.

---

### User Story 4 - Staff enrol a let into rent-collection management (Priority: P2)

After a Phase 5 deal is closed, the landlord can choose to have the platform collect monthly rent for a 5% fee. A staff member opens the closed deal in the back-office and starts management. The landlord confirms by reading back a one-time code sent by SMS to their own phone. Staff confirm the first due date (by default the move-in date plus the advance months already paid) and an optional end date. The system builds the monthly schedule and tells both parties: the tenant by SMS and in the app, the landlord on their usual channel.

**Why this priority**: This is the landlord-side revenue stream, but it only matters after deals exist and is optional for landlords.

**Independent Test**: For a closed deal with a landlord payout account, start management, enter the landlord's confirmation code, and confirm the schedule's first due date is move-in + advance months, each due amount equals the monthly rent, both parties were notified, and the landlord's message contains no tenant phone.

**Acceptance Scenarios**:

1. **Given** a closed deal whose landlord has a payout account, **When** staff start management, **Then** a one-time code is sent by SMS to the landlord's own phone (never the caretaker's), and management starts only after staff enter the correct code.
2. **Given** a deal that is not closed, a cancelled deal, a landlord with no payout account, or a deal already under management, **When** staff try to start management, **Then** it is refused with the reason.
3. **Given** management started, **When** the schedule is built, **Then** the first due date is the move-in date plus the advance months (staff can change it before confirming), each later due date is the same day of the following month (the last day of the month when that day does not exist), each amount is the lease's monthly rent in whole TSh, and the schedule runs to the end date or, with no end date, keeps adding the next month until management ends.
4. **Given** management started, **When** both parties are told, **Then** the tenant's message gives the first due date and amount, and the landlord's message gives the first due date, amount, the 5% fee and what they will receive, with no tenant phone number.

---

### User Story 5 - Tenant is reminded and pays monthly rent in the app (Priority: P2)

A tenant whose home is under management opens "My home" and sees their next rent due date and amount, plus past months marked paid. Before each due date they get a reminder by SMS or WhatsApp in their language, and more reminders if the rent is late. They pay from the app by mobile money (M-Pesa, Airtel Money, Mixx by Yas) or bank transfer, the same way they paid at deal closing. When the payment is confirmed, the month is marked paid, they get a receipt, and the landlord is paid the rent minus 5%.

**Why this priority**: This is what the landlord pays for and what keeps the tenant using the app after moving in; it depends on User Story 4.

**Independent Test**: With the in-memory gateway and messaging, advance time to 3 days before a due date and confirm one reminder is sent; pay the month in the app, approve it in the fake, and confirm the month is paid once, the tenant gets a receipt, and one landlord payout of rent − 5% (rounded to whole TSh) is sent.

**Acceptance Scenarios**:

1. **Given** a managed tenancy, **When** the tenant opens My home, **Then** they see the next due date and amount, how many days are left (or how many days late), and a list of past months with paid date and how each was paid.
2. **Given** a month that is not paid, **When** it is 3 days before, the day of, 3 days after and 7 days after the due date (in Dar es Salaam time), **Then** the tenant gets one reminder at each of those points on their language and channel, and no reminder is sent for a month that is already paid or while management is paused or ended.
3. **Given** a due or upcoming month, **When** the tenant pays by mobile money and the provider confirms the exact amount, **Then** that month is marked paid, the tenant gets a receipt by SMS and in the app, and a landlord payout of the amount minus the 5% fee is sent to the landlord's payout account.
4. **Given** the tenant chooses bank transfer, **When** they start, **Then** they see the platform's account details and a unique reference for that month, and the month is marked paid only when the exact amount with that reference is confirmed.
5. **Given** several months are unpaid, **When** the tenant pays, **Then** they pay the oldest unpaid month first; they cannot pay a month more than one month ahead of the next due one.
6. **Given** a payment is declined, fails or comes back with a wrong amount, **When** the outcome is known, **Then** the month stays unpaid, a wrong amount is refunded in full, and the tenant can try again.
7. **Given** the same payment confirmation arrives twice, **When** it is processed, **Then** the month is paid once and the landlord is paid once.
8. **Given** a month is paid, **When** the landlord is paid, **Then** the landlord gets a message with the month, the amount collected, the 5% fee and the amount sent, with no tenant phone number.
9. **Given** a month is still unpaid 7 days after its due date, **When** that point is reached, **Then** the landlord gets one overdue notice on their usual recipient and channel (the caretaker if set, as in Phase 3) with the month and amount due and no tenant phone number; no notice is sent if the month is paid or management is paused or ended.

---

### User Story 6 - Staff run managed tenancies (Priority: P3)

Staff see all managed tenancies and every rent month across them, filter to overdue months, and act: pause management (no reminders, no payments, for example while a dispute is handled), resume it, end it (no further months; open unpaid months are cancelled or kept as staff choose), record a rent payment made outside the platform (cash, direct to landlord) with a required note, and retry a failed landlord payout.

**Why this priority**: Needed for real operations, but the happy path in Stories 4 and 5 works without these tools on day one.

**Independent Test**: With a managed tenancy that has one overdue month, filter to overdue and see it; record an off-platform payment with a note and confirm the month is paid, no fee or payout is created, and reminders stop; pause and confirm no reminders go out; end and confirm no new months are added.

**Acceptance Scenarios**:

1. **Given** managed tenancies, **When** staff filter to overdue months, **Then** they see each unpaid month past its due date with tenant, listing, amount and days late.
2. **Given** an unpaid month, **When** staff record an off-platform payment with a note, **Then** the month is marked "paid outside the platform" with the staff member, time and note, no fee is charged, no payout is sent, and reminders for it stop.
3. **Given** an active managed tenancy, **When** staff pause it with a reason, **Then** no reminders go out and the tenant cannot pay in the app until staff resume it; the tenant sees that rent collection is paused.
4. **Given** a managed tenancy, **When** staff end it with a reason, **Then** no new months are added, the tenant and landlord are told, and staff choose whether open unpaid months are cancelled or kept for collection.
5. **Given** a landlord payout failed, **When** staff retry it, **Then** a new attempt is made for the same amount and the month never pays the landlord twice.
6. **Given** any staff action on a managed tenancy or month, **When** it is taken, **Then** who did it, when and why is recorded.

---

### Edge Cases

- A sign link with an unknown or mistyped code shows a friendly "sign not found" page with a link to browse verified rooms; it is not counted against any sign.
- Bots or repeated refreshes inflate scan counts: counts are a simple open count; the same browser re-opening within 10 minutes counts once.
- A listing with no video (photos only) shows its photos on the public page instead of a video.
- A sign link opened on an iPhone or desktop (no Android app) always gets the public web page; the "Get the app" link still points to the Play Store.
- A listing is verified again after being rented: the previous sign keeps working; staff may also reissue.
- The landlord's payout account is removed while management is active: payments still collect, payouts wait as "needs details" and are listed for staff under a "Payout needs details" back-office filter, as in Phase 5.
- The landlord does not receive or read back the management confirmation code: management does not start; staff can resend a new code (the old one stops working).
- A due date falls on the 29th–31st: in shorter months the due date is the last day of that month.
- Management starts after the first due date has already passed: that month is due at once and gets the post-due reminders still ahead of it.
- The tenant pays while management is being paused: a confirmed payment is still applied to its month; a payment confirmed for a month that was cancelled is refunded in full.
- The 5% fee does not divide evenly: the fee is rounded to the nearest whole TSh and the landlord gets the rest, so fee + landlord amount always equals the rent collected.
- A message fails to send: it is logged for staff to resend and never undoes a payment or a schedule change.

## Requirements *(mandatory)*

### Functional Requirements

**Gate signs**

- **FR-001**: Staff MUST be able to create a gate sign only for a verified listing; each listing MUST have at most one active sign at a time.
- **FR-002**: Each sign MUST have a unique, short, hard-to-guess code that does not reveal the listing's internal number, and a stable link built from that code.
- **FR-003**: Staff MUST be able to open a printable view of a sign with the "Inapangishwa — Scan Kuona Ndani" heading, the QR code for the sign link, the written short code and the platform name, fitting an A4 page.
- **FR-004**: Staff MUST be able to revoke an active sign and issue a new sign with a new code for the same listing; revoked signs MUST stay on record with their scans.
- **FR-005**: Opening a sign link on an Android phone with the app installed MUST open the app on that listing's detail screen; on any other device, or without the app, it MUST open a public web page.
- **FR-006**: The public page for an available listing MUST show the verified video tour (poster first) or photos, neighbourhood, listing type and monthly rent, and a "Get the app" link to the Play Store, in Swahili by default with an English switch.
- **FR-007**: The public page, the sign link and any data behind them MUST NOT expose the landlord's identity, any phone number, the exact location, the street address or verification location; map positions MUST be the same rounded approximation the app uses.
- **FR-008**: For a rented or unpublished listing, both the public page and the app MUST show "no longer available" with up to 3 other verified listings in the same neighbourhood (or a browse link if none) and none of the old listing's media, rent or location.
- **FR-009**: A revoked or unknown sign code MUST show a "sign not active / not found" message with a link to browse verified listings.
- **FR-010**: The system MUST count opens per sign (repeat opens from the same browser within 10 minutes count once) and show staff each sign's total scans and last scan time.

**Rent-collection management**

- **FR-011**: Staff MUST be able to start management only for a closed deal (both parties signed, paid) whose landlord has a payout account and that is not already managed.
- **FR-012**: Management MUST start only after the landlord confirms with a one-time code sent by SMS to the landlord's own phone (never the caretaker's) and entered by staff; codes for this purpose MUST NOT work for login, lease signing or anything else, with the same expiry and attempt limits as other codes.
- **FR-013**: On start, the system MUST build a monthly rent schedule: first due date = move-in date + advance months unless staff change it; each later month on the same day of the month (or the last day of shorter months); each amount = the lease's monthly rent in whole TSh; running to an optional end date or, without one, extended month by month while management is active.
- **FR-014**: The management fee MUST be 5% of each payment collected through the platform, rounded to the nearest whole TSh, with the landlord receiving the remainder; the rate MUST be stored on each tenancy when it starts so later rate changes do not alter it. The default rate MUST be editable by staff for new enrolments.
- **FR-015**: The system MUST send the tenant reminders for each unpaid month 3 days before, on, 3 days after and 7 days after the due date (Dar es Salaam time), at most one per point, on the tenant's language, and none while management is paused or ended or once the month is paid.
- **FR-016**: Tenants MUST see, in My home, their managed tenancy's next due date and amount, days left or days late, status (active, paused, ended) and past months with how and when each was paid.
- **FR-017**: Tenants MUST be able to pay a month in the app by mobile money (M-Pesa, Airtel Money, Mixx by Yas) or bank transfer with a unique reference, oldest unpaid month first, and no more than one month ahead of the next due month.
- **FR-018**: A month MUST be marked paid only when the provider confirms the exact amount; duplicates MUST be applied once; a wrong amount, or a payment for a cancelled or already-paid month, MUST be refunded in full.
- **FR-019**: When a month is paid through the platform, the system MUST send the landlord payout (amount − fee) to the landlord's payout account, log every payout attempt, let staff retry failed payouts, and never pay the same month twice.
- **FR-020**: Tenants MUST get a receipt (SMS and in app) for each paid month; landlords MUST get a message for each payout with the month, amount collected, fee and amount sent, and one overdue notice when a month is unpaid 7 days after its due date; landlord messages MUST NOT contain the tenant's phone number.
- **FR-021**: Staff MUST be able to list managed tenancies and their months, filter to overdue months, pause and resume management, end management (choosing to cancel or keep open unpaid months), record off-platform payments with a required note (no fee, no payout), and retry failed payouts; every such action MUST record who, when and why.
- **FR-022**: All messages MUST be available in Swahili and English, go through the existing messaging channels (SMS or WhatsApp per recipient), be logged, and a failed send MUST NOT undo a payment or schedule change.
- **FR-023**: All money MUST be whole TSh and all dates and reminders MUST use Dar es Salaam time.
- **FR-024**: Tenant-facing views of a managed tenancy MUST NOT expose the landlord's phone, payout account or exact details beyond what the Phase 5 deal already shows the tenant.

### Key Entities

- **Gate sign**: A printable sign for one listing. Code, status (active or revoked), created and revoked by/when, total scan count, last scan time.
- **Sign scan**: One counted open of a sign link: when, and whether it was answered by the app or the public page (no personal data stored).
- **Managed tenancy**: Rent-collection management for one closed deal. Fee rate (snapshot), first due date, optional end date, status (pending confirmation, active, paused, ended), landlord confirmation (code sent/confirmed, by which staff member), pause/end reasons and history.
- **Rent month**: One scheduled monthly rent in a managed tenancy. Due date, amount, status (upcoming, due, overdue, paid, paid outside platform, cancelled), paid time and method, fee and landlord amount, reminders sent (tenant) and overdue notice sent (landlord).
- **Rent payment**: One collection attempt for a rent month by mobile money or bank transfer, with a unique reference, amount, provider result, and any refund.
- **Rent payout**: The landlord's share of one paid rent month, with every payout attempt and its result.
- **Management settings**: Staff-editable defaults: fee percent (default 5) and reminder offsets.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A passer-by with the app installed goes from scanning a gate sign to seeing the listing's video tour in under 10 seconds on a 3G connection.
- **SC-002**: The public sign page shows rent and the poster image within 3 seconds on a 3G connection, before the video loads.
- **SC-003**: 100% of sign pages and sign-driven app screens, across available, rented, unpublished, revoked and unknown states, contain no landlord name, phone number or exact location (checked by automated tests).
- **SC-004**: A staff member can create and print a sign for a verified listing in under 2 minutes.
- **SC-005**: For every managed month, reminders are sent at exactly the defined points and never after the month is paid, and the landlord's overdue notice is sent exactly once per overdue month (checked by automated tests).
- **SC-006**: A tenant can pay a month's rent from My home in under 2 minutes, excluding time waiting for the provider.
- **SC-007**: For every paid month, fee + landlord payout equals the amount collected to the shilling, and no month is ever collected or paid out twice (checked by automated tests with duplicate confirmations).
- **SC-008**: Staff can find every overdue month across all managed tenancies in one view.

## Assumptions

- QR codes are per listing (confirmed), not per property; a property with several rooms gets one sign per listing.
- Managed rent is billed monthly (confirmed); billing in blocks of several months is out of scope.
- Signs are printed by staff from the back-office on A4 and laminated or transferred to metal/plastic by a printer; ordering physical signs is outside the app.
- The Play Store link points to the app's listing; until the app is published it can point to a configurable URL.
- The Android app opens sign links when installed (verified app link on the platform's public domain); iOS has no app and always gets the web page.
- The public page reuses the platform's public web pages (as the Phase 5 lease page does) and needs no login; booking still happens in the app.
- Scan counts are anonymous: no IP address, phone or location of the person scanning is stored.
- The lease has no end date in Phase 5; the managed schedule is open-ended unless staff set an end date.
- Landlord agreement is confirmed with an SMS code read back to staff, like the landlord's lease signature in Phase 5; the landlord needs no app.
- The 5% fee is taken from the rent collected, so the tenant pays only the monthly rent; there are no late fees or penalties in this phase.
- Payment provider fees are absorbed by the platform; refunds are full.
- Partial payments of a month are not supported in the app; staff can record an off-platform payment for the month.
- Out of scope (Phase 7): moving trucks, LUKU/DAWASA bill pay, rent-split financing. Also out of scope: lease renewals, rent increases, deposits held for damage, and a landlord app or portal.
- Depends on Phase 1 (listings, verified-only visibility, approximate location), Phase 3 (messaging gateway, notification log), Phase 4 (mobile-money gateway, callbacks) and Phase 5 (closed deals, leases, bank transfer, landlord payout accounts and payouts, My home).
