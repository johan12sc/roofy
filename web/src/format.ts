// src/format.ts : petites fonctions d'affichage
import { API_URL } from "./config";

export function formatPrice(value: number): string {
  return String(value).replace(/\B(?=(\d{3})+(?!\d))/g, " ") + " FCFA";
}

export function formatNumber(value: number): string {
  return String(value).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
}

export function formatPercent(value: number | null): string {
  return value === null ? "—" : `${value.toLocaleString("fr-FR")} %`;
}

export function capitalize(value?: string | null): string {
  const v = (value ?? "").trim();
  return v ? v.charAt(0).toUpperCase() + v.slice(1) : "";
}

// Chemin relatif (/uploads/...) -> on ajoute l'adresse du serveur
export function imageUrl(url?: string | null): string | null {
  const u = (url ?? "").trim();
  if (!u) return null;
  return u.startsWith("/") ? `${API_URL}${u}` : u;
}

export function formatDay(iso: string): string {
  return new Date(`${iso}T12:00:00`).toLocaleDateString("fr-FR", {
    day: "numeric",
    month: "short",
  });
}