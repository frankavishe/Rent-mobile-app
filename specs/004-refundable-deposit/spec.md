# Feature Specification: Refundable Commitment Deposit

**Feature Branch**: `004-refundable-deposit`

**Created**: 2026-12-04

**Status**: Draft

## Clarifications

### Session 2026-12-04

- Q: One deposit per booking, or one standing deposit per tenant? → A: One per booking; each booking's deposit has its own outcome.
- Q: Attended, room as advertised, tenant does not take it: what happens to the deposit? → A: Refunded automatically when staff mark the booking Attended.
- Q: Who keeps a forfeited (no-show) deposit? → A: The platform; no landlord payouts in this phase.

**Input**: User description: "Phase 4 – Refundable commitment deposit. To book a viewing, a tenant pays a TSh 5,000 refundable deposit via mobile money (M-Pesa, Airtel Money, Mixx by Yas) behind a gateway abstraction with a console/in-memory fake. The deposit is 100% credited toward rent if the tenant takes the room, and refunded if the room wasn't as advertised. Define deposit states, how it ties to viewing bookings (Phase 3), no-show and cancellation rules, staff actions in the Django admin for credit/refund, and tenant-facing mobile UI (pay, status, history) in sw/en. Money is integer TSh. Deal closing/checkout is Phase 5 — record the credit only, don't build checkout."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Tenant pays the deposit to secure a viewing (Priority: P1)

A tenant picks a viewing slot as in Phase 3. Before the booking is confirmed, the app shows the deposit amount (TSh 5,000), explains in one line that it is refunded or credited toward rent, and asks which mobile-money wallet to pay from (M-Pesa, Airtel Money or Mixx by Yas), pre-filled with their login phone. They tap "Pay", get a payment prompt on their phone, enter their PIN, and the app shows the booking as confirmed. The slot is held for them while they pay.

**Why this priority**: This is the anti-no-show mechanism the phase exists for. Landlords' time is only protected if a booking costs the tenant something they lose by not showing up.

**Independent Test**: With the in-memory payment gateway, book a slot, approve the payment in the fake, and confirm that the deposit is "Held", the booking is "Confirmed", the landlord/caretaker alert from Phase 3 is sent only then, and the slot is no longer free to others.

**Acceptance Scenarios**:

1. **Given** a logged-in tenant with a name on file who picks a free slot, **When** they continue, **Then** they see the deposit amount, a short refund/credit explanation, a wallet choice (M-Pesa, Airtel Money, Mixx by Yas) and a payment phone pre-filled with their login number that they may change.
2. **Given** the tenant taps "Pay", **When** the payment request is sent, **Then** the slot is held for them for the payment window (default 10 minutes), no other tenant can take it, and the app shows "Check your phone and enter your PIN" with a waiting state.
3. **Given** the tenant approves the payment, **When** the provider confirms it, **Then** the deposit becomes "Held", the booking becomes "Confirmed", the tenant gets the Phase 3 confirmation (now also stating the deposit was received), and the landlord/caretaker gets the Phase 3 alert.
4. **Given** the tenant declines, has insufficient funds, or the payment window passes without confirmation, **When** the outcome is known, **Then** no booking is confirmed, the slot is released, no landlord alert is sent, and the tenant sees why in plain language and can try again.
5. **Given** the provider's confirmation arrives after the payment window expired and the slot was released, **When** it is processed, **Then** the money is not kept: the deposit is refunded automatically and the tenant is told the slot was lost.
6. **Given** the same payment confirmation arrives more than once, **When** it is processed, **Then** the deposit is recorded as held exactly once.
7. **Given** the tenant closes the app while waiting, **When** they reopen it, **Then** they see the current state of that payment (waiting, confirmed or failed) in My viewings.

---

### User Story 2 - Deposit is refunded, forfeited or credited by clear rules (Priority: P1)

Each held deposit ends in exactly one outcome by fixed rules: refunded to the wallet it came from, forfeited, or credited toward rent on that listing. The tenant always knows which rule applies before they pay and sees the outcome afterwards.

