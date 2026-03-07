# ============================================================
# bot.py — Трекер привычек с подколами и графиком
# ============================================================

import logging
import random
from datetime import date, datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ContextTypes,
)
import config
import database

logging.basicConfig(format="%(asctime)s | %(levelname)s | %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

# ============================================================
# Подколы — если не выполнил ничего за день
# ============================================================
ROASTS = [
    "Ты серьёзно? Даже стакан воды осилить не смог? 💀",
    "Твой streak умер. Похороны в 18:00. Приходи. 🪦",
    "Я не злюсь. Я просто разочарован. 😔",
    "Твои привычки пропали, как и твоя мотивация. 👻",
    "День прошёл, привычки нет. Завтра точно, да? 😏",
    "Статистика говорит: ты прогуливаешь. Статистика не врёт. 📊",
    "Даже черепаха двигается. Намёк. 🐢",
    "Бот разочарован. Бот грустит. Бот всё помнит. 🤖",
    "Ну и ладно. Я запомню это. В базе данных. Навсегда. 🗄️",
    "Сегодня ноль привычек. Рекорд по-своему. 🏆",
]

CONGRATS = [
    "ВСЕ привычки выполнены! Ты машина! 🤖🔥",
    "Идеальный день! Streak растёт, враги плачут! 💪",
    "100% выполнение! Друзья в шоке, бот гордится! 🎉",
    "Легенда. Просто легенда. Так держать! 🏆",
]


# ============================================================
# Главное меню — без топа и добавления привычки
# ============================================================
def main_menu_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Отметить привычки", callback_data="menu_done")],
        [InlineKeyboardButton("📊 Моя статистика",   callback_data="menu_stats"),
         InlineKeyboardButton("📈 Мой график",       callback_data="menu_graph")],
        [InlineKeyboardButton("📅 Сегодня у всех",   callback_data="menu_today")],
    ])


# ============================================================
# График за 7 дней
# ============================================================
def build_week_graph(user_id: int) -> str:
    from datetime import timedelta
    habits = database.get_all_habits()
    today = date.today()

    habit_labels = [f"{e}" for _, e, _ in habits]
    header = "     " + "  ".join(habit_labels)
    lines = [f"📈 <b>Твой график за 7 дней:</b>\n", header]

    days_ru = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]

    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        day_str = day.isoformat()
        label = "сег" if i == 0 else days_ru[day.weekday()]
        checkins = database.get_checkins_for_day(user_id, day_str)
        cells = ["🟩" if habit_id in checkins else "⬜" for habit_id, _, _ in habits]
        lines.append(f"{label}  " + "  ".join(cells))

    lines.append(f"\n🟩 = выполнено  ⬜ = пропущено")
    return "\n".join(lines)


# ============================================================
# /start
# ============================================================
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    is_new = database.save_user(user.id, user.username or "", user.first_name or "Друг")

    if is_new:
        try:
            await context.bot.send_message(
                chat_id=config.ADMIN_ID,
                text=f"🆕 Новый участник!\n👤 {user.first_name} (@{user.username})\n🆔 {user.id}"
            )
        except Exception as e:
            logger.error(f"Ошибка уведомления админа: {e}")

    greeting = "🎉 Добро пожаловать" if is_new else "👋 Снова привет"

    text = (
        f"{greeting}, <b>{user.first_name}</b>!\n\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"💪 <b>Трекер привычек</b>\n"
        f"Отмечай каждый день — не теряй streak!\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"<b>Привычки:</b>\n"
        f"🏃 Спорт  •  📚 Чтение\n"
        f"💧 Вода   •  😴 Сон 8ч\n\n"
        f"⏰ Напоминание каждый день в <b>21:00</b>\n\n"
        f"Выбери действие:"
    )

    await update.message.reply_text(text, parse_mode="HTML", reply_markup=main_menu_keyboard())


