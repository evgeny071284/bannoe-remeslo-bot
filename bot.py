import asyncio
import random
import re
import os
import sys
from datetime import datetime, timedelta
sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup, default_state
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    Message, CallbackQuery, BotCommand,
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton,
)

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from database import (
    init_db, save_application, upsert_user, set_consent,
    get_subscribers, deactivate_user,
    add_notification, get_pending_notifications, mark_sent,
)
from ai_client import ask

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())
scheduler = AsyncIOScheduler()


async def send_pending_notifications() -> None:
    for nid, chat_id, text in get_pending_notifications():
        try:
            await bot.send_message(chat_id, text)
        except Exception as e:
            print(f"[scheduler] ошибка отправки chat_id={chat_id}: {e}")
        mark_sent(nid)

user_notes: dict[int, list[str]] = {}

QUOTES = [
    "🔥 «В бане все равны — и князь, и крестьянин.» — Русская пословица",
    "🌿 «Баня парит, баня правит, баня всё исправит.»",
    "💧 «После бани — как заново родился.»",
    "🪵 «Берёзовый веник — лучший лекарь.»",
    "🌊 «Жар костей не ломит, а душу греет.»",
    "🍯 «Мёд в бане — мёд вдвойне.»",
]

JOKES = [
    "😄 Почему в бане не врут? Там всё и так видно!",
    "😄 — Ты был в хорошей бане? — Да. — А в отличной? — Нет. — Тогда жди нашего приглашения.",
    "😄 Настоящий банщик — это тот, кто после третьего захода в парную ещё и разговаривает.",
    "😄 Баня — это единственное место, где потеть считается признаком хорошего тона.",
    "😄 — Сколько стоит час в бане? — Для тебя — бесценно.",
    "😄 После бани человек начинает верить в переселение душ. Точнее — в перерождение тела.",
]

TIPS = [
    "💡 Перед заходом в парную выпей стакан воды — баня обезвоживает.",
    "💡 Первый заход — короткий, 5–7 минут. Дай телу привыкнуть к жару.",
    "💡 Веник перед использованием замочи в горячей воде на 15 минут — он станет мягче и ароматнее.",
    "💡 После парной — холодный душ или купель. Это закаляет и даёт заряд бодрости.",
    "💡 Лучшее время в бане — 2–3 часа. Не торопись: баня любит спокойствие.",
    "💡 Мёд наносят на кожу в парной — он раскрывает поры и питает кожу.",
]


# ── FSM ──────────────────────────────────────────────────────────────────────

class Booking(StatesGroup):
    program        = State()
    experience     = State()
    health         = State()
    health_warning = State()
    date           = State()
    custom_date    = State()
    count          = State()
    phone          = State()
    confirm        = State()


# ── Клавиатуры ───────────────────────────────────────────────────────────────

def reply_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[
            KeyboardButton(text="📅 Записаться"),
            KeyboardButton(text="ℹ️ О бане"),
            KeyboardButton(text="❓ Помощь"),
        ]],
        resize_keyboard=True,
    )

def kb_consent() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Да, согласен",  callback_data="consent:yes"),
        InlineKeyboardButton(text="❌ Нет, спасибо", callback_data="consent:no"),
    ]])

def kb_about() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="💬 Цитата",    callback_data="quote"),
        InlineKeyboardButton(text="😄 Шутка",     callback_data="joke"),
        InlineKeyboardButton(text="💡 Совет",     callback_data="tip"),
        InlineKeyboardButton(text="📝 Заметки",   callback_data="notes"),
    ]])

def kb_program() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔥 Традиционная", callback_data="book_prog:Традиционная")],
        [InlineKeyboardButton(text="🌿 Тёплая",       callback_data="book_prog:Тёплая")],
        [InlineKeyboardButton(text="💪 Спортивная",   callback_data="book_prog:Спортивная")],
        [InlineKeyboardButton(text="❌ Отмена",        callback_data="book_cancel")],
    ])

