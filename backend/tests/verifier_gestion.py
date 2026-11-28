"""Vérifie la gestion locative (application desktop) de bout en bout.

Lancer depuis le dossier backend/ :
    python tests/verifier_gestion.py

Démarre une base PostgreSQL temporaire (les outils de PostgreSQL doivent être installés,
ex. C:\\Program Files\\PostgreSQL\\18\\bin) : ta vraie base n'est pas touchée.
Aucune clé d'API ni réseau nécessaires.
"""
import asyncio
import atexit
import os
import shutil
import subprocess
import sys
import tempfile
import types
from datetime import date
from pathlib import Path

# ---------------------------------------------------------------- PostgreSQL temporaire
PG_BIN = os.getenv("PG_BIN") or next(
    (str(p) for p in sorted(Path("C:/Program Files/PostgreSQL").glob("*/bin"), reverse=True)),
    "",
)
pg = lambda tool: str(Path(PG_BIN) / tool) if PG_BIN else tool
PORT = 54329
data_dir = tempfile.mkdtemp(prefix="roofy-pg-")
# Sorties vers DEVNULL : sinon, sous Windows, le serveur garde le terminal ouvert et tout se bloque
QUIET = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "stdin": subprocess.DEVNULL}
subprocess.run([pg("initdb"), "-D", data_dir, "-U", "postgres", "-A", "trust", "-E", "UTF8"],
               check=True, **QUIET)
subprocess.run([pg("pg_ctl"), "-D", data_dir, "-o", f"-p {PORT}", "-w", "-l",
                os.path.join(data_dir, "log.txt"), "start"], check=True, **QUIET)


@atexit.register
def _cleanup():
    """Arrête et efface la base temporaire, même si le test plante."""
    subprocess.run([pg("pg_ctl"), "-D", data_dir, "-m", "fast", "-w", "stop"], **QUIET)
    for folder in (data_dir, os.environ.get("PRIVATE_DIR"), os.environ.get("UPLOADS_DIR")):
        if folder:
            shutil.rmtree(folder, ignore_errors=True)


private_dir = tempfile.mkdtemp(prefix="roofy-private-")
os.environ["DATABASE_URL"] = f"postgresql+asyncpg://postgres@127.0.0.1:{PORT}/postgres"
os.environ["JWT_SECRET_KEY"] = "test-secret"
os.environ["GROQ_API_KEY"] = "x"
os.environ["PRIVATE_DIR"] = private_dir
os.environ["UPLOADS_DIR"] = tempfile.mkdtemp(prefix="roofy-uploads-")

# Faux services IA : pas de réseau, pas de modèle à charger
llm = types.ModuleType("app.services.llm_service")
sys.modules["app.services.llm_service"] = llm
ml = types.ModuleType("app.services.ml_service")
ml.get_ml_model = lambda: None
ml.get_ranking_scores = None
ml.COMMUNES, ml.TYPES = ["Cocody"], ["studio"]
sys.modules["app.services.ml_service"] = ml
for name in ("extract_filters", "generate_question", "generate_no_result_message"):
    setattr(llm, name, None)

sys.path.insert(0, os.getcwd())
import app.db.session as session_module  # noqa: E402

session_module.engine.echo = False
from httpx import ASGITransport, AsyncClient  # noqa: E402

import create_tables  # noqa: E402
from app.main import app  # noqa: E402
from app.services.gestion_service import number_to_words  # noqa: E402

failures = []


def check(label, condition, detail=""):
    print(("  ok   " if condition else "  ECHEC ") + label + ("" if condition else f"  -> {detail}"))
    if not condition:
        failures.append(label)


def periode(offset=0):
    t = date.today()
    total = t.year * 12 + t.month - 1 + offset
    return f"{total // 12:04d}-{total % 12 + 1:02d}"


