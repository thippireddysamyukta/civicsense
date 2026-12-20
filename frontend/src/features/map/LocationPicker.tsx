import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import { Crosshair, MapPin } from "lucide-react";

interface LocationPickerProps {
  latitude: number;
  longitude: number;
  accuracy: number | null;
  onChange: (lat: number, lon: number, accuracy: number | null) => void;
}

const DEFAULT_ICON = L.divIcon({
  className: "civicsense-pin",
  html: `<div style="width:24px;height:24px;border-radius:9999px;background:#0d9488;border:3px solid #fff;box-shadow:0 2px 8px rgba(0,0,0,0.35);"></div>`,
  iconSize: [24, 24],
  iconAnchor: [12, 12],
});

export function LocationPicker({ latitude, longitude, accuracy, onChange }: LocationPickerProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const markerRef = useRef<L.Marker | null>(null);
  const circleRef = useRef<L.Circle | null>(null);
  const [locating, setLocating] = useState(false);
  const [gpsError, setGpsError] = useState<string | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current).setView([latitude, longitude], 14);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      maxZoom: 19,
    }).addTo(map);

    const marker = L.marker([latitude, longitude], {
      draggable: true,
      icon: DEFAULT_ICON,
    }).addTo(map);

    marker.on("dragend", () => {
      const pos = marker.getLatLng();
      onChange(Number(pos.lat.toFixed(6)), Number(pos.lng.toFixed(6)), null);
    });

    map.on("click", (ev: L.LeafletMouseEvent) => {
      marker.setLatLng(ev.latlng);
      onChange(Number(ev.latlng.lat.toFixed(6)), Number(ev.latlng.lng.toFixed(6)), null);
    });

    mapRef.current = map;
    markerRef.current = marker;

    return () => {
      map.remove();
      mapRef.current = null;
      markerRef.current = null;
      circleRef.current = null;
    };
  }, []); // Initialize map once

  useEffect(() => {
    const map = mapRef.current;
    const marker = markerRef.current;
    if (!map || !marker) return;

    marker.setLatLng([latitude, longitude]);
    if (circleRef.current) {
      circleRef.current.remove();
      circleRef.current = null;
    }
    if (accuracy && accuracy > 0) {
      circleRef.current = L.circle([latitude, longitude], {
        radius: accuracy,
        color: "#0d9488",
        fillColor: "#0d9488",
        fillOpacity: 0.12,
        weight: 1.5,
      }).addTo(map);
    }
  }, [latitude, longitude, accuracy]);

  const handleUseGps = () => {
    if (!navigator.geolocation) {
      setGpsError("Geolocation is not supported by your browser. Drag the pin manually.");
      return;
    }
    setLocating(true);
    setGpsError(null);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const lat = Number(pos.coords.latitude.toFixed(6));
        const lon = Number(pos.coords.longitude.toFixed(6));
        const acc = Math.round(pos.coords.accuracy);
        onChange(lat, lon, acc);
        mapRef.current?.setView([lat, lon], 17);
        setLocating(false);
      },
      () => {
        setGpsError("Could not read GPS permission. Click or drag the pin to confirm location.");
        setLocating(false);
      },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  };

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 text-xs text-slate-600">
          <MapPin className="h-3.5 w-3.5 text-civic-600" />
          <span>
            Pin: <strong className="font-mono text-slate-800">{latitude.toFixed(5)}, {longitude.toFixed(5)}</strong>
            {accuracy !== null && <span className="ml-1 text-slate-500">(±{accuracy} m)</span>}
          </span>
        </div>
        <button
          type="button"
          onClick={handleUseGps}
          disabled={locating}
          className="inline-flex items-center gap-1.5 rounded-lg border border-civic-500/40 bg-civic-50 px-3 py-1.5 text-xs font-medium text-civic-700 transition hover:bg-civic-100 disabled:opacity-60"
        >
          <Crosshair className="h-3.5 w-3.5" />
          {locating ? "Locating..." : "Use my GPS"}
        </button>
      </div>

      <div
        ref={containerRef}
        className="h-64 w-full overflow-hidden rounded-xl border border-slate-200 shadow-inner"
      />
      <p className="text-[11px] text-slate-500">
        Click anywhere on the map or drag the teal marker to confirm the exact issue spot.
      </p>
      {gpsError && <p className="text-xs text-amber-700">{gpsError}</p>}
    </div>
  );
}
