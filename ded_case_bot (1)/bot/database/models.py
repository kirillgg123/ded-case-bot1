from __future__ import annotations

import datetime
import enum

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    """
    Игрок. balance — виртуальная игровая валюта (условные "коины").
    Никакой связи с реальными деньгами, выводов и платежей нет —
    это демо-экономика для учебных целей.
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)  # telegram user id
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    balance: Mapped[int] = mapped_column(Integer, default=1000, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    is_banned: Mapped[bool] = mapped_column(Boolean, default=False)

    inventory: Mapped[list["InventoryItem"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )
    case_openings: Mapped[list["CaseOpening"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    crash_bets: Mapped[list["CrashBet"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Rarity(str, enum.Enum):
    COMMON = "common"
    UNCOMMON = "uncommon"
    RARE = "rare"
    EPIC = "epic"
    LEGENDARY = "legendary"


class Item(Base):
    """Предмет, который может выпасть из кейса."""

    __tablename__ = "items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128))
    rarity: Mapped[Rarity] = mapped_column(Enum(Rarity), default=Rarity.COMMON)
    # Цена для отображения и для продажи предмета обратно в баланс
    value: Mapped[int] = mapped_column(Integer, default=0)
    emoji: Mapped[str] = mapped_column(String(8), default="🎁")

    case_drops: Mapped[list["CaseItem"]] = relationship(back_populates="item")


class Case(Base):
    """Кейс, который можно купить и открыть."""

    __tablename__ = "cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128))
    price: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    drops: Mapped[list["CaseItem"]] = relationship(
        back_populates="case", cascade="all, delete-orphan"
    )


class CaseItem(Base):
    """
    Связь кейса и предмета с весом выпадения (drop weight).
    Чем больше weight относительно суммы весов в кейсе — тем выше шанс.
    """

    __tablename__ = "case_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    weight: Mapped[int] = mapped_column(Integer, default=100)  # вес шанса выпадения

    case: Mapped["Case"] = relationship(back_populates="drops")
    item: Mapped["Item"] = relationship(back_populates="case_drops")


class InventoryItem(Base):
    """Предмет, лежащий у конкретного пользователя в инвентаре."""

    __tablename__ = "inventory_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    obtained_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    sold: Mapped[bool] = mapped_column(Boolean, default=False)

    owner: Mapped["User"] = relationship(back_populates="inventory")
    item: Mapped["Item"] = relationship()


class CaseOpening(Base):
    """История открытий кейсов — полезно для статистики и честности."""

    __tablename__ = "case_openings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id"))
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="case_openings")
    case: Mapped["Case"] = relationship()
    item: Mapped["Item"] = relationship()


class CrashRoundStatus(str, enum.Enum):
    WAITING = "waiting"      # приём ставок
    RUNNING = "running"      # коэффициент растёт
    CRASHED = "crashed"      # раунд завершён


class CrashRound(Base):
    """Один раунд игры 'краш'."""

    __tablename__ = "crash_rounds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    status: Mapped[CrashRoundStatus] = mapped_column(
        Enum(CrashRoundStatus), default=CrashRoundStatus.WAITING
    )
    # Точка, на которой раунд "взорвётся" — генерируется заранее, но скрыта от игроков
    crash_point: Mapped[float] = mapped_column(Numeric(10, 2))
    started_at: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    ended_at: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    bets: Mapped[list["CrashBet"]] = relationship(
        back_populates="round", cascade="all, delete-orphan"
    )


class CrashBet(Base):
    """Ставка пользователя в конкретном раунде краша."""

    __tablename__ = "crash_bets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    round_id: Mapped[int] = mapped_column(ForeignKey("crash_rounds.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    amount: Mapped[int] = mapped_column(Integer)
    cashed_out_at: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    win_amount: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    round: Mapped["CrashRound"] = relationship(back_populates="bets")
    user: Mapped["User"] = relationship(back_populates="crash_bets")
