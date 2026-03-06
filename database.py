# ============================================================
# database.py — база данных для трекера привычек
# ============================================================

import sqlite3
import logging
from datetime import date

DB_NAME = "habits.db"
logger = logging.getLogger(__name__)


def create_database():
    """Создаёт все таблицы при первом запуске."""
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()

        # Пользователи
        c.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    INTEGER UNIQUE NOT NULL,
                username   TEXT,
                first_name TEXT,
                joined_at  DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Список привычек (глобальный — одинаков для всех)
        c.execute("""
            CREATE TABLE IF NOT EXISTS habits (
                id    INTEGER PRIMARY KEY AUTOINCREMENT,
                emoji TEXT,
                name  TEXT UNIQUE NOT NULL
            )
        """)

        # Отметки выполнения — одна строка = один пользователь выполнил одну привычку за один день
        c.execute("""
            CREATE TABLE IF NOT EXISTS checkins (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id  INTEGER NOT NULL,
                habit_id INTEGER NOT NULL,
                day      TEXT NOT NULL,
                UNIQUE(user_id, habit_id, day)
            )
        """)
        # UNIQUE(user_id, habit_id, day) — нельзя отметить одну привычку дважды в один день

        # Свои (кастомные) привычки пользователей
        c.execute("""
            CREATE TABLE IF NOT EXISTS custom_habits (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name    TEXT NOT NULL,
                UNIQUE(user_id, name)
            )
        """)

        conn.commit()

        # Заполняем стандартные привычки если таблица пустая
        c.execute("SELECT COUNT(*) FROM habits")
        if c.fetchone()[0] == 0:
            default_habits = [
                ("🏃", "Спорт"),
                ("📚", "Чтение"),
                ("💧", "Вода"),
                ("😴", "Сон 8 часов"),
            ]
            c.executemany("INSERT INTO habits (emoji, name) VALUES (?, ?)", default_habits)
            conn.commit()
            logger.info("Стандартные привычки добавлены.")

        logger.info("База данных инициализирована.")

    except sqlite3.Error as e:
        logger.error(f"Ошибка создания БД: {e}")
    finally:
        conn.close()


def save_user(user_id: int, username: str, first_name: str):
    """Сохраняет пользователя. Возвращает True если новый."""
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("""
            INSERT OR IGNORE INTO users (user_id, username, first_name)
            VALUES (?, ?, ?)
        """, (user_id, username, first_name))
        conn.commit()
        is_new = c.rowcount == 1
        return is_new
    except sqlite3.Error as e:
        logger.error(f"Ошибка save_user: {e}")
        return False
    finally:
        conn.close()


def get_all_habits():
    """Возвращает все стандартные привычки: [(id, emoji, name), ...]"""
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT id, emoji, name FROM habits ORDER BY id")
        return c.fetchall()
    except sqlite3.Error as e:
        logger.error(f"Ошибка get_all_habits: {e}")
        return []
    finally:
        conn.close()


def get_custom_habits(user_id: int):
    """Возвращает кастомные привычки пользователя."""
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT id, name FROM custom_habits WHERE user_id = ?", (user_id,))
        return c.fetchall()
    except sqlite3.Error as e:
        logger.error(f"Ошибка get_custom_habits: {e}")
        return []
    finally:
        conn.close()


def add_custom_habit(user_id: int, name: str) -> bool:
    """Добавляет кастомную привычку. Возвращает True если успешно."""
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("""
            INSERT OR IGNORE INTO custom_habits (user_id, name) VALUES (?, ?)
        """, (user_id, name))
        conn.commit()
        return c.rowcount == 1
    except sqlite3.Error as e:
        logger.error(f"Ошибка add_custom_habit: {e}")
        return False
    finally:
        conn.close()


