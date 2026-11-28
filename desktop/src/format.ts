// src/format.ts : petites fonctions d'affichage
const MOIS = [
  "janvier", "février", "mars", "avril", "mai", "juin",
  "juillet", "août", "septembre", "octobre", "novembre", "décembre",
];

export const formatNumber = (n: number) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
export const fcfa = (n: number) => `${formatNumber(n)} FCFA`;

// "2026-11" -> "novembre 2026"
export function monthLabel(periode: string): string {
  const [y, m] = periode.split("-").map(Number);
  return `${MOIS[m - 1]} ${y}`;
}
const MOIS_COURTS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
export const monthShort = (periode: string) => MOIS_COURTS[Number(periode.split("-")[1]) - 1];

// "2026-11-05" -> "05/11/2026"
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const [y, m, d] = iso.slice(0, 10).split("-");
  return `${d}/${m}/${y}`;
}

const pad = (n: number) => String(n).padStart(2, "0");
export const todayIso = () => {
  const t = new Date();
  return `${t.getFullYear()}-${pad(t.getMonth() + 1)}-${pad(t.getDate())}`;
};
export const currentMonth = () => todayIso().slice(0, 7);
export function shiftMonth(periode: string, delta: number): string {
  const [y, m] = periode.split("-").map(Number);
  const total = y * 12 + (m - 1) + delta;
  return `${Math.floor(total / 12)}-${pad((total % 12) + 1)}`;
}

export const capitalize = (v?: string | null) => (v ? v.charAt(0).toUpperCase() + v.slice(1) : "");

// "0707070701" -> "07 07 07 07 01"
export const formatPhone = (t: string) => (t.length === 10 ? t.replace(/(\d{2})(?=\d)/g, "$1 ") : t);

export const STATUTS = {
  paye: "Payé",
  partiel: "Partiel",
  impaye: "Impayé",
  avance: "Avance",
} as const;
