"""
CrashGameManager управляет глобальным состоянием игры "краш" в памяти процесса.

Почему в памяти, а не только в БД: краш — игра реального времени с тиками
коэффициента несколько раз в секунду. Гонять SQL-запросы на каждый тик
неэффективно, поэтому "живое" состояние раунда живёт в памяти, а в БД
сохраняются только результаты (ставки, выигрыши) — для истории и баланса.

Для демо-проекта одного процесса этого достаточно. Если бот будет
масштабироваться на несколько инстансов, состояние раунда нужно вынести
в Redis или подобное хранилище.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from enum import Enum

from bot.utils.crash_engine import generate_server_seed, simple_random_crash_point

WAITING_DURATION = 7.0     # сколько секунд идёт приём ставок перед стартом
GROWTH_PER_SECOND = 0.13   # скорость роста коэффициента (подобрано "на глаз" под демо)
TICK_INTERVAL = 0.5        # как часто пересчитывать состояние


class RoundPhase(str, Enum):
    WAITING = "waiting"
    RUNNING = "running"
    CRASHED = "crashed"


@dataclass
class PlayerBet:
    user_id: int
    amount: int
    cashed_out_at: float | None = None
    win_amount: int = 0


@dataclass
class RoundState:
    round_number: int
    phase: RoundPhase = RoundPhase.WAITING
    crash_point: float = 1.0
    server_seed: str = ""
    phase_started_at: float = field(default_factory=time.monotonic)
    bets: dict[int, PlayerBet] = field(default_factory=dict)

    @property
    def current_multiplier(self) -> float:
        if self.phase == RoundPhase.WAITING:
            return 1.00
        elapsed = time.monotonic() - self.phase_started_at
        # Экспоненциальный рост выглядит динамичнее линейного и привычен по жанру
        multiplier = 1.00 * (1 + GROWTH_PER_SECOND) ** elapsed
        return round(min(multiplier, self.crash_point), 2)

    @property
    def seconds_left_waiting(self) -> float:
        if self.phase != RoundPhase.WAITING:
            return 0.0
        elapsed = time.monotonic() - self.phase_started_at
        return max(0.0, WAITING_DURATION - elapsed)


class CrashGameManager:
    def __init__(self) -> None:
        self._round_counter = 0
        self.state = RoundState(round_number=0)
        self._lock = asyncio.Lock()
        self._task: asyncio.Task | None = None
        # колбэк, который дёргается на каждой смене фазы — хендлеры могут им
        # пользоваться, чтобы рассылать уведомления игрокам (необязательно для MVP)
        self.on_phase_change = None

    def start_background_loop(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._loop())

    async def _loop(self) -> None:
        while True:
            await self._run_one_round()

    async def _run_one_round(self) -> None:
        async with self._lock:
            self._round_counter += 1
            seed = generate_server_seed()
            crash_point = simple_random_crash_point()
            self.state = RoundState(
                round_number=self._round_counter,
                phase=RoundPhase.WAITING,
                crash_point=crash_point,
                server_seed=seed,
                phase_started_at=time.monotonic(),
            )

        # Фаза ожидания ставок
        await asyncio.sleep(WAITING_DURATION)

        async with self._lock:
            self.state.phase = RoundPhase.RUNNING
            self.state.phase_started_at = time.monotonic()

        # Фаза роста коэффициента — ждём, пока он не достигнет crash_point
        while True:
            await asyncio.sleep(TICK_INTERVAL)
            async with self._lock:
                if self.state.current_multiplier >= self.state.crash_point:
                    self.state.phase = RoundPhase.CRASHED
                    break

        # Короткая пауза, чтобы игроки успели увидеть результат
        await asyncio.sleep(3.0)

    async def place_bet(self, user_id: int, amount: int) -> bool:
        async with self._lock:
            if self.state.phase != RoundPhase.WAITING:
                return False
            if user_id in self.state.bets:
                return False
            self.state.bets[user_id] = PlayerBet(user_id=user_id, amount=amount)
            return True

    async def cash_out(self, user_id: int) -> tuple[float, int] | None:
        """Возвращает (множитель, сумма выигрыша) или None, если забрать нельзя."""
        async with self._lock:
            if self.state.phase != RoundPhase.RUNNING:
                return None
            bet = self.state.bets.get(user_id)
            if bet is None or bet.cashed_out_at is not None:
                return None
            multiplier = self.state.current_multiplier
            if multiplier >= self.state.crash_point:
                return None  # опоздал на тик — раунд уже взорвался
            win = int(bet.amount * multiplier)
            bet.cashed_out_at = multiplier
            bet.win_amount = win
            return multiplier, win

    def get_player_bet(self, user_id: int) -> PlayerBet | None:
        return self.state.bets.get(user_id)


# Единственный на процесс инстанс менеджера — общий для всех пользователей бота
crash_manager = CrashGameManager()
