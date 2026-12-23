# Точка входа
import asyncio
import logging
import os
import re
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiohttp import web
from dotenv import load_dotenv

from calendar_sync import setup_scheduler, sync_all
from database import init_db, upsert_ical_source
from handlers import router

load_dotenv()


async def load_ical_sources_from_env():
    # Регистрируем источники из .env: ICAL_<id яхты>_<ИСТОЧНИК>=url
    for key, val in os.environ.items():
        m = re.fullmatch(r"ICAL_(\d+)_([A-Za-z0-9]+)", key)
        if m and val.strip():
            await upsert_ical_source(int(m.group(1)), m.group(2).capitalize(), val.strip())


async def start_health_server():
    # HTTP-заглушка для PaaS-хостингов: только если платформа задала PORT
    port = os.getenv("PORT")
    if not port:
        return

    async def health(request):
        return web.Response(text="OK")

    app = web.Application()
    app.router.add_get("/", health)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", int(port))
    await site.start()


async def main():
    logging.basicConfig(level=logging.INFO)

    # Временный сброс базы (если задана переменная RESET_DB=1)
    if os.getenv("RESET_DB") == "1":
        db_path = Path("yacht_bot.db")
        if db_path.exists():
            db_path.unlink()
            logging.info("DB reset: yacht_bot.db deleted")

    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        logging.error("BOT_TOKEN не задан! Проверьте переменные окружения.")
        return

    await init_db()
    await load_ical_sources_from_env()

    # PROXY_URL нужен, только если Telegram недоступен напрямую
    proxy = os.getenv("PROXY_URL")
    session = AiohttpSession(proxy=proxy) if proxy else None

    bot = Bot(
        token=token,
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp.include_router(router)

    await start_health_server()
    setup_scheduler()               # периодический синк календарей
    asyncio.create_task(sync_all()) # первый синк сразу, не блокируя старт

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
