/** Choice values mirror backend/listings/models.py; labels come from the message files. */
export const LISTING_TYPES = ["single_room", "master", "self_contained", "house"] as const;
export const LUKU_METERS = ["own", "shared", "none"] as const;
export const WATER_SOURCES = ["piped_inside", "shared_tap", "none", "other"] as const;
export const AMENITIES = [
  "tiles", "gypsum", "fence", "parking", "private_toilet", "kitchen", "wardrobe", "ac", "ceiling_fan", "security_guard",
] as const;
export const LISTING_STATUSES = ["draft", "verified", "rented"] as const;
export const WALLETS = ["mpesa", "airtel", "mixx"] as const;
export const WEEKDAYS = [0, 1, 2, 3, 4, 5, 6] as const;

export const RENT_MIN = 10_000;
export const RENT_MAX = 10_000_000;

export const PHOTO_TYPES = ["image/jpeg", "image/png", "image/webp"];
export const PHOTO_EXTENSIONS = [".jpg", ".jpeg", ".png", ".webp"];
export const PHOTO_MAX_BYTES = 10 * 1024 * 1024;
export const VIDEO_MAX_BYTES = 200 * 1024 * 1024;
