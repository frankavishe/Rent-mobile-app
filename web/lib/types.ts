export type Paged<T> = { count: number; next: string | null; previous: string | null; results: T[] };

export type StaffUser = {
  id: number;
  phone: string;
  full_name: string;
  role: string;
  is_superuser: boolean;
};

export type ConsoleFlag = "mobile_money" | "bank" | "payouts" | "lender" | "bill_pay";

export type Meta = {
  console: Record<ConsoleFlag, boolean>;
  languages: string[];
  public_base_url: string;
};

export type LatLng = { lat: number; lng: number };

export type StaffAction = {
  id: number;
  actor: { id: number; full_name: string };
  action: string;
  object_type: string;
  object_id: string;
  object_repr: string;
  reason: string;
  changes: Record<string, unknown>;
  created_at: string;
};

export type Dashboard = {
  listings_draft: number;
  visits_submitted: number;
  requests_new: number;
  viewings_today: number;
  deals_requested: number;
  deals_awaiting_landlord: number;
  payouts_failed: number;
  payouts_needs_details: number;
  refunds_failed: number;
  rent_overdue: number;
  moves_to_quote: number;
  financing_awaiting_decision: number;
  commissions_owed: number;
  by_app: {
    payouts_failed: Record<string, number>;
    payouts_needs_details: Record<string, number>;
    refunds_failed: Record<string, number>;
  };
};

export type Neighbourhood = {
  id: number;
  name: string;
  slug: string;
  ward: string;
  district: string;
  center: LatLng;
  listing_count?: number;
};

export type PayoutAccount = {
  kind: "wallet" | "bank";
  wallet_provider: string;
  wallet_phone: string;
  bank_name: string;
  account_name: string;
  account_number: string;
  masked: string;
  updated_at: string;
};

export type Landlord = {
  id: number;
  full_name: string;
  phone: string;
  channel: "sms" | "whatsapp";
  language: "sw" | "en";
  caretaker_name: string;
  caretaker_phone: string;
  caretaker_channel: "sms" | "whatsapp";
  caretaker_language: "sw" | "en";
  notes: string;
  payout_account: PayoutAccount | null;
  listing_count?: number;
  created_at: string;
};

export type ListingStatus = "draft" | "verified" | "rented";

export type ListingRow = {
  id: number;
  title: string;
  listing_type: string;
  rent_tsh: number;
  status: ListingStatus;
  neighbourhood: string;
  landlord_name: string;
  media_count: number;
  not_as_advertised_count: number;
  source: "staff" | "scout";
  thumbnail: string | null;
  created_at: string;
  verified_at: string | null;
};

export type Media = {
  id: number;
  kind: "photo" | "video";
  order: number;
  file_url: string | null;
  thumbnail_url: string | null;
};

export type VisitingWindow = { id?: number; weekday: number; start_time: string; end_time: string };
export type BlockedDate = { id?: number; date: string; note: string };

export type SignBrief = {
  id: number;
  code: string;
  display_code: string;
  link: string;
  status: "active" | "revoked";
  scan_count: number;
  last_scan_at: string | null;
  created_at: string;
};

export type ListingDetail = {
  id: number;
  title: string;
  description: string;
  listing_type: string;
  rent_tsh: number;
  advance_months: number;
  neighbourhood: number;
  neighbourhood_name: string;
  landlord: { id: number; full_name: string; phone: string; caretaker_phone: string };
  location: LatLng;
  landmark: string;
  amenities: string[];
  luku_meter: string;
  water_source: string;
  water_tank: boolean;
  status: ListingStatus;
  verified_by: { id: number; full_name: string } | null;
  verified_at: string | null;
  verified_scout: { id: number; full_name: string } | null;
  media: Media[];
  windows: VisitingWindow[];
  blocked_dates: BlockedDate[];
  signs: SignBrief[];
  media_count: number;
  not_as_advertised_count: number;
  source: "staff" | "scout";
  allowed_actions: string[];
  created_at: string;
  updated_at: string;
  warnings?: string[];
};

export type Favourite = {
  id: number;
  user: { id: number; full_name: string; phone: string };
  listing: number;
  listing_title: string;
  created_at: string;
};

export type UserBrief = { id: number; full_name: string };

export type PersonRow = {
  id: number;
  phone: string;
  full_name: string;
  role: "tenant" | "scout" | "staff" | "mover";
  is_staff: boolean;
  is_active: boolean;
  date_joined: string;
};

export type RequestStatus = "new" | "assigned" | "visited" | "submitted" | "approved" | "rejected";

export type LandlordRequest = {
  id: number;
  status: RequestStatus;
  pin: LatLng;
  requester: { id: number; full_name: string; phone: string };
  contact_phone: string;
  listing_type: string;
  note: string;
  assigned_scout: UserBrief | null;
  assigned_at: string | null;
  possible_duplicate: boolean;
  closed: boolean;
  rejection_reason: string;
  visit_id: number | null;
  allowed_actions: string[];
  created_at: string;
  updated_at: string;
};

export type VisitStatus = "submitted" | "approved" | "rejected";

export type ScoutVisitRow = {
  id: number;
  request_id: number;
  scout: UserBrief;
  listing: { id: number; title: string; status: ListingStatus };
  status: VisitStatus;
  distance_m: number;
  location_mismatch: boolean;
  is_mocked_location: boolean;
  consent_method: "sms" | "manual" | null;
  received_at: string;
};

export type VisitConsent = {
  consent_id: number;
  method: "sms" | "manual";
  collected_at: string;
  collected_by: UserBrief | null;
  verified_at: string | null;
  confirmed_by: UserBrief | null;
  slip_available: boolean;
  needs_confirmation: boolean;
};

export type ScoutVisitDetail = ScoutVisitRow & {
  media: Media[];
  pin: LatLng;
  capture_point: LatLng;
  capture_accuracy_m: number;
  captured_at: string;
  mismatch_explanation: string;
  match_radius_m: number;
  checklist: {
    title: string;
    description: string;
    listing_type: string;
    neighbourhood: string | null;
    rent_tsh: number;
    advance_months: number;
    luku_meter: string;
    water_source: string;
    water_tank: boolean;
    amenities: string[];
    landmark: string;
    landlord_name: string;
  };
  consent: VisitConsent | null;
  reviewed_by: UserBrief | null;
  reviewed_at: string | null;
  rejection_reason: string;
  allowed_actions: string[];
};

export type ScoutPayout = {
  id: number;
  scout: UserBrief;
  listing: { id: number; title: string; status: ListingStatus };
  amount_tsh: number;
  status: "pending" | "paid";
  created_at: string;
  paid_at: string | null;
  paid_by: UserBrief | null;
  reverted_reason: string;
  allowed_actions: string[];
};
