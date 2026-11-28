# creer_secret_modal.py
# Envoie à Modal les secrets du backend (Secret "roofy-secrets"), lus dans backend/.env
# et backend/.env.cloud. Rien n'est affiché à l'écran.
#
# À lancer soi-même, depuis le dossier du projet :
#   venv/Scripts/python.exe backend/creer_secret_modal.py
# À relancer si une clé ou l'adresse de la base change.
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

ICI = Path(__file__).parent
env = dotenv_values(ICI / ".env")
cloud = dotenv_values(ICI / ".env.cloud") if (ICI / ".env.cloud").exists() else {}

# Adresse de la base Supabase (Session pooler), au format attendu par SQLAlchemy
db = (cloud.get("SUPABASE_DB_URL") or "").strip()
if db.startswith("postgresql://"):
    db = "postgresql+asyncpg://" + db[len("postgresql://"):]
if not db:
    db = "postgresql+asyncpg://a-remplacer:x@localhost:5432/x"
    print("Attention : SUPABASE_DB_URL est vide dans .env.cloud (la base ne sera pas joignable).")

valeurs = {
    "DATABASE_URL": db,
    "JWT_SECRET_KEY": env["JWT_SECRET_KEY"],
    "GROQ_API_KEY": env["GROQ_API_KEY"],
    "ACCESS_TOKEN_EXPIRE_MINUTES": env.get("ACCESS_TOKEN_EXPIRE_MINUTES") or "60",
    "CORS_ORIGINS": (cloud.get("CORS_ORIGINS") or "http://localhost:5173").strip(),
    "PUBLIC_API_URL": (cloud.get("PUBLIC_API_URL") or "").strip(),
}
args = [sys.executable, "-W", "ignore", "-m", "modal", "secret", "create", "roofy-secrets", "--force"]
args += [f"{k}={v}" for k, v in valeurs.items() if v]
r = subprocess.run(args, capture_output=True, text=True)
if r.returncode == 0:
    print("Secret roofy-secrets envoyé à Modal :", ", ".join(k for k, v in valeurs.items() if v))
else:
    print("Erreur :", r.stderr.strip()[-400:])
