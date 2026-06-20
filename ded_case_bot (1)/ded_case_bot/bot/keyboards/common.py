from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def main_menu_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="📦 Кейсы", callback_data="menu:cases")
    builder.button(text="🚀 Краш", callback_data="menu:crash")
    builder.button(text="🎒 Инвентарь", callback_data="menu:inventory")
    builder.button(text="💰 Баланс", callback_data="menu:balance")
    builder.button(text="🏆 Топ игроков", callback_data="menu:top")
    builder.adjust(2, 2, 1)
    return builder.as_markup()


def back_to_menu_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="⬅️ В меню", callback_data="menu:main")
    return builder.as_markup()