# ============================================================
# Отметить привычки
# ============================================================
async def show_habits_keyboard(update, context, user_id: int):
    habits = database.get_all_habits()
    done_today = database.get_today_checkins(user_id)

    total = len(habits)
    done_count = sum(1 for h_id, _, _ in habits if h_id in done_today)

    filled = round((done_count / total) * 8) if total > 0 else 0
    progress = "█" * filled + "░" * (8 - filled)
    percent = round((done_count / total) * 100) if total > 0 else 0

    buttons = []
    for habit_id, emoji, name in habits:
        is_done = habit_id in done_today
        mark = "✅" if is_done else "⬜"
        buttons.append([InlineKeyboardButton(f"{mark} {emoji} {name}", callback_data=f"habit_{habit_id}_0")])

    buttons.append([InlineKeyboardButton("🔙 Главное меню", callback_data="menu_main")])

    text = (
        f"✅ <b>Привычки на сегодня</b>\n\n"
        f"[{progress}] {percent}% ({done_count}/{total})\n\n"
        f"Нажми чтобы отметить/снять:"
    )

    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(buttons))
    else:
        await update.message.reply_text(text, parse_mode="HTML", reply_markup=InlineKeyboardMarkup(buttons))


async def done_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user if update.message else update.callback_query.from_user
    database.save_user(user.id, user.username or "", user.first_name or "Друг")
    await show_habits_keyboard(update, context, user.id)


async def habit_checkin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    parts = query.data.split("_")
    habit_id = int(parts[1])
    is_custom = parts[2] == "1"

    is_new = database.checkin(user_id, habit_id, is_custom)

    habits = database.get_all_habits()
    done_today = database.get_today_checkins(user_id)
    all_done = all(h_id in done_today for h_id, _, _ in habits)

    if all_done and is_new:
        await query.answer(random.choice(CONGRATS), show_alert=True)
    elif is_new:
        await query.answer("✅ Отмечено!", show_alert=False)
    else:
        await query.answer("Уже отмечено сегодня!", show_alert=False)

    await show_habits_keyboard(update, context, user_id)


# ============================================================
# Статистика
# ============================================================
async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user if update.message else update.callback_query.from_user
    database.save_user(user.id, user.username or "", user.first_name or "Друг")

    stats = database.get_user_stats(user.id)
    habits = database.get_all_habits()

    streak_lines = ""
    best_streak = 0
    for habit_id, emoji, name in habits:
        streak = database.get_streak(user.id, habit_id, False)
        best_streak = max(best_streak, streak)
        icon = "🔥🔥" if streak >= 7 else ("🔥" if streak >= 3 else ("✨" if streak >= 1 else "💤"))
        streak_lines += f"{icon} {emoji} {name}: <b>{streak} дн.</b>\n"

    if best_streak >= 30:
        rank = "🏆 Легенда"
    elif best_streak >= 14:
        rank = "💎 Мастер"
    elif best_streak >= 7:
        rank = "🔥 На огне"
    elif best_streak >= 3:
        rank = "⚡ Набираю темп"
    else:
        rank = "🌱 Новичок"

    text = (
        f"📊 <b>Статистика — {user.first_name}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🎖 Звание: <b>{rank}</b>\n"
        f"📅 Активных дней: <b>{stats['active_days']}</b>\n"
        f"✅ Всего отметок: <b>{stats['total']}</b>\n"
        f"🏅 Лучший streak: <b>{best_streak} дн.</b>\n\n"
        f"<b>Стрики по привычкам:</b>\n"
        f"{streak_lines}\n"
        f"<i>🔥🔥 = 7+ дн.  🔥 = 3+ дн.  ✨ = идёт  💤 = нет</i>"
    )

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📈 Мой график", callback_data="menu_graph"),
         InlineKeyboardButton("🔙 Меню",       callback_data="menu_main")]
    ])

    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode="HTML", reply_markup=keyboard)
    else:
        await update.message.reply_text(text, parse_mode="HTML", reply_markup=keyboard)


# ============================================================
# График
# ============================================================
async def graph_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user if update.message else update.callback_query.from_user
    graph = build_week_graph(user.id)

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Статистика", callback_data="menu_stats"),
         InlineKeyboardButton("🔙 Меню",       callback_data="menu_main")]
    ])

    if update.callback_query:
        await update.callback_query.edit_message_text(graph, parse_mode="HTML", reply_markup=keyboard)
    else:
        await update.message.reply_text(graph, parse_mode="HTML", reply_markup=keyboard)


