# Feature Specification: Deal Closing

**Feature Branch**: `005-deal-closing`

**Created**: 2026-12-07

**Status**: Draft

## Clarifications

### Session 2026-12-07

- Q: How does the landlord, who has no app account, sign the lease? → A: Staff-assisted. Staff run the landlord's NIDA check in the back-office, a one-time signing code is sent by SMS to the landlord's phone, and the landlord reads it to the staff member or scout (in person or on a call), who enters it in the back-office.
- Q: Does the tenant pay before or after signing, and what if the other party never signs? → A: Tenant signs, then pays, then the landlord signs. The platform holds the money; if the landlord has not signed within the landlord signing window (default 3 days), the deal is cancelled and the tenant refunded in full.
- Planning note (2026-12-07): the listing is marked rented when the landlord signs (deal paid and fully signed), not when the payout is requested, so a landlord with missing payout details never leaves a taken room on the feed (research R11).

**Input**: User description: "Phase 5 — Deal closing. After a viewing, a tenant who chooses the room closes the deal in the app. (1) Advance-rent checkout: the tenant pays advance rent (for example 3 or 6 months) through the existing mobile-money gateway abstraction (M-Pesa, Airtel Money, Mixx by Yas); bank transfer goes behind the same kind of interface with a console/in-memory fake. Any RentCredit the tenant earned from the Phase 4 refundable deposit is applied to the amount due. (2) Tenant commission: 25–30% of one month's rent, or a flat TSh 20,000–50,000, configurable by staff in a single-row settings model. Money is integer TSh only. (3) Split disbursement: once paid, the landlord's full rent goes to their bank account or mobile wallet and the platform fee goes to the business account, through a payout interface with a console/in-memory fake; every payout attempt is logged and staff can retry failures. (4) Digital lease: a standardized bilingual Swahili/English lease is generated from the listing and deal terms, and both tenant and landlord sign it with NIDA ID verification (behind an interface with a fake) plus an SMS OTP code. Landlords are private and have no app account, so how the landlord signs must be specified. (5) When the deal closes, the listing is marked rented and leaves the feed. Staff manage deals, payouts and leases in the Django admin. Out of scope: QR gate signs, 5% rent-collection management and rent reminders (Phase 6), moving trucks, bill pay and rent-split financing (Phase 7)."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Tenant takes the room and pays through the app (Priority: P1)

After attending a viewing, a tenant opens the booking in My viewings and taps "Take this room". Staff confirm the terms with the landlord (move-in date, number of advance months, monthly rent) and send the tenant a deal offer. The tenant first reads and signs the lease (User Story 2), then sees a checkout summary in plain numbers: monthly rent × advance months, plus the platform commission, minus any rent credit from their deposit, equals the total to pay. They choose a wallet (M-Pesa, Airtel Money, Mixx by Yas) or bank transfer, confirm, approve the prompt on their phone, and see the payment received.

**Why this priority**: This is the step where the platform earns its fee and where the tenant gets the main benefit over a street broker: one transparent payment instead of cash handed around. Without it nothing else in the phase matters.

**Independent Test**: With the in-memory gateway, create an attended booking with a rent credit, have staff issue an offer, sign as the tenant, pay, approve the payment in the fake, and confirm that the amount charged equals rent × months + commission − credit, that the credit is consumed once, and that the deal shows "Paid".

**Acceptance Scenarios**:

1. **Given** a tenant whose booking on a listing was marked attended, **When** they open that booking, **Then** they see a "Take this room" action; tenants who have not attended a viewing of that listing do not.
2. **Given** a tenant tapped "Take this room", **When** staff record the agreed terms and issue the offer, **Then** the tenant is told by SMS and sees the offer in the app with the move-in date, monthly rent, advance months, commission, rent credit applied and total, each as whole TSh.
3. **Given** an offer the tenant has not signed, **When** they open checkout, **Then** they are asked to sign the lease first and cannot pay yet.
4. **Given** an offer the tenant has signed, **When** the tenant pays by mobile money and the provider confirms the exact total, **Then** the deal becomes "Paid", the money is held by the platform until the landlord signs, the rent credit is marked used, and the tenant gets a receipt by SMS and in the app.
5. **Given** an offer the tenant has signed, **When** the tenant chooses bank transfer, **Then** they see the platform's account details and a unique payment reference, and the deal becomes "Paid" only when the bank-transfer provider (or staff, using the fake) confirms the exact total arrived with that reference.
6. **Given** the payment is declined, fails or times out, **When** the outcome is known, **Then** the offer stays open until it expires, the credit is not consumed, and the tenant can try again.
7. **Given** the same payment confirmation arrives twice, **When** it is processed, **Then** the deal is paid exactly once and the credit is used exactly once.
8. **Given** an offer is not signed and paid before it expires (default 48 hours), **When** it expires, **Then** the tenant is told, the credit stays available, and the listing stays on the feed.

