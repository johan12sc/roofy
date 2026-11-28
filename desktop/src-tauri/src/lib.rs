// Tout le code Rust de l'application : il ouvre la fenêtre et active un seul module,
// « opener », qui permet d'ouvrir un lien (WhatsApp, reçu PDF) dans le navigateur.
// Toute la logique (paiements, reçus, rapports) est dans l'interface React et le backend.
#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .run(tauri::generate_context!())
        .expect("Impossible de démarrer Roofy Gestion");
}
