# ============================================================
# bot.py — Трекер привычек с лидербордом
# ============================================================
# Команды:
#   /start   — регистрация и главное меню
#   /done    — отметить привычки за сегодня
#   /stats   — моя статистика и стрики
#   /top     — лидерборд (за всё время)
#   /today   — кто что сделал сегодня
#   /add     — добавить свою привычку
# ============================================================

import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ConversationHandler,
    filters,
    ContextTypes,
)
import config
import database

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Состояние для ConversationHandler (добавление своей привычки)
WAITING_HABIT_NAME = 1

# Медали для лидерборда
MEDALS = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]


# ============================================================
# Вспомогательная функция — главное меню
# ============================================================
def main_menu_keyboard():
    """Возвращает клавиатуру главного меню."""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Отметить привычки", callback_data="menu_done")],
        [InlineKeyboardButton("📊 Моя статистика",   callback_data="menu_stats"),
         InlineKeyboardButton("🏆 Топ",              callback_data="menu_top")],
        [InlineKeyboardButton("📅 Сегодня у всех",   callback_data="menu_today"),
         InlineKeyboardButton("⚡ Добавить свою",    callback_data="menu_add")],
    ])


# ============================================================
# /start
# ============================================================
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    is_new = database.save_user(user.id, user.username or "", user.first_name or "Без имени")

    greeting = "👋 Добро пожаловать" if is_new else f"👋 Снова привет, {user.first_name}!"

    if is_new:
        # Уведомляем администратора о новом участнике
        try:
            await context.bot.send_message(
                chat_id=config.ADMIN_ID,
                text=f"🆕 Новый участник трекера!\n👤 {user.first_name} (@{user.username})\n🆔 {user.id}"
            )
        except Exception as e:
            logger.error(f"Не удалось уведомить админа: {e}")

    text = (
        f"{greeting}\n\n"
        f"💪 <b>Трекер привычек</b> — отмечай привычки каждый день,\n"
        f"соревнуйся с друзьями и не теряй streak!\n\n"
        f"<b>Привычки для трекинга:</b>\n"
        f"🏃 Спорт  •  📚 Чтение  •  💧 Вода  •  😴 Сон 8ч\n"
        f"+ можешь добавить свою!\n\n"
        f"Выбери действие:"
    )

    await update.message.reply_text(text, parse_mode="HTML", reply_markup=main_menu_keyboard())


# ============================================================
# /done — отметить привычки (также через кнопку меню)
# ============================================================
async def done_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user if update.message else update.callback_query.from_user
    database.save_user(user.id, user.username or "", user.first_name or "Без имени")

    await show_habits_keyboard(update, context, user.id)


async def show_habits_keyboard(update, context, user_id: int):
    """Показывает клавиатуру с привычками — отмеченные помечены ✅."""
    habits = database.get_all_habits()          # стандартные
    custom = database.get_custom_habits(user_id) # кастомные
    done_today = database.get_today_checkins(user_id)  # уже отмечены сегодня

    buttons = []

    for habit_id, emoji, name in habits:
        is_done = habit_id in done_today
        label = f"{'✅' if is_done else '⬜'} {emoji} {name}"
        buttons.append([InlineKeyboardButton(label, callback_data=f"habit_{habit_id}_0")])
        # callback_data: habit_{id}_{is_custom}

    for custom_id, name in custom:
        is_done = -custom_id in done_today  # кастомные хранятся с отрицательным ID
        label = f"{'✅' if is_done else '⬜'} ⚡ {name}"
        buttons.append([InlineKeyboardButton(label, callback_data=f"habit_{custom_id}_1")])

    buttons.append([InlineKeyboardButton("🔙 Главное меню", callback_data="menu_main")])

    keyboard = InlineKeyboardMarkup(buttons)
    text = "✅ <b>Отметь выполненные привычки за сегодня:</b>\n\nНажми на привычку чтобы отметить/снять:"

    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode="HTML", reply_markup=keyboard)
    else:
        await update.message.reply_text(text, parse_mode="HTML", reply_markup=keyboard)


