// src/api.ts : tous les appels au backend (le même que le site web et l'application mobile)
export const API_URL: string =
  (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, "") ?? "http://localhost:8000";

export type User = {
  id: number;
  full_name: string;
  role: "chercheur" | "proprietaire";
  telephone?: string | null;
};

export type Commune =
  | "Abobo" | "Adjamé" | "Bingerville" | "Cocody" | "Koumassi"
  | "Marcory" | "Plateau" | "Port-Bouët" | "Treichville" | "Yopougon";
export const COMMUNES: Commune[] = [
  "Abobo", "Adjamé", "Bingerville", "Cocody", "Koumassi",
  "Marcory", "Plateau", "Port-Bouët", "Treichville", "Yopougon",
];
export type TypeBien = "studio" | "appartement" | "maison" | "villa";
export const TYPES: TypeBien[] = ["studio", "appartement", "maison", "villa"];
export type Mode = "especes" | "mobile_money" | "virement";
export const MODES: Record<Mode, string> = {
  especes: "Espèces",
  mobile_money: "Mobile Money",
  virement: "Virement",
};
export type Statut = "paye" | "partiel" | "impaye" | "avance";

export type Building = {
  id: number;
  nom: string;
  commune: Commune | null;
  quartier: string | null;
  adresse: string | null;
  nb_logements: number;
  nb_occupes: number;
  loyers_mensuels: number;
};
export type BuildingInput = {
  nom: string;
  commune: Commune | null;
  quartier: string | null;
  adresse: string | null;
};

export type Unit = {
  id: number;
  building_id: number;
  building_nom: string;
  nom: string;
  type_bien: TypeBien;
  nombre_chambres: number | null;
  loyer: number;
  property_id: number | null;
  annonce_en_ligne: boolean;
  location: {
    lease_id: number;
    tenant_id: number;
    tenant_nom: string;
    tenant_telephone: string;
    date_debut: string;
    loyer: number;
  } | null;
};
export type UnitInput = {
  building_id: number;
  nom: string;
  type_bien: TypeBien;
  nombre_chambres: number | null;
  loyer: number;
};

export type Tenant = {
  id: number;
  nom: string;
  telephone: string;
  notes: string | null;
  lease_id: number | null;
  logement: string | null;
  reste_du: number;
};
export type TenantInput = { nom: string; telephone: string; notes: string | null };

export type Lease = {
  id: number;
  unit_id: number;
  tenant_id: number;
  tenant_nom: string;
  logement: string;
  date_debut: string;
  date_fin: string | null;
  loyer: number;
  avance_mois: number;
  caution: number;
};
export type LeaseInput = {
  unit_id: number;
  tenant_id: number;
  date_debut: string;
  loyer: number | null;
  avance_mois: number;
  caution: number;
};

export type Payment = {
  id: number;
  lease_id: number;
  periode: string;
  montant: number;
  date_paiement: string;
  mode: Mode;
  note: string | null;
  numero_recu: string;
  tenant_nom: string;
  tenant_telephone: string;
  logement: string;
  recu_url: string;
  reste_du_mois: number;
};
export type PaymentInput = {
  lease_id: number;
  periode: string;
  montant: number;
  date_paiement: string;
  mode: Mode;
  note: string | null;
};

export type MonthLine = {
  lease_id: number;
  unit_id: number;
  building_id: number;
  building_nom: string;
  logement: string;
  tenant_id: number;
  tenant_nom: string;
  tenant_telephone: string;
  loyer: number;
  paye: number;
  reste: number;
  statut: Statut;
  arrieres: number;
  dernier_paiement: string | null;
};
export type MonthReport = {
  periode: string;
  lignes: MonthLine[];
  totaux: {
    attendu: number;
    encaisse: number;
    reste: number;
    nb_payes: number;
    nb_partiels: number;
    nb_impayes: number;
    nb_avance: number;
    nb_libres: number;
  };
};
export type YearReport = {
  annee: number;
  attendu: number;
  encaisse: number;
  mois: { periode: string; attendu: number; encaisse: number; taux: number | null; a_venir: boolean }[];
};

export type Profile = {
  nom_recu: string | null;
  telephone: string | null;
  adresse: string | null;
  has_signature: boolean;
};

export type WhatsAppLink = { message: string; url: string; montant?: number };

// --- Token (gardé dans l'application) ---------------------------------------------------
const TOKEN_KEY = "roofy_desktop_token";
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
    const first = detail[0] as { msg?: unknown; loc?: unknown };
    const msg = String(first?.msg ?? "").replace(/^Value error, /, "");
    return msg || null;
  }
  return null;
}

// Quand la session expire, l'application revient à l'écran de connexion
let onUnauthorized: (() => void) | null = null;
export const setUnauthorizedHandler = (fn: (() => void) | null) => {
  onUnauthorized = fn;
};

async function send(path: string, init: RequestInit = {}, withToken = true): Promise<Response> {
  const headers = new Headers(init.headers);
  const token = withToken ? getToken() : null;
  if (token) headers.set("Authorization", `Bearer ${token}`);

  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(
      `Impossible de joindre le serveur (${API_URL}). Vérifiez votre connexion internet et que le serveur est démarré.`,
      0
    );
  }
  if (!response.ok) {
    let message: string | null = null;
    try {
      message = messageFromDetail((await response.json()).detail);
    } catch {
      message = null;
    }
    if (response.status === 401 && token) {
      clearToken();
      onUnauthorized?.();
      message = "Votre session a expiré : reconnectez-vous.";
    }
    throw new ApiError(message ?? `Erreur du serveur (${response.status}).`, response.status);
  }
  return response;
}

