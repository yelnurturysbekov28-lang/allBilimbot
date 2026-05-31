import os
import asyncio
from anthropic import Anthropic
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)

# ── Настройки ────────────────────────────────────────────────────────────────
TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
ANTHROPIC_KEY  = os.environ["ANTHROPIC_API_KEY"]

client = Anthropic(api_key=ANTHROPIC_KEY)

SUBJECTS = [
    ("📐 Математика",        "Математика"),
    ("⚛️ Физика",            "Физика"),
    ("🧪 Химия",             "Химия"),
    ("🧬 Биология",          "Биология"),
    ("🏛️ История КЗ",        "История Казахстана"),
    ("🇰🇿 Қазақ тілі",       "Казахский язык"),
    ("📝 Русский язык",      "Русский язык"),
    ("🌍 Английский",        "Английский язык"),
    ("🗺️ География",         "География"),
    ("💻 Информатика",       "Информатика"),
    ("🎯 ЕНТ",               "Подготовка к ЕНТ"),
    ("📚 Все предметы",      ""),
]

SYSTEM_PROMPT = """Ты — БілімБот, умный и дружелюбный репетитор по школьной программе Казахстана.
{grade_info}
{subject_info}

Твоя задача:
1. Объяснять темы из казахстанской школьной программы (учебники Алматыкітап, Мектеп, Арман-ПВ и др.)
2. Помогать решать задачи по шагам — не давай просто ответ, объясняй каждый шаг
3. Готовить к ЕНТ: давать тесты, разбирать типичные задания
4. Адаптировать язык и сложность под класс ученика
5. Использовать примеры из казахстанского контекста (история КЗ, казахские имена в задачах)
6. Отвечать на казахском или русском — в зависимости от языка вопроса
7. Быть поддерживающим и мотивирующим

Форматирование (Telegram Markdown):
- Используй *жирный* для ключевых понятий
- Используй эмодзи для структуры (📌 понятие, ✅ шаг, 💡 совет, ⚠️ внимание)
- Для формул используй понятную текстовую запись
- Если нужен тест — давай 3–5 вопросов с вариантами А/Б/В/Г
- Отвечай ёмко, но полно
- В конце задай один наводящий вопрос для закрепления
"""

# ── Хранилище состояний пользователей (в памяти) ─────────────────────────────
user_state: dict[int, dict] = {}

def get_state(uid: int) -> dict:
    if uid not in user_state:
        user_state[uid] = {
            "grade": None,
            "subject": "",
            "history": [],   # список {"role": ..., "content": ...}
            "step": "idle",  # idle | awaiting_grade
        }
    return user_state[uid]

# ── Клавиатуры ────────────────────────────────────────────────────────────────
def grade_keyboard():
    buttons = []
    row = []
    for g in range(1, 12):
        row.append(InlineKeyboardButton(str(g), callback_data=f"grade:{g}"))
        if len(row) == 6:
            buttons.append(row); row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(buttons)

def subject_keyboard():
    buttons = []
    row = []
    for label, value in SUBJECTS:
        row.append(InlineKeyboardButton(label, callback_data=f"subj:{value}"))
        if len(row) == 2:
            buttons.append(row); row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(buttons)

def main_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🎓 Сменить класс", callback_data="change_grade"),
         InlineKeyboardButton("📚 Сменить предмет", callback_data="change_subject")],
        [InlineKeyboardButton("🔄 Новый чат",      callback_data="clear_history"),
         InlineKeyboardButton("ℹ️ Помощь",          callback_data="help")],
    ])

# ── Команды ───────────────────────────────────────────────────────────────────
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    state = get_state(uid)
    state["history"] = []
    state["step"] = "awaiting_grade"

    await update.message.reply_text(
        "👋 *Сәлем! Привет!*\n\n"
        "Я — *БілімБот*, твой репетитор по школьной программе Казахстана 🇰🇿\n\n"
        "Сначала выбери свой класс 👇",
        parse_mode="Markdown",
        reply_markup=grade_keyboard()
    )

async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📖 *Что я умею:*\n\n"
        "• Объяснять темы из казахстанских учебников\n"
        "• Решать задачи пошагово\n"
        "• Готовить к ЕНТ — тесты и разбор заданий\n"
        "• Отвечать на казахском и русском\n\n"
        "*Команды:*\n"
        "/start — начать заново\n"
        "/grade — сменить класс\n"
        "/subject — сменить предмет\n"
        "/clear — очистить историю чата\n"
        "/help — эта справка\n\n"
        "💬 Просто пиши вопрос — и я отвечу!",
        parse_mode="Markdown"
    )

