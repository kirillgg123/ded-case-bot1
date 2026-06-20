from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from bot.config import settings
from bot.database.models import Base

engine = create_async_engine(settings.database_url, echo=False, pool_pre_ping=True)

async_session = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)


async def init_db() -> None:
    """Создаёт таблицы, если их ещё нет. Для продакшна лучше использовать alembic."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