def kb_experience() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🆕 Первый раз",        callback_data="book_exp:Первый раз")],
        [InlineKeyboardButton(text="🙂 Бывал раньше",      callback_data="book_exp:Бывал раньше")],
        [InlineKeyboardButton(text="✅ Регулярно посещаю", callback_data="book_exp:Регулярно посещаю")],
        [InlineKeyboardButton(text="🧖 Сам пармастер",     callback_data="book_exp:Сам пармастер")],
        [InlineKeyboardButton(text="❌ Отмена",             callback_data="book_cancel")],
    ])

def kb_health() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Нет",  callback_data="book_health:Нет"),
            InlineKeyboardButton(text="⚠️ Есть", callback_data="book_health:Есть"),
        ],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="book_cancel")],
    ])

def kb_health_warning() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Да, продолжить", callback_data="book_warn:Да"),
        InlineKeyboardButton(text="❌ Нет, отмена",    callback_data="book_warn:Нет"),
    ]])

def kb_date() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📅 Сегодня",    callback_data="book_date:Сегодня"),
            InlineKeyboardButton(text="📅 Завтра",      callback_data="book_date:Завтра"),
        ],
        [
            InlineKeyboardButton(text="📅 Послезавтра", callback_data="book_date:Послезавтра"),
            InlineKeyboardButton(text="✏️ Другая дата", callback_data="book_date:Другая"),
        ],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="book_cancel")],
    ])

def kb_count() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="👤 1–2 чел.", callback_data="book_count:1–2"),
            InlineKeyboardButton(text="👥 3–4 чел.", callback_data="book_count:3–4"),
            InlineKeyboardButton(text="👨‍👩‍👧‍👦 5+ чел.", callback_data="book_count:5+"),
        ],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="book_cancel")],
    ])

def kb_cancel_only() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="❌ Отмена", callback_data="book_cancel"),
    ]])

def kb_confirm() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Подтвердить", callback_data="book_confirm:yes"),
        InlineKeyboardButton(text="❌ Отмена",       callback_data="book_confirm:no"),
    ]])


# ── FSM helpers ───────────────────────────────────────────────────────────────

def confirm_text(data: dict) -> str:
    health_str = "Без ограничений" if data["health"] == "Нет" else "Есть ограничения"
    return (
        "📋 <b>Проверьте данные записи:</b>\n\n"
        f"🔥 Программа: <b>{data['program']}</b>\n"
        f"🧖 Опыт: <b>{data['experience']}</b>\n"
        f"❤️ Здоровье: <b>{health_str}</b>\n"
        f"📅 Дата: <b>{data['date']}</b>\n"
        f"👥 Кол-во: <b>{data['count']} чел.</b>\n"
        f"📞 Телефон: <b>{data['phone']}</b>\n\n"
        "Всё верно?"
    )

async def edit_booking(state: FSMContext, text: str, kb: InlineKeyboardMarkup | None) -> None:
    data = await state.get_data()
    try:
        await bot.edit_message_text(
            chat_id=data["chat_id"],
            message_id=data["msg_id"],
            text=text,
            reply_markup=kb,
            parse_mode="HTML",
        )
    except TelegramBadRequest:
        pass

async def delete_msg(message: Message) -> None:
    try:
        await message.delete()
    except TelegramBadRequest:
        pass


# ── Команды (до FSM-обработчиков — работают в любом состоянии) ───────────────

@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    upsert_user(message.from_user.id, message.from_user.full_name)
    await message.answer(
        f"Привет, {message.from_user.first_name}! 🔥\n\n"
        "Я — бот банного комплекса «Банное ремесло».\n"
        "Помогу записаться, расскажу о нас и поделюсь банными секретами.",
        reply_markup=reply_menu(),
    )
    await message.answer(
        "ℹ️ Этот бот собирает ваши данные (имя, телефон, дата записи) для оказания услуги.\n"
        "Подробности — команда /privacy.\n\n"
        "Хотите получать уведомления о новостях и акциях?",
        reply_markup=kb_consent(),
    )

@dp.message(Command("menu"))
async def cmd_menu(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Выберите раздел:", reply_markup=reply_menu())

@dp.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "❌ Запись отменена. Возвращайтесь, когда будете готовы!",
        reply_markup=reply_menu(),
    )

@dp.callback_query(F.data.in_({"consent:yes", "consent:no"}))
async def cb_consent(callback: CallbackQuery):
    value = 1 if callback.data == "consent:yes" else 0
    set_consent(callback.from_user.id, value)
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer("Спасибо, записал!")
    await callback.message.answer("Спасибо, записал!")

