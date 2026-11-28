from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
import joblib
import os
from sqlalchemy import text
from app.db.session import engine
from app.core.config import settings
from app.core.storage import UPLOADS_DIR
from app.api import auth, search, properties, favorites, history, gestion

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Démarrage de l'application...")
    
    # 1. Chargement du modèle ML
    model_path = os.path.join("app", "ml_models", "xgb_model.pkl")
    if os.path.exists(model_path):
        app.state.ml_model = joblib.load(model_path)
        print("Modèle XGBoost chargé avec succès.")
    else:
        app.state.ml_model = None
        print("ATTENTION : Modèle XGBoost introuvable.")

    # 2. Vérification de la connexion à la base de données
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        print("Connexion à la base de données vérifiée.")
    except Exception as e:
        print(f"ERREUR de connexion à la base de données : {e}")
    
    yield
    
    # --- ÉVÉNEMENT D'ARRÊT ---
    await engine.dispose()
    app.state.ml_model = None
    print("Fermeture de l'application. Ressources libérées.")

app = FastAPI(
    title=settings.PROJECT_NAME,
    lifespan=lifespan
)

# Les photos des biens sont servies à l'adresse /uploads/...
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR), name="uploads")

# Autorise le site web (React, Vite) à appeler l'API depuis le navigateur.
# En ligne, règle la variable CORS_ORIGINS avec l'adresse du site (séparées par des virgules).
# L'application desktop (Tauri) a toujours l'adresse http://tauri.localhost sous Windows
# (tauri://localhost sous macOS/Linux) : elle est autorisée en plus du site.
DESKTOP_ORIGINS = ["http://tauri.localhost", "tauri://localhost", "http://localhost:1420"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    + DESKTOP_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Inclusion des routers
app.include_router(auth.router)
app.include_router(search.router)
app.include_router(properties.router)
app.include_router(favorites.router)
app.include_router(history.router)
app.include_router(gestion.router)
app.include_router(gestion.public_router)

@app.get("/", include_in_schema=False)
async def accueil():
    """L'adresse principale de l'API ouvre sa documentation interactive."""
    return RedirectResponse(url="/docs")


@app.get("/health")
async def health_check(request: Request):
    """Vérifie la santé de l'API, de la DB et du modèle ML."""
    db_status = "disconnected"
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
            db_status = "ok"
    except Exception as e:
        db_status = f"error: {str(e)}"

    # On utilise request.app.state au lieu de ml_models
    model_loaded = request.app.state.ml_model is not None

    overall_status = "ok" if db_status == "ok" and model_loaded else "degraded"

    return {
        "status": overall_status,
        "db": db_status,
        "model_loaded": model_loaded
    }