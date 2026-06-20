"""
FastAPI-сервис для Telegram Mini App "Ded Case".

Переиспользует те же SQLAlchemy-модели и репозитории, что и aiogram-бот
(bot/database/...), просто оборачивает их в HTTP-эндпоинты. Бот и этот
сервис подключаются к одной и той же базе PostgreSQL — баланс, инвентарь
и кейсы у пользователя общие, независимо от того, играет он через чат
с ботом или через Mini App.

Запуск (отдельно от бота): uvicorn webapp.server:app --reload --port 8000
"""

from __future__ import annotations

import hashlib
import hmac
import json
from urllib.parse import parse_qsl

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import settings
from bot.database.engine import async_session, init_db
from bot.database.repositories.case_repo import (
    get_active_cases,
    get_case_with_drops,
    get_user_inventory,
    open_case,
    sell_inventory_item,
)
from bot.database.repositories.user_repo import change_balance, get_or_create_user

app = FastAPI(title="Ded Case Mini App API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # для прод-версии лучше сузить до домена Mini App
    allow_methods=["*"],
    allow_headers=["*"],
)


async def get_session() -> AsyncSession:
    async with async_session() as session:
        yield session


def verify_telegram_init_data(init_data: str) -> dict:
    """
    Проверяет подпись initData, которую Telegram передаёт Mini App.
    Это единственный надёжный способ убедиться, что запрос пришёл
    от настоящего Telegram-клиента, а не подделан кем-то извне.
    Документация: https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
    """
    try:
        parsed = dict(parse_qsl(init_data, strict_parsing=True))
    except ValueError:
        raise HTTPException(status_code=401, detail="Некорректный initData")

    received_hash = parsed.pop("hash", None)
    if not received_hash:
        raise HTTPException(status_code=401, detail="Отсутствует hash в initData")

    data_check_string = "\n".join(
        f"{k}={v}" for k, v in sorted(parsed.items())
    )
    secret_key = hmac.new(
        b"WebAppData", settings.BOT_TOKEN.encode(), hashlib.sha256
    ).digest()
    computed_hash = hmac.new(
        secret_key, data_check_string.encode(), hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(computed_hash, received_hash):
        raise HTTPException(status_code=401, detail="Неверная подпись initData")

    user_json = parsed.get("user")
    if not user_json:
        raise HTTPException(status_code=401, detail="В initData нет данных пользователя")
    return json.loads(user_json)


async def get_current_user_id(x_telegram_init_data: str = Header(...)) -> int:
    user = verify_telegram_init_data(x_telegram_init_data)
    return int(user["id"])


# ---------- Pydantic-схемы ответов ----------


class ItemOut(BaseModel):
    id: int
    name: str
    rarity: str
    value: int
    emoji: str


class CaseOut(BaseModel):
    id: int
    name: str
    price: int


class CaseDetailOut(CaseOut):
    items: list[ItemOut]


class OpenCaseResult(BaseModel):
    item: ItemOut
    balance: int


class UserOut(BaseModel):
    id: int
    username: str | None
    balance: int


class InventoryItemOut(BaseModel):
    id: int
    item: ItemOut


# ---------- Эндпоинты ----------


@app.on_event("startup")
async def on_startup() -> None:
    await init_db()


@app.get("/api/me", response_model=UserOut)
async def get_me(
    user_id: int = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
):
    user = await get_or_create_user(session, user_id, username=None)
    return UserOut(id=user.id, username=user.username, balance=user.balance)


@app.get("/api/cases", response_model=list[CaseOut])
async def list_cases(session: AsyncSession = Depends(get_session)):
    cases = await get_active_cases(session)
    return [CaseOut(id=c.id, name=c.name, price=c.price) for c in cases]


@app.get("/api/cases/{case_id}", response_model=CaseDetailOut)
async def case_detail(case_id: int, session: AsyncSession = Depends(get_session)):
    case = await get_case_with_drops(session, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Кейс не найден")
    items = [
        ItemOut(
            id=d.item.id,
            name=d.item.name,
            rarity=d.item.rarity.value,
            value=d.item.value,
            emoji=d.item.emoji,
        )
        for d in case.drops
    ]
    return CaseDetailOut(id=case.id, name=case.name, price=case.price, items=items)


@app.post("/api/cases/{case_id}/open", response_model=OpenCaseResult)
async def open_case_endpoint(
    case_id: int,
    user_id: int = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
):
    case = await get_case_with_drops(session, case_id)
    if case is None or not case.is_active:
        raise HTTPException(status_code=404, detail="Кейс недоступен")

    user = await get_or_create_user(session, user_id, username=None)
    if user.balance < case.price:
        raise HTTPException(status_code=400, detail="Недостаточно коинов")

    updated_user = await change_balance(session, user_id, -case.price)
    if updated_user is None:
        raise HTTPException(status_code=400, detail="Не удалось списать средства")

    item, _ = await open_case(session, user_id, case)

    return OpenCaseResult(
        item=ItemOut(
            id=item.id,
            name=item.name,
            rarity=item.rarity.value,
            value=item.value,
            emoji=item.emoji,
        ),
        balance=updated_user.balance,
    )


@app.get("/api/inventory", response_model=list[InventoryItemOut])
async def inventory(
    user_id: int = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
):
    items = await get_user_inventory(session, user_id)
    return [
        InventoryItemOut(
            id=inv.id,
            item=ItemOut(
                id=inv.item.id,
                name=inv.item.name,
                rarity=inv.item.rarity.value,
                value=inv.item.value,
                emoji=inv.item.emoji,
            ),
        )
        for inv in items
    ]


@app.post("/api/inventory/{inventory_item_id}/sell", response_model=UserOut)
async def sell_item(
    inventory_item_id: int,
    user_id: int = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
):
    value = await sell_inventory_item(session, user_id, inventory_item_id)
    if value is None:
        raise HTTPException(status_code=404, detail="Предмет не найден")
    updated_user = await change_balance(session, user_id, value)
    return UserOut(
        id=updated_user.id, username=updated_user.username, balance=updated_user.balance
    )


# Отдаём статику Mini App (HTML/CSS/JS) с того же сервера для простоты демо
app.mount("/", StaticFiles(directory="webapp/static", html=True), name="static")
