# Синк занятости с Booking/Airbnb через iCal-фиды + расчёт свободных дат
import asyncio
import logging
import os
from datetime import date, datetime, timedelta

import requests
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from icalendar import Calendar

import database as db

log = logging.getLogger("calendar_sync")


def _fetch_ics(url: str) -> bytes:
    # requests блокирующий — вызывается только через asyncio.to_thread
    resp = requests.get(url, timeout=20)
    resp.raise_for_status()
    return resp.content


def _parse_ranges(ics_bytes: bytes) -> list:
    # Достаём из .ics диапазоны занятости (DTEND у iCal эксклюзивен)
    cal = Calendar.from_ical(ics_bytes)
    ranges = []
    for event in cal.walk("VEVENT"):
        start = event.get("DTSTART")
        if start is None:
            continue
        start = start.dt
        end_prop = event.get("DTEND")
        end = end_prop.dt if end_prop is not None else start
        if isinstance(start, datetime):
            start = start.date()
        if isinstance(end, datetime):
            end = end.date()
        if end < start:
            start, end = end, start
        ranges.append((start.isoformat(), end.isoformat()))
    return ranges


async def sync_all():
    # Обходим все источники; ошибка одного не роняет остальные
    sources = await db.get_ical_sources()
    if not sources:
        log.info("Синк: источники iCal не настроены")
        return
    for src in sources:
        try:
            ics = await asyncio.to_thread(_fetch_ics, src["ical_url"])
            ranges = _parse_ranges(ics)
            await db.replace_occupied(src["yacht_id"], src["source_name"], ranges)
            await db.update_sync_status(src["id"], f"ok ({len(ranges)} событий)")
            log.info("Синк яхта %s / %s: %d событий", src["yacht_id"], src["source_name"], len(ranges))
        except Exception as e:
            await db.update_sync_status(src["id"], f"ошибка: {type(e).__name__}: {e}")
            log.error("Синк яхта %s / %s упал: %s", src["yacht_id"], src["source_name"], e)


def setup_scheduler() -> AsyncIOScheduler:
    # Периодический синк; интервал в минутах из .env
    interval = int(os.getenv("SYNC_INTERVAL_MINUTES", "45"))
    scheduler = AsyncIOScheduler()
    scheduler.add_job(sync_all, "interval", minutes=interval)
    scheduler.start()
    log.info("Планировщик синка запущен, интервал %d мин", interval)
    return scheduler


async def get_free_windows(yacht_id: int, days_ahead: int = 90, max_windows: int = 5) -> list:
    # Свободные окна: вычитаем занятые даты из горизонта days_ahead
    today = date.today()
    horizon = today + timedelta(days=days_ahead)

    busy = set()
    for row in await db.get_occupied(yacht_id, today.isoformat()):
        d = date.fromisoformat(row["date_from"])
        d_end = date.fromisoformat(row["date_to"])
        while d < d_end:  # date_to эксклюзивен (день выезда свободен для заезда)
            busy.add(d)
            d += timedelta(days=1)

    windows = []
    start = None
    d = today
    while d <= horizon:
        if d not in busy:
            if start is None:
                start = d
        elif start is not None:
            windows.append((start, d - timedelta(days=1)))
            start = None
        d += timedelta(days=1)
    if start is not None:
        windows.append((start, horizon))
    return windows[:max_windows]
