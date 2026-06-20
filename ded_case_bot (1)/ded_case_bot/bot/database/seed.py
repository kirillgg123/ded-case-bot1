"""
Запускается один раз вручную (python -m bot.database.seed),
чтобы наполнить базу демонстрационными кейсами и предметами.
"""

import asyncio

from sqlalchemy import select

from bot.database.engine import async_session, init_db
from bot.database.models import Case, CaseItem, Item, Rarity

CASES_DATA = [
    {
        "name": "Стартовый кейс",
        "price": 50,
        "items": [
            ("Ржавый гвоздь", Rarity.COMMON, 10, "🔩", 500),
            ("Деревянная палка", Rarity.COMMON, 15, "🪵", 400),
            ("Стеклянный шарик", Rarity.UNCOMMON, 40, "🔮", 200),
            ("Серебряное кольцо", Rarity.RARE, 120, "💍", 60),
            ("Золотая монета", Rarity.EPIC, 300, "🪙", 15),
            ("Древний амулет", Rarity.LEGENDARY, 1000, "🏺", 2),
        ],
    },
    {
        "name": "Премиум кейс",
        "price": 250,
        "items": [
            ("Кожаный ремень", Rarity.COMMON, 50, "🪢", 400),
            ("Бронзовый щит", Rarity.UNCOMMON, 150, "🛡️", 250),
            ("Магический посох", Rarity.RARE, 400, "🪄", 100),
            ("Кристалл силы", Rarity.EPIC, 900, "💎", 30),
            ("Корона дракона", Rarity.LEGENDARY, 3000, "👑", 5),
        ],
    },
]


async def seed() -> None:
    await init_db()
    async with async_session() as session:
        existing = await session.execute(select(Case))
        if existing.scalar_one_or_none() is not None:
            print("База уже наполнена, пропускаю seed.")
            return

        for case_data in CASES_DATA:
            case = Case(name=case_data["name"], price=case_data["price"])
            session.add(case)
            await session.flush()  # чтобы получить case.id

            for name, rarity, value, emoji, weight in case_data["items"]:
                item = Item(name=name, rarity=rarity, value=value, emoji=emoji)
                session.add(item)
                await session.flush()

                session.add(CaseItem(case_id=case.id, item_id=item.id, weight=weight))

        await session.commit()
        print("Кейсы и предметы успешно добавлены!")


if __name__ == "__main__":
    asyncio.run(seed())
