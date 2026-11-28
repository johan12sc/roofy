import asyncio
from sqlalchemy import text
from app.db.session import engine
from app.db.base import Base
from app.models.user import User
from app.models.favorite import Favorite
from app.models.property import Property
from app.models.property_image import PropertyImage
from app.models.property_event import PropertyEvent
from app.models.search_history import SearchHistory
from app.models.property_view import PropertyView
from app.models.search_session import SearchSession
from app.models.gestion import Building, Unit, Tenant, Lease, Payment, OwnerProfile

# Colonnes ajoutées après la création des tables. Sans effet si elles existent déjà.
NEW_COLUMNS = [
    "ALTER TABLE properties ADD COLUMN IF NOT EXISTS latitude DOUBLE PRECISION",
    "ALTER TABLE properties ADD COLUMN IF NOT EXISTS longitude DOUBLE PRECISION",
    "ALTER TABLE search_sessions ADD COLUMN IF NOT EXISTS last_query TEXT",
    "ALTER TABLE search_history ADD COLUMN IF NOT EXISTS session_id VARCHAR(64)",
    "ALTER TABLE search_history ADD COLUMN IF NOT EXISTS messages JSONB NOT NULL DEFAULT '[]'",
    "CREATE INDEX IF NOT EXISTS ix_search_history_session_id ON search_history (session_id)",
]

async def create_tables():
    print("Création des tables manquantes (les tables existantes ne sont pas touchées)...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        for statement in NEW_COLUMNS:
            await conn.execute(text(statement))
    print("Tables et colonnes à jour.")

if __name__ == "__main__":
    asyncio.run(create_tables())
