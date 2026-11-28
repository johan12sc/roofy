"""Vérifie que l'historique, les recherches et la mémoire de l'IA sont bien séparés par compte.

Lancer depuis le dossier backend/ :
    pip install pgserver httpx
    python tests/verifier_isolation.py

Utilise une base PostgreSQL temporaire (pgserver) et un faux LLM : aucune clé, aucun réseau,
ta vraie base n'est pas touchée.
"""
import asyncio, os, sys, types, re, tempfile

# ---- Postgres embarqué
import pgserver
d = tempfile.mkdtemp()
srv = pgserver.get_server(d, cleanup_mode="stop")
uri = srv.get_uri()  # postgresql://postgres:@/postgres?host=/tmp/...
print("PG URI:", uri)
m = re.match(r"postgresql://([^:@]*)(?::([^@]*))?@/(\w+)\?host=(.+)", uri)
user, pwd, dbname, host = m.group(1), m.group(2) or "", m.group(3), m.group(4)
os.environ["DATABASE_URL"] = f"postgresql+asyncpg://{user}:{pwd}@/{dbname}?host={host}"
os.environ["JWT_SECRET_KEY"] = "test-secret"
os.environ["GROQ_API_KEY"] = "x"

# ---- Faux LLM / ML (pas de réseau, pas de torch)
llm = types.ModuleType("app.services.llm_service")
async def extract_filters(query, history, references):
    q = query.lower(); out = {}
    for c in ["cocody", "yopougon", "marcory"]:
        if c in q: out["commune"] = c.capitalize()
    n = re.search(r"(\d{4,})", q)
    if n: out["prix_max"] = int(n.group(1))
    ch = re.search(r"(\d)\s*chambres", q)
    if ch: out["nombre_chambres"] = int(ch.group(1))
    for t in ["studio", "villa", "maison", "appartement"]:
        if t in q: out["type_bien"] = t
    return out
async def generate_question(q, f, missing): return "Question: " + ",".join(missing)
async def generate_no_result_message(f): return "Aucun résultat"
llm.extract_filters, llm.generate_question, llm.generate_no_result_message = extract_filters, generate_question, generate_no_result_message
sys.modules["app.services.llm_service"] = llm
ml = types.ModuleType("app.services.ml_service")
ml.get_ml_model = lambda: None
async def get_ranking_scores(model, q, props): return [1.0 - i * 0.01 for i, _ in enumerate(props)]
ml.get_ranking_scores = get_ranking_scores
ml.COMMUNES = ['Abobo','Cocody','Marcory','Yopougon']; ml.TYPES = ['appartement','maison','studio','villa']
sys.modules["app.services.ml_service"] = ml

sys.path.insert(0, os.getcwd())
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select, func
from app.main import app
from app.db.session import engine, AsyncSessionLocal
from app.db.base import Base
import create_tables  # importe tous les modèles
from app.models.search_history import SearchHistory
from app.models.search_session import SearchSession
from app.models.property_view import PropertyView
from app.models.property import Property
from app.models.user import User

app.dependency_overrides[ml.get_ml_model] = lambda: None

