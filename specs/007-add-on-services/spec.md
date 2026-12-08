# Feature Specification: Add-on Services (Bill Pay, Moving Trucks, Rent-Split Financing)

**Feature Branch**: `007-add-on-services`

**Created**: 2026-12-08

**Status**: Draft

## Clarifications

### Session 2026-12-08

- Q: Which add-on services does Phase 7 cover? → A: All three from the roadmap (LUKU/DAWASA bill pay, moving truck booking, rent-split financing), each its own user story and independently shippable.
- Q: Who funds rent-split financing? → A: A partner lender. The platform only refers the tenant and earns a referral commission; it never lends its own money or collects instalments.
- Q: How are moving trucks dispatched? → A: Staff-mediated. Staff assign a partner mover and send a quote; the tenant pays in the app; no automated dispatch.
- Q: How is bill pay fulfilled and charged? → A: Through a bill-pay provider behind an interface (a local fake until a real provider is chosen), paid by mobile money with a flat convenience fee on top of the bill amount.

**Input**: User description: "Phase 7: Add-on services for tenants (Digital Dalali, Dar es Salaam). US1 (P1) LUKU/DAWASA bill pay with saved meters/accounts, mobile-money payment plus a flat fee, token/receipt in app and by SMS, automatic refund when vending fails, staff retry/refund. US2 (P2) Moving truck booking (Kirikuu / Canter): tenant request, staff assign a partner mover and quote with expiry, tenant pays in-app, mover SMS job sheet without landlord data, staff mark completed which pays the mover minus a commission, cancellation/refund rules. US3 (P3) Rent-split financing via a partner lender (referral only): application with explicit consent on an offered deal, asynchronous lender decision, tenant accepts the lender's plan, the lender funds the deal total and the deal becomes paid as if the tenant paid, referral commission owed by the lender, refunds after cancellation go back to the lender. Cross-cutting: integer TSh, Africa/Dar_es_Salaam, sw/en, logged messages, no landlord data, a Services hub in the app, staff operate everything in the back-office. Out of scope: real provider integrations, automated mover dispatch, platform-funded loans, landlord-side add-ons."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Tenant buys a LUKU token or pays a DAWASA bill (Priority: P1)

A tenant who has moved in opens Services → Bill pay. For electricity they pick LUKU, type their meter number (or pick a saved meter such as "Nyumbani"), enter how much to buy and choose their wallet (M-Pesa, Airtel Money or Mixx by Yas). The app shows the amount, the platform's small convenience fee and the total, and the customer name the provider returns for that meter, so they can check it is the right meter before paying. They approve the prompt on their phone; within moments the app shows the 20-digit token and the units bought, and the same token arrives by SMS. For water they pick DAWASA, enter their account number, see the outstanding bill and pay all of it or part of it. If the provider cannot deliver after the money was taken, the tenant is refunded in full automatically and told so.

**Why this priority**: It is fully automated, needs no staff, works for any logged-in tenant on day one, and is a repeat monthly reason to open the app after move-in, which is the point of add-on services.

**Independent Test**: With the fake payment and bill-pay providers, buy a LUKU token for a valid meter, approve the payment in the fake, and confirm the purchase shows the token, an SMS with the token was logged, and the amount charged equals amount + fee. Repeat with the bill-pay fake set to fail, and confirm the tenant is refunded the full total and told.

**Acceptance Scenarios**:

1. **Given** a logged-in tenant, **When** they enter a LUKU meter number, **Then** the app looks it up and shows the customer name on that meter before payment, or a clear "meter not found" error.
2. **Given** a valid meter, **When** the tenant enters an amount, **Then** it must be a whole TSh amount within the minimum and maximum set by staff, and the app shows amount, convenience fee and total before they pay.
3. **Given** the tenant pays and the mobile-money provider confirms the exact total, **When** the bill-pay provider returns a token, **Then** the purchase shows the token and units in the app and in their purchase history, and the token is sent to the tenant by SMS in their language.
4. **Given** the tenant enters a DAWASA account number, **When** it is looked up, **Then** the app shows the account name and the outstanding bill; the tenant can pay the full bill or a part of it no lower than the minimum, and gets a receipt number in the app and by SMS when it is posted.
5. **Given** the payment is declined, fails or times out, **When** the outcome is known, **Then** nothing is sent to the bill-pay provider, the purchase shows as not paid, and the tenant can try again.
6. **Given** the payment succeeded but the bill-pay provider fails, **When** the failure is known, **Then** the tenant is refunded the full total (amount + fee) automatically, is told by SMS and in the app, and staff see the failure in the back-office.
7. **Given** the same payment confirmation arrives twice, **When** it is processed, **Then** the token is bought once and the tenant is charged once.
8. **Given** a tenant has used a meter or account, **When** they choose to save it with a nickname, **Then** it appears as a one-tap choice next time; they can rename or delete it.

---

### User Story 2 - Staff fix a failed bill payment (Priority: P1)

A staff member sees, in the back-office, every bill purchase with its status and filters to the ones where the provider failed or the refund failed. For a provider failure that was not yet refunded (for example the provider was down for a minute), staff can retry the purchase; for a failed refund they can retry the refund or record a manual refund with a reference.

**Why this priority**: Money has been taken from the tenant in these cases; without a staff path the tenant is stuck. It ships with User Story 1.

**Independent Test**: With the refund fake set to fail, make a purchase whose vend fails, confirm it shows under "refund failed", retry the refund and confirm it becomes refunded with who/when recorded.

**Acceptance Scenarios**:

1. **Given** bill purchases, **When** staff filter by status, **Then** they can see failed vends, pending and failed refunds, with tenant, type, meter/account, amount, fee and every payment and provider attempt.
2. **Given** a refund failed, **When** staff retry it or record a manual refund with a bank/wallet reference, **Then** the purchase becomes refunded, the tenant is told, and who did it, when and why is recorded.
3. **Given** a vend failed and the automatic refund has not been sent yet, **When** staff retry the vend and it succeeds, **Then** the tenant gets the token and no refund is sent; a purchase is never both vended and refunded.

---

### User Story 3 - Tenant books a moving truck (Priority: P2)

A tenant who is about to move opens Services → Moving and asks for a truck: Kirikuu (small, a room's worth) or Canter (large, a house's worth), the day and a time window (morning, midday or afternoon), the pickup point on a map with a short note ("behind the mosque, blue gate"), the destination (filled in for them with their new home when they have closed a deal through the platform) and how many helpers they want. Staff receive the request, call a partner mover and send the tenant a quote in TSh that is valid for a limited time. The tenant sees the quote in the app (and gets an SMS), accepts and pays by mobile money. The mover gets an SMS job sheet; the tenant gets a confirmation with the mover's name and phone. On the day, after the move, staff mark it completed and the mover is paid.

**Why this priority**: High value at exactly the moment the platform has the tenant's attention (deal closing), but it needs staff and partner movers, so it is less automatic than bill pay.

**Independent Test**: As a tenant with a closed deal, request a Kirikuu move (destination pre-filled), quote it in the back-office with a partner mover, accept and pay in the app with the fake provider approving, and confirm the mover's SMS has the pins, time and tenant first name and phone but nothing about the landlord; mark it completed and confirm one mover payout of quote − commission.

**Acceptance Scenarios**:

1. **Given** a logged-in tenant, **When** they request a move, **Then** they must choose a truck size, a date from tomorrow up to 30 days ahead, a time window, a pickup point and a destination point, and may add notes and 0–4 helpers; the request shows as "Waiting for a quote".
2. **Given** the tenant has a closed deal, **When** they open the request form, **Then** the destination is pre-filled with that home (they can change it); tenants without a deal pick it on the map.
3. **Given** a new request, **When** staff assign a partner mover and enter a price in whole TSh, **Then** the tenant sees the quote with the price and its expiry time in the app and gets an SMS; the quote is valid for the offer window set by staff (default 24 hours).
4. **Given** a quote, **When** the tenant accepts and the mobile-money provider confirms the exact amount, **Then** the move is booked, the tenant gets a confirmation with the mover's name and phone, and the mover gets an SMS job sheet with date, time window, pickup and destination points and notes, truck size, helpers and the tenant's first name and phone.
5. **Given** a quote is not paid before it expires, **When** the expiry passes, **Then** it shows as expired, the tenant is told and can ask again, and a payment confirmed after expiry is refunded in full.
6. **Given** a booked move, **When** the tenant cancels at least 24 hours before the start of the time window, **Then** they are refunded in full; less than 24 hours before, the app does not offer cancellation and tells them to contact support.
7. **Given** a booked move, **When** staff cancel it (for example the mover cannot come) with a reason, **Then** the tenant is refunded in full and both the tenant and the mover are told.
8. **Given** a booked move, **When** staff mark it completed, **Then** the mover is paid the quote minus the platform commission (rounded to whole TSh) to their payout wallet, every payout attempt is logged, staff can retry a failed payout, and the mover is never paid twice for one move.
9. **Given** any move, **When** the tenant views it, **Then** they see its status (waiting for quote, quoted, expired, booked, completed, cancelled) and, once booked, the mover's name and phone; messages to the mover never contain the landlord's name, phone or anything about the landlord.

---

### User Story 4 - Staff run moves and partner movers (Priority: P2)

Staff keep a list of partner movers (name, phone, truck sizes they run, payout wallet, active or not). They see move requests by status and date, quote them, cancel them, mark them completed and retry failed mover payouts. They can set the default offer window and the platform commission.

**Why this priority**: User Story 3 cannot happen without it; it ships with it.

**Independent Test**: Add a partner mover, quote a request with them, mark it completed and confirm the payout uses the commission rate stored on that move even after staff change the default rate.

**Acceptance Scenarios**:

1. **Given** partner movers, **When** staff quote a request, **Then** they can only pick an active mover who runs the requested truck size.
2. **Given** a move is quoted, **When** staff look at it, **Then** they see the price, the commission rate and mover share stored with the quote, the expiry, and the payment and payout history.
3. **Given** staff change the commission or offer window, **When** later quotes are made, **Then** they use the new values; existing quotes keep theirs.
4. **Given** any staff action on a move (quote, cancel, complete, retry payout), **When** it is taken, **Then** who did it, when and why (for cancellations) is recorded.

---

### User Story 5 - Tenant splits their advance rent with a partner lender (Priority: P3)

A tenant has been offered a room through the platform but cannot pay 3 or 6 months of advance rent at once. On the deal screen, under the payment options, they tap "Split my advance rent". They see who the lender is and what will be shared, answer two questions (monthly income band and where their income comes from) and tick that they agree to share their name, phone, NIDA-verified name and the deal amount with the lender. A short while later the app (and an SMS) tells them the answer. If approved, they see the lender's plan (for example 6 monthly instalments of TSh 92,000, total TSh 552,000), which is the lender's offer, not the platform's, and accept it. Once they have signed the lease, the lender pays the deal total and the deal moves on exactly as if the tenant had paid: the landlord signs and is paid in full. The tenant repays the lender directly. If declined, the normal payment options are still there.

**Why this priority**: It unlocks tenants who cannot afford the lump sum and earns a referral commission, but it depends on a lender partnership and on the deal flow; the platform works without it.

**Independent Test**: With the fake lender, apply on an offered deal with consent, deliver an "approved" decision via the signed callback, accept the plan after the tenant has signed, deliver the lender's "funded" confirmation, and confirm the deal is paid with the funding source shown as the lender, the landlord-signing window starts, and one referral commission record is created at the configured percent.

**Acceptance Scenarios**:

1. **Given** a deal that is offered or signed by the tenant but not paid, **When** the tenant opens the deal, **Then** they see "Split my advance rent" next to the normal payment options; it is not shown for any other deal status or when an application is already open.
2. **Given** the tenant starts an application, **When** they submit, **Then** they must pick an income band and an income source and explicitly agree to share the listed data with the named lender (the NIDA-verified name is shared only if the tenant has already signed the lease; otherwise their account name); the system records who agreed, when and to what text; without agreement nothing is sent.
3. **Given** an application is sent, **When** the lender's decision arrives, **Then** the tenant is told in the app and by SMS: approved (with the lender's plan: number of instalments, instalment amount, total repayable), or declined (with the normal payment options still available). Decisions that do not carry a valid signature are rejected.
4. **Given** an approved application, **When** the tenant accepts the plan, **Then** they must already have signed the lease (or are asked to sign first), and the lender is asked to fund the deal total.
5. **Given** the lender confirms funding of the exact deal total, **When** it is processed, **Then** the deal becomes paid exactly as after a tenant payment (rent credit used, landlord signing window starts, receipts sent), with the deal showing it was funded by the lender, and a referral commission owed by the lender is recorded at the rate stored on the application.
6. **Given** the lender confirms the wrong amount, or funds a deal that is no longer payable (expired, cancelled or already paid), **When** it is processed, **Then** the deal is not marked paid by it and the money is returned to the lender, never to the tenant.
7. **Given** a lender-funded deal is cancelled before the landlord signs (including when the landlord signing window passes), **When** the refund is made, **Then** it goes back to the lender in full, never to the tenant, and the referral commission is voided.
8. **Given** an application gets no decision within 48 hours, or the deal's offer expires or the deal is paid another way first, **When** that happens, **Then** the application is closed as expired or withdrawn and the tenant can pay normally; the tenant can also withdraw an open application themselves.
9. **Given** any financing screen or message, **When** it is shown, **Then** it makes clear the platform is not the lender and the plan's figures come from the lender.

---

### User Story 6 - Staff track lender referrals (Priority: P3)

Staff see every financing application by status, with the consent record and the lender's decision. For funded deals they see the referral commission owed by the lender and mark it received with a reference once the lender pays it. They set the default commission rate and which lender is active.

**Why this priority**: It is how the platform gets paid for the referral, but the tenant flow works without it on day one.

**Independent Test**: For a funded application, mark its referral commission received with a reference and confirm it shows as received with who/when; cancel the deal and confirm an unreceived commission is voided.

**Acceptance Scenarios**:

1. **Given** applications, **When** staff filter by status (sent, approved, declined, accepted, funded, expired, withdrawn), **Then** they see the tenant, deal, amount, lender, decision and the consent record.
2. **Given** a referral commission owed, **When** staff mark it received with a reference, **Then** it is recorded with who and when; a voided commission cannot be marked received.
3. **Given** staff change the referral rate, **When** new applications are made, **Then** they use the new rate; existing applications keep theirs.

---

### User Story 7 - Tenant finds the services in the app (Priority: P1)

A tenant opens Settings (or My home) and taps Services. They see Bill pay and Moving with a short line each, and their recent purchases and moves. Rent-split financing is not on this screen; it appears only on a deal that can use it.

**Why this priority**: It is the entry point for User Stories 1 and 3.

**Independent Test**: Open Services from Settings and from My home, confirm both tiles open their screens, and that the screen is fully translated in Swahili and English.

**Acceptance Scenarios**:

1. **Given** a logged-in tenant, **When** they open Services, **Then** they see Bill pay and Moving tiles and links to their purchase and move history.
2. **Given** a logged-out user, **When** they open Services and pick a service, **Then** they are asked to log in first and come back to where they were.
3. **Given** the app language is Swahili or English, **When** any add-on screen or message is shown, **Then** it is fully in that language.

---

### Edge Cases