@dp.message(Command("privacy"))
async def cmd_privacy(message: Message):
    await message.answer(
        "🔒 <b>Политика конфиденциальности</b>\n\n"
        "<b>Какие данные мы собираем:</b>\n"
        "• Имя (из вашего профиля Telegram)\n"
        "• Номер телефона (при записи)\n"
        "• Дата и параметры визита\n\n"
        "<b>Зачем:</b> данные используются исключительно для обработки вашей заявки "
        "и связи по вопросам записи.\n\n"
        "<b>Рассылка:</b> с вашего согласия мы можем сообщать о новостях и акциях. "
        "Отписаться можно в любой момент командой /unsubscribe.\n\n"
        "<b>Контакт:</b> по вопросам — напишите нам напрямую через бот или свяжитесь "
        "с администратором банного комплекса «Банное ремесло».",
        parse_mode="HTML",
    )

@dp.message(Command("unsubscribe"))
async def cmd_unsubscribe(message: Message):
    set_consent(message.from_user.id, 0)
    await message.answer("Вы отписались от рассылки. Заявки принимаются по-прежнему.")

@dp.message(Command("broadcast"))
async def cmd_broadcast(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("У вас нет доступа к этой команде.")
        return
    text = message.text.removeprefix("/broadcast").strip()
    if not text:
        await message.answer("Укажите текст: /broadcast <текст>")
        return
    subscribers = get_subscribers()
    sent = blocked = 0
    for chat_id in subscribers:
        try:
            await bot.send_message(chat_id, text)
            sent += 1
        except Exception:
            deactivate_user(chat_id)
            blocked += 1
    await message.answer(f"Рассылка завершена.\nОтправлено: {sent}, заблокировано: {blocked}.")

@dp.message(Command("myid"))
async def cmd_myid(message: Message):
    await message.answer(f"Ваш Telegram ID: `{message.from_user.id}`", parse_mode="Markdown")

@dp.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "📋 <b>Список команд:</b>\n\n"
        "/start — главное меню\n"
        "/menu — показать меню\n"
        "/записаться — записаться в баню\n"
        "/cancel — отменить текущую запись\n"
        "/help — список команд\n"
        "/about — о банном комплексе\n"
        "/quote — банная цитата\n"
        "/joke — банная шутка\n"
        "/tip — полезный совет\n"
        "/note &lt;текст&gt; — сохранить заметку\n"
        "/notes — мои заметки\n"
        "/clear — удалить все заметки\n"
        "/privacy — политика конфиденциальности\n"
        "/unsubscribe — отписаться от рассылки",
        parse_mode="HTML",
    )

@dp.message(Command("about"))
async def cmd_about(message: Message):
    await message.answer(
        "🏠 <b>Банное ремесло</b>\n\n"
        "Русская баня в традициях предков.\n"
        "Берёзовые и дубовые веники, купель, ароматный пар.\n\n"
        "📍 Тюмень\n"
        "🌐 bannoe-remeslo.netlify.app",
        reply_markup=kb_about(),
        parse_mode="HTML",
    )

@dp.message(Command("quote"))
async def cmd_quote(message: Message):
    await message.answer(random.choice(QUOTES))

@dp.message(Command("joke"))
async def cmd_joke(message: Message):
    await message.answer(random.choice(JOKES))

@dp.message(Command("tip"))
async def cmd_tip(message: Message):
    await message.answer(random.choice(TIPS))

@dp.message(Command("note"))
async def cmd_note(message: Message):
    text = message.text.replace("/note", "", 1).strip()
    if not text:
        await message.answer("Напиши текст после команды. Например:\n/note хочу парение с мёдом в субботу")
        return
    uid = message.from_user.id
    user_notes.setdefault(uid, []).append(text)
    await message.answer(f"✅ Заметка сохранена:\n«{text}»")

@dp.message(Command("notes"))
async def cmd_notes(message: Message):
    notes = user_notes.get(message.from_user.id, [])
    if not notes:
        await message.answer("У тебя пока нет заметок.\nДобавь через /note <текст>")
        return
    lines = "\n".join(f"{i}. {n}" for i, n in enumerate(notes, 1))
    await message.answer(f"📝 <b>Твои заметки:</b>\n\n{lines}", parse_mode="HTML")

