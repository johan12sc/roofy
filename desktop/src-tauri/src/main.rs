// En version finale, pas de fenêtre de terminal noire derrière l'application (Windows).
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    roofy_gestion_lib::run()
}