async function request<T>(path: string, init: RequestInit = {}, withToken = true): Promise<T> {
  return (await (await send(path, init, withToken)).json()) as T;
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const errorMessage = (e: unknown) =>
  e instanceof Error ? e.message : "Une erreur est survenue.";

// --- Connexion ----------------------------------------------------------------------------
export async function login(telephone: string, code: string): Promise<void> {
  const body = `username=${encodeURIComponent(telephone.trim())}&password=${encodeURIComponent(code)}`;
  const data = await request<{ access_token: string }>(
    "/auth/login",
    { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" }, body },
    false
  );
  saveToken(data.access_token);
}
export const fetchMe = () => request<User>("/auth/me");

// --- Vue du mois et rapports --------------------------------------------------------------
export const fetchMonth = (periode: string) => request<MonthReport>(`/gestion/mois?periode=${periode}`);
export const fetchYear = (annee: number) => request<YearReport>(`/gestion/annee?annee=${annee}`);

// --- Immeubles et logements ---------------------------------------------------------------
export const fetchBuildings = () => request<Building[]>("/gestion/immeubles");
export const createBuilding = (data: BuildingInput) => request<Building>("/gestion/immeubles", json("POST", data));
export const updateBuilding = (id: number, data: Partial<BuildingInput>) =>
  request<Building>(`/gestion/immeubles/${id}`, json("PATCH", data));
export const deleteBuilding = (id: number) => request<{ ok: boolean }>(`/gestion/immeubles/${id}`, { method: "DELETE" });

export const fetchUnits = (buildingId?: number) =>
  request<Unit[]>(`/gestion/logements${buildingId ? `?building_id=${buildingId}` : ""}`);
export const createUnit = (data: UnitInput) => request<Unit>("/gestion/logements", json("POST", data));
export const updateUnit = (id: number, data: Partial<UnitInput>) =>
  request<Unit>(`/gestion/logements/${id}`, json("PATCH", data));
export const deleteUnit = (id: number) => request<{ ok: boolean }>(`/gestion/logements/${id}`, { method: "DELETE" });
export const publishUnit = (id: number) => request<Unit>(`/gestion/logements/${id}/publier`, { method: "POST" });

// --- Locataires et locations --------------------------------------------------------------
export const fetchTenants = () => request<Tenant[]>("/gestion/locataires");
export const createTenant = (data: TenantInput) => request<Tenant>("/gestion/locataires", json("POST", data));
export const updateTenant = (id: number, data: Partial<TenantInput>) =>
  request<Tenant>(`/gestion/locataires/${id}`, json("PATCH", data));
export const deleteTenant = (id: number) => request<{ ok: boolean }>(`/gestion/locataires/${id}`, { method: "DELETE" });

export const fetchLeases = (filter: { tenant_id?: number; unit_id?: number } = {}) => {
  const q = new URLSearchParams();
  if (filter.tenant_id) q.set("tenant_id", String(filter.tenant_id));
  if (filter.unit_id) q.set("unit_id", String(filter.unit_id));
  return request<Lease[]>(`/gestion/locations?${q}`);
};
export const createLease = (data: LeaseInput) => request<Lease>("/gestion/locations", json("POST", data));
export const endLease = (id: number, date_fin: string) =>
  request<Lease>(`/gestion/locations/${id}/terminer`, json("POST", { date_fin }));
export const reminderLink = (leaseId: number) => request<WhatsAppLink>(`/gestion/locations/${leaseId}/relance`);

// --- Paiements et reçus -------------------------------------------------------------------
export const fetchPayments = (filter: { periode?: string; tenant_id?: number; lease_id?: number } = {}) => {
  const q = new URLSearchParams();
  if (filter.periode) q.set("periode", filter.periode);
  if (filter.tenant_id) q.set("tenant_id", String(filter.tenant_id));
  if (filter.lease_id) q.set("lease_id", String(filter.lease_id));
  return request<Payment[]>(`/gestion/paiements?${q}`);
};
export const createPayment = (data: PaymentInput) => request<Payment>("/gestion/paiements", json("POST", data));
export const deletePayment = (id: number) => request<{ ok: boolean }>(`/gestion/paiements/${id}`, { method: "DELETE" });
export const receiptWhatsApp = (id: number) => request<WhatsAppLink>(`/gestion/paiements/${id}/whatsapp`);

// --- Profil des reçus ---------------------------------------------------------------------
export const fetchProfile = () => request<Profile>("/gestion/profil");
export const saveProfile = (data: Omit<Profile, "has_signature">) =>
  request<Profile>("/gestion/profil", json("PUT", data));
export function uploadSignature(file: Blob): Promise<Profile> {
  const body = new FormData();
  body.append("file", file, "signature.png");
  return request<Profile>("/gestion/profil/signature", { method: "POST", body });
}
export const deleteSignature = () => request<Profile>("/gestion/profil/signature", { method: "DELETE" });
export async function fetchSignatureUrl(): Promise<string> {
  const blob = await (await send("/gestion/profil/signature")).blob();
  return URL.createObjectURL(blob);
}