---

### User Story 2 - Both parties sign a bilingual lease (Priority: P1)

The system produces a standard lease in Swahili and English from the deal: parties, room description, address, monthly rent, advance months, move-in date, house rules from the listing (LUKU/DAWASA arrangement), and the platform's role. The tenant reads it in the app, enters their NIDA number, has it verified, and signs by entering an SMS code; only then can they pay. After payment, staff collect the landlord's signature: they check the landlord's NIDA in the back-office, a signing code is sent to the landlord's phone, and the landlord reads it to the staff member or scout, who enters it. Once both have signed, each gets the final lease.

**Why this priority**: The legal contract is a headline promise ("gets a legal contract") and protects both sides; a paid deal without a signed lease leaves the tenant exposed.

**Independent Test**: With the fake identity checker and the in-memory SMS backend, generate a lease for a deal, sign as the tenant with a valid NIDA number and code, pay, complete the staff-assisted landlord signature, and confirm the lease is locked, both signatures carry the name returned by the NIDA check, the time and the phone that received the code, and both parties can get a copy.

**Acceptance Scenarios**:

1. **Given** a deal offer, **When** the tenant opens the lease, **Then** they see the full text in their app language with a switch to the other language, and both language versions contain the same terms.
2. **Given** the tenant enters a NIDA number, **When** the identity check confirms it and the name matches their profile closely enough, **Then** they can request a signing code; **When** the check fails or the name does not match, **Then** they are told why and cannot sign.
3. **Given** a verified tenant, **When** they enter the correct SMS code, **Then** their signature is recorded with the verified name, NIDA number (stored privately), time and phone; a wrong or expired code is refused, and too many wrong attempts lock signing for a while.
4. **Given** a deal the tenant has signed and paid, **When** staff open it in the back-office and enter the landlord's NIDA number, **Then** it is checked through the same identity interface against the landlord's name on file; on success staff can send a one-time signing code by SMS to the landlord's own phone (never the caretaker's).
5. **Given** a signing code was sent to the landlord, **When** the landlord reads it to the staff member or scout (in person or on a call) and staff enter it, **Then** the landlord's signature is recorded with the verified name, time, the phone that received the code and the staff member who assisted; a wrong or expired code is refused with the same attempt limits as the tenant's.
6. **Given** a deal is paid but the landlord has not signed within the landlord signing window (default 3 days after payment), **When** the window ends, **Then** the deal is cancelled automatically, the tenant's full payment is refunded to where it came from, any rent credit used is restored, the lease is marked void, and the tenant is told.
7. **Given** both parties have signed, **When** the landlord's signature is recorded, **Then** the lease is locked (no further edits), each party gets it (the tenant in the app and by SMS link; the landlord by SMS or WhatsApp on their channel), and the lease shows a unique reference.
8. **Given** a signing code was issued for a lease, **When** it is used for login or anything else, **Then** it is refused; login codes cannot sign a lease.
9. **Given** the tenant has signed a lease, **When** anyone tries to change its terms, **Then** the change is refused; staff must cancel the deal and start a new one.

---

### User Story 3 - Money is split and paid out (Priority: P1)

When the deal is complete, the platform sends the landlord the full advance rent (rent × months) to their mobile wallet or bank account, and keeps the commission as the platform fee. Each payout and its result is logged. If a payout fails, staff see it and retry it.

**Why this priority**: Landlords only trust the platform if they get their full rent quickly; this is the "instant split disbursement" promise.

**Independent Test**: With the in-memory payout fake, complete a paid and signed deal and confirm one landlord payout for rent × months is requested, the platform fee is recorded as commission, a failed payout shows as "Payout failed" and can be retried, and a duplicate success is applied once.

**Acceptance Scenarios**:

1. **Given** a deal is paid and fully signed, **When** it closes, **Then** a payout of rent × advance months is requested to the landlord's payout account, and the commission is recorded as platform revenue.
2. **Given** the rent credit was used, **When** the payout is calculated, **Then** the landlord still gets the full rent × months; the credit reduces what the tenant pays, not what the landlord receives.
3. **Given** the payout succeeds, **When** the provider confirms it, **Then** the landlord gets an SMS or WhatsApp in their language with the amount and the tenant's name (never the tenant's phone).
4. **Given** the payout fails, **When** the failure is reported, **Then** the payout shows "Payout failed" with the reason, staff see it in a failed-payouts view, and can retry it; each retry is logged.
5. **Given** a landlord has no payout account on file, **When** a deal reaches payout, **Then** the payout waits as "Needs payout details" and staff are shown the case; nothing is sent.
6. **Given** the same payout result arrives twice, **When** it is processed, **Then** it is applied once.

