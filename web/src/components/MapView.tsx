// Cartes (Leaflet + OpenStreetMap) : la carte de tous les biens, et le choix de la position d'un bien.
import { useEffect, useRef } from "react";
import L from "leaflet";
import { MAP_ATTRIBUTION, MAP_TILES } from "../config";
import { ABIDJAN_CENTER } from "../places";

const GREEN = "#1B7F55";
const INK = "#18181B";

function createMap(el: HTMLElement, center: [number, number], zoom: number): L.Map {
  const map = L.map(el, { center, zoom, scrollWheelZoom: false });
  L.tileLayer(MAP_TILES, { attribution: MAP_ATTRIBUTION, maxZoom: 19 }).addTo(map);
  return map;
}

const escapeHtml = (s: string) =>
  s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c] as string);

// --- Carte de tous les biens -------------------------------------------------------------
export type CommuneArea = {
  commune: string;
  center: [number, number];
  count: number; // nombre de biens dans la commune
  detail: string; // texte affiché au survol
};

export type PropertyDot = {
  id: number;
  position: [number, number];
  title: string;
  detail: string;
  online: boolean;
};

type OwnerMapProps = {
  areas: CommuneArea[];
  dots: PropertyDot[];
  selected: string | null;
  onSelect: (commune: string) => void;
};

export function OwnerMap({ areas, dots, selected, onSelect }: OwnerMapProps) {
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const layer = useRef<L.LayerGroup | null>(null);
  const framed = useRef(false);
  const select = useRef(onSelect);
  useEffect(() => {
    select.current = onSelect;
  });

  useEffect(() => {
    if (!el.current) return;
    const m = createMap(el.current, ABIDJAN_CENTER, 11);
    map.current = m;
    layer.current = L.layerGroup().addTo(m);
    return () => {
      m.remove();
      map.current = null;
      framed.current = false;
    };
  }, []);

  useEffect(() => {
    const group = layer.current;
    if (!group) return;
    group.clearLayers();

    // Un cercle par commune : sa surface suit le nombre de biens
    const max = Math.max(1, ...areas.map((a) => a.count));
    areas.forEach((a) => {
      const active = a.commune === selected;
      L.circleMarker(a.center, {
        radius: 12 + 26 * Math.sqrt(a.count / max),
        color: GREEN,
        weight: active ? 3 : 1.5,
        fillColor: GREEN,
        fillOpacity: active ? 0.34 : 0.18,
      })
        .bindTooltip(`<strong>${escapeHtml(a.commune)}</strong><br>${escapeHtml(a.detail)}`, { direction: "top" })
        .on("click", () => select.current(a.commune))
        .addTo(group);
    });

    // Un point par bien dont la position exacte est connue
    dots.forEach((d) => {
      L.circleMarker(d.position, {
        radius: 6,
        color: "#FFFFFF",
        weight: 2,
        fillColor: d.online ? INK : "#9CA3AF",
        fillOpacity: 1,
      })
        .bindPopup(
          `<strong>${escapeHtml(d.title)}</strong><br>${escapeHtml(d.detail)}<br><a href="/biens/${d.id}">Voir les chiffres</a>`
        )
        .addTo(group);
    });

    // Au premier affichage, la carte se cadre sur les biens
    const points = [...areas.map((a) => a.center), ...dots.map((d) => d.position)];
    if (!framed.current && points.length > 0) {
      framed.current = true;
      map.current?.fitBounds(L.latLngBounds(points).pad(0.35), { maxZoom: 13 });
    }
  }, [areas, dots, selected]);

  return <div ref={el} className="map" role="application" aria-label="Carte de vos biens à Abidjan" />;
}

// --- Choix de la position d'un bien ---------------------------------------------------------
type PickerProps = {
  value: [number, number] | null;
  onChange: (position: [number, number]) => void;
  focus: [number, number]; // centre de la commune choisie
};

export function LocationPicker({ value, onChange, focus }: PickerProps) {
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const marker = useRef<L.CircleMarker | null>(null);
  const change = useRef(onChange);
  const start = useRef(value ?? focus);
  const placed = useRef(value !== null);
  useEffect(() => {
    change.current = onChange;
    placed.current = value !== null;
  });

  useEffect(() => {
    if (!el.current) return;
    const m = createMap(el.current, start.current, placed.current ? 15 : 13);
    m.on("click", (e) => change.current([Number(e.latlng.lat.toFixed(6)), Number(e.latlng.lng.toFixed(6))]));
    map.current = m;
    return () => {
      m.remove();
      map.current = null;
      marker.current = null;
    };
  }, []);

  // Le point suit la position choisie
  useEffect(() => {
    const m = map.current;
    if (!m) return;
    if (!value) {
      marker.current?.remove();
      marker.current = null;
      return;
    }
    if (marker.current) marker.current.setLatLng(value);
    else {
      marker.current = L.circleMarker(value, {
        radius: 9,
        color: "#FFFFFF",
        weight: 3,
        fillColor: GREEN,
        fillOpacity: 1,
      }).addTo(m);
    }
  }, [value]);

  // Changement de commune sans position choisie : la carte se déplace sur cette commune
  const [lat, lng] = focus;
  useEffect(() => {
    if (!placed.current) map.current?.setView([lat, lng], 13);
  }, [lat, lng]);

  return <div ref={el} className="map map-picker" role="application" aria-label="Cliquez sur la carte pour placer le bien" />;
}
