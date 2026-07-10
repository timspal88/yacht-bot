# Работа с SQLite через aiosqlite
import aiosqlite

DB_PATH = "yacht_bot.db"

# Яхты-заглушки для первого запуска (потом заменить реальными)
SEED_YACHTS = [
    (1, "Aurora", "motor", 8, 1500),
    (2, "White Wind", "sail", 6, 900),
    (3, "Poseidon", "motor", 12, 2800),
    (4, "Sirena", "sail", 10, 1700),
]


async def init_db():
    # Создаём таблицы и заполняем каталог при первом запуске
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                language TEXT DEFAULT 'ru',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS yachts (
                id INTEGER PRIMARY KEY,
                name TEXT,
                type TEXT,
                capacity INTEGER,
                price_per_day INTEGER
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS yacht_ical_sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                yacht_id INTEGER,
                source_name TEXT,
                ical_url TEXT,
                last_sync_at TEXT,
                last_sync_status TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS occupied_dates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                yacht_id INTEGER,
                date_from TEXT,
                date_to TEXT,
                source TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                name TEXT,
                contact TEXT,
                yacht_id INTEGER,
                date_from TEXT,
                date_to TEXT,
                guests_count INTEGER,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # Каталог-заглушка, только если таблица пуста
        async with db.execute("SELECT COUNT(*) FROM yachts") as cur:
            count = (await cur.fetchone())[0]
        if count == 0:
            await db.executemany(
                "INSERT INTO yachts (id, name, type, capacity, price_per_day) VALUES (?, ?, ?, ?, ?)",
                SEED_YACHTS,
            )
        await db.commit()


# ---------- Пользователи ----------

async def set_language(user_id: int, lang: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """INSERT INTO users (user_id, language) VALUES (?, ?)
               ON CONFLICT(user_id) DO UPDATE SET language = excluded.language""",
            (user_id, lang),
        )
        await db.commit()


async def get_language(user_id: int) -> str:
    # Язык всегда берём из БД — смена языка работает мгновенно
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT language FROM users WHERE user_id = ?", (user_id,)
        ) as cur:
            row = await cur.fetchone()
            return row[0] if row else "ru"


# ---------- Яхты ----------

async def get_yachts() -> list:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM yachts ORDER BY id") as cur:
            return await cur.fetchall()


async def get_yacht(yacht_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM yachts WHERE id = ?", (yacht_id,)) as cur:
            return await cur.fetchone()


# ---------- iCal-источники ----------

async def upsert_ical_source(yacht_id: int, source_name: str, ical_url: str):
    # Добавляем/обновляем источник, если такая яхта существует
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT 1 FROM yachts WHERE id = ?", (yacht_id,)) as cur:
            if not await cur.fetchone():
                return
        async with db.execute(
            "SELECT id FROM yacht_ical_sources WHERE yacht_id = ? AND source_name = ?",
            (yacht_id, source_name),
        ) as cur:
            row = await cur.fetchone()
        if row:
            await db.execute(
                "UPDATE yacht_ical_sources SET ical_url = ? WHERE id = ?",
                (ical_url, row[0]),
            )
        else:
            await db.execute(
                "INSERT INTO yacht_ical_sources (yacht_id, source_name, ical_url) VALUES (?, ?, ?)",
                (yacht_id, source_name, ical_url),
            )
        await db.commit()


async def get_ical_sources() -> list:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM yacht_ical_sources") as cur:
            return await cur.fetchall()


async def get_sources_status() -> list:
    # Для /sync_status: источники + имена яхт
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT s.source_name, s.last_sync_at, s.last_sync_status, y.name AS yacht_name
            FROM yacht_ical_sources s JOIN yachts y ON y.id = s.yacht_id
            ORDER BY y.id, s.source_name
        """) as cur:
            return await cur.fetchall()


async def update_sync_status(source_id: int, status: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """UPDATE yacht_ical_sources
               SET last_sync_at = datetime('now'), last_sync_status = ?
               WHERE id = ?""",
            (status, source_id),
        )
        await db.commit()


# ---------- Занятые даты ----------

async def replace_occupied(yacht_id: int, source: str, ranges: list):
    # Полностью заменяем даты по источнику — синк идемпотентен
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM occupied_dates WHERE yacht_id = ? AND source = ?",
            (yacht_id, source),
        )
        await db.executemany(
            "INSERT INTO occupied_dates (yacht_id, date_from, date_to, source) VALUES (?, ?, ?, ?)",
            [(yacht_id, r[0], r[1], source) for r in ranges],
        )
        await db.commit()


async def get_occupied(yacht_id: int, from_date: str) -> list:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT date_from, date_to FROM occupied_dates WHERE yacht_id = ? AND date_to >= ?",
            (yacht_id, from_date),
        ) as cur:
            return await cur.fetchall()


# ---------- Заявки ----------

async def add_lead(user_id: int, name: str, contact: str, yacht_id: int,
                   date_from: str, date_to: str, guests_count: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            """INSERT INTO leads (user_id, name, contact, yacht_id, date_from, date_to, guests_count)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (user_id, name, contact, yacht_id, date_from, date_to, guests_count),
        )
        await db.commit()
        return cur.lastrowid


async def get_last_leads(limit: int = 10) -> list:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT l.*, y.name AS yacht_name
            FROM leads l LEFT JOIN yachts y ON y.id = l.yacht_id
            ORDER BY l.id DESC LIMIT ?
        """, (limit,)) as cur:
            return await cur.fetchall()