---

### User Story 4 - Deal closes and the listing is rented (Priority: P2)

As soon as the deal is paid and both parties have signed, the listing is marked rented and leaves the feed, and other pending deals and future viewing bookings on that listing are cancelled with their deposits refunded under Phase 4 rules. The deal is "Closed" once the landlord payout has been requested, and the tenant sees the deal, receipt and lease in a "My home" (deals) screen reached from Settings.

**Why this priority**: Closing keeps the feed honest (Trust First) and stops other tenants booking a room that is gone, but it builds on stories 1–3.

**Independent Test**: Close a deal on a listing that has another tenant's upcoming confirmed booking and confirm the listing no longer appears in the feed or detail, the other booking is cancelled by staff rules with a refund, and the tenant sees their deal and lease.

**Acceptance Scenarios**:

1. **Given** a deal is paid and the tenant has signed, **When** the landlord's signature is recorded, **Then** the listing is marked rented and is no longer shown to tenants.
2. **Given** other tenants have upcoming bookings or open offers on that listing, **When** the landlord's signature is recorded, **Then** those bookings are cancelled as staff cancellations (deposits refunded) and those offers are withdrawn, and each tenant is told the room was taken.
3. **Given** a tenant has deals, **When** they open "My home", **Then** they see each deal with listing, status, amounts paid, receipt reference and a link to the signed lease; they never see the landlord's phone, NIDA number or payout account, and see the landlord's name and the address only in the lease text.
4. **Given** another tenant's deal, **When** a tenant tries to view it or its lease, **Then** they are refused.

---

### User Story 5 - Staff run deals in the back-office (Priority: P2)

Staff list deals filtered by status and date; issue offers from a "Take this room" request with the agreed terms; see payments, signatures and payouts per deal; retry failed payouts; set landlord payout accounts; cancel a deal with a reason (refunding the tenant according to the rules below); and edit the commission settings and offer expiry.

**Why this priority**: Landlords don't use the app and terms are agreed by phone, so staff are how offers get created and problems get resolved.

**Independent Test**: In the back-office, issue an offer, change the commission settings and see the next offer use them while existing offers keep theirs, cancel a paid deal before payout and see the refund requested, and retry a failed payout; confirm each action records who and when.

**Acceptance Scenarios**:

1. **Given** a "Take this room" request, **When** staff enter the move-in date, advance months (1–12, defaulting to the listing's) and monthly rent (defaulting to the listing's), **Then** an offer is created with the commission and credit calculated, and the tenant is told.
2. **Given** staff set the commission as a percentage of one month's rent (allowed 25–30%) or a flat amount (allowed TSh 20,000–50,000), **When** a new offer is created, **Then** it uses the current setting; offers already issued keep their amount.
3. **Given** a paid deal whose landlord payout has not been sent, **When** staff cancel it with a reason, **Then** the tenant's full payment is refunded to where it came from, any rent credit used is restored, and the lease (if any) is marked void.
4. **Given** a deal whose landlord payout has already been sent, **When** staff try to cancel it, **Then** the system refuses and tells staff to handle it outside the app.
5. **Given** a landlord record, **When** staff set its payout account (mobile wallet with provider and phone, or bank with bank name, account name and number), **Then** it is stored privately and never shown to tenants.

---

### Edge Cases

- Two tenants both tap "Take this room" on the same listing: both requests reach staff; staff may issue offers to more than one, but only the first deal to close wins and the others are withdrawn (US4 scenario 2) and refunded if paid.
- The tenant pays but the landlord never signs: the money stays held by the platform (nothing is paid out); when the landlord signing window ends (default 3 days after payment) the deal is cancelled and the tenant refunded in full, with the rent credit restored (US2 scenario 6).
- The tenant signs but never pays: the offer expires at the end of the offer window and the tenant's signature is voided with the lease.
- The landlord's NIDA name does not match the landlord name on file: staff cannot send the signing code; they correct the landlord record (or cancel the deal) first.
- Staff cancel a deal while the signing code is outstanding: the code stops working.
- The tenant's rent credit is from a different listing: it is not applied; credits apply only to the listing they were earned on.
- A credit is larger than the total due: not possible in practice (credit is TSh 5,000), but the total due never goes below zero and the excess stays as credit.
- The listing is unpublished or rented by staff while an offer is open: the offer is withdrawn and any payment refunded.
- The amount reported by the provider does not match the total: the deal is not marked paid; it is flagged for staff and the money refunded.
- The payment or payout provider is down: the tenant (or staff) sees "service unavailable, try again shortly" and nothing changes.
- The NIDA service is down: the tenant cannot sign now and is asked to try later; nothing is recorded.
- The tenant's NIDA name differs slightly from their profile name (e.g., middle name): accepted when the first and last names match; otherwise refused with a message to update their profile name.
- The landlord's payout phone or account is wrong and the payout fails repeatedly: staff correct the account and retry.
- A tenant who is a scout or staff takes a room: same flow as any tenant.

