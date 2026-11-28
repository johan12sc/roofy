// src/native.ts : ce qui passe par Windows (via Tauri) plutôt que par la page
import { openUrl } from "@tauri-apps/plugin-opener";

const inTauri = () => "__TAURI_INTERNALS__" in window;

// Ouvre un lien hors de l'application : WhatsApp, ou le reçu PDF dans le navigateur.
// Seuls les liens autorisés dans src-tauri/capabilities/default.json passent.
export async function openExternal(url: string): Promise<void> {
  if (inTauri()) {
    await openUrl(url);
  } else {
    window.open(url, "_blank", "noopener");
  }
}

// Fenêtre d'impression de Windows (on peut aussi y choisir « Enregistrer en PDF »)
export function printPage(): void {
  window.print();
}
