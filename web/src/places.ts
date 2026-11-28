// src/places.ts : communes et types de biens acceptés par le serveur (schemas/property.py)

export const TYPES = ["studio", "appartement", "maison", "villa"] as const;

// Centre approximatif de chaque commune d'Abidjan : [latitude, longitude]
export const COMMUNE_CENTERS: Record<string, [number, number]> = {
  Abobo: [5.416, -4.016],
  Adjamé: [5.365, -4.023],
  Bingerville: [5.355, -3.885],
  Cocody: [5.36, -3.968],
  Koumassi: [5.297, -3.943],
  Marcory: [5.303, -3.983],
  Plateau: [5.323, -4.019],
  "Port-Bouët": [5.255, -3.93],
  Treichville: [5.293, -4.008],
  Yopougon: [5.34, -4.075],
};

export const COMMUNES = Object.keys(COMMUNE_CENTERS);

export const ABIDJAN_CENTER: [number, number] = [5.34, -3.99];

// Limites des photos, les mêmes que sur le serveur (core/storage.py)
export const MAX_PHOTOS = 10;
export const MAX_PHOTO_BYTES = 5 * 1024 * 1024;
export const PHOTO_TYPES = ["image/jpeg", "image/png", "image/webp"];
