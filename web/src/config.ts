// Adresse du backend (réglable avec VITE_API_URL dans le fichier .env)
// Fond de carte : OpenStreetMap (gratuit, sans clé)
export const MAP_TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
export const MAP_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>';

export const API_URL: string =
  (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000";