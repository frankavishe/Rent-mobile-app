# Research: Landlord Request + Scout Mode

Decisions taken to resolve the open points in the plan's Technical Context. Each item: Decision / Rationale /
Alternatives considered.

## R1. Where the new domain lives (backend)

- **Decision**: New Django app `scouting` containing `LandlordRequest`, `ScoutVisit`, `LandlordConsent`,
  `ScoutPayout`, `ScoutSettings`. `listings.Listing` gains verification-metadata fields and a `water_source` field;
  `accounts.OTPCode` gains a `purpose` field.
- **Rationale**: Keeps the tenant-facing `listings` app free of scout data (privacy is easier to reason about), and the
  new app depends on `listings`/`accounts`, never the reverse.
- **Alternatives**: Putting everything in `listings` (mixes private workflow data with tenant serializers); one app per
  entity (too fragmented for one phase).

## R2. Scout role and gating

- **Decision**: Reuse the existing `User.role` field (`Role.SCOUT` already exists). A DRF permission `IsScout`
  (`role == scout and is_active`) guards every `/scout/` endpoint and returns 403 `code=not_scout`. The mobile app reads
  `role` from the existing `GET /me/` response. Revoking the role (role changed away from scout in admin) triggers a
  `post_save` handler that returns that scout's open assignments (Assigned/Visited) to New and clears the assignee.
- **Rationale**: No migration on `User`; `/me/` already exposes `role`.
- **Alternatives**: Django groups/permissions (heavier, and the app would need another endpoint to read them).

## R3. Consent codes (SMS)

- **Decision**: Add `purpose` (`login` | `consent`) and nullable `subject_id` to `OTPCode`; generalize
  `accounts.otp.issue_code(phone, purpose=..., message=...)` and add `check_code(phone, code, purpose)` that runs the
  existing expiry/attempt/single-use rules without creating a user. `verify_code` (login) calls `check_code` with
  `purpose=login`, so login behaviour is unchanged. Rate limits (resend 60 s, 5/hour, 5 attempts, 5-minute TTL) are
  shared settings, scoped per (phone, purpose).
- **Rationale**: FR-019 says consent codes use the same rules as login codes; one hardened implementation and its
  tests are reused. A login code can never satisfy consent and vice versa.
- **Alternatives**: A separate consent-code model (duplicates the security logic).

## R4. Manual consent (paper slip)

- **Decision**: The slip photo is uploaded with the visit and stored through a **private storage** (`PRIVATE_MEDIA_ROOT`,
  not under `MEDIA_URL`, never served by the public media route). Staff view it through a staff-only admin view that
  streams the file. Approval requires `consent.confirmed_by` set for `method=manual`.
- **Rationale**: The slip contains the landlord's name and signature (Constitution II). Public media URLs are guessable.
- **Alternatives**: Normal `MEDIA_ROOT` (leaks through `/media/`); signed URLs (needs a storage provider not yet in use).

## R5. Live capture, GPS and the poster image (mobile)

- **Decision**: Use the `camera` package for live preview and recording (no `image_picker`, so no gallery is possible).
  Just before `startVideoRecording` the app calls `takePicture()` and uses that still as the video poster, which
  `ListingMedia` requires for videos. Resolution preset `medium` (≈480p) and a 3-minute auto-stop keep files around
  20–40 MB. `geolocator` gives the fix at recording start (lat, lng, accuracy, timestamp, `isMocked`). Recording is
  blocked without a fix or permission. Camera and location sit behind `CaptureService` and `LocationService`
  interfaces so widget tests use fakes.
- **Limits**: the 3-minute cap is enforced on the phone only; the server relies on the existing 200 MB file limit
  (`VIDEO_MAX_BYTES`). A fix with accuracy worse than 100 m prompts the scout to wait or "record anyway"; the server
  stores the accuracy without blocking.
- **Rationale**: Satisfies FR-011/FR-012 with no server-side video processing (no ffmpeg in the container).
  `isMocked` is shown to staff as an extra trust signal.
- **Alternatives**: `video_thumbnail` package for posters (extra native dependency); server-side ffmpeg (heavier image);
  `image_picker` camera mode (also exposes gallery flows and less control over length).

## R6. Location-mismatch check

- **Decision**: The server is authoritative: on submit it computes the geodesic distance (PostGIS
  `Distance` on geography) between the capture point and the request pin, stores `distance_m`, sets
  `location_mismatch = distance_m > 150`, and refuses with 400 `code=mismatch_explanation_required` when there is a
  mismatch and no explanation. The app computes the same distance offline (latlong2 `Distance`) only to warn the scout
  early.
