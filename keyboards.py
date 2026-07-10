# Все inline-клавиатуры
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from locales import t


def lang_kb() -> InlineKeyboardMarkup:
    # Выбор языка
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang:ru")],
        [InlineKeyboardButton(text="🇬🇧 English", callback_data="lang:en")],
        [InlineKeyboardButton(text="🇪🇸 Español", callback_data="lang:es")],
    ])


def main_menu_kb(lang: str) -> InlineKeyboardMarkup:
    # Главное меню, включая смену языка
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t(lang, "btn_catalog"), callback_data="menu:catalog")],
        [InlineKeyboardButton(text=t(lang, "btn_avail"), callback_data="menu:avail")],
        [InlineKeyboardButton(text=t(lang, "btn_book"), callback_data="menu:book")],
        [InlineKeyboardButton(text=t(lang, "btn_contacts"), callback_data="menu:contacts")],
        [InlineKeyboardButton(text=t(lang, "btn_about"), callback_data="menu:about")],
        [InlineKeyboardButton(text=t(lang, "btn_lang"), callback_data="menu:lang")],
    ])


def yachts_kb(yachts: list, prefix: str, lang: str) -> InlineKeyboardMarkup:
    # Список яхт; prefix: yacht / avail / book
    rows = [
        [InlineKeyboardButton(text=y["name"], callback_data=f"{prefix}:{y['id']}")]
        for y in yachts
    ]
    rows.append([InlineKeyboardButton(text=t(lang, "btn_menu"), callback_data="menu:main")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def yacht_card_kb(yacht_id: int, lang: str) -> InlineKeyboardMarkup:
    # Кнопки в карточке яхты
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t(lang, "btn_avail_this"), callback_data=f"avail:{yacht_id}")],
        [InlineKeyboardButton(text=t(lang, "btn_book_this"), callback_data=f"book:{yacht_id}")],
        [InlineKeyboardButton(text=t(lang, "btn_back"), callback_data="menu:catalog")],
    ])


def avail_result_kb(yacht_id: int, lang: str) -> InlineKeyboardMarkup:
    # После показа свободных дат: бронь или назад
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t(lang, "btn_book_this"), callback_data=f"book:{yacht_id}")],
        [InlineKeyboardButton(text=t(lang, "btn_back"), callback_data="menu:avail")],
    ])


def back_to_menu_kb(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t(lang, "btn_menu"), callback_data="menu:main")],
    ])