## Requirements *(mandatory)*

### Functional Requirements

**Starting a deal**

- **FR-001**: A tenant MUST be able to request "Take this room" only for a listing that is verified and on which they have an attended viewing booking.
- **FR-002**: Staff MUST be able to turn a request into an offer by recording the move-in date, advance months (1–12) and monthly rent; the offer MUST show the commission, rent credit applied and total, and MUST expire after the offer window (default 48 hours, staff-editable) unless the tenant has signed and paid by then. The landlord signing window (default 3 days after payment) is also staff-editable.
- **FR-003**: Each offer MUST keep the amounts it was issued with; later changes to the listing or settings MUST NOT change it.

**Checkout**

- **FR-004**: Total due MUST be monthly rent × advance months + commission − available rent credit on that listing, never below zero; all amounts are whole TSh.
- **FR-004a**: The tenant MUST sign the lease (FR-011) before they can pay; payment MUST be refused for an offer the tenant has not signed.
- **FR-005**: The tenant MUST be able to pay by M-Pesa, Airtel Money, Mixx by Yas (through the existing mobile-money gateway) or bank transfer (through a bank-transfer interface with a console fake that staff can confirm by hand and an in-memory fake for tests).
- **FR-006**: The deal MUST become Paid only when the provider confirms the exact total; confirmations MUST be processed idempotently and authenticated as coming from the provider.
- **FR-007**: A rent credit MUST be consumed exactly once, only when the payment is confirmed, and restored if the deal is cancelled and refunded.
- **FR-008**: A tenant MUST NOT have more than one deal payment in progress at a time.

**Commission**

- **FR-009**: The commission MUST be configured by staff as either a percentage of one month's rent (25–30%) or a flat amount (TSh 20,000–50,000), with a default of 25% of one month's rent; a percentage result MUST be rounded to whole shillings.

**Lease**

- **FR-010**: The system MUST generate a standard lease in Swahili and English from the deal terms and listing; both language versions MUST carry identical terms.
- **FR-011**: Each signer MUST pass a NIDA identity check through an identity-verification interface (with a fake for development and tests) and confirm with an SMS code issued only for signing that lease; signing codes MUST NOT work for login, consent or any other lease.
- **FR-012**: The landlord MUST sign only after the tenant has signed and paid, through staff assistance in the back-office: staff enter the landlord's NIDA number for the identity check, the system sends a lease signing code by SMS to the landlord's own phone, and staff enter the code the landlord reads to them. The signature MUST record the staff member who assisted.
- **FR-012a**: If the landlord has not signed within the landlord signing window after payment, the deal MUST be cancelled automatically and the tenant refunded in full (FR-020 refund rules).
- **FR-013**: Each signature MUST record the signer's verified name, NIDA number (stored privately, never returned to the other party in full), time and the phone that received the code. A signed lease MUST be locked against edits.
- **FR-014**: When both have signed, each party MUST receive the final lease (tenant in the app and by SMS link; landlord on their message channel and language).

**Disbursement**

- **FR-015**: Tenant payments MUST be held by the platform until the landlord signs. When the landlord's signature completes the lease, the system MUST request one payout of monthly rent × advance months to the landlord's payout account through a payout interface (console fake in development, in-memory fake in tests) and record the commission as platform revenue.
- **FR-016**: Every payout attempt MUST be logged with amount, destination type, provider reference, outcome, error and time; failures MUST be visible to staff and retryable; duplicate results MUST be applied once.
- **FR-017**: A payout MUST NOT be sent when the landlord has no payout account; the deal waits in "Needs payout details".

**Closing**