# ============================================================
# Сегодня у всех
# ============================================================
async def today_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user if update.message else update.callback_query.from_user
    leaderboard = database.get_today_leaderboard()
    total_habits = len(database.get_all_habits())

    if not leaderboard or all(r[2] == 0 for r in leaderboard):
        text = "😴 Сегодня ещё никто ничего не отметил.\nБудь первым! 💪"
    else:
        lines = ""
        for first_name, username, done in leaderboard:
            if done == 0:
                continue
            name = first_name or username or "Аноним"
            bar = "🟩" * done + "⬜" * max(0, total_habits - done)
            me = " ← ты" if username == user.username else ""
            if me:
                lines += f"<b>{name}</b> {bar}{me}\n"
            else:
                lines += f"{name} {bar}\n"

        text = (
            f"📅 <b>Активность сегодня</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"{lines}"
        )

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔙 Меню", callback_data="menu_main")]
    ])

    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode="HTML", reply_markup=keyboard)
    else:
        await update.message.reply_text(text, parse_mode="HTML", reply_markup=keyboard)


# ============================================================
# Напоминание в 21:00
# ============================================================
async def daily_reminder(context: ContextTypes.DEFAULT_TYPE):
    users = database.get_all_users()
    habits = database.get_all_habits()

    for user_row in users:
        user_id = user_row[1]
        first_name = user_row[3] or "Друг"

        done_today = database.get_today_checkins(user_id)
        total = len(habits)
        done_count = sum(1 for h_id, _, _ in habits if h_id in done_today)

        try:
            if done_count == 0:
                text = (
                    f"🌙 <b>Вечерняя проверка, {first_name}</b>\n\n"
                    f"{random.choice(ROASTS)}\n\n"
                    f"Ещё не поздно отметить привычки! 👇"
                )
            elif done_count == total:
                text = (
                    f"🌙 <b>Отличный день, {first_name}!</b>\n\n"
                    f"✅ Все привычки выполнены! {done_count}/{total}\n\n"
                    f"🔥 Streak продолжается — не останавливайся!"
                )
            else:
                text = (
                    f"🌙 <b>Вечернее напоминание, {first_name}</b>\n\n"
                    f"Выполнено {done_count}/{total} привычек.\n"
                    f"Осталось немного — добей до конца! 💪"
                )

            await context.bot.send_message(
                chat_id=user_id,
                text=text,
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("✅ Отметить привычки", callback_data="menu_done")]
                ])
            )
        except Exception as e:
            logger.error(f"Не удалось отправить напоминание {user_id}: {e}")


# ============================================================
# Обработчик кнопок меню
# ============================================================
async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    action = query.data

    if action == "menu_done":
        await done_command(update, context)
    elif action == "menu_stats":
        await stats_command(update, context)
    elif action == "menu_graph":
        await graph_command(update, context)
    elif action == "menu_today":
        await today_command(update, context)
    elif action == "menu_main":
        user = query.from_user
        text = (
            f"👋 Привет, <b>{user.first_name}</b>!\n\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"💪 <b>Трекер привычек</b>\n"
            f"Отмечай каждый день — не теряй streak!\n"
            f"━━━━━━━━━━━━━━━━━━━━\n\n"
            f"Выбери действие:"
        )
        await query.edit_message_text(text, parse_mode="HTML", reply_markup=main_menu_keyboard())


# ============================================================
# Точка входа
# ============================================================
def main():
    database.create_database()
    logger.info("База данных инициализирована.")

    app = ApplicationBuilder().token(config.TOKEN).build()

    # Напоминание каждый день в 21:00 МСК (18:00 UTC)
    app.job_queue.run_daily(
        daily_reminder,
        time=datetime.strptime("18:00", "%H:%M").time(),
    )

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("done",  done_command))
    app.add_handler(CommandHandler("stats", stats_command))
    app.add_handler(CommandHandler("graph", graph_command))
    app.add_handler(CommandHandler("today", today_command))
    app.add_handler(CallbackQueryHandler(habit_checkin_callback, pattern=r"^habit_\d+_\d$"))
    app.add_handler(CallbackQueryHandler(menu_callback,          pattern=r"^menu_"))

    logger.info("Бот запущен. Нажмите Ctrl+C для остановки.")
    app.run_polling()


if __name__ == "__main__":
    main()