- **Rationale**: The client can't be trusted for the flag; the offline warning keeps the UX usable with no data.

## R7. Offline capture and the upload queue

- **Decision**: The scout's assignment list is cached as JSON in the app documents directory (via `path_provider`) after
  every successful load. A visit draft is a JSON file plus captured files in a per-visit folder; a `VisitQueue`
  service lists drafts with state `editing | waiting | uploading | failed`. Submission is **one multipart request**
  (`POST /scout/assignments/{id}/visit/`) carrying checklist fields, capture metadata, video, poster, photos and the
  optional consent slip, plus a client-generated `client_visit_id` (UUID) used as an idempotency key, so a retry after a
  timeout never creates a second visit. The queue retries when the Scout tab opens, on app resume, and on tap.
  Drafts are deleted after a 2xx, or after 404/409 (`not_assigned`, `request_closed`) with a notice.
- **Rationale**: Meets FR-017/FR-017a and SC-007/SC-008 without a sync engine or extra dependencies; a single request
  keeps the server state simple (a visit either fully exists or not).
- **Alternatives**: Resumable/chunked uploads (tus): better for large files but adds a server component; deferred
  unless quickstart shows uploads failing. `connectivity_plus` for auto-retry on reconnect: not needed given
  resume/open/tap triggers.

## R8. Draft listing creation and the landlord record

- **Decision**: On submit the server creates (resubmission: updates) a draft `Listing` with the checklist data,
  `location` = request pin (exact, private) and a `Landlord` created from the scout-entered landlord name + the
  request's contact phone. Media go into `ListingMedia` on that draft (`order` 0 = video). On resubmission old media
  are replaced.
- **Rationale**: Reuses the Phase 1 listing, media, thumbnail and privacy machinery; the draft is invisible to tenants
  via `Listing.verified`.

## R9. Water and rent fields

- **Decision**: Add `Listing.water_source` (`piped_inside | shared_tap | none | other`). Keep `dawasa_water` (Phase 1
  API field) and derive it on save: `True` for `piped_inside` and `shared_tap`. Rent keeps the existing validators
  (TSh 10,000–10,000,000, integer), which is stricter than "greater than zero" in FR-015.
- **Rationale**: No breaking change to the tenant API or the mobile `ListingDetail` model; `water_source` is added to
  the detail response as a new field.

## R10. Approval and payouts

- **Decision**: A service `scouting.services.approve_visit(visit, staff_user)` runs in one transaction: checks consent
  (SMS, or manual with staff confirmation) and a video on the draft, calls `Listing.mark_verified(staff_user)`, stores
  `verified_scout`, `verified_location`, `verified_captured_at` on the listing, sets request/visit Approved, and
  `ScoutPayout.objects.get_or_create(listing=..., defaults={scout, amount_tsh=ScoutSettings.current().payout_rate_tsh})`.
  `ScoutPayout.listing` is unique, so re-approval never creates a second entry. Exposed as admin actions ("Approve",
  "Reject with reason", "Confirm consent slip", "Mark payouts paid").
- **Rationale**: Unique constraint makes FR-024 / SC-005 hold even under double clicks. The rate is copied onto the
  entry so later changes don't alter it.
- `ScoutSettings` is a single-row model edited in admin (default `payout_rate_tsh = 4000`).

## R11. Landlord-request spam and duplicates

- **Decision**: 5 requests per user per rolling 24 h → 429 `code=request_rate_limited`. A request within 50 m of
  another non-closed request created in the last 30 days is saved with `possible_duplicate = true` (admin list filter).
- **Rationale**: FR-006 and the duplicate edge case; cheap PostGIS `dwithin` query.

## R12. Mobile navigation

- **Decision**: Keep one `StatefulShellRoute` with four branches (feed, favourites, scout, settings). The Scout
  destination is shown only when `currentUser.role == 'scout'`; a router `redirect` sends non-scouts from `/scout/**`
  to `/`. The landlord-request FAB plugs into the feed through a `feedFabBuilderProvider` overridden in `main.dart`
  (same pattern as favourites), so `features/listings` never imports the new feature. "My requests" is a tile on the
  Settings screen pushing `/my-requests`.
- **Rationale**: A static branch list avoids rebuilding the router (and losing navigation state) when the role changes.

## R13. New mobile dependencies

`camera`, `geolocator`, `path_provider`, `uuid`. Android manifest: `CAMERA`, `RECORD_AUDIO`,
`ACCESS_FINE_LOCATION`, `ACCESS_COARSE_LOCATION`. `flutter_map` + `latlong2` (already present) for the pin picker.
