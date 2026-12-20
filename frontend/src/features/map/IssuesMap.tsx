import { useEffect, useRef } from "react";
import L from "leaflet";
import type { GeoFeatureCollection } from "../../api/types";

interface IssuesMapProps {
  geoJson: GeoFeatureCollection | null;
  onSelectTicket: (id: string) => void;
  onBoundsChange?: (bbox: string) => void;
}

const STATUS_COLORS: Record<string, string> = {
  submitted: "#64748b",
  under_review: "#d97706",
  assigned: "#0284c7",
  in_progress: "#4f46e5",
  resolved: "#059669",
  rejected: "#e11d48",
  reopened: "#ea580c",
};

export function IssuesMap({ geoJson, onSelectTicket, onBoundsChange }: IssuesMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current).setView([17.435, 78.42], 12);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      maxZoom: 19,
    }).addTo(map);

    const layer = L.layerGroup().addTo(map);
    mapRef.current = map;
    layerRef.current = layer;

    if (onBoundsChange) {
      map.on("moveend", () => {
        const b = map.getBounds();
        const spanLon = b.getEast() - b.getWest();
        const spanLat = b.getNorth() - b.getSouth();
        if (spanLon < 4.5 && spanLat < 4.5) {
          onBoundsChange(
            `${b.getWest().toFixed(4)},${b.getSouth().toFixed(4)},${b.getEast().toFixed(4)},${b.getNorth().toFixed(4)}`
          );
        }
      });
    }

    return () => {
      map.remove();
      mapRef.current = null;
      layerRef.current = null;
    };
  }, []);

  useEffect(() => {
    const layer = layerRef.current;
    if (!layer || !geoJson) return;
    layer.clearLayers();

    for (const f of geoJson.features) {
      const [lon, lat] = f.geometry.coordinates;
      const p = f.properties;
      const color = STATUS_COLORS[p.status] ?? "#0d9488";

      const marker = L.circleMarker([lat, lon], {
        radius: 8,
        fillColor: color,
        color: "#ffffff",
        weight: 2,
        opacity: 1,
        fillOpacity: 0.9,
      });

      const popup = document.createElement("div");
      popup.style.fontSize = "12px";
      popup.innerHTML = `
        <div style="font-weight:700;color:#0d2230">${p.ticket_code}</div>
        <div style="text-transform:capitalize;color:#475569;margin:2px 0">${p.category.replace("_", " ")} · ${p.status.replace("_", " ")}</div>
        <div style="color:#64748b;margin-bottom:6px">${p.location_label || "Confirmed pin"}</div>
      `;
      const btn = document.createElement("button");
      btn.textContent = "Inspect ticket →";
      btn.style.cssText =
        "background:#0d9488;color:#fff;border:none;border-radius:6px;padding:4px 8px;font-size:11px;cursor:pointer;font-weight:600;";
      btn.onclick = () => onSelectTicket(p.id);
      popup.appendChild(btn);

      marker.bindPopup(popup);
      marker.addTo(layer);
    }
  }, [geoJson, onSelectTicket]);

  return (
    <div
      ref={containerRef}
      className="h-[440px] w-full overflow-hidden rounded-xl border border-slate-200 shadow-sm"
    />
  );
}
