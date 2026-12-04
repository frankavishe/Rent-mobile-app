# Feature Specification: Foundation & Verified-Listing Browsing

**Feature Branch**: `001-foundation-listing-browse`

**Created**: 2026-12-04

**Status**: Draft

**Input**: User description: "Phase 1 — Foundation & verified-listing browsing. Tenants in Dar es Salaam browse
verified rental listings (single rooms, master rooms, self-contained, houses) in Sinza and Kinondoni; filter by
neighborhood, room type and rent; open a detail page with an unedited walkthrough video, photos, amenities, LUKU and
DAWASA info, advance months and approximate area; never see landlord contact. Tenants log in with phone + SMS OTP and
save favourites. Staff create neighborhoods, private landlord records and listings with media in an admin console
and mark them verified. Swahili and English. Out of scope: scout mode, landlord self-requests, viewing booking,
payments, contracts."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Browse and filter verified listings (Priority: P1)

A house-hunting tenant opens the app and immediately sees a feed of verified rooms and houses available in the launch
neighborhoods. They narrow the feed by neighborhood (e.g., Sinza Mori), room type (chumba cha kawaida, master,
self-contained, nyumba nzima) and a monthly rent range in TSh. Each card shows a thumbnail, monthly rent, room type
and a neighborhood + landmark tag such as "Sinza Mori · 3 mins from Shekilango Rd". No login is required.

**Why this priority**: Free browsing of verified rooms is the core promise that replaces the street dalali's viewing
fee; without it there is no product.

**Independent Test**: Seed a set of verified and unverified listings; open the app without logging in, apply filters,
and confirm only verified listings matching the filters appear, newest first.

**Acceptance Scenarios**:

1. **Given** 10 verified and 3 draft listings exist, **When** a tenant opens the feed, **Then** exactly the 10 verified
   listings are shown (newest verified first) and none of the drafts.
2. **Given** the feed is open, **When** the tenant selects neighborhood "Sinza Mori", type "Master" and max rent
   TSh 150,000, **Then** only verified master rooms in Sinza Mori costing at most TSh 150,000/month appear.
3. **Given** filters match no listings, **When** results load, **Then** the tenant sees a friendly empty state with a
   way to clear filters.
4. **Given** more listings exist than fit on one page, **When** the tenant scrolls to the end, **Then** the next page
   loads automatically.

---

### User Story 2 - View listing details with walkthrough video (Priority: P1)

The tenant taps a card and sees the full listing: walkthrough video (as recorded, unedited), photo gallery, monthly
rent, number of advance months required, room type, amenities (e.g., tiles, gypsum ceiling, fence, parking, private
toilet), electricity (LUKU prepaid meter: own or shared) and water (DAWASA connection: yes/no, storage tank),
landmark description, date verified, and the approximate area on a map. There is no landlord name, phone number or
exact address anywhere.

**Why this priority**: The "free virtual first-look" lets tenants rule out unsuitable rooms from home; it is the
second half of the MVP.

**Independent Test**: Open any verified listing and confirm all listed fields render and the video plays; inspect the
data delivered to the app and confirm no landlord contact or exact coordinates are present.

**Acceptance Scenarios**:

1. **Given** a verified listing with a video and 4 photos, **When** the tenant opens it, **Then** the video can be
   played and all 4 photos can be swiped through.
2. **Given** any listing, **When** its details are delivered to the tenant app, **Then** no landlord name, phone number
   or exact location is included; the map shows an approximate area only.
3. **Given** a listing is draft or rented, **When** a tenant follows an old link to it, **Then** they see a
   "no longer available" message.

---

### User Story 3 - Phone login and favourites (Priority: P2)

A tenant who likes a room taps the heart. If not logged in, they are asked for their Tanzanian mobile number,
receive a 6-digit code by SMS, enter it, and are logged in (an account is created on first login). The room is then
saved to their Favourites list, which persists across app restarts and devices.

