from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

BET_PRESETS = [50, 100, 250, 500, 1000]


def crash_bet_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for amount in BET_PRESETS:
        builder.button(text=f"{amount}🪙", callback_data=f"crash:bet:{amount}")
    builder.button(text="✏️ Своя сумма", callback_data="crash:bet:custom")
    builder.button(text="⬅️ В меню", callback_data="menu:main")
    builder.adjust(3, 2, 1)
    return builder.as_markup()


def crash_waiting_kb(has_bet: bool) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if not has_bet:
        builder.button(text="💵 Сделать ставку", callback_data="crash:place")
    builder.button(text="🔄 Обновить", callback_data="crash:refresh")
    builder.adjust(1)
    return builder.as_markup()


def crash_running_kb(can_cashout: bool) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if can_cashout:
        builder.button(text="💸 Забрать выигрыш", callback_data="crash:cashout")
    builder.button(text="🔄 Обновить", callback_data="crash:refresh")
    builder.adjust(1)
    return builder.as_markup()
