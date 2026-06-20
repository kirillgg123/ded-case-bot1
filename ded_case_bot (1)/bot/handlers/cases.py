from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.repositories.case_repo import (
    get_active_cases,
    get_case_with_drops,
    get_user_inventory,
    open_case,
    sell_inventory_item,
)
from bot.database.repositories.user_repo import change_balance, get_or_create_user
from bot.keyboards.cases import case_opened_kb, cases_list_kb, inventory_kb
from bot.keyboards.common import back_to_menu_kb

router = Router(name="cases")


@router.callback_query(F.data == "menu:cases")
async def cb_cases_menu(callback: CallbackQuery, session: AsyncSession) -> None:
    cases = await get_active_cases(session)
    if not cases:
        await callback.answer("Кейсов пока нет 😔", show_alert=True)
        return
    await callback.message.edit_text(
        "📦 <b>Доступные кейсы</b>\n\nВыбери кейс, чтобы открыть его за виртуальные коины:",
        reply_markup=cases_list_kb(cases),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("case:open:"))
async def cb_open_case(callback: CallbackQuery, session: AsyncSession) -> None:
    case_id = int(callback.data.split(":")[2])
    case = await get_case_with_drops(session, case_id)
    if case is None or not case.is_active:
        await callback.answer("Этот кейс недоступен", show_alert=True)
        return

    user = await get_or_create_user(
        session, callback.from_user.id, callback.from_user.username
    )
    if user.balance < case.price:
        await callback.answer(
            f"Недостаточно коинов! Нужно {case.price}🪙, у тебя {user.balance}🪙",
            show_alert=True,
        )
        return

    # Списываем цену кейса перед открытием
    updated_user = await change_balance(session, user.id, -case.price)
    if updated_user is None:
        await callback.answer("Не удалось списать средства, попробуй ещё раз", show_alert=True)
        return

    item, _ = await open_case(session, user.id, case)

    rarity_emoji = {
        "common": "⚪️",
        "uncommon": "🟢",
        "rare": "🔵",
        "epic": "🟣",
        "legendary": "🟡",
    }.get(item.rarity.value, "⚪️")

    text = (
        f"📦 Открываешь «{case.name}»...\n\n"
        f"🎉 Выпало: {rarity_emoji} <b>{item.emoji} {item.name}</b>\n"
        f"Стоимость предмета: {item.value}🪙\n\n"
        f"💰 Баланс: {updated_user.balance}🪙\n\n"
        f"Предмет добавлен в инвентарь — можешь продать его там."
    )
    await callback.message.edit_text(text, reply_markup=case_opened_kb(case.id))
    await callback.answer()


@router.callback_query(F.data == "menu:inventory")
async def cb_inventory(callback: CallbackQuery, session: AsyncSession) -> None:
    items = await get_user_inventory(session, callback.from_user.id)
    if not items:
        await callback.message.edit_text(
            "🎒 Инвентарь пуст. Открой кейс, чтобы что-то получить!",
            reply_markup=back_to_menu_kb(),
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        f"🎒 <b>Твой инвентарь</b> ({len(items)} предметов)\n\nНажми на предмет, чтобы продать:",
        reply_markup=inventory_kb(items),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("inv:sell:"))
async def cb_sell_item(callback: CallbackQuery, session: AsyncSession) -> None:
    inv_item_id = int(callback.data.split(":")[2])
    value = await sell_inventory_item(session, callback.from_user.id, inv_item_id)
    if value is None:
        await callback.answer("Предмет уже продан или не найден", show_alert=True)
        return

    await change_balance(session, callback.from_user.id, value)
    await callback.answer(f"Продано за {value}🪙!", show_alert=True)

    # Обновляем список инвентаря после продажи
    items = await get_user_inventory(session, callback.from_user.id)
    if not items:
        await callback.message.edit_text(
            "🎒 Инвентарь пуст. Открой кейс, чтобы что-то получить!",
            reply_markup=back_to_menu_kb(),
        )
    else:
        await callback.message.edit_text(
            f"🎒 <b>Твой инвентарь</b> ({len(items)} предметов)\n\nНажми на предмет, чтобы продать:",
            reply_markup=inventory_kb(items),
        )
