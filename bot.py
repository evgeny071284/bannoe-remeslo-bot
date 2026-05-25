import asyncio
import random
import re
import os
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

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

def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="💬 Цитата",      callback_data="quote"),
            InlineKeyboardButton(text="😄 Шутка",       callback_data="joke"),
            InlineKeyboardButton(text="💡 Совет",       callback_data="tip"),
        ],
        [
            InlineKeyboardButton(text="📝 Мои заметки", callback_data="notes"),
            InlineKeyboardButton(text="ℹ️ О бане",      callback_data="about"),
            InlineKeyboardButton(text="❓ Помощь",       callback_data="help"),
        ],
        [
            InlineKeyboardButton(text="📅 Записаться",  callback_data="book"),
        ],
    ])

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
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Да, продолжить", callback_data="book_warn:Да"),
            InlineKeyboardButton(text="❌ Нет, отмена",    callback_data="book_warn:Нет"),
        ],
    ])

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
            InlineKeyboardButton(text="👨‍👩‍👧‍👦 5+ чел.",  callback_data="book_count:5+"),
        ],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="book_cancel")],
    ])

def kb_confirm() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data="book_confirm:yes"),
            InlineKeyboardButton(text="❌ Отмена",       callback_data="book_confirm:no"),
        ],
    ])


async def send_confirm(target: Message, data: dict) -> None:
    health_str = "Без ограничений" if data["health"] == "Нет" else "Есть ограничения"
    text = (
        "📋 <b>Проверьте данные записи:</b>\n\n"
        f"🔥 Программа: <b>{data['program']}</b>\n"
        f"🧖 Опыт: <b>{data['experience']}</b>\n"
        f"❤️ Здоровье: <b>{health_str}</b>\n"
        f"📅 Дата: <b>{data['date']}</b>\n"
        f"👥 Кол-во: <b>{data['count']} чел.</b>\n"
        f"📞 Телефон: <b>{data['phone']}</b>\n\n"
        "Всё верно?"
    )
    await target.answer(text, reply_markup=kb_confirm(), parse_mode="HTML")


# ── Команды (регистрируем до FSM-обработчиков, чтобы /команды работали в любом состоянии) ──

@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    name = message.from_user.first_name
    await message.answer(
        f"Привет, {name}! 🔥\n\n"
        "Я — бот банного комплекса «Банное ремесло».\n"
        "Помогу записаться, расскажу о нас и поделюсь банными секретами.\n\n"
        "Выбери что тебя интересует:",
        reply_markup=main_menu()
    )

@dp.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "❌ Запись отменена. Возвращайтесь, когда будете готовы!",
        reply_markup=main_menu()
    )

@dp.message(Command("записаться"))
async def cmd_book(message: Message, state: FSMContext):
    await state.clear()
    await state.set_state(Booking.program)
    await message.answer(
        "📅 <b>Записаться в Банное ремесло</b>\n\nВыберите программу парения:",
        reply_markup=kb_program(),
        parse_mode="HTML"
    )

@dp.message(Command("help"))
async def cmd_help(message: Message):
    text = (
        "📋 <b>Список команд:</b>\n\n"
        "/start — главное меню\n"
        "/записаться — записаться в баню\n"
        "/help — список команд\n"
        "/about — о банном комплексе\n"
        "/quote — банная цитата\n"
        "/joke — банная шутка\n"
        "/tip — полезный совет\n"
        "/note &lt;текст&gt; — сохранить заметку\n"
        "/notes — мои заметки\n"
        "/clear — удалить все заметки\n"
        "/cancel — отменить текущую запись\n\n"
        "Или просто напиши что-нибудь — я отвечу 😊"
    )
    await message.answer(text, parse_mode="HTML")