# ============================================================
# Обработчик нажатия на привычку
# ============================================================
async def habit_checkin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмечает/снимает привычку при нажатии на кнопку."""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    parts = query.data.split("_")
    habit_id = int(parts[1])
    is_custom = parts[2] == "1"

    already_done = database.checkin(user_id, habit_id, is_custom)

    if already_done:
        await query.answer("✅ Отмечено!", show_alert=False)
    else:
        await query.answer("Уже отмечено сегодня!", show_alert=False)

    # Обновляем клавиатуру чтобы показать новое состояние
    await show_habits_keyboard(update, context, user_id)


# ============================================================
# /stats — личная статистика
# ============================================================
async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user if update.message else update.callback_query.from_user
    database.save_user(user.id, user.username or "", user.first_name or "Без имени")

    stats = database.get_user_stats(user.id)
    habits = database.get_all_habits()
    custom = database.get_custom_habits(user.id)

    # Считаем стрики по каждой привычке
    streak_lines = ""
    for habit_id, emoji, name in habits:
        streak = database.get_streak(user.id, habit_id, is_custom=False)
        fire = "🔥" if streak >= 3 else ("✨" if streak >= 1 else "💤")
        streak_lines += f"{fire} {emoji} {name}: <b>{streak} дн. подряд</b>\n"

    for custom_id, name in custom:
        streak = database.get_streak(user.id, custom_id, is_custom=True)
        fire = "🔥" if streak >= 3 else ("✨" if streak >= 1 else "💤")
        streak_lines += f"{fire} ⚡ {name}: <b>{streak} дн. подряд</b>\n"

    text = (
        f"📊 <b>Твоя статистика, {user.first_name}:</b>\n\n"
        f"📅 Активных дней: <b>{stats['active_days']}</b>\n"
        f"✅ Всего отметок: <b>{stats['total']}</b>\n\n"
        f"<b>Стрики по привычкам:</b>\n"
        f"{streak_lines}\n"
        f"🔥 = 3+ дней подряд  ✨ = есть streak  💤 = нет streak"
    )

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔙 Главное меню", callback_data="menu_main")]
    ])

    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode="HTML", reply_markup=keyboard)
    else:
        await update.message.reply_text(text, parse_mode="HTML", reply_markup=keyboard)


# ============================================================
# /top — лидерборд за всё время
# ============================================================
async def top_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user if update.message else update.callback_query.from_user
    leaderboard = database.get_leaderboard()

    if not leaderboard:
        text = "Пока никто ничего не отмечал. Будь первым! 🚀"
    else:
        lines = ""
        for i, (first_name, username, total) in enumerate(leaderboard):
            medal = MEDALS[i] if i < len(MEDALS) else f"{i+1}."
            name_display = first_name or username or "Аноним"
            # Выделяем текущего пользователя жирным
            if username == user.username:
                lines += f"{medal} <b>{name_display} — {total} отметок ← ты</b>\n"
            else:
                lines += f"{medal} {name_display} — {total} отметок\n"

        text = f"🏆 <b>Лидерборд (за всё время):</b>\n\n{lines}"

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📅 Топ за сегодня", callback_data="menu_today"),
         InlineKeyboardButton("🔙 Меню",           callback_data="menu_main")]
    ])

    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode="HTML", reply_markup=keyboard)
    else:
        await update.message.reply_text(text, parse_mode="HTML", reply_markup=keyboard)


# ============================================================
# /today — что сделали сегодня
# ============================================================
async def today_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user if update.message else update.callback_query.from_user
    leaderboard = database.get_today_leaderboard()

    if not leaderboard or all(row[2] == 0 for row in leaderboard):
        text = "😴 Сегодня ещё никто ничего не отметил.\nБудь первым! 💪"
    else:
        lines = ""
        for i, (first_name, username, done_today) in enumerate(leaderboard):
            if done_today == 0:
                continue
            medal = MEDALS[i] if i < len(MEDALS) else f"{i+1}."
            name_display = first_name or username or "Аноним"
            bar = "🟩" * done_today + "⬜" * max(0, 4 - done_today)  # визуальный прогресс-бар
            if username == user.username:
                lines += f"{medal} <b>{name_display}</b> {bar} {done_today}/4 ← ты\n"
            else:
                lines += f"{medal} {name_display} {bar} {done_today}/4\n"

        text = f"📅 <b>Активность сегодня:</b>\n\n{lines}"

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🏆 Топ за всё время", callback_data="menu_top"),
         InlineKeyboardButton("🔙 Меню",             callback_data="menu_main")]
    ])

    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode="HTML", reply_markup=keyboard)
    else:
        await update.message.reply_text(text, parse_mode="HTML", reply_markup=keyboard)


# ============================================================
# /add — добавить свою привычку (ConversationHandler)
# ============================================================
async def add_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Первый шаг — просим написать название привычки."""
    text = (
        "⚡ <b>Добавить свою привычку</b>\n\n"
        "Напиши название привычки одним сообщением.\n"
        "Например: <i>Медитация</i>, <i>Прогулка</i>, <i>Без сладкого</i>\n\n"
        "Или нажми /cancel чтобы отменить."
    )
    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode="HTML")
    else:
        await update.message.reply_text(text, parse_mode="HTML")

    return WAITING_HABIT_NAME


