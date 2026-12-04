# Digital Dalali — Phase Roadmap

Each phase is a Spec Kit feature (`specs/NNN-*`) delivering a working end-to-end slice
(Postgres/PostGIS + Django API + Flutter app + tests). See `docs/source-of-truth.md`.

| # | Phase | Scope |
|---|-------|-------|
| 1 | Foundation & verified-listing browsing | Docker Postgres/PostGIS, Django API, Flutter app shell, phone+OTP login, browse/filter verified listings, listing detail with walkthrough video, favourites, Swahili/English. Listings created by staff in Django admin. |
| 2 | Landlord request + Scout Mode | "Nina Chumba / Nyumba" one-tap request (location pin + phone), scout assignments, GPS-locked video capture, LUKU/DAWASA checklist, landlord consent, staff approval, per-listing scout payout ledger. |
| 3 | Viewing scheduler + notifications | Book viewing slots, SMS/WhatsApp alerts to landlord/caretaker with tenant profile, masked contact routing. |
| 4 | Refundable commitment deposit | TSh 5,000 deposit via mobile-money gateway abstraction (M-Pesa, Airtel Money, Mixx by Yas); credit-to-rent and refund rules. |
| 5 | Deal closing | Advance-rent checkout, split disbursement (landlord payout + platform fee), tenant commission, bilingual digital lease signed with NIDA verification + SMS OTP. |
| 6 | QR gate signs + landlord management | "Inapangishwa — Scan Kuona Ndani" QR signs with deep links; optional 5% rent-collection management and reminders. |
| 7 | Add-on services | Moving truck booking (Kirikuu/Canter), LUKU/DAWASA bill pay, rent-split financing. |

Launch market: Sinza (Kijiweni / Mori / Palestina) and Kinondoni (Studio / Biafra).