async def main():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        async def reg(name, tel, role):
            r = await c.post("/auth/register", json={"full_name": name, "telephone": tel, "role": role, "password": "1234"}); assert r.status_code == 201, r.text
            r = await c.post("/auth/login", data={"username": tel, "password": "1234"}); assert r.status_code == 200, r.text
            tok = r.json()["access_token"]
            me = (await c.get("/auth/me", headers={"Authorization": f"Bearer {tok}"})).json()
            return {"Authorization": f"Bearer {tok}"}, me["id"]
        J, jid = await reg("Johan", "0700000011", "chercheur")
        A, aid = await reg("Awa", "0700000022", "chercheur")
        O, oid = await reg("Proprio", "0700000033", "proprietaire")

        pids = []
        for t in ["Studio Cocody", "Villa Yopougon"]:
            r = await c.post("/properties/", headers=O, json={"titre": t, "type_bien": "studio", "commune": "Cocody", "prix": 90000}); assert r.status_code == 201, r.text
            pids.append(r.json()["id"])
        p1, p2 = pids

        # --- sans token : pas d'historique
        for path in ["/history/searches", "/history/views"]:
            assert (await c.get(path)).status_code == 401
        assert (await c.post(f"/history/views/{p1}")).status_code == 401
        print("OK  historique refusé sans token")

        # --- Johan et Awa cherchent
        r = await c.post("/search/", headers=J, json={"query": "studio à Cocody 100000"}); assert r.status_code == 200, r.text
        assert r.json()["status"] in ("success", "clarification_needed"), r.json()
        js = r.json()["session_id"]
        r = await c.post("/search/", headers=A, json={"query": "villa à Yopougon 500000"}); assert r.status_code == 200, r.text
        as_ = r.json()["session_id"]
        assert js != as_

        hj = (await c.get("/history/searches", headers=J)).json()
        ha = (await c.get("/history/searches", headers=A)).json()
        assert [x["query"] for x in hj] == ["studio à Cocody 100000"], hj
        assert [x["query"] for x in ha] == ["villa à Yopougon 500000"], ha
        print("OK  recherches séparées par compte")

        # --- Awa tente d'utiliser la session de Johan : nouvelle session, filtres de Johan NON hérités
        r = await c.post("/search/", headers=A, json={"query": "ok", "session_id": js}); assert r.status_code == 200
        body = r.json()
        assert body["session_id"] != js, "la session de Johan a été réutilisée !"
        assert body["status"] == "clarification_needed", body  # elle n'hérite pas de Cocody/100000
        # session de Johan intacte
        async with AsyncSessionLocal() as db:
            row = (await db.execute(select(SearchSession).where(SearchSession.session_id == js))).scalar_one()
            assert row.user_id == jid and row.filters.get("commune") == "Cocody" and row.first_query == "studio à Cocody 100000"
        # visiteur sans token avec la session de Johan
        r = await c.post("/search/", json={"query": "ok", "session_id": js}); assert r.status_code == 200
        assert r.json()["session_id"] != js and r.json()["status"] == "clarification_needed"
        # Johan retrouve sa propre session (mémoire conservée : pas de question)
        r = await c.post("/search/", headers=J, json={"query": "avec 2 chambres", "session_id": js}); assert r.status_code == 200
        assert r.json()["session_id"] == js and r.json()["status"] == "success", r.json()
        print("OK  session IA liée au compte (pas de lecture croisée, mémoire gardée pour le bon compte)")

        # --- le visiteur et les tours de clarification n'ajoutent rien
        hj = (await c.get("/history/searches", headers=J)).json()
        assert [x["query"] for x in hj] == ["studio à Cocody 100000"], hj
        async with AsyncSessionLocal() as db:
            assert (await db.execute(select(func.count()).select_from(SearchHistory))).scalar_one() == 3  # Johan 1 + Awa 2 (sa 1re recherche + le "ok" qui ouvre une nouvelle session)
        print("OK  visiteurs et réponses de suivi non enregistrés")

        # --- doublon : même requête (autre casse) = une seule ligne, en tête
        await c.post("/search/", headers=J, json={"query": "Villa à Marcory 300000"})
        await c.post("/search/", headers=J, json={"query": "STUDIO À COCODY 100000"})
        hj = (await c.get("/history/searches", headers=J)).json()
        assert [x["query"] for x in hj] == ["STUDIO À COCODY 100000", "Villa à Marcory 300000"], hj
        print("OK  doublons fusionnés, plus récent en tête")

        # --- Awa ne peut pas supprimer la recherche de Johan
        jid_search = hj[0]["id"]
        assert (await c.delete(f"/history/searches/{jid_search}", headers=A)).status_code == 404
        assert len((await c.get("/history/searches", headers=J)).json()) == 2
        assert (await c.delete(f"/history/searches/{jid_search}", headers=J)).status_code == 200
        assert len((await c.get("/history/searches", headers=J)).json()) == 1
        print("OK  suppression d'une recherche limitée à son propriétaire")

        # --- biens consultés
        assert (await c.post(f"/history/views/{p1}", headers=J)).status_code == 200
        assert (await c.post(f"/history/views/{p2}", headers=J)).status_code == 200
        assert (await c.post(f"/history/views/{p1}", headers=J)).status_code == 200  # réouvre p1
        assert (await c.post(f"/history/views/{p2}", headers=A)).status_code == 200
        assert (await c.post("/history/views/999999", headers=A)).status_code == 404
        vj = (await c.get("/history/views", headers=J)).json()
        va = (await c.get("/history/views", headers=A)).json()
        assert [v["id"] for v in vj] == [p1, p2], vj      # p1 remonte en tête, pas de doublon
        assert [v["id"] for v in va] == [p2], va
        assert "viewed_at" in vj[0] and vj[0]["titre"] == "Studio Cocody"
        print("OK  biens consultés séparés par compte, sans doublon, plus récent en tête")

        # --- effacer : seulement le sien
        assert (await c.delete("/history/views", headers=A)).status_code == 200
        assert (await c.get("/history/views", headers=A)).json() == []
        assert len((await c.get("/history/views", headers=J)).json()) == 2
        assert (await c.delete("/history/searches", headers=A)).status_code == 200
        assert (await c.get("/history/searches", headers=A)).json() == []
        assert len((await c.get("/history/searches", headers=J)).json()) == 1
        print("OK  « Effacer » n'efface que l'historique de la personne connectée")

        # --- bien rendu indisponible : disparaît ; bien supprimé : pas d'erreur (cascade)
        assert (await c.patch(f"/properties/{p2}", headers=O, json={"disponible": False})).status_code == 200
        assert [v["id"] for v in (await c.get("/history/views", headers=J)).json()] == [p1]
        assert (await c.delete(f"/properties/{p2}", headers=O)).status_code == 200, "suppression bloquée par property_views"
        async with AsyncSessionLocal() as db:
            assert (await db.execute(select(func.count()).select_from(PropertyView).where(PropertyView.property_id == p2))).scalar_one() == 0
        print("OK  bien indisponible masqué, bien supprimé sans erreur")

        # --- plafond de 50 recherches
        for i in range(55):
            await c.post("/search/", headers=J, json={"query": f"studio à Cocody {100000 + i}"})
        assert len((await c.get("/history/searches?limit=50", headers=J)).json()) == 50
        async with AsyncSessionLocal() as db:
            assert (await db.execute(select(func.count()).select_from(SearchHistory).where(SearchHistory.user_id == jid))).scalar_one() == 50
        print("OK  plafond de 50 recherches par personne")

        # --- anciennes sessions purgées
        async with AsyncSessionLocal() as db:
            from sqlalchemy import update, text
            await db.execute(text("UPDATE search_sessions SET updated_at = now() - interval '40 days' WHERE session_id = :s"), {"s": as_})
            await db.commit()
        await c.post("/search/", headers=J, json={"query": "nouvelle conversation"})
        async with AsyncSessionLocal() as db:
            assert (await db.execute(select(SearchSession).where(SearchSession.session_id == as_))).scalar_one_or_none() is None
        print("OK  sessions inactives > 30 jours purgées")
    await engine.dispose()
    print("\nTOUS LES TESTS PASSENT")

asyncio.run(main())