async def receive_habit_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Второй шаг — получаем название и сохраняем."""
    user = update.effective_user
    name = update.message.text.strip()

    if len(name) > 30:
        await update.message.reply_text("Слишком длинное название. Попробуй покороче (до 30 символов).")
        return WAITING_HABIT_NAME

    success = database.add_custom_habit(user.id, name)

    if success:
        await update.message.reply_text(
            f"✅ Привычка <b>«{name}»</b> добавлена!\n\n"
            f"Теперь она появится в списке когда будешь отмечать привычки.",
            parse_mode="HTML",
            reply_markup=main_menu_keyboard()
        )
    else:
        await update.message.reply_text(
            f"Привычка «{name}» уже есть в твоём списке.",
            reply_markup=main_menu_keyboard()
        )

    return ConversationHandler.END


async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Отменено.", reply_markup=main_menu_keyboard())
    return ConversationHandler.END


# ============================================================
# Обработчик кнопок главного меню
# ============================================================
async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    action = query.data

    if action == "menu_done":
        await done_command(update, context)
    elif action == "menu_stats":
        await stats_command(update, context)
    elif action == "menu_top":
        await top_command(update, context)
    elif action == "menu_today":
        await today_command(update, context)
    elif action == "menu_add":
        await add_command(update, context)
    elif action == "menu_main":
        user = query.from_user
        text = (
            f"👋 Привет, {user.first_name}!\n\n"
            f"💪 <b>Трекер привычек</b> — отмечай привычки каждый день,\n"
            f"соревнуйся с друзьями и не теряй streak!\n\n"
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

    # ConversationHandler для добавления привычки
    add_habit_conv = ConversationHandler(
        entry_points=[
            CommandHandler("add", add_command),
        ],
        states={
            WAITING_HABIT_NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_habit_name)
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel_command)],
    )

    # Регистрируем обработчики
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("done",  done_command))
    app.add_handler(CommandHandler("stats", stats_command))
    app.add_handler(CommandHandler("top",   top_command))
    app.add_handler(CommandHandler("today", today_command))
    app.add_handler(add_habit_conv)

    # Кнопки меню
    app.add_handler(CallbackQueryHandler(habit_checkin_callback, pattern=r"^habit_\d+_\d$"))
    app.add_handler(CallbackQueryHandler(menu_callback,          pattern=r"^menu_"))

    logger.info("Бот запущен. Нажмите Ctrl+C для остановки.")
    app.run_polling()


if __name__ == "__main__":
    main()