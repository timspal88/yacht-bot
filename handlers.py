# Все хендлеры бота
import os
import re
from datetime import date

from aiogram import Router, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, CallbackQuery
from dotenv import load_dotenv

import database as db
from calendar_sync import get_free_windows
from locales import t
from keyboards import (
    lang_kb, main_menu_kb, yachts_kb, yacht_card_kb,
    avail_result_kb, back_to_menu_kb,
)

load_dotenv()

# Достаём число из ADMIN_CHAT_ID, не падаем на мусорном значении
_admin_match = re.search(r"-?\d+", os.getenv("ADMIN_CHAT_ID", "") or "")
ADMIN_CHAT_ID = int(_admin_match.group()) if _admin_match else 0

router = Router()


class BookForm(StatesGroup):
    # Шаги формы бронирования (яхта выбирается кнопкой до формы)
    name = State()
    contact = State()
    dates = State()
    guests = State()


def fmt_date(d: date) -> str:
    return d.strftime("%d.%m.%Y")


def parse_date_range(text: str):
    # Две даты дд.мм[.гггг]; без года — текущий (или следующий, если прошла)
    found = re.findall(r"(\d{1,2})\.(\d{1,2})(?:\.(\d{2,4}))?", text)
    if len(found) < 2:
        return None
    today = date.today()
    result = []
    for day, month, year in found[:2]:
        has_year = bool(year)
        y = int(year) if has_year else today.year
        if y < 100:
            y += 2000
        try:
            d = date(y, int(month), int(day))
        except ValueError:
            return None
        if not has_year and d < today:
            d = d.replace(year=y + 1)
        result.append(d)
    d1, d2 = result
    if d2 < d1:
        d1, d2 = d2, d1
    return d1, d2


# ---------- Старт и язык ----------

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(t("ru", "choose_lang"), reply_markup=lang_kb())


@router.callback_query(F.data == "menu:lang")
async def change_lang(callback: CallbackQuery):
    lang = await db.get_language(callback.from_user.id)
    await callback.message.edit_text(t(lang, "choose_lang"), reply_markup=lang_kb())
    await callback.answer()


@router.callback_query(F.data.startswith("lang:"))
async def set_lang(callback: CallbackQuery, state: FSMContext):
    lang = callback.data.split(":")[1]
    await db.set_language(callback.from_user.id, lang)
    await callback.answer(t(lang, "lang_saved"))
    await callback.message.edit_text(t(lang, "menu"), reply_markup=main_menu_kb(lang))


# ---------- Главное меню ----------