**Why this priority**: A deposit without clear, automatic rules is a trust problem, the exact thing the product is meant to remove. Tenants must never wonder where their TSh 5,000 went.

**Independent Test**: Create held deposits and drive each booking to each end state (tenant cancels early, staff cancels, no-show, attended) and confirm the deposit outcome, the refund request sent through the gateway, and the tenant message for each.

**Acceptance Scenarios**:

1. **Given** a held deposit, **When** the tenant cancels the booking before the cancellation cut-off, **Then** the deposit is refunded in full automatically and the tenant is told.
2. **Given** a held deposit, **When** staff cancel the booking (for any reason), **Then** the deposit is refunded in full automatically and the tenant is told.
3. **Given** a held deposit, **When** staff mark the booking "No-show", **Then** the deposit is forfeited and the tenant is told why, with how to contact support if they disagree.
4. **Given** a held deposit, **When** staff mark the booking "Attended" without recording that the tenant is taking the room, **Then** the deposit is refunded in full automatically and the tenant is told.
5. **Given** a held deposit on a booking whose time has passed, **When** staff mark it "Attended – taking the room", **Then** the deposit becomes a rent credit of the full amount for that tenant on that listing, visible to the tenant, and is not refunded.
6. **Given** a held deposit, **When** staff record that the room was not as advertised, **Then** the deposit is refunded in full regardless of the booking's other outcome, and the case is flagged on the listing for staff review.
7. **Given** a refund request fails at the provider, **When** the failure is reported, **Then** the deposit shows "Refund failed", the tenant sees "refund in progress", and staff see it in a failed-refunds view and can retry it.
8. **Given** a deposit is already refunded, forfeited or credited, **When** anyone tries to move it to another outcome, **Then** the change is refused (outcomes are final, except staff reversing a forfeit to a refund on appeal).

---

### User Story 3 - Tenant sees deposit status and history (Priority: P2)

In My viewings, each booking shows its deposit status (Waiting for payment, Held, Refunded, Forfeited, Credited to rent, Refund in progress). A "Deposits" list, reached from Settings, shows every deposit with date, listing, amount, wallet and outcome, and the tenant's total rent credits.

**Why this priority**: Visibility is what makes the rules feel fair; without it, support gets every question.

**Independent Test**: With deposits in each state for one tenant, open My viewings and the Deposits screen and confirm each shows the right status and amount in Swahili and English, and that another tenant's deposits are never shown.

**Acceptance Scenarios**:

1. **Given** a tenant with deposits, **When** they open Deposits, **Then** they see each one newest first with listing title, date, amount in TSh, wallet type, last digits of the paying phone and status.
2. **Given** a booking with a held deposit, **When** the tenant opens it in My viewings, **Then** they see "Deposit held: TSh 5,000" and the rule that applies if they cancel now (refund before the cut-off; after it, they must attend or lose it).
3. **Given** a deposit credited to rent, **When** the tenant views it, **Then** they see "Credited to rent" with the listing, and the credit total on the Deposits screen.
4. **Given** a tenant who is not logged in, **When** they open Deposits, **Then** they are asked to log in.
5. **Given** another tenant's deposit, **When** a tenant tries to view it, **Then** they are refused.

---

### User Story 4 - Staff oversee and resolve deposits (Priority: P2)

Staff, in the back-office, list deposits filtered by status, provider and date; open one to see its booking, payment and refund attempts with provider references; record "taking the room" (credit) or "not as advertised" (refund); retry failed refunds; and reverse a forfeit to a refund when a tenant's appeal is accepted. Staff set the deposit amount and payment window.

**Why this priority**: Landlords don't use the app, so staff are how "taking the room" and "not as advertised" get recorded, and failed refunds need a human.

**Independent Test**: In the back-office, mark an attended booking's deposit as credited, mark another as not-as-advertised and see the refund go out, retry a failed refund, and reverse a forfeit; confirm each records who did it and when.

**Acceptance Scenarios**:

1. **Given** deposits in various states, **When** staff open the deposits list, **Then** they can filter by status, provider and date, and see amount, tenant, listing and booking.
2. **Given** a held deposit on a past booking, **When** staff mark it "Attended – taking the room", **Then** the deposit becomes credited with who did it and when; if they mark it plain "Attended", it is refunded.
3. **Given** a held deposit, **When** staff choose "Not as advertised" with a note, **Then** the refund is sent and the note and staff member are recorded.
4. **Given** a deposit with a failed refund, **When** staff retry, **Then** a new refund attempt is sent and logged.
5. **Given** a forfeited deposit, **When** staff reverse it with a reason, **Then** it is refunded and the reversal is recorded.
6. **Given** staff change the deposit amount, **When** a tenant starts a new booking, **Then** the new amount applies; deposits already paid keep their original amount.

---

### Edge Cases

- The tenant pays from a phone number different from their login number: allowed; refunds always go back to the paying number and wallet.
- The tenant changes their mind mid-payment and goes back: the pending booking and slot hold are released when the payment fails or the window ends; a late confirmation is refunded (US1 scenario 5).
- The tenant starts payment for two slots at once: refused; one pending payment per tenant at a time.
- The listing is marked rented or unpublished while a deposit is held: staff cancel the bookings per Phase 3, which refunds the deposits.
- The provider reports a refund as successful twice, or reports success after staff retried: the deposit is refunded exactly once and duplicate outcomes are logged, not applied.
- The payment provider is down: the tenant sees "payment service unavailable, try again shortly" and no booking or hold is created.
- The amount the provider reports does not match the deposit amount: the deposit is not marked held; it is flagged for staff and refunded.
- Bookings made before this phase (no deposit) keep working with their Phase 3 rules and show no deposit status.
- A scout or staff account books a viewing: pays the deposit like anyone else.
- A credited deposit whose deal later falls through before Phase 5 checkout exists: staff can refund it as a staff action with a reason.

## Requirements *(mandatory)*

### Functional Requirements

**Payment**

- **FR-001**: Every new viewing booking MUST require its own paid deposit before it becomes Confirmed; each booking's deposit has its own outcome.
- **FR-002**: The deposit amount MUST be a staff-editable integer number of TSh (default 5,000); each deposit keeps the amount it was paid with.
- **FR-003**: The tenant MUST choose the wallet (M-Pesa, Airtel Money, Mixx by Yas) and may change the paying phone (default: login phone, normalised to +255).
- **FR-004**: Starting payment MUST hold the slot for the payment window (default 10 minutes). The booking stays "Awaiting payment" during this time and is not shown to the landlord or counted as confirmed.
- **FR-005**: The booking MUST become Confirmed, and the Phase 3 alert and confirmation sent, only after the provider confirms payment of the exact amount.
- **FR-006**: If payment fails, is declined, or the window ends unconfirmed, the hold MUST be released and the pending booking closed without any landlord message.
- **FR-007**: A payment confirmed after its hold ended MUST be refunded automatically.
- **FR-008**: Provider notifications MUST be processed idempotently: the same payment or refund confirmation applied twice has the effect of once.
- **FR-009**: A tenant MUST NOT have more than one payment in progress at a time.

**Gateway**

- **FR-010**: All payment requests and refunds MUST go through a mobile-money gateway with one interface for the three wallets, a console fake for development (with a way to approve or decline a pending payment by hand) and an in-memory fake for tests; real providers are configured by environment only.
- **FR-011**: Every payment and refund attempt MUST be logged against its deposit with provider, direction, amount, provider reference, outcome, error and time.

**Outcomes**

