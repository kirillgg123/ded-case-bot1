from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from bot.database.repositories.user_repo import change_balance, get_or_create_user
from bot.keyboards.crash import crash_bet_kb, crash_running_kb, crash_waiting_kb
from bot.utils.crash_manager import RoundPhase, crash_manager

router = Router(name="crash")


class CrashStates(StatesGroup):
    waiting_custom_bet = State()


def render_round_text(user_bet=None) -> str:
    state = crash_manager.state

    if state.phase == RoundPhase.WAITING:
        text = (
            f"🚀 <b>Краш — раунд #{state.round_number}</b>\n\n"
            f"⏳ Приём ставок: {state.seconds_left_waiting:.0f} сек.\n"
            f"Игроков в раунде: {len(state.bets)}\n"
        )
    elif state.phase == RoundPhase.RUNNING:
        text = (
            f"🚀 <b>Краш — раунд #{state.round_number}</b>\n\n"
            f"📈 Текущий коэффициент: <b>x{state.current_multiplier:.2f}</b>\n"
            f"Игроков в раунде: {len(state.bets)}\n"
        )
    else:
        text = (
            f"💥 <b>Раунд #{state.round_number} завершён на x{state.crash_point:.2f}!</b>\n\n"
            f"Новый раунд начнётся через пару секунд.\n"
        )

    if user_bet is not None:
        text += f"\n💵 Твоя ставка: {user_bet.amount}🪙"
        if user_bet.cashed_out_at:
            text += f"\n✅ Забрано на x{user_bet.cashed_out_at:.2f} → выигрыш {user_bet.win_amount}🪙"

    return text


@router.callback_query(F.data == "menu:crash")
@router.callback_query(F.data == "crash:refresh")
async def cb_crash_menu(callback: CallbackQuery, session: AsyncSession) -> None:
    await get_or_create_user(session, callback.from_user.id, callback.from_user.username)
    user_bet = crash_manager.get_player_bet(callback.from_user.id)
    state = crash_manager.state

    if state.phase == RoundPhase.WAITING:
        kb = crash_waiting_kb(has_bet=user_bet is not None)
    elif state.phase == RoundPhase.RUNNING:
        can_cashout = user_bet is not None and user_bet.cashed_out_at is None
        kb = crash_running_kb(can_cashout=can_cashout)
    else:
        kb = crash_waiting_kb(has_bet=False)

    try:
        await callback.message.edit_text(render_round_text(user_bet), reply_markup=kb)
    except Exception:
        # Игнорируем ошибку "сообщение не изменилось" при частом обновлении
        pass
    await callback.answer()


@router.callback_query(F.data == "crash:place")
async def cb_crash_place(callback: CallbackQuery) -> None:
    await callback.message.edit_text(
        "💵 Выбери сумму ставки:", reply_markup=crash_bet_kb()
    )
    await callback.answer()


@router.callback_query(F.data == "crash:bet:custom")
async def cb_crash_custom_bet(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(CrashStates.waiting_custom_bet)
    await callback.message.edit_text("Напиши сумму ставки числом (например, 350):")
    await callback.answer()


@router.message(CrashStates.waiting_custom_bet)
async def msg_custom_bet_amount(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    if not message.text or not message.text.isdigit():
        await message.answer("Нужно отправить целое число, например 350. Попробуй ещё раз:")
        return
    amount = int(message.text)
    await state.clear()
    await _try_place_bet(message.from_user.id, amount, session, message)


@router.callback_query(F.data.startswith("crash:bet:"))
async def cb_crash_bet_amount(callback: CallbackQuery, session: AsyncSession) -> None:
    amount_str = callback.data.split(":")[2]
    if amount_str == "custom":
        return  # обрабатывается отдельным хендлером выше
    amount = int(amount_str)
    await _try_place_bet(callback.from_user.id, amount, session, callback.message, callback)


async def _try_place_bet(
    user_id: int,
    amount: int,
    session: AsyncSession,
    message: Message,
    callback: CallbackQuery | None = None,
) -> None:
    if amount <= 0:
        text = "Ставка должна быть больше нуля 🙂"
        await (callback.answer(text, show_alert=True) if callback else message.answer(text))
        return

    user = await get_or_create_user(session, user_id, None)
    if user.balance < amount:
        text = f"Недостаточно коинов! У тебя {user.balance}🪙"
        await (callback.answer(text, show_alert=True) if callback else message.answer(text))
        return

    placed = await crash_manager.place_bet(user_id, amount)
    if not placed:
        text = "Сейчас нельзя сделать ставку (раунд уже идёт или ставка уже сделана)"
        await (callback.answer(text, show_alert=True) if callback else message.answer(text))
        return

    updated_user = await change_balance(session, user_id, -amount)
    if updated_user is None:
        text = "Не удалось списать средства, попробуй ещё раз"
        await (callback.answer(text, show_alert=True) if callback else message.answer(text))
        return

    user_bet = crash_manager.get_player_bet(user_id)
    text = render_round_text(user_bet)
    kb = crash_waiting_kb(has_bet=True)

    if callback:
        await callback.message.edit_text(text, reply_markup=kb)
        await callback.answer(f"Ставка {amount}🪙 принята!")
    else:
        await message.answer(text, reply_markup=kb)


@router.callback_query(F.data == "crash:cashout")
async def cb_crash_cashout(callback: CallbackQuery, session: AsyncSession) -> None:
    result = await crash_manager.cash_out(callback.from_user.id)
    if result is None:
        await callback.answer("Не успел — раунд уже завершился или ставки нет", show_alert=True)
        return

    multiplier, win_amount = result
    await change_balance(session, callback.from_user.id, win_amount)

    user_bet = crash_manager.get_player_bet(callback.from_user.id)
    await callback.message.edit_text(
        render_round_text(user_bet), reply_markup=crash_running_kb(can_cashout=False)
    )
    await callback.answer(f"Забрал на x{multiplier:.2f}! Выигрыш: {win_amount}🪙", show_alert=True)