- A LUKU meter that is blocked or unknown at the provider: lookup fails with a clear message and no payment is started.
- The provider returns a token after a long delay: the purchase stays "processing" and the tenant sees it update when the token arrives; the SMS is sent then.
- The tenant leaves the app while waiting: the token is still delivered by SMS and appears in purchase history.
- A DAWASA bill of zero: the app says there is nothing to pay; overpaying is not allowed (the amount cannot exceed the outstanding bill).
- Two bill purchases for the same meter in quick succession: allowed, each is a separate purchase; a second wallet prompt is not started while the first payment for the same purchase is still pending.
- The tenant requests a move for a date with no partner mover available: staff cancel the request with a reason; no money was taken, the tenant is told.
- The mover does not show up: staff cancel the booked move, the tenant is refunded in full and no mover payout is made.
- The tenant pays a quote at the same moment it expires: if the provider confirms after expiry, the payment is refunded in full and the tenant is told to ask for a new quote.
- A partner mover's payout wallet is missing or wrong: the payout fails, is listed for staff, and can be retried after the wallet is fixed.
- The lender approves after the tenant already paid the deal another way: the application is closed as withdrawn, and any later funding confirmation is returned to the lender.
- The lender funds a deal while the tenant is also paying by mobile money: whichever is confirmed first pays the deal; the other is refunded to whoever paid it (the lender's money to the lender, the tenant's to the tenant).
- The tenant has a rent credit from a deposit: the lender funds the deal total after the credit, just as the tenant would pay.
- A message fails to send: it is logged for staff to resend and never undoes a payment, vend, booking or funding.

## Requirements *(mandatory)*

### Functional Requirements

**Bill pay (LUKU and DAWASA)**

- **FR-001**: Logged-in users MUST be able to buy a LUKU token by meter number and amount, and pay a DAWASA bill by account number and amount.
- **FR-002**: Before payment the system MUST look up the meter or account with the bill-pay provider and show the customer name (and for DAWASA the outstanding bill); an unknown or blocked meter/account MUST stop the purchase with a clear message.
- **FR-003**: LUKU amounts MUST be whole TSh between a staff-set minimum and maximum; DAWASA amounts MUST be whole TSh between the staff-set minimum and the outstanding bill.
- **FR-004**: The tenant MUST pay amount + a flat convenience fee (staff-set, stored on each purchase) by M-Pesa, Airtel Money or Mixx by Yas, and see amount, fee and total before paying.
- **FR-005**: The system MUST ask the bill-pay provider to deliver only after the payment provider confirms the exact total; a purchase MUST be delivered at most once even if confirmations repeat.
- **FR-006**: On delivery the tenant MUST see the LUKU token and units (or the DAWASA receipt number) in the app and get it by SMS in their language.
- **FR-007**: If delivery fails, or a payment for the purchase arrives with a wrong amount, the system MUST refund the full amount paid automatically and tell the tenant; a purchase MUST never be both delivered and refunded.
- **FR-008**: Tenants MUST see their purchase history (newest first, paginated) with status, meter/account, amount, fee, token or receipt, and date.
- **FR-009**: Tenants MUST be able to save meters and accounts with a nickname, and rename or delete them; saved entries are private to the tenant.
- **FR-010**: Staff MUST be able to list and filter purchases by type and status, see every payment and provider attempt, retry a failed delivery that has not been refunded, retry a failed refund, and record a manual refund with a reference; each action MUST record who, when and why.

**Moving trucks**

- **FR-011**: Logged-in users MUST be able to request a move with truck size (Kirikuu or Canter), date (tomorrow to 30 days ahead), time window (morning 08:00–11:00, midday 11:00–14:00, afternoon 14:00–17:00), pickup point and note, destination point and note, and 0–4 helpers.
- **FR-012**: If the user has a closed deal, the destination MUST be pre-filled with that home's location; the user can change it.
- **FR-013**: Staff MUST be able to manage partner movers (name, phone, truck sizes, payout wallet, active) and quote a request by choosing an active mover who runs that truck size and a whole-TSh price; the quote MUST store the price, the commission rate and the mover share at that moment and expire after the staff-set offer window (default 24 hours).
- **FR-014**: The tenant MUST be told of a quote in the app and by SMS, and be able to accept and pay it by mobile money before it expires; the move is booked only when the provider confirms the exact amount.
- **FR-015**: On booking, the tenant MUST get a confirmation with the mover's name and phone, and the mover MUST get an SMS job sheet with date, time window, truck size, helpers, pickup and destination points (as map links) and notes, and the tenant's first name and phone; nothing about any landlord.
- **FR-016**: Unpaid quotes MUST expire automatically; payments confirmed after expiry or cancellation MUST be refunded in full.
- **FR-017**: Tenants MUST be able to withdraw a request that has not been paid at any time, and cancel a booked move in the app until 24 hours before the start of its time window, with a full refund; staff MUST be able to cancel any request or booked move with a reason, with a full refund of anything paid; both parties MUST be told.
- **FR-018**: When staff mark a booked move completed, the system MUST pay the mover their stored share through the payout provider, log every attempt, let staff retry failed payouts, and never pay a move twice.
- **FR-019**: Tenants MUST see their moves (newest first, paginated) with status, details, price and, once booked, the mover's name and phone.