**Why this priority**: Saving shortlisted rooms is valuable but browsing works without it; it also establishes the
tenant identity needed by later phases (viewings, deposits).

**Independent Test**: Log in with a phone number using the code from the development SMS log, favourite two listings,
restart the app, and confirm both remain in Favourites.

**Acceptance Scenarios**:

1. **Given** a logged-out tenant, **When** they enter "0712 345 678" and request a code, **Then** a 6-digit code is
   sent to +255712345678 and the app asks for it.
2. **Given** a valid code entered within 5 minutes, **When** submitted, **Then** the tenant is logged in and stays
   logged in on that device until they log out.
3. **Given** a wrong code is entered 5 times, **When** the tenant tries again, **Then** the code is invalidated and they
   must request a new one.
4. **Given** a logged-in tenant, **When** they favourite and later unfavourite a listing, **Then** the Favourites list
   reflects each change.

---

### User Story 4 - Staff manage and verify listings (Priority: P3)

Platform staff use an internal admin console to create neighborhoods (name, ward, central point), private landlord
records (name, phone), and listings (type, rent, advance months, location pin, landmark, amenities, LUKU/DAWASA
details), upload the walkthrough video and photos, and set the status to Verified — which records who verified it
and when. Staff can later mark a listing Rented to remove it from the feed.

**Why this priority**: Until Scout Mode (Phase 2) exists, this is how supply gets into the app; it can be operated
by a single staff member.

**Independent Test**: In the admin console, create a listing with media, verify it, and confirm it appears in the
tenant feed; mark it Rented and confirm it disappears.

**Acceptance Scenarios**:

1. **Given** a staff member creates a listing, **When** it is saved, **Then** its status is Draft and it is not visible
   to tenants.
2. **Given** a Draft listing with at least one video or photo, **When** staff mark it Verified, **Then** the verifier and
   time are recorded and it appears in the tenant feed.
3. **Given** a Draft listing with no media, **When** staff try to mark it Verified, **Then** the action is rejected with
   a clear message.
4. **Given** a non-staff account, **When** it tries to open the admin console, **Then** access is denied.

---

### User Story 5 - Swahili / English (Priority: P2)

The tenant can use the app in Kiswahili or English. The app starts in the phone's language when it is Swahili or
English (otherwise Swahili) and can be switched in settings; the choice is remembered.

**Why this priority**: Many target tenants prefer Swahili; language must be in place from the start (Constitution III).

**Independent Test**: Switch language in settings and confirm every screen's labels change and the choice survives a
restart.

**Acceptance Scenarios**:

1. **Given** the app is in English, **When** the tenant switches to Kiswahili, **Then** all labels, buttons, filter
   names and messages appear in Swahili immediately.

### Edge Cases

- Video fails to load on a weak connection: thumbnail and photos remain usable and a retry option is shown.
- Phone number entered in local (07xx/06xx), international (+255…) or spaced formats is normalized; non-Tanzanian or
  malformed numbers are rejected with a clear message.
- Repeated OTP requests: at most one new code per 60 seconds and at most 5 per hour per number.
- A favourited listing becomes Rented: it stays in Favourites marked "No longer available".
- Rent range with minimum greater than maximum: the app prevents applying it.
- No network at launch: the app shows an offline message with retry rather than an empty feed.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST show tenants only listings in Verified status; Draft and Rented listings MUST NOT appear in
  the feed or be openable as available.
- **FR-002**: Tenants MUST be able to browse listings without an account.
- **FR-003**: Tenants MUST be able to filter by one or more neighborhoods, one or more room types, and a minimum and/or
  maximum monthly rent in whole TSh; filters combine with AND.
- **FR-004**: The feed MUST be ordered newest-verified first and delivered in pages of 20.
- **FR-005**: Each listing card MUST show a thumbnail, monthly rent in TSh (formatted, e.g., "TSh 120,000 / mwezi"),
  room type, and neighborhood + landmark tag.
