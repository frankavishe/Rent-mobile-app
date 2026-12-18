/** Choice values mirror backend/scouting/models.py; labels come from the message files. */
export const REQUEST_STATUSES = ["new", "assigned", "visited", "submitted", "approved", "rejected"] as const;
export const VISIT_STATUSES = ["submitted", "approved", "rejected"] as const;
export const PAYOUT_STATUSES = ["pending", "paid"] as const;

/** The manual consent slip, streamed through the BFF proxy (never a public media URL). */
export function slipPath(consentId: number): string {
  return `/api/staff/scouting/consents/${consentId}/slip`;
}
