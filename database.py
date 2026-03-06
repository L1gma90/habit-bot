# ============================================================
# database.py — база данных трекера привычек
# ============================================================

import sqlite3
import logging
from datetime import date

DB_NAME = "habits.db"
logger = logging.getLogger(__name__)


def create_database():
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()

        c.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    INTEGER UNIQUE NOT NULL,
                username   TEXT,
                first_name TEXT,
                joined_at  DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS habits (
                id    INTEGER PRIMARY KEY AUTOINCREMENT,
                emoji TEXT,
                name  TEXT UNIQUE NOT NULL
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS checkins (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id  INTEGER NOT NULL,
                habit_id INTEGER NOT NULL,
                day      TEXT NOT NULL,
                UNIQUE(user_id, habit_id, day)
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS custom_habits (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name    TEXT NOT NULL,
                UNIQUE(user_id, name)
            )
        """)

        conn.commit()

        c.execute("SELECT COUNT(*) FROM habits")
        if c.fetchone()[0] == 0:
            c.executemany("INSERT INTO habits (emoji, name) VALUES (?, ?)", [
                ("🏃", "Спорт"),
                ("📚", "Чтение"),
                ("💧", "Вода"),
                ("😴", "Сон 8 часов"),
            ])
            conn.commit()

        logger.info("База данных готова.")
    except sqlite3.Error as e:
        logger.error(f"Ошибка БД: {e}")
    finally:
        conn.close()


def save_user(user_id, username, first_name):
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("INSERT OR IGNORE INTO users (user_id, username, first_name) VALUES (?, ?, ?)",
                  (user_id, username, first_name))
        conn.commit()
        return c.rowcount == 1
    except sqlite3.Error as e:
        logger.error(f"Ошибка save_user: {e}")
        return False
    finally:
        conn.close()


def get_all_habits():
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


def get_custom_habits(user_id):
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


def add_custom_habit(user_id, name):
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("INSERT OR IGNORE INTO custom_habits (user_id, name) VALUES (?, ?)", (user_id, name))
        conn.commit()
        return c.rowcount == 1
    except sqlite3.Error as e:
        logger.error(f"Ошибка add_custom_habit: {e}")
        return False
    finally:
        conn.close()


def checkin(user_id, habit_id, is_custom=False):
    today = date.today().isoformat()
    stored_id = -habit_id if is_custom else habit_id
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("INSERT OR IGNORE INTO checkins (user_id, habit_id, day) VALUES (?, ?, ?)",
                  (user_id, stored_id, today))
        conn.commit()
        return c.rowcount == 1
    except sqlite3.Error as e:
        logger.error(f"Ошибка checkin: {e}")
        return False
    finally:
        conn.close()


def get_today_checkins(user_id):
    today = date.today().isoformat()
    return get_checkins_for_day(user_id, today)


def get_checkins_for_day(user_id, day_str):
    """Возвращает список habit_id выполненных пользователем в указанный день."""
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT habit_id FROM checkins WHERE user_id = ? AND day = ?", (user_id, day_str))
        return [row[0] for row in c.fetchall()]
    except sqlite3.Error as e:
        logger.error(f"Ошибка get_checkins_for_day: {e}")
        return []
    finally:
        conn.close()


def get_streak(user_id, habit_id, is_custom=False):
    from datetime import timedelta
    stored_id = -habit_id if is_custom else habit_id
    today = date.today()
    streak = 0
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT day FROM checkins WHERE user_id = ? AND habit_id = ? ORDER BY day DESC",
                  (user_id, stored_id))
        days = {row[0] for row in c.fetchall()}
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


def get_leaderboard():
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("""
            SELECT u.first_name, u.username, COUNT(ch.id) as total
            FROM users u LEFT JOIN checkins ch ON u.user_id = ch.user_id
            GROUP BY u.user_id ORDER BY total DESC LIMIT 10
        """)
        return c.fetchall()
    except sqlite3.Error as e:
        logger.error(f"Ошибка get_leaderboard: {e}")
        return []
    finally:
        conn.close()


def get_today_leaderboard():
    today = date.today().isoformat()
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("""
            SELECT u.first_name, u.username, COUNT(ch.id) as done_today
            FROM users u LEFT JOIN checkins ch ON u.user_id = ch.user_id AND ch.day = ?
            GROUP BY u.user_id ORDER BY done_today DESC LIMIT 10
        """, (today,))
        return c.fetchall()
    except sqlite3.Error as e:
        logger.error(f"Ошибка get_today_leaderboard: {e}")
        return []
    finally:
        conn.close()


def get_user_stats(user_id):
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


def get_all_users():
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT * FROM users")
        return c.fetchall()
    except sqlite3.Error as e:
        logger.error(f"Ошибка get_all_users: {e}")
        return []
    finally:
        conn.close()


def get_total_users():
    try:
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM users")
        return c.fetchone()[0]
    except sqlite3.Error as e:
        return 0
    finally:
        conn.close()