- **FR-012**: Deposit statuses MUST be: Awaiting payment, Payment failed, Held, Refund pending, Refunded, Refund failed, Forfeited, Credited. Every change MUST go through one shared set of business rules used by the app, the provider notifications and the back-office.
- **FR-013**: Tenant cancellation before the Phase 3 cancellation cut-off, and any staff cancellation, MUST refund the deposit in full.
- **FR-014**: A No-show MUST forfeit the deposit; forfeited money stays with the platform (no landlord payout in this phase).
- **FR-015**: Marking a booking Attended MUST refund its deposit in full, unless staff mark it "Attended – taking the room", which credits it instead.
- **FR-016**: A credit MUST record the full deposit amount, tenant and listing, and stay available for the Phase 5 rent checkout. This phase records and shows the credit only.
- **FR-017**: "Not as advertised" MUST refund in full and flag the listing for staff review.
- **FR-018**: Refunded, Forfeited and Credited are final, except that staff MAY reverse a Forfeited or Credited deposit to a refund with a recorded reason.
- **FR-019**: The tenant MUST get an SMS, in their language, when a deposit is held, refunded, forfeited or credited.

**Tenant app**

- **FR-020**: Before paying, the app MUST show the amount and the refund/forfeit/credit rules in one short, plain statement.
- **FR-021**: My viewings MUST show each booking's deposit status; a Deposits screen, reached from Settings, MUST list all of the tenant's deposits and their total rent credit.
- **FR-022**: Every user-facing string and message MUST exist in English and Swahili; amounts are shown as whole TSh with thousands separators.

**Privacy & security**

- **FR-023**: A tenant MUST only see their own deposits; the paying phone is shown masked except for its last digits.
- **FR-024**: Landlord/caretaker messages MUST NOT mention deposit details or the tenant's phone.
- **FR-025**: Provider notifications MUST be accepted only when they can be authenticated as coming from the provider.

**Back-office**

- **FR-026**: Staff MUST be able to list, filter and inspect deposits and their attempt logs; record "taking the room" and "not as advertised"; retry failed refunds; reverse a forfeit or credit with a reason; and edit the deposit amount and payment window. Each action records who and when.

### Key Entities

- **Deposit**: one tenant's payment tied to one booking: amount (TSh), wallet, paying phone, status, outcome reason, who and when for each change.
- **Payment attempt**: one charge or refund request to the gateway: direction, amount, provider reference, outcome, error, time.
- **Rent credit**: a credited deposit's amount for a tenant on a listing, for Phase 5 checkout to consume.
- **Deposit settings**: amount and payment window, staff-editable.
- **Viewing booking** (Phase 3, extended): gains an "Awaiting payment" state before Confirmed and links to its deposit.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A tenant can go from choosing a slot to a confirmed, paid booking in under 2 minutes, excluding time spent on the provider's PIN prompt.
- **SC-002**: 100% of deposits end in exactly one of Refunded, Forfeited or Credited (or are visibly in progress), and none is applied twice under duplicate provider notifications.
- **SC-003**: Automatic refunds are requested within 1 minute of the event that triggers them.
- **SC-004**: 0 landlord/caretaker alerts are sent for bookings whose payment never completed.
- **SC-005**: The no-show rate on deposit-backed bookings is lower than on Phase 3 bookings without a deposit (tracked by staff over the first month).
- **SC-006**: Every deposit screen and message is available in Swahili and English, and amounts never show fractions of a shilling.

## Assumptions

- Defaults (staff-editable): deposit TSh 5,000, payment window 10 minutes.
- Payment is a push prompt to the tenant's phone (they enter their PIN); USSD codes and manual paybill entry are out of scope.
- The fee charged by the provider for collecting and refunding is absorbed by the platform; the tenant always gets the full amount back on refund.
- The Phase 3 cancellation cut-off (default 1 hour) also decides when cancelling still refunds; inside it the tenant can't cancel in the app, so the booking ends as Attended or No-show.
- Whether the tenant takes the room is recorded by staff when they mark the booking attended ("Attended – taking the room") (landlords don't use the app); there is no tenant-side "I'm taking it" button in this phase.
- Real provider integrations are not required to run the quickstart; the console and in-memory fakes are enough.
- Out of scope (later phases): advance-rent checkout that consumes the credit, landlord disbursement and platform fees (Phase 5), and partial refunds.
- Depends on Phase 1 (phone+OTP login, preferred language) and Phase 3 (bookings, cancellation cut-off, attended/no-show marking, messaging gateway).
