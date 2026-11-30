import { CircleMarker, GeoJSON, MapContainer, Popup, TileLayer, useMap } from "react-leaflet";
import { useEffect, useMemo } from "react";
import { MapPin } from "lucide-react";
import countriesJson from "../data/countries.geojson?raw";
import "leaflet/dist/leaflet.css";

const countries = JSON.parse(countriesJson);

const categoryColors = {
  "protests/unrest": "#e45151",
  politics: "#4b8fd8",
  economy: "#e49a42",
  "security/conflict": "#9b6bd3",
  "weather/disaster": "#36a7a5",
  other: "#929a96",
};

const severityStyles = {
  low: { radius: 6, opacity: 0.52 },
  medium: { radius: 8, opacity: 0.72 },
  high: { radius: 11, opacity: 0.9 },
};

function MapFocus({ center, zoom }) {
  const map = useMap();
  useEffect(() => {
    if (center) map.setView(center, zoom);
  }, [center, map, zoom]);
  return null;
}

function getCountryFeature(mapData) {
  const countryCode = String(mapData.country_code || "").toUpperCase();
  const countryName = String(mapData.country_name || "").trim().toLowerCase();
  return countries.features.find((feature) => {
    const properties = feature.properties || {};
    const featureCode = String(properties.ISO_A2_EH || properties.ISO_A2 || "").toUpperCase();
    const featureName = String(properties.ADMIN || properties.NAME_EN || "").trim().toLowerCase();
    return (countryCode && featureCode === countryCode) || (countryName && featureName === countryName);
  }) || null;
}

export default function CurrentAffairsMap({ mapData }) {
  const countryFeature = useMemo(() => getCountryFeature(mapData || {}), [mapData]);
  const events = Array.isArray(mapData?.events) ? mapData.events : [];
  const center = Array.isArray(mapData?.center) && mapData.center.length === 2
    ? mapData.center.map(Number)
    : [20, 0];
  const validCenter = center.every(Number.isFinite) && Math.abs(center[0]) <= 90 && Math.abs(center[1]) <= 180;
  const position = validCenter ? center : [20, 0];

  return (
    <section className="panel result-section" aria-label="Current affairs map">
      <div className="section-heading">
        <div><span className="section-kicker">Geographic coverage</span><h2>Current affairs in {mapData?.country_name || "the requested place"}</h2></div>
        <MapPin aria-hidden="true" size={19} />
      </div>
      <div className="map-wrap">
        <div className="map-heading">Country boundaries: Natural Earth · Map tiles: © OpenStreetMap contributors</div>
        <MapContainer center={position} zoom={countryFeature ? 4 : 2} className="result-map" scrollWheelZoom={false}>
          <TileLayer
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            attribution="© OpenStreetMap contributors"
          />
          {countryFeature && <GeoJSON data={countryFeature} style={{ color: "#b4c6ba", weight: 1.5, fillColor: "#899f91", fillOpacity: 0.28 }} />}
          {events.map((event, index) => {
            const latitude = Number(event.latitude);
            const longitude = Number(event.longitude);
            if (!Number.isFinite(latitude) || !Number.isFinite(longitude) || Math.abs(latitude) > 90 || Math.abs(longitude) > 180) return null;
            const style = severityStyles[event.severity] || severityStyles.low;
            const color = categoryColors[event.category] || categoryColors.other;
            return (
              <CircleMarker
                key={`${event.source_url}-${index}`}
                center={[latitude, longitude]}
                radius={style.radius}
                pathOptions={{ color, fillColor: color, fillOpacity: style.opacity, weight: 2 }}
              >
                <Popup>
                  <strong>{event.headline}</strong>
                  <br />
                  <span>{event.place} · {event.category} · {event.severity}</span>
                  <br />
                  <a href={event.source_url} target="_blank" rel="noopener noreferrer">Open source</a>
                </Popup>
              </CircleMarker>
            );
          })}
          <MapFocus center={position} zoom={countryFeature ? 4 : 2} />
        </MapContainer>
      </div>
      <div className="map-legend" aria-label="Map event categories">
        {Object.entries(categoryColors).map(([category, color]) => (
          <span key={category}><i style={{ backgroundColor: color }} />{category}</span>
        ))}
      </div>
      {events.length === 0 && <p className="map-note">{mapData?.message || "No specific locations found in the results"}</p>}
      {mapData?.error && <p className="map-note map-error">{mapData.error}</p>}
    </section>
  );
}
