# Yacht Charter Bot

Telegram-бот аренды/чартера яхт: каталог, проверка доступности с автосинком
календарей Booking/Airbnb (iCal), заявки на бронирование, три языка (RU/EN/ES).

## Запуск локально

1. Токен: [@BotFather](https://t.me/BotFather) → `/newbot` → скопируйте токен.
2. Свой Telegram ID: напишите [@userinfobot](https://t.me/userinfobot).
3. Скопируйте `.env.example` в `.env`, заполните `BOT_TOKEN` и `ADMIN_CHAT_ID`.
4. `pip install -r requirements.txt`
5. `python main.py`

## Как получить iCal-ссылки

**Booking.com** (Partner Hub / Extranet):
Календарь → «Синхронизация календарей» (Sync calendars) → «Экспортировать календарь»
(Export calendar) → скопируйте ссылку вида `https://ical.booking.com/v1/export?t=...`

**Airbnb**:
Календарь объявления → «Доступность» (Availability) → «Подключить другой сайт»
(Connect to another website) → «Экспорт календаря» (Export Calendar) → скопируйте
ссылку вида `https://www.airbnb.com/calendar/ical/…ics?s=...`

Полученные ссылки впишите в `.env`:
```
ICAL_1_BOOKING=https://ical.booking.com/v1/export?t=xxxx   # яхта id=1
ICAL_1_AIRBNB=https://www.airbnb.com/calendar/ical/...     # та же яхта, второй источник
```
Синк выполняется при старте и далее каждые `SYNC_INTERVAL_MINUTES` минут.
Проверка: админ-команда `/sync_status` в боте.

## Деплой на Railway

1. Запушьте проект в GitHub (секреты не попадут — `.env` в `.gitignore`).
2. [railway.app](https://railway.app) → New Project → Deploy from GitHub repo.
3. Variables: добавьте `BOT_TOKEN`, `ADMIN_CHAT_ID`, `SYNC_INTERVAL_MINUTES` и все `ICAL_...`.
4. Settings → Start Command: `python main.py`.
5. Обновление — просто `git push`.

Railway не усыпляет сервисы (в отличие от Render Free), поэтому APScheduler
и фоновый синк календарей работают там стабильно. Учтите: бесплатным Railway
является только в рамках стартового кредита, дальше от $5/мес.

## Деплой на свой VPS (systemd)

```bash
cd /opt && git clone <repo> bot_yacht_rental && cd bot_yacht_rental
python3 -m venv venv && venv/bin/pip install -r requirements.txt
cp .env.example .env && nano .env   # заполнить токены и ICAL_...
```
Затем создайте systemd-сервис с `ExecStart=/opt/bot_yacht_rental/venv/bin/python main.py`
и `Restart=always` — по аналогии с другими ботами на сервере.

## Админ-команды

- `/leads` — последние 10 заявок
- `/sync_status` — время и результат последнего синка по каждой яхте
