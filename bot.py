import asyncio
import random
import os
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Хранение заметок (словарь: user_id -> список заметок)
user_notes: dict[int, list[str]] = {}

# Контент для генераторов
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

# Главное меню (inline-кнопки)
def main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="💬 Цитата", callback_data="quote"),
            InlineKeyboardButton(text="😄 Шутка", callback_data="joke"),
            InlineKeyboardButton(text="💡 Совет", callback_data="tip"),
        ],
        [
            InlineKeyboardButton(text="📝 Мои заметки", callback_data="notes"),
            InlineKeyboardButton(text="ℹ️ О бане", callback_data="about"),
            InlineKeyboardButton(text="❓ Помощь", callback_data="help"),
        ],
    ])

# /start
@dp.message(CommandStart())
async def cmd_start(message: Message):
    name = message.from_user.first_name
    await message.answer(
        f"Привет, {name}! 🔥\n\n"
        "Я — бот банного комплекса «Банное ремесло».\n"
        "Помогу записаться, расскажу о нас и поделюсь банными секретами.\n\n"
        "Выбери что тебя интересует:",
        reply_markup=main_menu()
    )

# /help
@dp.message(Command("help"))
async def cmd_help(message: Message):
    text = (
        "📋 <b>Список команд:</b>\n\n"
        "/start — главное меню\n"
        "/help — список команд\n"
        "/about — о банном комплексе\n"
        "/quote — банная цитата\n"
        "/joke — банная шутка\n"
        "/tip — полезный совет\n"
        "/note &lt;текст&gt; — сохранить заметку\n"
        "/notes — мои заметки\n"
        "/clear — удалить все заметки\n\n"
        "Или просто напиши что-нибудь — я отвечу 😊"
    )
    await message.answer(text, parse_mode="HTML")

# /about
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

# /quote
@dp.message(Command("quote"))
async def cmd_quote(message: Message):
    await message.answer(random.choice(QUOTES))

# /joke
@dp.message(Command("joke"))
async def cmd_joke(message: Message):
    await message.answer(random.choice(JOKES))

# /tip
@dp.message(Command("tip"))
async def cmd_tip(message: Message):
    await message.answer(random.choice(TIPS))

# /note <текст>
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

# /notes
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

# /clear
@dp.message(Command("clear"))
async def cmd_clear(message: Message):
    uid = message.from_user.id
    user_notes[uid] = []
    await message.answer("🗑️ Все заметки удалены.")

# Эхо — любое текстовое сообщение
@dp.message(F.text)
async def echo(message: Message):
    await message.answer(f"Ты написал: {message.text}\n\nЕсли хочешь записаться — напиши нам напрямую или нажми /start 😊")

# Обработка inline-кнопок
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
        "/help — список команд\n"
        "/about — о банном комплексе\n"
        "/quote — банная цитата\n"
        "/joke — банная шутка\n"
        "/tip — полезный совет\n"
        "/note &lt;текст&gt; — сохранить заметку\n"
        "/notes — мои заметки\n"
        "/clear — удалить все заметки"
    )
    await callback.message.answer(text, parse_mode="HTML")
    await callback.answer()

# Запуск
async def main():
    print("Бот «Банное ремесло» запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
