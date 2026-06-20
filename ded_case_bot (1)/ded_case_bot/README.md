# Ded Case — учебный демо-проект

Telegram-бот с кейсами и игрой «Краш» + Mini App с экраном кейсов.
Виртуальная валюта только внутри бота, без реальных денег, платежей и выводов.

## Состав проекта

- `bot/` — aiogram-бот (чат-интерфейс): кейсы, краш, инвентарь, топ игроков.
- `webapp/server.py` — FastAPI-сервис, отдаёт API для Mini App и саму статику.
- `webapp/static/index.html` — сам Mini App (экран кейсов с анимацией открытия).
- Бот и API используют одну и ту же базу PostgreSQL и одни и те же
  репозитории (`bot/database/repositories/...`) — баланс и инвентарь общие.

## Установка

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# впиши BOT_TOKEN от @BotFather и доступы к своей PostgreSQL
```

Создай базу данных в PostgreSQL (имя как в `.env`, например `ded_case_db`), затем:

```bash
python -m bot.database.seed   # создаст таблицы и наполнит демо-кейсами
```

## Запуск бота (чат-версия)

```bash
python main.py
```

## Запуск API + Mini App

```bash
uvicorn webapp.server:app --reload --port 8000
```

Открой `http://localhost:8000` в браузере — увидишь экран кейсов
(вне Telegram initData не проверяется по-настоящему, для локального
теста баланс подставится заглушкой 1000).

## Подключение Mini App к боту в Telegram

1. В Mini App нужен публичный HTTPS-адрес — на этапе разработки удобно
   поднять туннель, например `ngrok http 8000`, и взять выданный
   `https://...ngrok-free.app` URL.
2. Напиши `@BotFather` → `/mybots` → выбери бота → `Bot Settings` →
   `Menu Button` → `Configure Menu Button` → вставь HTTPS-адрес из шага 1.
   После этого у бота в чате появится кнопка, открывающая Mini App.
3. Либо через `/newapp` у `@BotFather`, если хочешь полноценное Mini App
   с отдельной карточкой в списке приложений, а не просто кнопку меню.
4. Для прод-деплоя замени адрес в Menu Button на реальный домен, где будет
   крутиться `uvicorn webapp.server:app` (за nginx/Caddy с HTTPS).

## Важно про initData и безопасность

Mini App присылает на бэкенд `initData` — подписанные Telegram данные
о пользователе. `webapp/server.py` проверяет эту подпись (`verify_telegram_init_data`)
через HMAC с `BOT_TOKEN`, поэтому **никогда не публикуй `.env`** и не светите
`BOT_TOKEN` на фронтенде — он используется только на сервере.

## Что дальше можно добавить

- Экран краша в Mini App (canvas/SVG-график роста коэффициента в реальном
  времени, polling или WebSocket к `crash_manager`).
- Экран инвентаря с продажей предметов (эндпоинты `/api/inventory` уже есть).
- WebSocket-эндпоинт в FastAPI, чтобы коэффициент краша обновлялся
  без поллинга каждые N мс.
