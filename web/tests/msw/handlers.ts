import { http, HttpResponse } from "msw";

import type { Dashboard, LandlordRequest, Landlord, ListingDetail, Paged, PersonRow, ScoutPayout, ScoutVisitDetail, StaffAction } from "@/lib/types";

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

export const scoutJson = (over: Partial<PersonRow> = {}): PersonRow => ({
  id: 2,
  phone: "+255711000002",
  full_name: "Demo Scout",
  role: "scout",
  is_staff: false,
  is_active: true,
  date_joined: "2026-12-01T09:00:00Z",
  ...over,
});

export const landlordRequestJson = (over: Partial<LandlordRequest> = {}): LandlordRequest => ({
  id: 11,
  status: "new",
  pin: { lat: -6.7766, lng: 39.225 },
  requester: { id: 5, full_name: "Asha Mwinyi", phone: "+255700000097" },
  contact_phone: "+255754111222",
  listing_type: "master",
  note: "",
  assigned_scout: null,
  assigned_at: null,
  possible_duplicate: false,
  closed: false,
  rejection_reason: "",
  visit_id: null,
  allowed_actions: ["assign", "close_rejected"],
  created_at: "2026-12-01T09:00:00Z",
  updated_at: "2026-12-01T09:00:00Z",
  ...over,
});

export const visitJson = (over: Partial<ScoutVisitDetail> = {}): ScoutVisitDetail => ({
  id: 21,
  request_id: 11,
  scout: { id: 2, full_name: "Demo Scout" },
  listing: { id: 7, title: "Master room, Sinza Mori", status: "draft" },
  status: "submitted",
  distance_m: 40,
  location_mismatch: false,
  is_mocked_location: false,
  consent_method: "manual",
  received_at: "2026-12-04T09:35:00Z",
  media: [
    { id: 1, kind: "video", order: 0, file_url: "/media/listings/walk0.mp4", thumbnail_url: "/media/listings/poster0.jpg" },
    { id: 2, kind: "photo", order: 1, file_url: "/media/listings/room0.jpg", thumbnail_url: "/media/listings/room0_t.jpg" },
  ],
  pin: { lat: -6.7766, lng: 39.225 },
  capture_point: { lat: -6.77624, lng: 39.225 },
  capture_accuracy_m: 12,
  captured_at: "2026-12-04T09:30:00Z",
  mismatch_explanation: "",
  match_radius_m: 150,
  checklist: {
    title: "Master room, Sinza Mori",
    description: "Tiled, own toilet",
    listing_type: "master",
    neighbourhood: "Sinza Mori",
    rent_tsh: 180000,
    advance_months: 6,
    luku_meter: "own",
    water_source: "shared_tap",
    water_tank: true,
    amenities: ["tiles", "private_toilet"],
    landmark: "Near Shekilango Rd",
    landlord_name: "Mama Rehema",
  },
  consent: {
    consent_id: 31,
    method: "manual",
    collected_at: "2026-12-04T09:20:00Z",
    collected_by: { id: 2, full_name: "Demo Scout" },
    verified_at: "2026-12-04T10:00:00Z",
    confirmed_by: { id: 1, full_name: "Demo Staff" },
    slip_available: true,
    needs_confirmation: false,
  },
  reviewed_by: null,
  reviewed_at: null,
  rejection_reason: "",
  allowed_actions: ["approve", "reject"],
  ...over,
});

export const payoutJson = (over: Partial<ScoutPayout> = {}): ScoutPayout => ({
  id: 41,
  scout: { id: 2, full_name: "Demo Scout" },
  listing: { id: 7, title: "Master room, Sinza Mori", status: "verified" },
  amount_tsh: 4000,
  status: "pending",
  created_at: "2026-12-04T10:00:00Z",
  paid_at: null,
  paid_by: null,
  reverted_reason: "",
  allowed_actions: ["mark_paid"],
  ...over,
});

export const handlers = [
  http.get(staffUrl("audit"), () => HttpResponse.json(paged<StaffAction>([]))),
  http.get(staffUrl("listings/landlords"), () => HttpResponse.json(paged([landlordJson()]))),
  http.get(staffUrl("people/users"), () => HttpResponse.json(paged([scoutJson()]))),
];