@dp.message(Command("about"))
async def cmd_about(message: Message):
    await message.answer(
        "🏠 <b>Банное ремесло</b>\n\n"
        "Русская баня в традициях предков.\n"
        "Берёзовые и дубовые веники, купель, ароматный пар.\n\n"
        "📍 Тюмень\n"
        "🌐 bannoe-remeslo.netlify.app\n\n"
        "Для записи — просто напишите нам!",
        parse_mode="HTML"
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
    if uid not in user_notes:
        user_notes[uid] = []
    user_notes[uid].append(text)
    await message.answer(f"✅ Заметка сохранена:\n«{text}»")

@dp.message(Command("notes"))
async def cmd_notes(message: Message):
    uid = message.from_user.id
    notes = user_notes.get(uid, [])
    if not notes:
        await message.answer("У тебя пока нет заметок.\nДобавь через /note <текст>")
        return
    text = "📝 <b>Твои заметки:</b>\n\n"
    for i, note in enumerate(notes, 1):
        text += f"{i}. {note}\n"
    await message.answer(text, parse_mode="HTML")

@dp.message(Command("clear"))
async def cmd_clear(message: Message):
    uid = message.from_user.id
    user_notes[uid] = []
    await message.answer("🗑️ Все заметки удалены.")


# ── FSM: кнопка «Отмена» в клавиатурах записи ────────────────────────────────

@dp.callback_query(F.data == "book_cancel")
async def cb_book_cancel(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.answer("❌ Запись отменена.", reply_markup=main_menu())
    await callback.answer()


# ── FSM: запуск из главного меню ──────────────────────────────────────────────

@dp.callback_query(F.data == "book")
async def cb_book(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(Booking.program)
    await callback.message.answer(
        "📅 <b>Записаться в Банное ремесло</b>\n\nВыберите программу парения:",
        reply_markup=kb_program(),
        parse_mode="HTML"
    )
    await callback.answer()


# ── FSM: шаг 1 — Программа ───────────────────────────────────────────────────

@dp.callback_query(StateFilter(Booking.program), F.data.startswith("book_prog:"))
async def booking_program(callback: CallbackQuery, state: FSMContext):
    await state.update_data(program=callback.data.split(":", 1)[1])
    await state.set_state(Booking.experience)
    await callback.message.answer("Ваш опыт с баней?", reply_markup=kb_experience())
    await callback.answer()

@dp.message(StateFilter(Booking.program), F.text, ~F.text.startswith("/"))
async def booking_program_guard(message: Message):
    await message.answer("Нажмите одну из кнопок ↓", reply_markup=kb_program())


# ── FSM: шаг 2 — Опыт ────────────────────────────────────────────────────────

@dp.callback_query(StateFilter(Booking.experience), F.data.startswith("book_exp:"))
async def booking_experience(callback: CallbackQuery, state: FSMContext):
    await state.update_data(experience=callback.data.split(":", 1)[1])
    await state.set_state(Booking.health)
    await callback.message.answer("Есть ограничения по здоровью?", reply_markup=kb_health())
    await callback.answer()

@dp.message(StateFilter(Booking.experience), F.text, ~F.text.startswith("/"))
async def booking_experience_guard(message: Message):
    await message.answer("Нажмите одну из кнопок ↓", reply_markup=kb_experience())


# ── FSM: шаг 3 — Здоровье ────────────────────────────────────────────────────

@dp.callback_query(StateFilter(Booking.health), F.data.startswith("book_health:"))
async def booking_health(callback: CallbackQuery, state: FSMContext):
    health = callback.data.split(":", 1)[1]
    await state.update_data(health=health)
    if health == "Нет":
        await state.set_state(Booking.date)
        await callback.message.answer("Выберите дату:", reply_markup=kb_date())
    else:
        await state.set_state(Booking.health_warning)
        await callback.message.answer(
            "⚠️ Рекомендуем проконсультироваться с врачом.\n\nПродолжить запись?",
            reply_markup=kb_health_warning()
        )
    await callback.answer()

@dp.message(StateFilter(Booking.health), F.text, ~F.text.startswith("/"))
async def booking_health_guard(message: Message):
    await message.answer("Нажмите одну из кнопок ↓", reply_markup=kb_health())


# ── FSM: шаг 3б — Предупреждение о здоровье ──────────────────────────────────

@dp.callback_query(StateFilter(Booking.health_warning), F.data.startswith("book_warn:"))
async def booking_health_warning(callback: CallbackQuery, state: FSMContext):
    if callback.data.split(":", 1)[1] == "Да":
        await state.set_state(Booking.date)
        await callback.message.answer("Выберите дату:", reply_markup=kb_date())
    else:
        await state.clear()
        await callback.message.answer(
            "❌ Запись отменена. Возвращайтесь, когда будете готовы!",
            reply_markup=main_menu()
        )
    await callback.answer()

@dp.message(StateFilter(Booking.health_warning), F.text, ~F.text.startswith("/"))
async def booking_health_warning_guard(message: Message):
    await message.answer("Нажмите одну из кнопок ↓", reply_markup=kb_health_warning())


# ── FSM: шаг 4 — Дата ────────────────────────────────────────────────────────

@dp.callback_query(StateFilter(Booking.date), F.data.startswith("book_date:"))
async def booking_date(callback: CallbackQuery, state: FSMContext):
    choice = callback.data.split(":", 1)[1]
    if choice == "Другая":
        await state.set_state(Booking.custom_date)
        await callback.message.answer("Напишите удобную дату (например: 15 июня, пятница):")
    else:
        await state.update_data(date=choice)
        await state.set_state(Booking.count)
        await callback.message.answer("Сколько человек?", reply_markup=kb_count())
    await callback.answer()

@dp.message(StateFilter(Booking.date), F.text, ~F.text.startswith("/"))
async def booking_date_guard(message: Message):
    await message.answer("Нажмите одну из кнопок ↓", reply_markup=kb_date())


# ── FSM: шаг 4б — Своя дата (свободный ввод) ─────────────────────────────────

@dp.message(StateFilter(Booking.custom_date), F.text, ~F.text.startswith("/"))
async def booking_custom_date(message: Message, state: FSMContext):
    text = message.text.strip()
    # Дата должна содержать число от 1 до 31
    if not re.search(r'\b([1-9]|[12]\d|3[01])\b', text):
        await message.answer(
            "⚠️ Укажите конкретную дату с числом.\n\n"
            "Например: <b>15 июня</b>, <b>20.07</b>, <b>3 августа, воскресенье</b>",
            parse_mode="HTML"
        )
        return
    await state.update_data(date=text)
    await state.set_state(Booking.count)
    await message.answer("Сколько человек?", reply_markup=kb_count())


# ── FSM: шаг 5 — Количество ──────────────────────────────────────────────────

@dp.callback_query(StateFilter(Booking.count), F.data.startswith("book_count:"))
async def booking_count(callback: CallbackQuery, state: FSMContext):
    await state.update_data(count=callback.data.split(":", 1)[1])
    await state.set_state(Booking.phone)
    await callback.message.answer("Ваш номер телефона:")
    await callback.answer()

@dp.message(StateFilter(Booking.count), F.text, ~F.text.startswith("/"))
async def booking_count_guard(message: Message):
    await message.answer("Нажмите одну из кнопок ↓", reply_markup=kb_count())


# ── FSM: шаг 6 — Телефон (свободный ввод) ────────────────────────────────────

@dp.message(StateFilter(Booking.phone), F.text, ~F.text.startswith("/"))
async def booking_phone(message: Message, state: FSMContext):
    digits = re.sub(r"[\s\-\(\)\+]", "", message.text.strip())
    if not digits.isdigit() or len(digits) not in (10, 11):
        await message.answer(
            "⚠️ Введите корректный номер телефона.\n\n"
            "Например: <b>+7 900 123-45-67</b> или <b>89001234567</b>",
            parse_mode="HTML"
        )
        return
    await state.update_data(phone=message.text.strip())
    await state.set_state(Booking.confirm)
    data = await state.get_data()
    await send_confirm(message, data)


# ── FSM: шаг 7 — Подтверждение ───────────────────────────────────────────────

@dp.callback_query(StateFilter(Booking.confirm), F.data == "book_confirm:yes")
async def booking_confirm_yes(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    await state.clear()
    health_str = "Без ограничений" if data["health"] == "Нет" else "Есть ограничения"
    print(
        f"Новая запись: программа={data['program']}, опыт={data['experience']}, "
        f"здоровье={health_str}, дата={data['date']}, "
        f"кол-во={data['count']}, телефон={data['phone']}"
    )
    await callback.message.answer(
        "✅ Готово! Ждём вас в Банном ремесле! 🔥\n\n"
        "Наш администратор свяжется с вами для подтверждения.",
        reply_markup=main_menu()
    )
    await callback.answer()

@dp.callback_query(StateFilter(Booking.confirm), F.data == "book_confirm:no")
async def booking_confirm_no(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.answer("❌ Запись отменена.", reply_markup=main_menu())
    await callback.answer()

@dp.message(StateFilter(Booking.confirm), F.text, ~F.text.startswith("/"))
async def booking_confirm_guard(message: Message, state: FSMContext):
    data = await state.get_data()
    await message.answer("Нажмите одну из кнопок ↓")
    await send_confirm(message, data)


# ── Callback-кнопки главного меню ────────────────────────────────────────────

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
    uid = callback.from_user.id
    notes = user_notes.get(uid, [])
    if not notes:
        await callback.message.answer("У тебя пока нет заметок.\nДобавь через /note <текст>")
    else:
        text = "📝 <b>Твои заметки:</b>\n\n"
        for i, note in enumerate(notes, 1):
            text += f"{i}. {note}\n"
        await callback.message.answer(text, parse_mode="HTML")
    await callback.answer()

@dp.callback_query(F.data == "about")
async def cb_about(callback: CallbackQuery):
    await callback.message.answer(
        "🏠 <b>Банное ремесло</b>\n\n"
        "Русская баня в традициях предков.\n"
        "Берёзовые и дубовые веники, купель, ароматный пар.\n\n"
        "📍 Тюмень\n"
        "🌐 bannoe-remeslo.netlify.app\n\n"
        "Для записи — просто напишите нам!",
        parse_mode="HTML"
    )
    await callback.answer()

@dp.callback_query(F.data == "help")
async def cb_help(callback: CallbackQuery):
    text = (
        "📋 <b>Список команд:</b>\n\n"
        "/start — главное меню\n"
        "/записаться — записаться в баню\n"
        "/help — список команд\n"
        "/about — о банном комплексе\n"
        "/quote — банная цитата\n"
        "/joke — банная шутка\n"
        "/tip — полезный совет\n"
        "/note &lt;текст&gt; — сохранить заметку\n"
        "/notes — мои заметки\n"
        "/clear — удалить все заметки\n"
        "/cancel — отменить текущую запись"
    )
    await callback.message.answer(text, parse_mode="HTML")
    await callback.answer()


# ── Эхо ──────────────────────────────────────────────────────────────────────

@dp.message(F.text)
async def echo(message: Message):
    await message.answer(
        f"Ты написал: {message.text}\n\n"
        "Если хочешь записаться — нажми /записаться или /start 😊"
    )


# ── Запуск ────────────────────────────────────────────────────────────────────

async def main():
    print("Бот «Банное ремесло» запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