**Rent-split financing**

- **FR-020**: For a deal that is offered or signed by the tenant but not yet paid, the deal's own tenant MUST be able to apply for rent-split financing with the active partner lender; at most one open application per deal.
- **FR-021**: The application MUST include an income band and income source, and MUST record the tenant's explicit consent (who, when, the consent text and lender shown) to share their name, phone, NIDA-verified name and the deal amount; nothing is sent to the lender without it, and nothing else (no landlord data, no listing location) is ever sent.
- **FR-022**: The lender's decisions and funding confirmations MUST arrive as signed messages; unsigned or wrongly signed messages MUST be rejected, and repeats MUST be applied once.
- **FR-023**: On approval the tenant MUST see the lender's name and plan (instalment count, instalment amount, total repayable) marked as the lender's offer, and be able to accept it once the lease is signed by the tenant, or decline it.
- **FR-024**: When the lender confirms funding of the exact deal total for a payable deal, the deal MUST become paid exactly as after a tenant payment, recorded as funded by the lender; any other funding (wrong amount, deal not payable) MUST be returned to the lender.
- **FR-025**: If a lender-funded deal is cancelled before the landlord signs, the refund MUST go to the lender, never the tenant.
- **FR-026**: For each lender-funded deal the system MUST record a referral commission owed by the lender (rate stored on the application × amount funded, whole TSh); it MUST be voided if the deal is cancelled, and staff MUST be able to mark it received with a reference.
- **FR-027**: Applications without a decision after 48 hours, applications whose deal expires, is cancelled or is paid another way, and applications the tenant withdraws MUST be closed; the normal payment options MUST stay available whenever no funding has been confirmed.
- **FR-028**: Staff MUST be able to list applications by status with the consent record, decision and commission, and set the referral rate and the active lender.

**Cross-cutting**

- **FR-029**: The app MUST have a Services screen reachable from Settings and My home with Bill pay and Moving; rent-split financing appears only on eligible deals.
- **FR-030**: All add-on screens and messages MUST be available in Swahili and English; messages MUST go through the existing messaging channels, be logged, and a failed send MUST NOT undo a payment, delivery, booking or funding.
- **FR-031**: No add-on response, screen or message (to tenants, movers or lenders) MUST contain a landlord's name, phone, payout details or a listing's exact location, except that the tenant's own destination point for a move may be their closed deal's home.
- **FR-032**: Tenants MUST only ever see their own purchases, saved accounts, moves and applications.
- **FR-033**: All money MUST be whole TSh and all dates, windows and expiries MUST use Dar es Salaam time.

### Key Entities

