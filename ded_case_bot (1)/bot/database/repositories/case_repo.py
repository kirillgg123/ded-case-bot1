import random

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from bot.database.models import Case, CaseItem, CaseOpening, InventoryItem, Item


async def get_active_cases(session: AsyncSession) -> list[Case]:
    result = await session.execute(select(Case).where(Case.is_active.is_(True)))
    return list(result.scalars().all())


async def get_case_with_drops(session: AsyncSession, case_id: int) -> Case | None:
    result = await session.execute(
        select(Case)
        .where(Case.id == case_id)
        .options(selectinload(Case.drops).selectinload(CaseItem.item))
    )
    return result.scalar_one_or_none()


def roll_item(case: Case) -> Item:
    """
    Взвешенный случайный выбор предмета из кейса.
    random.choices учитывает weight каждого предмета как относительный шанс.
    """
    drops = case.drops
    if not drops:
        raise ValueError(f"У кейса '{case.name}' нет предметов")
    weights = [d.weight for d in drops]
    chosen: CaseItem = random.choices(drops, weights=weights, k=1)[0]
    return chosen.item


async def open_case(
    session: AsyncSession, user_id: int, case: Case
) -> tuple[Item, InventoryItem]:
    """Открывает кейс: выбирает предмет, кладёт в инвентарь, пишет в историю."""
    item = roll_item(case)

    inv_item = InventoryItem(user_id=user_id, item_id=item.id)
    session.add(inv_item)

    opening = CaseOpening(user_id=user_id, case_id=case.id, item_id=item.id)
    session.add(opening)

    await session.commit()
    await session.refresh(inv_item)
    return item, inv_item


async def get_user_inventory(
    session: AsyncSession, user_id: int
) -> list[InventoryItem]:
    result = await session.execute(
        select(InventoryItem)
        .where(InventoryItem.user_id == user_id, InventoryItem.sold.is_(False))
        .options(selectinload(InventoryItem.item))
        .order_by(InventoryItem.obtained_at.desc())
    )
    return list(result.scalars().all())


async def sell_inventory_item(
    session: AsyncSession, user_id: int, inventory_item_id: int
) -> int | None:
    """Продаёт предмет из инвентаря обратно за виртуальный баланс. Возвращает сумму продажи."""
    result = await session.execute(
        select(InventoryItem)
        .where(
            InventoryItem.id == inventory_item_id,
            InventoryItem.user_id == user_id,
            InventoryItem.sold.is_(False),
        )
        .options(selectinload(InventoryItem.item))
    )
    inv_item = result.scalar_one_or_none()
    if inv_item is None:
        return None

    inv_item.sold = True
    value = inv_item.item.value
    await session.commit()
    return value