async def main():
    await create_tables.create_tables()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:

        async def account(tel, role="proprietaire"):
            r = await c.post("/auth/register", json={"full_name": f"Compte {tel}", "role": role,
                                                     "telephone": tel, "password": "1234"})
            assert r.status_code == 201, r.text
            r = await c.post("/auth/login", data={"username": tel, "password": "1234"})
            return {"Authorization": f"Bearer {r.json()['access_token']}"}

        A = await account("0700000001")
        B = await account("0700000002")
        S = await account("0700000003", role="chercheur")

        print("\n1. Montant en lettres")
        for n, words in [(75000, "soixante-quinze mille"), (110000, "cent dix mille"),
                         (80000, "quatre-vingt mille"), (200000, "deux cent mille"),
                         (71000, "soixante et onze mille"), (1250000, "un million deux cent cinquante mille")]:
            check(f"{n} -> {words}", number_to_words(n) == words, number_to_words(n))

        print("\n2. Accès")
        r = await c.get("/gestion/immeubles", headers=S)
        check("un chercheur est refusé (403)", r.status_code == 403, r.status_code)
        r = await c.get("/gestion/immeubles")
        check("sans connexion : refusé (401)", r.status_code == 401, r.status_code)

        print("\n3. Immeuble et logements (l'exemple : immeuble de 9)")
        r = await c.post("/gestion/immeubles", headers=A,
                         json={"nom": "Résidence Les Palmiers", "commune": "Cocody", "quartier": "Angré"})
        check("création de l'immeuble", r.status_code == 201, r.text)
        bid = r.json()["id"]
        r = await c.post("/gestion/immeubles", headers=A, json={"nom": "X", "commune": "Paris"})
        check("commune inconnue refusée (422)", r.status_code == 422, r.status_code)

        plan = [("A1", "appartement", 2, 110000), ("A2", "appartement", 2, 110000),
                ("B1", "studio", 0, 75000), ("B2", "studio", 0, 80000),
                ("C1", "appartement", 1, 80000)]
        units = {}
        for nom, t, ch, loyer in plan:
            r = await c.post("/gestion/logements", headers=A, json={
                "building_id": bid, "nom": nom, "type_bien": t, "nombre_chambres": ch, "loyer": loyer})
            units[nom] = r.json()["id"]
        check("5 logements créés", len(units) == 5)
        r = await c.post("/gestion/logements", headers=B, json={
            "building_id": bid, "nom": "pirate", "type_bien": "studio", "loyer": 1})
        check("un autre propriétaire ne peut pas ajouter dans cet immeuble (404)", r.status_code == 404, r.status_code)

        print("\n4. Locataires et locations")
        tenants = {}
        for nom, tel in [("Koffi Yao", "07 07 07 07 01"), ("Awa Traoré", "+225 0505050502"),
                         ("Jean Kouassi", "0101010103")]:
            r = await c.post("/gestion/locataires", headers=A, json={"nom": nom, "telephone": tel})
            tenants[nom] = r.json()["id"]
        check("numéro normalisé", r.json()["telephone"] == "0101010103", r.json())
        r = await c.post("/gestion/locataires", headers=A, json={"nom": "Bad", "telephone": "abc"})
        check("numéro invalide refusé", r.status_code == 422, r.status_code)

        debut = periode(-2) + "-01"  # entrés il y a 2 mois
        r = await c.post("/gestion/locations", headers=A, json={
            "unit_id": units["A1"], "tenant_id": tenants["Koffi Yao"], "date_debut": debut,
            "avance_mois": 1, "caution": 220000})
        check("location Koffi (A1, 1 mois d'avance)", r.status_code == 201, r.text)
        koffi = r.json()["id"]
        check("loyer repris du logement", r.json()["loyer"] == 110000, r.json())
        r = await c.post("/gestion/locations", headers=A, json={
            "unit_id": units["A1"], "tenant_id": tenants["Awa Traoré"], "date_debut": debut})
        check("logement déjà occupé refusé (409)", r.status_code == 409, r.status_code)
        r = await c.post("/gestion/locations", headers=A, json={
            "unit_id": units["B1"], "tenant_id": tenants["Awa Traoré"], "date_debut": periode(0) + "-01"})
        awa = r.json()["id"]
        r = await c.post("/gestion/locations", headers=A, json={
            "unit_id": units["C1"], "tenant_id": tenants["Jean Kouassi"], "date_debut": periode(0) + "-01"})
        jean = r.json()["id"]

        print("\n5. Paiements, y compris en deux fois")
        r = await c.post("/gestion/paiements", headers=A, json={
            "lease_id": awa, "periode": periode(0), "montant": 40000, "mode": "especes"})
        check("1er versement d'Awa (40 000 sur 75 000)", r.status_code == 201, r.text)
        p1 = r.json()
        check("reste du mois = 35 000", p1["reste_du_mois"] == 35000, p1)
        check("numéro de reçu R-AAAA-0001", p1["numero_recu"].endswith("-0001"), p1["numero_recu"])
        r = await c.post("/gestion/paiements", headers=A, json={
            "lease_id": awa, "periode": periode(0), "montant": 35000, "mode": "mobile_money"})
        p2 = r.json()
        check("2e versement : mois soldé", p2["reste_du_mois"] == 0, p2)
        check("numéro suivant -0002", p2["numero_recu"].endswith("-0002"), p2["numero_recu"])
        r = await c.post("/gestion/paiements", headers=A, json={
            "lease_id": jean, "periode": periode(0), "montant": 90000})
        check("montant supérieur au loyer refusé (422)", r.status_code == 422, r.text)
        r = await c.post("/gestion/paiements", headers=A, json={
            "lease_id": awa, "periode": periode(0), "montant": 1000})
        check("mois déjà soldé : refusé (409)", r.status_code == 409, r.text)
        r = await c.post("/gestion/paiements", headers=A, json={
            "lease_id": koffi, "periode": periode(-2), "montant": 1000})
        check("mois couvert par l'avance : refusé (422)", r.status_code == 422, r.text)
        r = await c.post("/gestion/paiements", headers=A, json={
            "lease_id": jean, "periode": periode(0), "montant": 50000})
        r = await c.post("/gestion/paiements", headers=A, json={
            "lease_id": koffi, "periode": periode(-1), "montant": 110000})
        check("Koffi paie le mois dernier", r.status_code == 201, r.text)
        r = await c.post("/gestion/paiements", headers=A, json={
            "lease_id": jean, "periode": periode(-3), "montant": 1000})
        check("mois avant l'entrée refusé (422)", r.status_code == 422, r.text)
        r = await c.post("/gestion/paiements", headers=A, json={
            "lease_id": jean, "periode": "2026-13", "montant": 1000})
        check("mois invalide refusé (422)", r.status_code == 422, r.status_code)
        r = await c.post("/gestion/paiements", headers=B, json={
            "lease_id": jean, "periode": periode(0), "montant": 1000})
        check("un autre propriétaire ne peut pas encaisser (404)", r.status_code == 404, r.status_code)

        print("\n6. Vue du mois")
        r = await c.get("/gestion/mois", headers=A)
        m = r.json()
        by = {l["tenant_nom"]: l for l in m["lignes"]}
        check("Awa : payé", by["Awa Traoré"]["statut"] == "paye", by["Awa Traoré"])
        check("Jean : partiel, reste 30 000", by["Jean Kouassi"]["statut"] == "partiel"
              and by["Jean Kouassi"]["reste"] == 30000, by["Jean Kouassi"])
        check("Koffi : impayé ce mois", by["Koffi Yao"]["statut"] == "impaye", by["Koffi Yao"])
        check("Koffi : pas d'arriéré (1er mois = avance, 2e payé)",
              by["Koffi Yao"]["arrieres"] == 0, by["Koffi Yao"])
        t = m["totaux"]
        check("attendu 265 000", t["attendu"] == 110000 + 75000 + 80000, t)
        check("encaissé 125 000", t["encaisse"] == 75000 + 50000, t)
        check("2 logements libres", t["nb_libres"] == 2, t)
        r = await c.get(f"/gestion/mois?periode={periode(-2)}", headers=A)
        check("il y a 2 mois : Koffi couvert par l'avance",
              r.json()["lignes"][0]["statut"] == "avance", r.json())
        r = await c.get("/gestion/mois", headers=B)
        check("le propriétaire B ne voit rien", r.json()["lignes"] == [], r.json())

        print("\n7. Reçus PDF et WhatsApp")
        r = await c.get(f"/gestion/paiements/{p1['id']}/recu.pdf", headers=A)
        check("reçu PDF (connecté)", r.status_code == 200 and r.content[:4] == b"%PDF", r.status_code)
        public = p1["recu_url"].replace("http://test", "")
        r = await c.get(public)
        check("lien public du reçu sans connexion", r.status_code == 200 and r.content[:4] == b"%PDF", r.status_code)
        r = await c.get("/recus/devine-pas-ca-0000000000000.pdf")
        check("mauvaise clé : 404", r.status_code == 404, r.status_code)
        r = await c.get(f"/gestion/paiements/{p1['id']}/recu.pdf", headers=B)
        check("autre propriétaire : 404", r.status_code == 404, r.status_code)
        r = await c.get(f"/gestion/paiements/{p1['id']}/whatsapp", headers=A)
        w = r.json()
        check("lien WhatsApp vers +225", w["url"].startswith("https://wa.me/2250505050502?text="), w)
        check("le message contient le lien du reçu", p1["recu_url"] in w["message"], w["message"])
        r = await c.get(f"/gestion/locations/{koffi}/relance", headers=A)
        check("relance de Koffi : 110 000", r.status_code == 200 and r.json()["montant"] == 110000, r.text)
        r = await c.get(f"/gestion/locations/{awa}/relance", headers=A)
        check("Awa est à jour : pas de relance (409)", r.status_code == 409, r.status_code)

        print("\n8. Signature")
        png = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00"
               b"\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00"
               b"\x00\x00IEND\xaeB`\x82")
        r = await c.post("/gestion/profil/signature", headers=A, files={"file": ("s.png", png, "image/png")})
        check("signature PNG enregistrée", r.status_code == 200 and r.json()["has_signature"], r.text)
        r = await c.post("/gestion/profil/signature", headers=A, files={"file": ("s.txt", b"hello", "text/plain")})
        check("fichier non image refusé", r.status_code == 400, r.status_code)
        r = await c.get(public)
        check("reçu avec signature toujours valide", r.content[:4] == b"%PDF", r.status_code)
        check("signature hors du dossier public /uploads",
              any(Path(private_dir, "signatures").iterdir()), private_dir)

        print("\n9. Annonce liée et fin de location")
        r = await c.post(f"/gestion/logements/{units['A2']}/publier", headers=A)
        check("logement libre publié dans l'appli", r.status_code == 200 and r.json()["annonce_en_ligne"], r.text)
        prop_id = r.json()["property_id"]
        r = await c.get(f"/properties/{prop_id}")
        check("l'annonce est visible", r.status_code == 200, r.status_code)
        r = await c.post(f"/gestion/logements/{units['A1']}/publier", headers=A)
        check("logement occupé : publication refusée (409)", r.status_code == 409, r.status_code)
        r = await c.post("/gestion/locataires", headers=A, json={"nom": "Marc Bamba", "telephone": "0707070799"})
        marc = r.json()["id"]
        r = await c.post("/gestion/locations", headers=A, json={
            "unit_id": units["A2"], "tenant_id": marc, "date_debut": periode(0) + "-01"})
        check("location de A2", r.status_code == 201, r.text)
        r = await c.get(f"/gestion/logements?building_id={bid}", headers=A)
        a2 = next(u for u in r.json() if u["id"] == units["A2"])
        check("A2 loué : l'annonce n'est plus en ligne", a2["annonce_en_ligne"] is False, a2)
        r = await c.post(f"/gestion/locations/{awa}/terminer", headers=A, json={"date_fin": periode(0) + "-28"})
        check("fin de la location d'Awa", r.status_code == 200 and r.json()["date_fin"], r.text)
        r = await c.delete(f"/gestion/locataires/{tenants['Awa Traoré']}", headers=A)
        check("locataire avec historique : suppression refusée (409)", r.status_code == 409, r.status_code)
        r = await c.delete(f"/gestion/immeubles/{bid}", headers=A)
        check("immeuble avec historique : suppression refusée (409)", r.status_code == 409, r.status_code)

        print("\n10. Rapport annuel et annulation")
        r = await c.get(f"/gestion/annee?annee={date.today().year}", headers=A)
        check("rapport de l'année : 12 mois", r.status_code == 200 and len(r.json()["mois"]) == 12, r.text)
        y = r.json()
        check("les mois à venir ne comptent pas dans le total",
              y["attendu"] == sum(m["attendu"] for m in y["mois"] if not m["a_venir"]), y)
        r = await c.get("/gestion/profil", headers=A)
        check("profil prérempli avec le nom du compte", r.json()["nom_recu"] == "Compte 0700000001", r.json())
        r = await c.delete(f"/gestion/paiements/{p2['id']}", headers=A)
        check("paiement annulé", r.status_code == 200, r.status_code)
        r = await c.get(p2["recu_url"].replace("http://test", ""))
        check("le reçu annulé n'est plus accessible", r.status_code == 404, r.status_code)
        r = await c.get("/gestion/locataires", headers=A)
        awa_row = next(t for t in r.json() if t["nom"] == "Awa Traoré")
        check("Awa doit de nouveau 35 000", awa_row["reste_du"] == 35000, awa_row)

        print("\n11. CORS de l'application desktop")
        r = await c.options("/gestion/mois", headers={
            "Origin": "http://tauri.localhost", "Access-Control-Request-Method": "GET"})
        check("origine http://tauri.localhost autorisée",
              r.headers.get("access-control-allow-origin") == "http://tauri.localhost", dict(r.headers))

    await session_module.engine.dispose()


asyncio.run(main())

print(f"\n{'TOUT EST BON' if not failures else str(len(failures)) + ' ECHEC(S)'}")
sys.exit(1 if failures else 0)