- **FR-018**: When a paid deal becomes fully signed, the system MUST mark the listing rented, withdraw other open offers (refunding any paid ones) and cancel other upcoming viewing bookings on that listing as staff cancellations under Phase 4 refund rules. The deal MUST become Closed when its landlord payout has been requested.
- **FR-019**: Deal statuses MUST be, in order: Requested, Offered, Tenant signed, Paid, Signed (both parties), Closed; plus the end states Expired and Cancelled, with a separate payout status (Not due, Needs payout details, Pending, Paid out, Failed). Every change MUST go through one shared set of business rules used by the app, provider notifications and the back-office.
- **FR-020**: Staff MUST be able to cancel a deal with a reason until the landlord payout has been sent; a cancelled paid deal MUST be refunded in full to the paying wallet or bank account.

**Tenant app**

- **FR-021**: The tenant MUST see the offer, checkout summary, payment status, lease and receipt; a "My home" screen, reached from Settings, MUST list their deals.
- **FR-022**: Every user-facing string and message MUST exist in English and Swahili; amounts are shown as whole TSh with thousands separators.

**Privacy & security**

- **FR-023**: A tenant MUST only see their own deals, payments and leases.
- **FR-024**: The landlord's phone, payout account and NIDA number MUST NEVER be returned to tenants; the landlord's name and the property address appear only in the lease text, shown to the tenant only once they hold an offer (they must read the full lease before signing). This is a deliberate, narrow exception to Landlord Privacy: the tenant has attended a viewing and staff have issued an offer. Landlord messages MUST NOT contain the tenant's phone or NIDA number.
- **FR-025**: NIDA numbers and payout accounts MUST be stored so that only staff can see them, and shown masked in the back-office lists.

**Back-office**

- **FR-026**: Staff MUST be able to list and filter deals; issue offers; view payments, signatures and payout attempts; set landlord payout accounts; retry failed payouts; cancel deals with a reason; confirm bank transfers when the console fake is used; and edit commission settings and the offer window. Each action records who and when.

### Key Entities

- **Deal**: a tenant taking one listing: request time, terms (move-in date, monthly rent, advance months), commission, credit applied, total, status, payout status, offer expiry, landlord signing deadline, who and when for each change.
- **Deal payment**: one collection or refund for a deal: method (wallet or bank transfer), payer phone or reference, amount, provider reference, outcome, time.
- **Lease**: generated text in Swahili and English with a unique reference, the terms it was built from, locked once both have signed.
- **Signature**: one party's signing of a lease: role (tenant or landlord), verified name, private NIDA number, phone, time, and for the landlord the staff member who assisted.
- **Landlord payout account**: wallet (provider and phone) or bank (bank, account name, number), private to staff.
- **Payout**: one transfer to a landlord for a deal, with its attempts and results.
- **Deal settings**: commission mode and value, offer window, landlord signing window; staff-editable single record.
- **Rent credit** (Phase 4, extended): gains "used by deal" so it is consumed once and can be restored.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A tenant with an offer can go from opening it to a confirmed payment in under 3 minutes, excluding time on the provider's PIN prompt.
- **SC-002**: A tenant can read and sign the lease in under 5 minutes once their NIDA check passes.
- **SC-003**: 100% of closed deals pay the landlord exactly monthly rent × advance months, and the tenant's total always equals rent × months + commission − credit used.
- **SC-004**: Landlord payouts are requested within 1 minute of a deal becoming paid and fully signed.
- **SC-005**: 0 rented listings remain visible in the tenant feed after their deal closes.
- **SC-006**: No payment, credit or payout is applied twice under duplicate provider notifications.
- **SC-007**: Every deal screen, lease and message is available in Swahili and English.

## Assumptions

- Defaults (staff-editable): commission 25% of one month's rent, offer window 48 hours, landlord signing window 3 days after payment.
- Landlord signing is staff-assisted; the landlord needs no app or web page. Scouts may be with the landlord in person, but the code is entered by staff in the back-office.
- Terms are agreed between staff and the landlord by phone; the app does not negotiate rent.
- Only the tenant pays the commission; landlords pay nothing in this phase.
- The payment provider's fees are absorbed by the platform; landlords receive the full rent and refunds are full.
- Bank transfer for the tenant is a manual transfer to the platform's account with a reference, confirmed by the bank-transfer interface; card payments are out of scope.
- The lease is one standard template for all listings; custom clauses are out of scope.
- The lease is shown as text in the app and shared as a link; a downloadable PDF is not required.
- Real NIDA, bank and payout integrations are not required to run the quickstart; the fakes are enough.
- Out of scope (later phases): QR gate signs, 5% rent-collection management and rent reminders, renewals and monthly rent (Phase 6); moving trucks, bill pay, rent-split financing (Phase 7).
- Depends on Phase 1 (login, profile name, language), Phase 3 (attended bookings, messaging, staff cancellation) and Phase 4 (mobile-money gateway, rent credits, refund rules).
