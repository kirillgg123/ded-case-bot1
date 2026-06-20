from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.repositories.user_repo import get_or_create_user, get_top_users
from bot.keyboards.common import main_menu_kb

router = Router(name="common")

WELCOME_TEXT = (
    "👋 Привет, {name}!\n\n"
    "Это <b>Ded Case</b> — учебный демо-бот с кейсами и игрой «Краш».\n"
    "Внутри только виртуальная игровая валюта 🪙 — никаких реальных денег, "
    "пополнений или выводов здесь нет, это симулятор для обучения.\n\n"
    "Твой стартовый баланс: <b>{balance}🪙</b>\n\n"
    "Выбери, что делать дальше 👇"
)


@router.message(CommandStart())
async def cmd_start(message: Message, session: AsyncSession) -> None:
    user = await get_or_create_user(
        session, message.from_user.id, message.from_user.username
    )
    await message.answer(
        WELCOME_TEXT.format(name=message.from_user.first_name, balance=user.balance),
        reply_markup=main_menu_kb(),
    )


@router.callback_query(F.data == "menu:main")
async def cb_main_menu(callback: CallbackQuery, session: AsyncSession) -> None:
    user = await get_or_create_user(
        session, callback.from_user.id, callback.from_user.username
    )
    await callback.message.edit_text(
        WELCOME_TEXT.format(name=callback.from_user.first_name, balance=user.balance),
        reply_markup=main_menu_kb(),
    )
    await callback.answer()


@router.callback_query(F.data == "menu:balance")
async def cb_balance(callback: CallbackQuery, session: AsyncSession) -> None:
    user = await get_or_create_user(
        session, callback.from_user.id, callback.from_user.username
    )
    await callback.answer(f"💰 Твой баланс: {user.balance}🪙", show_alert=True)


@router.callback_query(F.data == "menu:top")
async def cb_top(callback: CallbackQuery, session: AsyncSession) -> None:
    top_users = await get_top_users(session, limit=10)
    lines = ["🏆 <b>Топ игроков по балансу:</b>\n"]
    for i, u in enumerate(top_users, start=1):
        name = u.username or f"id{u.id}"
        lines.append(f"{i}. @{name} — {u.balance}🪙")
    from bot.keyboards.common import back_to_menu_kb

    await callback.message.edit_text("\n".join(lines), reply_markup=back_to_menu_kb())
    await callback.answer()
