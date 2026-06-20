from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.database.models import Case, InventoryItem


def cases_list_kb(cases: list[Case]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for case in cases:
        builder.button(
            text=f"{case.name} — {case.price}🪙",
            callback_data=f"case:open:{case.id}",
        )
    builder.button(text="⬅️ В меню", callback_data="menu:main")
    builder.adjust(1)
    return builder.as_markup()


def case_opened_kb(case_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="🔄 Открыть ещё раз", callback_data=f"case:open:{case_id}")
    builder.button(text="⬅️ К кейсам", callback_data="menu:cases")
    builder.adjust(1)
    return builder.as_markup()


def inventory_kb(items: list[InventoryItem]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for inv_item in items[:20]:  # ограничим вывод, чтобы не упереться в лимиты Telegram
        item = inv_item.item
        builder.button(
            text=f"{item.emoji} {item.name} — продать за {item.value}🪙",
            callback_data=f"inv:sell:{inv_item.id}",
        )
    builder.button(text="⬅️ В меню", callback_data="menu:main")
    builder.adjust(1)
    return builder.as_markup()
