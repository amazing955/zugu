import { MapContainer, TileLayer, Marker, Popup, CircleMarker } from "react-leaflet";
import type { ComponentType } from "react";
import "leaflet/dist/leaflet.css";
import { sampleMapMarkers } from "../../data/mockData";

export function LiveOperationsMap() {
  const MapContainerAny = MapContainer as ComponentType<any>;
  const TileLayerAny = TileLayer as ComponentType<any>;
  const CircleMarkerAny = CircleMarker as ComponentType<any>;
  return (
    <article className="admin-card live-map-card">
      <div className="admin-card-heading"><div><h3>Live Operations Map</h3><p>Kampala operations · sample data</p></div><span className="live-pill"><i /> Live</span></div>
      <MapContainerAny center={[0.3476, 32.5811]} zoom={12} scrollWheelZoom className="live-map">
        <TileLayerAny attribution="&copy; OpenStreetMap" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        {sampleMapMarkers.map((marker) => marker.type === "emergency"
          ? <CircleMarkerAny key={marker.id} center={[marker.lat, marker.lng]} radius={12} pathOptions={{ color: "#EF4444", fillColor: "#EF4444", fillOpacity: 0.9 }}><Popup>{marker.name}<br /><small>UI demonstration marker</small></Popup></CircleMarkerAny>
          : <CircleMarkerAny key={marker.id} center={[marker.lat, marker.lng]} radius={8} pathOptions={{ color: marker.type === "trip" ? "#0EA5E9" : "#16A34A", fillColor: marker.type === "trip" ? "#0EA5E9" : "#16A34A", fillOpacity: 0.9 }}><Popup>{marker.name}</Popup></CircleMarkerAny>)}
      </MapContainerAny>
      <div className="map-counts"><span><b>12</b> Active trips</span><span className="danger"><b>3</b> Emergencies</span><span><b>5</b> Incidents</span></div>
    </article>
  );
}