def checkin(user_id: int, habit_id: int, is_custom: bool = False) -> bool:
    """
    Отмечает привычку выполненной сегодня.
    habit_id — ID из таблицы habits или custom_habits.
    is_custom — True если это кастомная привычка.
    Возвращает True если отметка новая, False если уже была.
    """
    today = date.today().isoformat()  # например "2024-01-15"
    # Для кастомных привычек делаем отрицательный ID чтобы не пересекался со стандартными
    stored_id = -habit_id if is_custom else habit_id
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("""
            INSERT OR IGNORE INTO checkins (user_id, habit_id, day)
            VALUES (?, ?, ?)
        """, (user_id, stored_id, today))
        conn.commit()
        return c.rowcount == 1
    except sqlite3.Error as e:
        logger.error(f"Ошибка checkin: {e}")
        return False
    finally:
        conn.close()


def get_today_checkins(user_id: int) -> list:
    """Возвращает список habit_id которые пользователь отметил сегодня."""
    today = date.today().isoformat()
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT habit_id FROM checkins WHERE user_id = ? AND day = ?", (user_id, today))
        return [row[0] for row in c.fetchall()]
    except sqlite3.Error as e:
        logger.error(f"Ошибка get_today_checkins: {e}")
        return []
    finally:
        conn.close()


def get_streak(user_id: int, habit_id: int, is_custom: bool = False) -> int:
    """
    Считает streak — сколько дней подряд пользователь выполнял привычку.
    Streak считается назад от сегодня.
    """
    from datetime import timedelta
    stored_id = -habit_id if is_custom else habit_id
    today = date.today()
    streak = 0
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        # Получаем все дни когда была отметка, сортируем по убыванию
        c.execute("""
            SELECT day FROM checkins
            WHERE user_id = ? AND habit_id = ?
            ORDER BY day DESC
        """, (user_id, stored_id))
        days = {row[0] for row in c.fetchall()}  # множество дат

        # Идём назад от сегодня и считаем непрерывную серию
        check_day = today
        while check_day.isoformat() in days:
            streak += 1
            check_day -= timedelta(days=1)

        return streak
    except sqlite3.Error as e:
        logger.error(f"Ошибка get_streak: {e}")
        return 0
    finally:
        conn.close()


def get_leaderboard() -> list:
    """
    Возвращает топ пользователей по суммарному количеству отметок за всё время.
    Формат: [(first_name, username, total_checkins), ...]
    """
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("""
            SELECT u.first_name, u.username, COUNT(ch.id) as total
            FROM users u
            LEFT JOIN checkins ch ON u.user_id = ch.user_id
            GROUP BY u.user_id
            ORDER BY total DESC
            LIMIT 10
        """)
        return c.fetchall()
    except sqlite3.Error as e:
        logger.error(f"Ошибка get_leaderboard: {e}")
        return []
    finally:
        conn.close()


def get_today_leaderboard() -> list:
    """Топ пользователей по количеству привычек выполненных СЕГОДНЯ."""
    today = date.today().isoformat()
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("""
            SELECT u.first_name, u.username, COUNT(ch.id) as done_today
            FROM users u
            LEFT JOIN checkins ch ON u.user_id = ch.user_id AND ch.day = ?
            GROUP BY u.user_id
            ORDER BY done_today DESC
            LIMIT 10
        """, (today,))
        return c.fetchall()
    except sqlite3.Error as e:
        logger.error(f"Ошибка get_today_leaderboard: {e}")
        return []
    finally:
        conn.close()


def get_user_stats(user_id: int) -> dict:
    """Возвращает статистику пользователя: всего отметок, дней активности."""
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()

        c.execute("SELECT COUNT(*) FROM checkins WHERE user_id = ?", (user_id,))
        total = c.fetchone()[0]

        c.execute("SELECT COUNT(DISTINCT day) FROM checkins WHERE user_id = ?", (user_id,))
        active_days = c.fetchone()[0]

        return {"total": total, "active_days": active_days}
    except sqlite3.Error as e:
        logger.error(f"Ошибка get_user_stats: {e}")
        return {"total": 0, "active_days": 0}
    finally:
        conn.close()