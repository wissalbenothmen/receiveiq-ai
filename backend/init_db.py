"""One-shot DB initializer for SQLite dev/audit mode."""
import asyncio
import os

os.environ.setdefault("SECRET_KEY", "receiveiq-audit-secret-key-minimum-32-chars!")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./receiveiq_audit.db")

from sqlalchemy.ext.asyncio import create_async_engine
from app.database import Base
import app.models  # noqa: F401 — registers all models


async def main():
    engine = create_async_engine(os.environ["DATABASE_URL"], echo=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()
    print("✅ All tables created.")


asyncio.run(main())