@dp.message(Command("clear"))
async def cmd_clear(message: Message):
    user_notes[message.from_user.id] = []
    await message.answer("🗑️ Все заметки удалены.")

@dp.message(Command("записаться"))
async def cmd_book_cmd(message: Message, state: FSMContext):
    await _start_booking(message, state)


# ── Reply-кнопки ─────────────────────────────────────────────────────────────

@dp.message(StateFilter(default_state), F.text == "📅 Записаться")
async def reply_book(message: Message, state: FSMContext):
    await _start_booking(message, state)

@dp.message(F.text == "ℹ️ О бане")
async def reply_about(message: Message):
    await message.answer(
        "🏠 <b>Банное ремесло</b>\n\n"
        "Русская баня в традициях предков.\n"
        "Берёзовые и дубовые веники, купель, ароматный пар.\n\n"
        "📍 Тюмень\n"
        "🌐 bannoe-remeslo.netlify.app",
        reply_markup=kb_about(),
        parse_mode="HTML",
    )

@dp.message(F.text == "❓ Помощь")
async def reply_help(message: Message):
    await message.answer(
        "📋 <b>Список команд:</b>\n\n"
        "/start — главное меню\n"
        "/menu — показать меню\n"
        "/записаться — записаться в баню\n"
        "/cancel — отменить текущую запись\n"
        "/help — список команд\n"
        "/about — о банном комплексе\n"
        "/quote, /joke, /tip — цитата, шутка, совет",
        parse_mode="HTML",
    )


# ── Inline callbacks (контент) ────────────────────────────────────────────────

@dp.callback_query(F.data == "quote")
async def cb_quote(callback: CallbackQuery):
    await callback.message.answer(random.choice(QUOTES))
    await callback.answer()

@dp.callback_query(F.data == "joke")
async def cb_joke(callback: CallbackQuery):
    await callback.message.answer(random.choice(JOKES))
    await callback.answer()

@dp.callback_query(F.data == "tip")
async def cb_tip(callback: CallbackQuery):
    await callback.message.answer(random.choice(TIPS))
    await callback.answer()

@dp.callback_query(F.data == "notes")
async def cb_notes(callback: CallbackQuery):
    notes = user_notes.get(callback.from_user.id, [])
    if not notes:
        await callback.message.answer("У тебя пока нет заметок.\nДобавь через /note <текст>")
    else:
        lines = "\n".join(f"{i}. {n}" for i, n in enumerate(notes, 1))
        await callback.message.answer(f"📝 <b>Твои заметки:</b>\n\n{lines}", parse_mode="HTML")
    await callback.answer()


# ── FSM: запуск ──────────────────────────────────────────────────────────────

