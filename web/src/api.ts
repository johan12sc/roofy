// src/api.ts : tous les appels au backend
import { API_URL } from "./config";

export type Role = "chercheur" | "proprietaire";

export type User = {
  id: number;
  full_name: string;
  role: Role;
  telephone?: string | null;
  email?: string | null;
};

export type MyProperty = {
  id: number;
  titre?: string | null;
  type_bien?: string | null;
  commune?: string | null;
  quartier?: string | null;
  prix?: number | null;
  frequence_prix?: string | null;
  nombre_chambres?: number | null;
  surface_m2?: number | null;
  image_url?: string | null;
  disponible: boolean;
  latitude?: number | null;
  longitude?: number | null;
};

export type PropertyPhoto = { id: number; url: string; position: number };

export type MyPropertyDetail = {
  id: number;
  titre?: string | null;
  type_bien?: string | null;
  commune?: string | null;
  quartier?: string | null;
  prix?: number | null;
  surface_m2?: number | null;
  nombre_pieces?: number | null;
  nombre_chambres?: number | null;
  parking?: number | null;
  description?: string | null;
  disponible: boolean;
  photos: PropertyPhoto[];
  latitude?: number | null;
  longitude?: number | null;
};

// Ce que le formulaire envoie pour publier ou modifier un bien
export type PropertyInput = {
  titre: string;
  type_bien: string;
  commune: string;
  quartier: string | null;
  prix: number;
  surface_m2: number | null;
  nombre_pieces: number | null;
  nombre_chambres: number | null;
  parking: boolean;
  description: string | null;
  latitude: number | null;
  longitude: number | null;
};

export type PropertyStats = {
  property_id: number;
  favorites: number;
  views: number;
  unique_views: number;
  contacts: number;
  unique_contacts: number;
  conversion_rate: number | null;
};

export type OwnerStats = { totals: PropertyStats; items: PropertyStats[] };

export type DailyPoint = { date: string; views: number; contacts: number };

export type PropertyStatsDetail = PropertyStats & {
  days: number;
  daily: DailyPoint[];
};

// --- Token (gardé dans le navigateur) -----------------------------------------------
const TOKEN_KEY = "roofy_web_token";
export const getToken = () => localStorage.getItem(TOKEN_KEY);
const saveToken = (token: string) => localStorage.setItem(TOKEN_KEY, token);
export const clearToken = () => localStorage.removeItem(TOKEN_KEY);

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function messageFromDetail(detail: unknown): string | null {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    const msg = String((detail[0] as { msg?: unknown })?.msg ?? "");
    return msg.replace(/^Value error, /, "") || null;
  }
  return null;
}

export async function request<T>(
  path: string,
  init: RequestInit = {},
  withToken = true
): Promise<T> {
  const headers = new Headers(init.headers);
  if (withToken) {
    const token = getToken();
    if (token) headers.set("Authorization", `Bearer ${token}`);
  }

  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { ...init, headers });
  } catch {
    throw new ApiError("Impossible de joindre le serveur. Vérifiez que le backend tourne.", 0);
  }

  if (!response.ok) {
    let message: string | null = null;
    try {
      message = messageFromDetail((await response.json()).detail);
    } catch {
      message = null;
    }
    throw new ApiError(message ?? `Erreur serveur (${response.status}).`, response.status);
  }
  return (await response.json()) as T;
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const errorMessage = (e: unknown) =>
  e instanceof Error ? e.message : "Une erreur est survenue.";

// --- Connexion ------------------------------------------------------------------------
// Le backend attend un formulaire : username = le téléphone, password = le code à 4 chiffres
export async function login(telephone: string, code: string): Promise<void> {
  const body =
    `username=${encodeURIComponent(telephone.trim())}` +
    `&password=${encodeURIComponent(code)}`;
  const data = await request<{ access_token: string }>(
    "/auth/login",
    {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body,
    },
    false
  );
  saveToken(data.access_token);
}

export const fetchMe = () => request<User>("/auth/me");

// --- Lecture --------------------------------------------------------------------------
export const fetchMyProperties = () => request<MyProperty[]>("/properties/mine");
export const fetchMyProperty = (id: number) => request<MyPropertyDetail>(`/properties/mine/${id}`);
export const fetchOwnerStats = () => request<OwnerStats>("/properties/mine/stats");
export const fetchPropertyStats = (id: number, days: number) =>
  request<PropertyStatsDetail>(`/properties/mine/${id}/stats?days=${days}`);

// --- Gestion des annonces -------------------------------------------------------------
export const createProperty = (data: PropertyInput) =>
  request<{ id: number }>("/properties/", json("POST", data));

export const updateProperty = (id: number, changes: Partial<PropertyInput> & { disponible?: boolean }) =>
  request<MyPropertyDetail>(`/properties/${id}`, json("PATCH", changes));

export const deleteProperty = (id: number) =>
  request<{ ok: boolean }>(`/properties/${id}`, { method: "DELETE" });

// Les photos s'envoient une par une
export function uploadPhoto(id: number, file: File): Promise<PropertyPhoto> {
  const body = new FormData();
  body.append("file", file);
  return request<PropertyPhoto>(`/properties/${id}/images`, { method: "POST", body });
}

export const deletePhoto = (id: number, photoId: number) =>
  request<{ ok: boolean }>(`/properties/${id}/images/${photoId}`, { method: "DELETE" });