- **FR-006**: The listing detail MUST show walkthrough video, photos (in staff-defined order), rent, advance months,
  room type, amenities, LUKU details, DAWASA details, landmark description, verification date and an approximate map
  area.
- **FR-007**: System MUST NEVER expose landlord name, phone number or exact listing coordinates to tenants; shared
  location MUST be rounded to roughly 300 m precision.
- **FR-008**: Tenants MUST be able to log in with a Tanzanian mobile number and a 6-digit one-time code delivered by
  SMS; codes expire after 5 minutes and allow at most 5 attempts.
- **FR-009**: System MUST create a tenant account on first successful login; no password is used.
- **FR-010**: System MUST rate-limit code requests (1 per 60 s, 5 per hour per number).
- **FR-011**: Logged-in tenants MUST be able to add, list and remove favourite listings; favourites persist on the
  server.
- **FR-012**: Staff MUST be able to create and edit neighborhoods, landlords, listings and listing media (video and
  photos with display order) in an access-controlled admin console.
- **FR-013**: Marking a listing Verified MUST require at least one media item and MUST record verifying staff member
  and timestamp; staff MUST be able to mark a listing Rented.
- **FR-014**: The app MUST be fully usable in Kiswahili and English with an in-app language switch that persists.
- **FR-015**: In development, SMS MUST be delivered to a local log instead of a real provider.
- **FR-016**: The list of neighborhoods offered as filters MUST come from the system (only those with at least one
  verified listing are highlighted, all are selectable).

### Key Entities

- **User**: a person using the platform, identified by normalized phone number; role is tenant, landlord, scout or
  staff (only tenant and staff are active in this phase); preferred language.
- **One-time code**: a short-lived login code bound to a phone number, with expiry and attempt count.
- **Neighborhood**: a named area (e.g., "Sinza Mori") within a ward (e.g., Sinza) and district (Ubungo/Kinondoni),
  with a central point.
- **Landlord**: private owner/caretaker contact record (name, phone, optional caretaker); never shown to tenants.
- **Listing**: a rentable room or house: type, title, description, monthly rent (TSh), advance months required,
  neighborhood, exact location (private) and approximate location (public), landmark text, amenities, LUKU details,
  DAWASA details, status (Draft / Verified / Rented), verifier and verification time.
- **Listing media**: a video or photo belonging to a listing, with thumbnail and display order.
- **Favourite**: a tenant's saved listing.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A first-time tenant can open the app and view a matching listing's walkthrough video in under 60
  seconds without creating an account.
- **SC-002**: Filtered results appear within 2 seconds on a typical 3G/4G connection in Dar es Salaam.
- **SC-003**: 100% of tenant-facing listing data excludes landlord contact and exact coordinates (verified by
  automated tests).
- **SC-004**: A tenant can complete phone login in under 90 seconds, including receiving the code.
- **SC-005**: A staff member can create, upload media for and verify a new listing in under 10 minutes.
- **SC-006**: 100% of tenant-facing text is available in both Kiswahili and English.

## Assumptions

- Launch content (150–200 listings target from the source of truth) is entered by staff; Phase 1 demo uses seeded
  sample data for Sinza (Kijiweni, Mori, Palestina) and Kinondoni (Studio, Biafra).
- Room types for this phase: chumba cha kawaida (single room), master (en-suite room), self-contained (room + own
  kitchen/toilet), nyumba nzima (whole house).
- Android is the only mobile platform targeted in this phase.
- Default language is Swahili when the phone language is neither Swahili nor English.
- Videos are uploaded as recorded; compression/transcoding beyond what the upload provides is deferred.
- Real SMS provider integration is deferred to Phase 3; development uses a log-based fake.
- Landlord accounts, scouts, viewings, deposits, payments and contracts are deferred to later roadmap phases.