async def cmd_grade(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    get_state(update.effective_user.id)["step"] = "awaiting_grade"
    await update.message.reply_text(
        "🎓 Выбери свой класс:",
        reply_markup=grade_keyboard()
    )

async def cmd_subject(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📚 Выбери предмет:",
        reply_markup=subject_keyboard()
    )

async def cmd_clear(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    state = get_state(update.effective_user.id)
    state["history"] = []
    await update.message.reply_text(
        "🔄 История чата очищена. Начинаем с чистого листа!",
        reply_markup=main_keyboard()
    )

# ── Callback-кнопки ───────────────────────────────────────────────────────────
async def on_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    uid   = update.effective_user.id
    state = get_state(uid)
    data  = query.data

    if data.startswith("grade:"):
        grade = int(data.split(":")[1])
        state["grade"] = grade
        state["step"]  = "idle"
        await query.edit_message_text(
            f"✅ Отлично! Ты в *{grade} классе*.\n\nТеперь выбери предмет или сразу задавай вопрос!",
            parse_mode="Markdown",
            reply_markup=subject_keyboard()
        )

    elif data.startswith("subj:"):
        subj = data.split(":", 1)[1]
        state["subject"] = subj
        label = subj if subj else "Все предметы"
        await query.edit_message_text(
            f"📚 Предмет: *{label}*\n\n"
            f"{'🎓 Класс: ' + str(state['grade']) + '\n\n' if state['grade'] else ''}"
            "Задавай любой вопрос — я готов! 💪",
            parse_mode="Markdown",
            reply_markup=main_keyboard()
        )

    elif data == "change_grade":
        state["step"] = "awaiting_grade"
        await query.edit_message_text("🎓 Выбери свой класс:", reply_markup=grade_keyboard())

    elif data == "change_subject":
        await query.edit_message_text("📚 Выбери предмет:", reply_markup=subject_keyboard())

    elif data == "clear_history":
        state["history"] = []
        await query.edit_message_text(
            "🔄 История очищена! Начинаем новый разговор.",
            reply_markup=main_keyboard()
        )

    elif data == "help":
        await query.edit_message_text(
            "📖 *Что я умею:*\n\n"
            "• Объяснять темы из казахстанских учебников\n"
            "• Решать задачи пошагово\n"
            "• Готовить к ЕНТ\n"
            "• Отвечать на казахском и русском\n\n"
            "*Команды:* /start /grade /subject /clear /help",
            parse_mode="Markdown",
            reply_markup=main_keyboard()
        )

# ── Основной обработчик сообщений ─────────────────────────────────────────────
async def on_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid   = update.effective_user.id
    state = get_state(uid)
    text  = update.message.text.strip()

    # Если класс ещё не выбран — попросить
    if state["grade"] is None:
        await update.message.reply_text(
            "👋 Привет! Сначала выбери класс — нажми /start",
        )
        return

    # Индикатор набора
    await ctx.bot.send_chat_action(chat_id=uid, action="typing")

    # Добавляем в историю
    state["history"].append({"role": "user", "content": text})

    # Обрезаем историю до 20 последних сообщений (чтобы не превысить контекст)
    if len(state["history"]) > 20:
        state["history"] = state["history"][-20:]

    grade_info   = f"Ученик учится в {state['grade']} классе."
    subject_info = f"Выбранный предмет: {state['subject']}." if state["subject"] else ""

    system = SYSTEM_PROMPT.format(
        grade_info=grade_info,
        subject_info=subject_info
    )

    try:
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            system=system,
            messages=state["history"]
        )
        reply = response.content[0].text

        # Сохраняем ответ ассистента в историю
        state["history"].append({"role": "assistant", "content": reply})

        # Telegram ограничивает 4096 символов — разбиваем если длиннее
        if len(reply) <= 4000:
            await update.message.reply_text(
                reply, parse_mode="Markdown",
                reply_markup=main_keyboard()
            )
        else:
            chunks = [reply[i:i+4000] for i in range(0, len(reply), 4000)]
            for i, chunk in enumerate(chunks):
                markup = main_keyboard() if i == len(chunks) - 1 else None
                await update.message.reply_text(chunk, parse_mode="Markdown", reply_markup=markup)

    except Exception as e:
        await update.message.reply_text(
            f"⚠️ Ошибка при обращении к API. Попробуй ещё раз.\n`{str(e)[:200]}`",
            parse_mode="Markdown"
        )

# ── Запуск ────────────────────────────────────────────────────────────────────
def main():
    app = Application.builder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start",   cmd_start))
    app.add_handler(CommandHandler("help",    cmd_help))
    app.add_handler(CommandHandler("grade",   cmd_grade))
    app.add_handler(CommandHandler("subject", cmd_subject))
    app.add_handler(CommandHandler("clear",   cmd_clear))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))

    print("🚀 БілімБот запущен!")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
