
from pathlib import Path

import modal

BACKEND = Path(__file__).parent
MODELE_EMBEDDINGS = "paraphrase-multilingual-MiniLM-L12-v2"


def telecharger_modele() -> None:
    """Exécuté une seule fois, à la construction de l'image : le modèle est déjà là au démarrage."""
    from sentence_transformers import SentenceTransformer

    SentenceTransformer(MODELE_EMBEDDINGS)


image = (
    modal.Image.debian_slim(python_version="3.12")
    # PyTorch version processeur (sans carte graphique) : identique en calcul, image plus légère
    .pip_install("torch==2.14.1", index_url="https://download.pytorch.org/whl/cpu")
    .pip_install(
        # Mêmes versions que l'environnement de développement (venv)
        "fastapi==0.162.0",
        "uvicorn==0.54.0",
        "sqlalchemy[asyncio]==2.1.6",
        "asyncpg==0.32.0",
        "pydantic==2.14.1",
        "pydantic-settings==2.16.1",
        "joblib==1.6.0",
        "scikit-learn==1.9.1",
        "xgboost==3.4.1",
        "numpy==2.5.4",
        "pandas==3.1.0",
        "scipy==1.18.1",
        "sentence-transformers==6.2.0",
        "transformers==5.21.0",
        "tokenizers==0.23.3",
        "PyJWT[crypto]==2.15.1",
        "pwdlib[argon2]==0.3.1",
        "python-multipart==0.0.32",
        "email-validator==2.3.0",
        "groq==1.7.0",
        "reportlab==5.1.0",
        "pillow==13.0.0",
    )
    .env({
        "HF_HOME": "/modeles",           # le modèle d'embeddings est rangé dans l'image
        "UPLOADS_DIR": "/data/uploads",  # photos des biens (disque permanent)
        "PRIVATE_DIR": "/data/private",  # signatures des reçus (disque permanent, non public)
    })
    .run_function(telecharger_modele)
    .workdir("/root")
    # Le code du backend (dossier app/), sans les fichiers de cache
    .add_local_dir(BACKEND / "app", "/root/app", ignore=["**/__pycache__", "**/*.pyc"])
)

disque = modal.Volume.from_name("roofy-donnees", create_if_missing=True)
app = modal.App("roofy", image=image)


@app.function(cpu=1.0, memory=2048, timeout=300)
def verifier(chemin_modele: bytes) -> dict:
    """Test : le modèle XGBoost et le modèle d'embeddings se chargent et donnent des scores.

    Lancement : venv/Scripts/python.exe -m modal run backend/modal_app.py::verifier_en_ligne
    """
    import io
    import resource

    import joblib
    from sentence_transformers import SentenceTransformer

    modele = joblib.load(io.BytesIO(chemin_modele))
    emb = SentenceTransformer(MODELE_EMBEDDINGS).encode("appartement 2 chambres à Cocody")
    return {
        "dimensions_embedding": len(emb),
        "debut_embedding": [round(float(x), 6) for x in emb[:5]],
        "nb_variables_xgboost": len(modele.get_booster().feature_names),
        "memoire_max_Mo": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024,
    }


@app.local_entrypoint()
def verifier_en_ligne():
    resultat = verifier.remote((BACKEND / "app" / "ml_models" / "xgb_model.pkl").read_bytes())
    print(resultat)


@app.function(
    cpu=1.0,
    memory=2048,                 # 2 Go
    volumes={"/data": disque},
    secrets=[modal.Secret.from_name("roofy-secrets")],
    max_containers=1,            # un seul serveur à la fois : le crédit ne peut pas s'emballer
    scaledown_window=300,        # s'éteint après 5 minutes sans requête
    timeout=600,
)
@modal.concurrent(max_inputs=50)  # plusieurs visiteurs servis en même temps par le même serveur
@modal.asgi_app()
def api():
    from app.main import app as fastapi_app

    return fastapi_app