async def _start_booking(target: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(Booking.program)
    msg = await target.answer(
        "📅 <b>Запись в Банное ремесло</b>\n\n"
        "<b>Шаг 1 из 7 — Программа парения</b>\n\n"
        "Выберите программу:",
        reply_markup=kb_program(),
        parse_mode="HTML",
    )
    await state.update_data(msg_id=msg.message_id, chat_id=msg.chat.id)


# ── FSM: кнопка «Отмена» ─────────────────────────────────────────────────────

@dp.callback_query(F.data == "book_cancel")
async def cb_book_cancel(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Запись отменена.")
    await callback.message.answer("Выберите раздел:", reply_markup=reply_menu())
    await callback.answer()


# ── FSM: шаг 1 — Программа ───────────────────────────────────────────────────

@dp.callback_query(StateFilter(Booking.program), F.data.startswith("book_prog:"))
async def booking_program(callback: CallbackQuery, state: FSMContext):
    await state.update_data(program=callback.data.split(":", 1)[1])
    await state.set_state(Booking.experience)
    await callback.message.edit_text(
        "📅 <b>Запись в Банное ремесло</b>\n\n"
        "<b>Шаг 2 из 7 — Опыт с баней</b>\n\n"
        "Ваш опыт с баней?",
        reply_markup=kb_experience(),
        parse_mode="HTML",
    )
    await callback.answer()

@dp.message(StateFilter(Booking.program), F.text, ~F.text.startswith("/"))
async def booking_program_guard(message: Message, state: FSMContext):
    await delete_msg(message)
    await edit_booking(state,
        "📅 <b>Запись в Банное ремесло</b>\n\n"
        "<b>Шаг 1 из 7 — Программа парения</b>\n\n"
        "⚠️ Нажмите одну из кнопок:\n\nВыберите программу:",
        kb_program(),
    )


# ── FSM: шаг 2 — Опыт ────────────────────────────────────────────────────────

@dp.callback_query(StateFilter(Booking.experience), F.data.startswith("book_exp:"))
async def booking_experience(callback: CallbackQuery, state: FSMContext):
    await state.update_data(experience=callback.data.split(":", 1)[1])
    await state.set_state(Booking.health)
    await callback.message.edit_text(
        "📅 <b>Запись в Банное ремесло</b>\n\n"
        "<b>Шаг 3 из 7 — Здоровье</b>\n\n"
        "Есть ограничения по здоровью?",
        reply_markup=kb_health(),
        parse_mode="HTML",
    )
    await callback.answer()

@dp.message(StateFilter(Booking.experience), F.text, ~F.text.startswith("/"))
async def booking_experience_guard(message: Message, state: FSMContext):
    await delete_msg(message)
    await edit_booking(state,
        "📅 <b>Запись в Банное ремесло</b>\n\n"
        "<b>Шаг 2 из 7 — Опыт с баней</b>\n\n"
        "⚠️ Нажмите одну из кнопок:\n\nВаш опыт с баней?",
        kb_experience(),
    )


# ── FSM: шаг 3 — Здоровье ────────────────────────────────────────────────────

@dp.callback_query(StateFilter(Booking.health), F.data.startswith("book_health:"))
async def booking_health(callback: CallbackQuery, state: FSMContext):
    health = callback.data.split(":", 1)[1]
    await state.update_data(health=health)
    if health == "Нет":
        await state.set_state(Booking.date)
        await callback.message.edit_text(
            "📅 <b>Запись в Банное ремесло</b>\n\n"
            "<b>Шаг 4 из 7 — Дата</b>\n\n"
            "Выберите дату:",
            reply_markup=kb_date(),
            parse_mode="HTML",
        )
    else:
        await state.set_state(Booking.health_warning)
        await callback.message.edit_text(
            "📅 <b>Запись в Банное ремесло</b>\n\n"
            "⚠️ Рекомендуем проконсультироваться с врачом.\n\n"
            "Продолжить запись?",
            reply_markup=kb_health_warning(),
            parse_mode="HTML",
        )
    await callback.answer()

@dp.message(StateFilter(Booking.health), F.text, ~F.text.startswith("/"))
async def booking_health_guard(message: Message, state: FSMContext):
    await delete_msg(message)
    await edit_booking(state,
        "📅 <b>Запись в Банное ремесло</b>\n\n"
        "<b>Шаг 3 из 7 — Здоровье</b>\n\n"
        "⚠️ Нажмите одну из кнопок:\n\nЕсть ограничения по здоровью?",
        kb_health(),
    )


# ── FSM: шаг 3б — Предупреждение ─────────────────────────────────────────────

@dp.callback_query(StateFilter(Booking.health_warning), F.data.startswith("book_warn:"))
async def booking_health_warning(callback: CallbackQuery, state: FSMContext):
    if callback.data.split(":", 1)[1] == "Да":
        await state.set_state(Booking.date)
        await callback.message.edit_text(
            "📅 <b>Запись в Банное ремесло</b>\n\n"
            "<b>Шаг 4 из 7 — Дата</b>\n\n"
            "Выберите дату:",
            reply_markup=kb_date(),
            parse_mode="HTML",
        )
    else:
        await state.clear()
        await callback.message.edit_text("❌ Запись отменена. Возвращайтесь!")
        await callback.message.answer("Выберите раздел:", reply_markup=reply_menu())
    await callback.answer()

@dp.message(StateFilter(Booking.health_warning), F.text, ~F.text.startswith("/"))
async def booking_health_warning_guard(message: Message, state: FSMContext):
    await delete_msg(message)
    await edit_booking(state,
        "📅 <b>Запись в Банное ремесло</b>\n\n"
        "⚠️ Рекомендуем проконсультироваться с врачом.\n\n"
        "⚠️ Нажмите одну из кнопок:\n\nПродолжить запись?",
        kb_health_warning(),
    )


# ── FSM: шаг 4 — Дата ────────────────────────────────────────────────────────

@dp.callback_query(StateFilter(Booking.date), F.data.startswith("book_date:"))
async def booking_date(callback: CallbackQuery, state: FSMContext):
    choice = callback.data.split(":", 1)[1]
    if choice == "Другая":
        await state.set_state(Booking.custom_date)
        await callback.message.edit_text(
            "📅 <b>Запись в Банное ремесло</b>\n\n"
            "<b>Шаг 4 из 7 — Дата</b>\n\n"
            "Напишите удобную дату (например: <b>15 июня</b>, <b>20.07</b>):",
            reply_markup=kb_cancel_only(),
            parse_mode="HTML",
        )
    else:
        await state.update_data(date=choice)
        await state.set_state(Booking.count)
        await callback.message.edit_text(
            "📅 <b>Запись в Банное ремесло</b>\n\n"
            "<b>Шаг 5 из 7 — Количество гостей</b>\n\n"
            "Сколько человек?",
            reply_markup=kb_count(),
            parse_mode="HTML",
        )
    await callback.answer()

@dp.message(StateFilter(Booking.date), F.text, ~F.text.startswith("/"))
async def booking_date_guard(message: Message, state: FSMContext):
    await delete_msg(message)
    await edit_booking(state,
        "📅 <b>Запись в Банное ремесло</b>\n\n"
        "<b>Шаг 4 из 7 — Дата</b>\n\n"
        "⚠️ Нажмите одну из кнопок:\n\nВыберите дату:",
        kb_date(),
    )


# ── FSM: шаг 4б — Своя дата ──────────────────────────────────────────────────

@dp.message(StateFilter(Booking.custom_date), F.text, ~F.text.startswith("/"))
async def booking_custom_date(message: Message, state: FSMContext):
    text = message.text.strip()
    await delete_msg(message)
    if not re.search(r'\b([1-9]|[12]\d|3[01])\b', text):
        await edit_booking(state,
            "📅 <b>Запись в Банное ремесло</b>\n\n"
            "<b>Шаг 4 из 7 — Дата</b>\n\n"
            "⚠️ Укажите конкретную дату с числом.\n"
            "Например: <b>15 июня</b>, <b>20.07</b>, <b>3 августа</b>",
            kb_cancel_only(),
        )
        return
    await state.update_data(date=text)
    await state.set_state(Booking.count)
    await edit_booking(state,
        "📅 <b>Запись в Банное ремесло</b>\n\n"
        "<b>Шаг 5 из 7 — Количество гостей</b>\n\n"
        "Сколько человек?",
        kb_count(),
    )


# ── FSM: шаг 5 — Количество ──────────────────────────────────────────────────

@dp.callback_query(StateFilter(Booking.count), F.data.startswith("book_count:"))
async def booking_count(callback: CallbackQuery, state: FSMContext):
    await state.update_data(count=callback.data.split(":", 1)[1])
    await state.set_state(Booking.phone)
    await callback.message.edit_text(
        "📅 <b>Запись в Банное ремесло</b>\n\n"
        "<b>Шаг 6 из 7 — Телефон</b>\n\n"
        "Ваш номер телефона:",
        reply_markup=kb_cancel_only(),
        parse_mode="HTML",
    )
    await callback.answer()

@dp.message(StateFilter(Booking.count), F.text, ~F.text.startswith("/"))
async def booking_count_guard(message: Message, state: FSMContext):
    await delete_msg(message)
    await edit_booking(state,
        "📅 <b>Запись в Банное ремесло</b>\n\n"
        "<b>Шаг 5 из 7 — Количество гостей</b>\n\n"
        "⚠️ Нажмите одну из кнопок:\n\nСколько человек?",
        kb_count(),
    )


# ── FSM: шаг 6 — Телефон ─────────────────────────────────────────────────────

@dp.message(StateFilter(Booking.phone), F.text, ~F.text.startswith("/"))
async def booking_phone(message: Message, state: FSMContext):
    digits = re.sub(r"[\s\-\(\)\+]", "", message.text.strip())
    await delete_msg(message)
    if not digits.isdigit() or len(digits) not in (10, 11):
        await edit_booking(state,
            "📅 <b>Запись в Банное ремесло</b>\n\n"
            "<b>Шаг 6 из 7 — Телефон</b>\n\n"
            "⚠️ Введите корректный номер телефона.\n"
            "Например: <b>+7 900 123-45-67</b> или <b>89001234567</b>",
            kb_cancel_only(),
        )
        return
    await state.update_data(phone=message.text.strip())
    await state.set_state(Booking.confirm)
    data = await state.get_data()
    await edit_booking(state, confirm_text(data), kb_confirm())


# ── FSM: шаг 7 — Подтверждение ───────────────────────────────────────────────

@dp.callback_query(StateFilter(Booking.confirm), F.data == "book_confirm:yes")
async def booking_confirm_yes(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.clear()
    app_id = save_application(
        user_id=callback.from_user.id,
        user_name=callback.from_user.full_name,
        phone=data["phone"],
        service=data["program"],
        experience=data["experience"],
        guests=data["count"],
        visit_date=data["date"],
    )
    print(
        f"Новая запись #{app_id}: программа={data['program']}, опыт={data['experience']}, "
        f"дата={data['date']}, кол-во={data['count']}, телефон={data['phone']}"
    )
    add_notification(
        chat_id=callback.from_user.id,
        message="🔥 Напоминание: скоро ваша парная у нас! Ждём вас в Банном ремесле.",
        send_at=datetime.now() + timedelta(minutes=2),
    )
    await callback.message.edit_text(
        f"✅ <b>Записал! Номер заявки: {app_id}</b>\n\n"
        "Ждём вас в Банном ремесле! 🔥\n"
        "Администратор свяжется с вами для подтверждения.",
        parse_mode="HTML",
    )
    await callback.message.answer("Выберите раздел:", reply_markup=reply_menu())
    await callback.answer()

@dp.callback_query(StateFilter(Booking.confirm), F.data == "book_confirm:no")
async def booking_confirm_no(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Запись отменена.")
    await callback.message.answer("Выберите раздел:", reply_markup=reply_menu())
    await callback.answer()

@dp.message(StateFilter(Booking.confirm), F.text, ~F.text.startswith("/"))
async def booking_confirm_guard(message: Message, state: FSMContext):
    await delete_msg(message)


# ── ИИ-ответ на свободный текст ──────────────────────────────────────────────

@dp.message(F.text)
async def ai_reply(message: Message):
    import traceback
    print(f"[ai_reply] пришёл текст от {message.from_user.id}: {message.text[:60]!r}")
    thinking = await message.answer("Думаю...")
    try:
        answer, provider = await ask(message.text)
        print(f"[ai_reply] [{provider}] готово, отправляю ответ")
        await thinking.delete()
        await message.answer(answer)
    except RuntimeError as e:
        print(f"[ai_reply] оба провайдера упали: {e}")
        await thinking.delete()
        await message.answer("Не получилось ответить, попробуй через минуту.")
    except Exception as e:
        print(f"[ai_reply] неожиданная ошибка:\n{traceback.format_exc()}")
        await thinking.delete()
        await message.answer("Не получилось ответить, попробуй через минуту.")


# ── Запуск ────────────────────────────────────────────────────────────────────

async def set_commands() -> None:
    await bot.set_my_commands([
        BotCommand(command="start",       description="Главное меню"),
        BotCommand(command="menu",        description="Показать меню"),
        BotCommand(command="cancel",      description="Отменить запись"),
        BotCommand(command="help",        description="Список команд"),
        BotCommand(command="privacy",     description="Политика конфиденциальности"),
        BotCommand(command="unsubscribe", description="Отписаться от рассылки"),
    ])

async def main():
    init_db()
    await set_commands()
    scheduler.add_job(send_pending_notifications, "interval", minutes=1)
    scheduler.start()
    print("Бот «Банное ремесло» запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