- **Bill settings**: Staff-editable: convenience fee, LUKU minimum and maximum, DAWASA minimum.
- **Saved account**: A tenant's saved LUKU meter or DAWASA account: type, number, nickname, customer name last seen.
- **Bill purchase**: One LUKU or DAWASA purchase: tenant, type, number, customer name, amount, fee (snapshot), total, status (awaiting payment, payment failed, paid, delivered, delivery failed, refund pending, refunded, refund failed), token/units or receipt, provider attempts.
- **Bill payment**: One collection or refund attempt for a purchase by mobile money, with a unique reference, amount, provider result.
- **Moving settings**: Staff-editable commission percent, quote offer window, cancellation cut-off (24 h).
- **Partner mover**: Name, phone, truck sizes, payout wallet (provider + phone), active.
- **Move request**: Tenant, truck size, date, time window, pickup and destination points with notes, helpers, status (waiting for quote, quoted, expired, booked, completed, cancelled by tenant, cancelled by staff), quote (mover, price, commission rate and mover share snapshot, expiry), who/when/why for staff actions.
- **Move payment**: Collection or refund attempt for a move by mobile money.
- **Mover payout**: The mover's share for one completed move, with every attempt and its result.
- **Financing settings / lender**: Active partner lender (name, consent text), referral commission percent, decision timeout (48 h).
- **Financing application**: Tenant, deal, amount, income band and source, consent record, rate snapshot, status (sent, approved, declined, accepted, funded, expired, withdrawn), lender plan, lender references.
- **Lender funding**: The lender's funding (or return of funds) for one deal: amount, reference, result.
- **Referral commission**: Owed by the lender for one funded deal: amount, status (owed, received, voided), received reference, who/when.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A tenant can buy a LUKU token from opening Services to seeing the token in under 90 seconds, excluding time waiting for the providers.
- **SC-002**: 100% of bill purchases end either delivered or fully refunded; none is both, and none is charged twice (checked by automated tests with duplicate confirmations and provider failures).
- **SC-003**: A tenant can request a move in under 2 minutes, and a staff member can quote a request in under 1 minute.
- **SC-004**: For every completed move, mover share + platform commission equals the price paid to the shilling, and no mover is paid twice for a move (checked by automated tests).
- **SC-005**: 100% of add-on responses and messages to tenants, movers and lenders contain no landlord name, phone or payout details and no listing exact location other than the tenant's own move destination (checked by automated tests).
- **SC-006**: No data is ever sent to a lender without a recorded consent, and every lender-funded refund goes to the lender (checked by automated tests).
- **SC-007**: A lender-funded deal follows the same landlord signing and payout path as a tenant-paid deal, with no difference visible to the landlord.
- **SC-008**: Every add-on screen and message is available in Swahili and English.

## Assumptions

- Add-on services are open to any logged-in user (not only those with a closed deal); the destination pre-fill and the financing button are the only deal-linked parts.
- Add-on payments use mobile money only (M-Pesa, Airtel Money, Mixx by Yas); bank transfer is not offered because bill pay is instant and quotes expire quickly.
- Default settings (staff can change them): bill convenience fee TSh 500; LUKU minimum TSh 1,000 and maximum TSh 500,000; DAWASA minimum TSh 1,000; moving commission 10%; quote offer window 24 hours; tenant cancellation cut-off 24 hours; financing referral commission 3% of the amount funded; lender decision timeout 48 hours.
- Real bill-pay, lender and mover providers are not integrated in this phase; each sits behind an interface with a local fake for development and tests, and a real provider is plugged in later through configuration.
- The platform absorbs payment-provider fees; refunds are always the full amount paid, including the convenience fee.
- Movers do not use the app; they are reached by SMS and paid to a mobile-money wallet. Price negotiation with the mover happens off-platform before staff enter the quote.
- Truck sizes are Kirikuu (small pickup, about one room) and Canter (light truck, about a house); prices are not computed by the system.
- The lender's plan figures are the lender's; the platform displays them and does not compute interest. Repayment, collections and credit decisions are entirely the lender's.
- The lender funds the deal total the tenant would otherwise pay (rent × months + commission − any rent credit). Financing covers deal payments only, not managed monthly rent.
- There is one active lender at a time.
- Out of scope: real provider integrations, automated mover dispatch or tracking, platform-funded loans or instalment collection, financing for monthly rent, other utilities (TV, internet), landlord-side add-ons, and ratings of movers.
- Depends on Phase 1 (login, users), Phase 3 (messaging gateway and notification log), Phase 4 (mobile-money gateway and payment callbacks), Phase 5 (deals, lease signing, deal payment, payouts, My home) and Phase 6 (My home extensions).
