"use client";

import dynamic from "next/dynamic";

import type { LatLng } from "@/lib/types";

/** The admin's DAR_MAP centre (research R11). */
export const DAR_CENTER: LatLng = { lat: -6.7924, lng: 39.2083 };
export const DAR_ZOOM = 13;

export type MapMarker = { position: LatLng; label: string; color?: string };

export function roundPin(p: { lat: number; lng: number }): LatLng {
  return { lat: Math.round(p.lat * 1e6) / 1e6, lng: Math.round(p.lng * 1e6) / 1e6 };
}

const Inner = dynamic(() => import("./map-pin-inner"), {
  ssr: false,
  loading: () => <div className="h-full w-full animate-pulse rounded-md bg-muted" />,
});

type Props = {
  value?: LatLng | null;
  /** Omit for a read-only map. */
  onChange?: (pin: LatLng) => void;
  /** Extra read-only markers (e.g. the landlord pin and the capture point). */
  markers?: MapMarker[];
  height?: number;
};

/** OpenStreetMap pin picker; click or drag sets {lat, lng} rounded to 6 decimals. */
export function MapPin({ height = 320, ...props }: Props) {
  return (
    <div style={{ height }} data-testid="map-pin">
      <Inner height={height} {...props} />
    </div>
  );
}