@router.callback_query(F.data == "menu:main")
async def show_menu(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    lang = await db.get_language(callback.from_user.id)
    await callback.message.edit_text(t(lang, "menu"), reply_markup=main_menu_kb(lang))
    await callback.answer()


@router.callback_query(F.data == "menu:contacts")
async def show_contacts(callback: CallbackQuery):
    lang = await db.get_language(callback.from_user.id)
    await callback.message.edit_text(t(lang, "contacts"), reply_markup=back_to_menu_kb(lang))
    await callback.answer()


@router.callback_query(F.data == "menu:about")
async def show_about(callback: CallbackQuery):
    lang = await db.get_language(callback.from_user.id)
    await callback.message.edit_text(t(lang, "about"), reply_markup=back_to_menu_kb(lang))
    await callback.answer()


# ---------- Каталог ----------

@router.callback_query(F.data == "menu:catalog")
async def show_catalog(callback: CallbackQuery):
    lang = await db.get_language(callback.from_user.id)
    yachts = await db.get_yachts()
    await callback.message.edit_text(
        t(lang, "catalog_title"), reply_markup=yachts_kb(yachts, "yacht", lang)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("yacht:"))
async def show_yacht_card(callback: CallbackQuery):
    lang = await db.get_language(callback.from_user.id)
    yacht = await db.get_yacht(int(callback.data.split(":")[1]))
    if not yacht:
        await callback.answer()
        return

    type_key = "type_motor" if yacht["type"] == "motor" else "type_sail"
    # Можно добавить свои типы в locales.py, если нужно
    if yacht["type"] not in ("motor", "sail"):
        type_text = yacht["type"]
    else:
        type_text = t(lang, type_key)

    card = t(lang, "yacht_card").format(
        name=yacht["name"],
        type=type_text,
        capacity=yacht["capacity"],
        price=yacht["price_per_day"],
    )

    photo = yacht["photo_url"] if "photo_url" in yacht.keys() else None

    # Удаляем старое сообщение и отправляем новое с фото
    try:
        await callback.message.delete()
    except Exception:
        pass

    if photo:
        await callback.message.answer_photo(
            photo=photo,
            caption=card,
            reply_markup=yacht_card_kb(yacht["id"], lang),
        )
    else:
        await callback.message.answer(
            card,
            reply_markup=yacht_card_kb(yacht["id"], lang),
        )
    await callback.answer()


# ---------- Доступность ----------

@router.callback_query(F.data == "menu:avail")
async def avail_choose(callback: CallbackQuery):
    lang = await db.get_language(callback.from_user.id)
    yachts = await db.get_yachts()
    await callback.message.edit_text(
        t(lang, "avail_choose"), reply_markup=yachts_kb(yachts, "avail", lang)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("avail:"))
async def show_availability(callback: CallbackQuery):
    lang = await db.get_language(callback.from_user.id)
    yacht_id = int(callback.data.split(":")[1])
    yacht = await db.get_yacht(yacht_id)
    if not yacht:
        await callback.answer()
        return
    windows = await get_free_windows(yacht_id)
    occupied = await db.get_occupied(yacht_id, date.today().isoformat())
    if not occupied:
        text_windows = t(lang, "avail_all_free")
    elif not windows:
        text_windows = t(lang, "avail_none")
    else:
        text_windows = "\n".join(
            f"✅ {fmt_date(w[0])} — {fmt_date(w[1])}" for w in windows
        )
    text = t(lang, "avail_header").format(name=yacht["name"], windows=text_windows)
    await callback.message.edit_text(text, reply_markup=avail_result_kb(yacht_id, lang))
    await callback.answer()


# ---------- Бронирование ----------

@router.callback_query(F.data == "menu:book")
async def book_choose(callback: CallbackQuery):
    lang = await db.get_language(callback.from_user.id)
    yachts = await db.get_yachts()
    await callback.message.edit_text(
        t(lang, "book_choose"), reply_markup=yachts_kb(yachts, "book", lang)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("book:"))
async def book_start(callback: CallbackQuery, state: FSMContext):
    lang = await db.get_language(callback.from_user.id)
    yacht_id = int(callback.data.split(":")[1])
    yacht = await db.get_yacht(yacht_id)
    if not yacht:
        await callback.answer()
        return
    await state.clear()
    await state.update_data(yacht_id=yacht_id)
    await state.set_state(BookForm.name)
    await callback.message.answer(t(lang, "ask_name").format(yacht=yacht["name"]))
    await callback.answer()


@router.message(BookForm.name, F.text)
async def book_name(message: Message, state: FSMContext):
    lang = await db.get_language(message.from_user.id)
    await state.update_data(name=message.text.strip())
    await state.set_state(BookForm.contact)
    await message.answer(t(lang, "ask_contact"))


@router.message(BookForm.contact, F.text)
async def book_contact(message: Message, state: FSMContext):
    lang = await db.get_language(message.from_user.id)
    await state.update_data(contact=message.text.strip())
    await state.set_state(BookForm.dates)
    await message.answer(t(lang, "ask_dates"))


@router.message(BookForm.dates, F.text)
async def book_dates(message: Message, state: FSMContext):
    lang = await db.get_language(message.from_user.id)
    parsed = parse_date_range(message.text)
    if not parsed:
        await message.answer(t(lang, "dates_error"))
        return
    await state.update_data(date_from=parsed[0].isoformat(), date_to=parsed[1].isoformat())
    await state.set_state(BookForm.guests)
    await message.answer(t(lang, "ask_guests"))


@router.message(BookForm.guests, F.text)
async def book_guests(message: Message, state: FSMContext):
    lang = await db.get_language(message.from_user.id)
    match = re.search(r"\d+", message.text)
    if not match:
        await message.answer(t(lang, "guests_error"))
        return
    guests = int(match.group())
    data = await state.get_data()
    await state.clear()

    yacht = await db.get_yacht(data["yacht_id"])
    lead_id = await db.add_lead(
        user_id=message.from_user.id,
        name=data["name"],
        contact=data["contact"],
        yacht_id=data["yacht_id"],
        date_from=data["date_from"],
        date_to=data["date_to"],
        guests_count=guests,
    )

    # Уведомление владельцу
    if ADMIN_CHAT_ID:
        username = f"@{message.from_user.username}" if message.from_user.username else "—"
        d_from = fmt_date(date.fromisoformat(data["date_from"]))
        d_to = fmt_date(date.fromisoformat(data["date_to"]))
        text = (
            f"🔔 <b>Новая заявка #{lead_id}</b>\n\n"
            f"⛵ Яхта: {yacht['name'] if yacht else data['yacht_id']}\n"
            f"👤 Имя: {data['name']}\n"
            f"📱 Контакт: {data['contact']}\n"
            f"🗓 Даты: {d_from} — {d_to}\n"
            f"👥 Гостей: {guests}\n\n"
            f"Telegram: {username} (id {message.from_user.id})"
        )
        try:
            await message.bot.send_message(ADMIN_CHAT_ID, text)
        except Exception:
            pass  # Админ не написал боту — не роняем форму

    await message.answer(t(lang, "lead_done"), reply_markup=back_to_menu_kb(lang))


# ---------- Админ-команды ----------

@router.message(Command("leads"))
async def cmd_leads(message: Message):
    if message.from_user.id != ADMIN_CHAT_ID:
        return
    leads = await db.get_last_leads(10)
    if not leads:
        await message.answer("📭 Заявок пока нет.")
        return
    parts = []
    for lead in leads:
        d_from = fmt_date(date.fromisoformat(lead["date_from"]))
        d_to = fmt_date(date.fromisoformat(lead["date_to"]))
        parts.append(
            f"<b>#{lead['id']}</b> • {lead['created_at']}\n"
            f"⛵ {lead['yacht_name'] or '?'} • 👥 {lead['guests_count']} чел.\n"
            f"👤 {lead['name']} • 📱 {lead['contact']}\n"
            f"🗓 {d_from} — {d_to}"
        )
    await message.answer("📋 <b>Последние заявки:</b>\n\n" + "\n\n".join(parts))


@router.message(Command("sync_status"))
async def cmd_sync_status(message: Message):
    if message.from_user.id != ADMIN_CHAT_ID:
        return
    sources = await db.get_sources_status()
    if not sources:
        await message.answer(
            "📭 Источники iCal не настроены.\n"
            "Добавьте в .env строки вида <code>ICAL_1_BOOKING=https://...</code> и перезапустите бота."
        )
        return
    parts = []
    for s in sources:
        parts.append(
            f"⛵ <b>{s['yacht_name']}</b> • {s['source_name']}\n"
            f"   синк: {s['last_sync_at'] or 'ещё не было'}\n"
            f"   статус: {s['last_sync_status'] or '—'}"
        )
    await message.answer("🔄 <b>Статус синка календарей:</b>\n\n" + "\n\n".join(parts))


# ---------- Фолбэк ----------

@router.message(F.text)
async def fallback(message: Message, state: FSMContext):
    await state.clear()
    lang = await db.get_language(message.from_user.id)
    await message.answer(t(lang, "menu"), reply_markup=main_menu_kb(lang))
