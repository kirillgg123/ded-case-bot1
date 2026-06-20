from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database.models import User


async def get_or_create_user(
    session: AsyncSession, user_id: int, username: str | None
) -> User:
    user = await session.get(User, user_id)
    if user is None:
        user = User(
            id=user_id,
            username=username,
            balance=settings.START_BALANCE,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
    elif user.username != username:
        user.username = username
        await session.commit()
    return user


async def change_balance(session: AsyncSession, user_id: int, delta: int) -> User | None:
    """
    Атомарно меняет баланс. delta может быть отрицательным (списание)
    или положительным (начисление). Возвращает None, если средств не хватает.
    """
    user = await session.get(User, user_id)
    if user is None:
        return None
    if user.balance + delta < 0:
        return None
    user.balance += delta
    await session.commit()
    await session.refresh(user)
    return user


async def get_top_users(session: AsyncSession, limit: int = 10) -> list[User]:
    result = await session.execute(
        select(User).order_by(User.balance.desc()).limit(limit)
    )
    return list(result.scalars().all())
