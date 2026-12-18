import { http, HttpResponse } from "msw";

import type { Dashboard, Landlord, ListingDetail, Paged, StaffAction } from "@/lib/types";

/** Browser calls go to the BFF at /api/staff/<path> (no trailing slash): see lib/api.client.ts. */
export const staffUrl = (path: string) => `http://localhost:3000/api/staff/${path}`;

export function paged<T>(results: T[]): Paged<T> {
  return { count: results.length, next: null, previous: null, results };
}

export const landlordJson = (over: Partial<Landlord> = {}): Landlord =>
  ({
    id: 1,
    full_name: "Mama Neema",
    phone: "+255712000001",
    channel: "sms",
    language: "sw",
    caretaker_name: "",
    caretaker_phone: "",
    caretaker_channel: "sms",
    caretaker_language: "sw",
    notes: "",
    listing_count: 1,
    payout_account: null,
    ...over,
  }) as Landlord;

export const dashboardJson = (over: Partial<Dashboard> = {}): Dashboard => ({
  listings_draft: 3,
  visits_submitted: 1,
  requests_new: 2,
  viewings_today: 0,
  deals_requested: 0,
  deals_awaiting_landlord: 0,
  payouts_failed: 2,
  payouts_needs_details: 0,
  refunds_failed: 0,
  rent_overdue: 1,
  moves_to_quote: 0,
  financing_awaiting_decision: 0,
  commissions_owed: 0,
  by_app: {
    payouts_failed: { deals: 1, rent: 1, moving: 0 },
    payouts_needs_details: { deals: 0, rent: 0 },
    refunds_failed: { deposits: 0, deals: 0, rent: 0, bills: 0, moving: 0 },
  },
  ...over,
});

export const listingJson = (over: Partial<ListingDetail> = {}): ListingDetail =>
  ({
    id: 7,
    title: "Self-contained in Sinza",
    description: "",
    listing_type: "self_contained",
    rent_tsh: 250000,
    advance_months: 6,
    neighbourhood: 1,
    neighbourhood_name: "Sinza",
    landlord: { id: 1, full_name: "Mama Neema", phone: "+255712000001" },
    landmark: "",
    amenities: ["tiles"],
    luku_meter: "own",
    water_source: "piped_inside",
    water_tank: false,
    location: { lat: -6.78, lng: 39.23 },
    status: "draft",
    source: "staff",
    media: [],
    media_count: 0,
    windows: [],
    blocked_dates: [],
    signs: [],
    verified_by: null,
    verified_at: null,
    verified_scout: null,
    not_as_advertised_count: 0,
    allowed_actions: ["mark_verified", "unpublish"],
    created_at: "2026-12-01T09:00:00Z",
    updated_at: "2026-12-01T09:00:00Z",
    ...over,
  }) as ListingDetail;

export const auditJson = (over: Partial<StaffAction> = {}): StaffAction => ({
  id: 1,
  actor: { id: 1, full_name: "Demo Staff" },
  action: "listing.mark_verified",
  object_type: "listings.listing",
  object_id: "7",
  object_repr: "Self-contained in Sinza",
  reason: "",
  changes: { status: ["draft", "verified"] },
  created_at: "2026-12-01T10:00:00Z",
  ...over,
});

export const handlers = [
  http.get(staffUrl("audit"), () => HttpResponse.json(paged<StaffAction>([]))),
  http.get(staffUrl("listings/landlords"), () => HttpResponse.json(paged([landlordJson()]))),
];
