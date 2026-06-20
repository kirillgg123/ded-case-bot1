"""
Генератор результата раунда игры "краш".

Идея игры: коэффициент множителя растёт от x1.00, игрок может
"забрать" выигрыш (cash out) в любой момент, умножив свою ставку
на текущий коэффициент. В какой-то случайный момент раунд "взрывается"
(crash point) — все, кто не успел забрать выигрыш, теряют ставку.

Это упрощённая, но честная (в математическом смысле) модель:
распределение даёт казино-эффект (house edge), как в большинстве
crash-игр, но через понятную, проверяемую формулу — а не "по настроению".
"""

import hashlib
import hmac
import random
import secrets

# House edge — какой процент раундов в среднем "съедает" казино.
# 0.04 = 4%. Это стандартный подход индустрии (аналог RTP 96%).
HOUSE_EDGE = 0.04

MIN_CRASH_POINT = 1.00
MAX_CRASH_POINT = 100.00  # верхний потолок для демо, чтобы не было бесконечности


def generate_server_seed() -> str:
    """Генерирует случайное серверное зерно для раунда (хранится скрыто до конца раунда)."""
    return secrets.token_hex(32)


def generate_crash_point(server_seed: str, round_id: int) -> float:
    """
    Считает crash point по схеме "provably fair":
    1. Берём server_seed (известен только серверу до конца раунда)
       и round_id (публичный номер раунда) — получаем детерминированный хэш.
    2. Превращаем хэш в число от 0 до 1.
    3. Применяем формулу с house edge, чтобы получить множитель.

    После раунда server_seed публикуется — игроки могут сами пересчитать
    crash_point и убедиться, что результат не подменили задним числом.
    """
    h = hmac.new(
        server_seed.encode(), str(round_id).encode(), hashlib.sha256
    ).hexdigest()

    # Берём первые 13 hex-символов как целое число и нормализуем в [0, 1)
    int_value = int(h[:13], 16)
    max_value = 16**13
    r = int_value / max_value  # равномерно распределённое число от 0 до 1

    if r < HOUSE_EDGE:
        # Небольшая доля раундов сразу "взрывается" на x1.00 — это и есть house edge
        return MIN_CRASH_POINT

    # Формула даёт распределение с длинным хвостом: часто низкие множители,
    # редко — очень высокие. Это стандартная модель crash-игр.
    crash_point = (1 - HOUSE_EDGE) / (1 - r)
    return round(min(crash_point, MAX_CRASH_POINT), 2)


def verify_crash_point(server_seed: str, round_id: int, claimed_point: float) -> bool:
    """Позволяет игроку проверить честность раунда после его завершения."""
    return abs(generate_crash_point(server_seed, round_id) - claimed_point) < 0.001


def simple_random_crash_point() -> float:
    """
    Упрощённый вариант без provably-fair схемы — просто случайное число
    с тем же распределением. Можно использовать вместо generate_crash_point,
    если честность через хэши не нужна на демо-этапе.
    """
    r = random.random()
    if r < HOUSE_EDGE:
        return MIN_CRASH_POINT
    crash_point = (1 - HOUSE_EDGE) / (1 - r)
    return round(min(crash_point, MAX_CRASH_POINT), 2)
