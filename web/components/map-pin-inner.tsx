"use client";

import "leaflet/dist/leaflet.css";

import L from "leaflet";
import { MapContainer, Marker, TileLayer, Tooltip, useMapEvents } from "react-leaflet";

import type { LatLng } from "@/lib/types";

import { DAR_CENTER, DAR_ZOOM, type MapMarker, roundPin } from "./map-pin";

function pinIcon(color: string) {
  return L.divIcon({
    className: "",
    html: `<span style="display:block;width:18px;height:18px;border-radius:50%;background:${color};border:3px solid white;box-shadow:0 0 0 1px rgba(0,0,0,.4)"></span>`,
    iconSize: [18, 18],
    iconAnchor: [9, 9],
  });
}

function ClickToSet({ onChange }: { onChange: (pin: LatLng) => void }) {
  useMapEvents({ click: (e) => onChange(roundPin(e.latlng)) });
  return null;
}

type Props = {
  value?: LatLng | null;
  onChange?: (pin: LatLng) => void;
  markers?: MapMarker[];
  height: number;
};

export default function MapPinInner({ value, onChange, markers = [], height }: Props) {
  const center = value ?? markers[0]?.position ?? DAR_CENTER;
  return (
    <div style={{ height }} className="overflow-hidden rounded-md border">
      <MapContainer center={[center.lat, center.lng]} zoom={DAR_ZOOM} scrollWheelZoom={false}>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {onChange && <ClickToSet onChange={onChange} />}
        {value && (
          <Marker
            position={[value.lat, value.lng]}
            icon={pinIcon("#dc2626")}
            draggable={!!onChange}
            eventHandlers={{
              dragend: (e) => onChange?.(roundPin((e.target as L.Marker).getLatLng())),
            }}
          />
        )}
        {markers.map((m) => (
          <Marker key={m.label} position={[m.position.lat, m.position.lng]} icon={pinIcon(m.color ?? "#2563eb")}>
            <Tooltip permanent direction="top">{m.label}</Tooltip>
          </Marker>
        ))}
      </MapContainer>
    </div>
  );
}
