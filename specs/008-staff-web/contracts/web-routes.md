# Staff Web Routes and BFF Contract (Phase 8)

## Pages

All pages sit under `/{locale}/` (`en` default, `sw`). Every page except `login` requires a session. `proxy.ts` (Next 16's name for middleware) sends a page request without a `dd_staff_access` cookie to `GET /api/auth/refresh?next=<path>`, which renews the session from the refresh cookie and redirects back, or goes to `/{locale}/login?next=<path>`. The server layout re-checks with `GET /staff/me/`; a 401 there goes the same way.

| Path | Screen | API used |
|---|---|---|
| `login` | Phone → code (two steps) | `/api/auth/request`, `/api/auth/verify` |
| `dashboard` | Queue cards → filtered lists | `dashboard/` |
| `listings`, `listings/new`, `listings/[id]` | List; create/edit form with map pin, media, windows, blocked dates, signs; actions | `listings/**` |
| `listings/landlords`, `listings/landlords/[id]` | Landlords + payout account | `listings/landlords/**` |
| `listings/neighbourhoods` | Neighbourhoods (inline edit) | `listings/neighbourhoods/**` |
| `listings/favourites` | Read-only list | `listings/favourites/` |
| `scouting/requests`, `scouting/requests/[id]` | List (status, scout, duplicate filters); detail with a read-only pin map; assign dialog (active scouts only); close rejected (R) | `scouting/requests/**`, `people/users/?role=scout&is_active=true` |
| `scouting/visits`, `scouting/visits/[id]` | Review: media, map (pin vs capture), distance + mismatch/mocked badges, checklist, consent slip (`<img src="/api/staff/scouting/consents/<id>/slip">` through the proxy); approve, reject (R), confirm consent slip | `scouting/visits/**`, `scouting/consents/**` |
| `scouting/payouts` | Row selection (pending only) → bulk mark paid; revert (R) per paid row | `scouting/payouts/**` |
| `viewings`, `viewings/[id]` | Bookings; outcome actions | `viewings/bookings/**` |
| `viewings/messages` | Message log; resend | `viewings/messages/**` |
| `deposits`, `deposits/[id]`, `deposits/attempts` | Deposits; attempts (+Sim) | `deposits/**` |
| `deals`, `deals/[id]` | Deal detail with step panel: offer form → (tenant steps) → landlord signing (NIDA → code) → payout | `deals/**` |
| `deals/payments`, `deals/payout-attempts` | Payments and attempts (+Sim) | `deals/payments/**`, `deals/payout-attempts/**` |
| `signs`, `signs/[id]` | Signs; revoke, reissue, print | `signs/**` |
| `print/signs/[id]` | A4 print page (no shell; `window.print()` button) | `signs/<id>/`, `signs/<id>/qr.svg` |
| `rent`, `rent/start`, `rent/[id]` | Tenancies; start wizard (eligible deal → dates → code); month table with actions | `rent/**` |
| `rent/payments`, `rent/payout-attempts` | (+Sim) | `rent/payments/**`, `rent/payout-attempts/**` |
| `bills`, `bills/[id]`, `bills/saved-accounts` | Purchases; retry/refund (+Sim) | `bills/**` |
| `moving`, `moving/[id]`, `moving/movers`, `moving/payout-attempts` | Moves (quote dialog), partners | `moving/**` |
| `financing`, `financing/[id]`, `financing/commissions` | Applications (+Sim decision), commissions | `financing/**` |
| `settings`, `settings/[name]` | One form per settings row | `settings/**` |
| `people`, `people/[id]`, `people/otp-codes` | Users; OTP log | `people/**` |
| `audit` | Audit trail with filters; also embedded as "History" on every detail page (`audit/?object_type=&object_id=`) | `audit/` |

**Shared UI rules**:
- Lists keep their filters, search and page in the URL query, so a dashboard card links straight to a filtered list.
- Action buttons come from the detail's `allowed_actions`, or else from the status. Buttons marked R/N/Ref open a dialog with a required field. Sim buttons render only when `meta.console[flag]` is true.
- A 409 refetches and shows a toast with the current status. A 401 from the proxy (after the refresh failed) goes to `login?next=`, and unsaved form values are kept in `sessionStorage` for that path.
- Navigation is a sidebar on desktop and a drawer below 768 px; tables collapse into cards on phones.

## BFF route handlers (`web/app/api/…`)

| Method | Path | Behaviour |
|---|---|---|
| POST | `/api/auth/request` | `{phone}` → forwards to `staff/auth/otp/request/`. Rate limit: 10 per IP per 10 min (in-memory) → 429 |
| POST | `/api/auth/verify` | `{phone, code}` → forwards to `staff/auth/otp/verify/`. On 200 sets the `dd_staff_access` and `dd_staff_refresh` cookies and returns `{user}` (never the tokens) |
| POST | `/api/auth/refresh` | Uses the refresh cookie → sets new cookies (204); 401 clears them |
| GET | `/api/auth/refresh?next=` | As POST, then redirects to `next` (same-origin paths only), or to login when the refresh fails |
| POST | `/api/auth/logout` | Clears both cookies → 204 |
| GET | `/api/auth/logout` | Clears both cookies and redirects to login |
| GET | `/media/[...path]` | Streams listing media from `API_INTERNAL_URL/media/` at request time (passes `Range`) |
| ANY | `/api/staff/[...path]` | Forwards method, query and body (streamed, including multipart) to `API_INTERNAL_URL/api/v1/staff/<path>` with the bearer token. It refreshes first when the access token has under 30 s left (a streamed body can't be replayed); on a 401 for a buffered request it refreshes once and retries. It passes through status, JSON, `Content-Type`, `Content-Disposition`, `Cache-Control` and `X-Staff-Action`. It refuses requests whose `Origin` is not the web's own origin (403) |

**Environment**: `API_INTERNAL_URL` (e.g. `http://api:8000`), `COOKIE_SECURE` (default `true`; `false` for local http), `NEXT_PUBLIC_DEFAULT_LOCALE=en`.
