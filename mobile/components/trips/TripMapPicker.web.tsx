import { useEffect } from "react";
import { Text, View } from "react-native";
import { MapContainer, Marker, TileLayer, useMap, useMapEvents } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { colors, radii, typography } from "../../theme/tokens";
import type { MapPoint } from "./mapTypes";

const KAMPALA: MapPoint = { latitude: 0.3476, longitude: 32.5825 };

const pickupIcon = L.divIcon({
  className: "zugu-map-marker",
  html: '<div style="width:18px;height:18px;border-radius:50%;background:#147D59;border:4px solid white;box-shadow:0 2px 8px #0005"></div>',
  iconSize: [18, 18],
  iconAnchor: [9, 9],
});
const destinationIcon = L.divIcon({
  className: "zugu-map-marker",
  html: '<div style="width:18px;height:18px;border-radius:50%;background:#E6A23C;border:4px solid white;box-shadow:0 2px 8px #0005"></div>',
  iconSize: [18, 18],
  iconAnchor: [9, 9],
});

function MapClickHandler({ onSelect }: { onSelect: (point: MapPoint) => void }) {
  useMapEvents({
    click(event) {
      onSelect({ latitude: event.latlng.lat, longitude: event.latlng.lng });
    },
  });
  return null;
}

function RecenterMap({ point }: { point: MapPoint | null }) {
  const map = useMap();
  useEffect(() => {
    if (point) map.flyTo([point.latitude, point.longitude], Math.max(map.getZoom(), 15));
  }, [map, point?.latitude, point?.longitude]);
  return null;
}

export function TripMapPicker({
  target,
  pickup,
  destination,
  onSelect,
}: {
  target: "pickup" | "destination";
  pickup: MapPoint | null;
  destination: MapPoint | null;
  onSelect: (point: MapPoint) => void;
}) {
  const active = target === "pickup" ? pickup : destination;
  const center = active ?? pickup ?? destination ?? KAMPALA;

  return (
    <View style={{ flex: 1, overflow: "hidden", backgroundColor: "#E8EEE9" }}>
      <MapContainer
        center={[center.latitude, center.longitude]}
        zoom={13}
        zoomControl
        scrollWheelZoom
        style={{ width: "100%", height: "100%", minHeight: 260 }}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          maxZoom={19}
        />
        <MapClickHandler onSelect={onSelect} />
        <RecenterMap point={active} />
        {pickup ? <Marker position={[pickup.latitude, pickup.longitude]} icon={pickupIcon} /> : null}
        {destination ? <Marker position={[destination.latitude, destination.longitude]} icon={destinationIcon} /> : null}
      </MapContainer>
      <View
        pointerEvents="none"
        style={{
          position: "absolute",
          top: 62,
          left: 12,
          paddingHorizontal: 12,
          paddingVertical: 8,
          backgroundColor: "rgba(255,255,255,0.95)",
          borderRadius: radii.sm,
        }}
      >
        <Text style={{ color: colors.darkBlue, fontFamily: typography.family.semiBold, fontSize: 11 }}>
          Tap map to set {target} location
        </Text>
      </View>
    </View>
  );
}
