# Проект: Telegram-бот «Банное ремесло»

## Контекст
Это проект Telegram-бота для банного комплекса «Банное ремесло».
Бот принимает запросы на запись от клиентов.

Используем библиотеку aiogram (актуальная версия 3.x).
Бот работает локально через polling.
Токен лежит в `.env` под именем `BOT_TOKEN`.

Целевая аудитория: клиенты банного комплекса — хотят записаться, узнать расписание, цены.

## Технологии
- Python 3.x
- aiogram 3.x
- python-dotenv
- sqlite3 (стандартная библиотека) — хранение заявок клиентов в `bot.db`
- openai — клиент для ИИ-провайдеров с OpenAI-совместимым API (Cerebras, OpenRouter)
- apscheduler 3.x (`AsyncIOScheduler`) — планировщик отложенных уведомлений
- Заметки пользователей — по-прежнему в памяти (словарь `user_notes`)

## Правила
- Токен НИКОГДА не попадает в код — только через .env
- `ADMIN_ID` (Telegram ID администратора) хранится в `.env` — используется для защиты команды `/broadcast`
- В этом модуле только локальные коммиты, без push на GitHub
- Все изменения вносить через Claude Code, не вручную

## Сценарий записи (FSM)

Реализован через `aiogram.fsm` (классы `State`, `StatesGroup`, `FSMContext`, хранилище `MemoryStorage`).

**Команда запуска:** `/записаться` или кнопка «📅 Записаться» в главном меню.  
**Прерывание:** `/cancel` в любой момент сбрасывает состояние и возвращает главное меню.

**Шаги сценария:**
1. Программа парения — inline-кнопки (Традиционная / Тёплая / Спортивная)
2. Опыт с баней — inline-кнопки (4 варианта)
3. Ограничения по здоровью — если «Есть», предупреждение с выбором продолжить/отменить
4. Дата — inline-кнопки + свободный ввод «Другая дата» (валидация: обязательно число 1–31)
5. Количество человек — inline-кнопки (1–2 / 3–4 / 5+)
6. Телефон — свободный ввод (валидация: только цифры, 10–11 знаков)
7. Подтверждение — сводка всех данных, кнопки «Подтвердить» / «Отмена»

После подтверждения запись сохраняется в SQLite (`bot.db`, таблица `applications`). Клиенту отправляется: `«Записал! Номер заявки: [id]»`. В консоль выводится строка с номером заявки и её данными.

Во всех шагах с inline-кнопками: если пользователь пишет текст — бот просит нажать кнопку и повторно показывает клавиатуру. Команды (начинаются с `/`) всегда проходят к своим обработчикам.

```mermaid
flowchart TD
    Start([/записаться]) --> AskProgram[Выберите программу парения]
    AskProgram --> Prog{Программа}
    Prog -->|Традиционная| AskExp[Ваш опыт с баней?]
    Prog -->|Тёплая| AskExp
    Prog -->|Спортивная| AskExp
    AskExp --> Exp{Опыт}
    Exp -->|Первый раз| AskHealth[Есть ограничения по здоровью?]
    Exp -->|Бывал раньше| AskHealth
    Exp -->|Регулярно посещаю| AskHealth
    Exp -->|Сам пармастер| AskHealth
    AskHealth --> Health{Здоровье}
    Health -->|Нет| AskDate[Выберите дату]
    Health -->|Есть| Warn[Рекомендуем проконсультироваться с врачом.\nПродолжить запись?]
    Warn --> WarnChoice{Продолжить?}
    WarnChoice -->|Да| AskDate
    WarnChoice -->|Нет| Cancel([Запись отменена])
    AskDate --> Date{Дата}
    Date -->|Сегодня| AskCount[Сколько человек?]
    Date -->|Завтра| AskCount
    Date -->|Послезавтра| AskCount
    Date -->|Другая дата| AskCustomDate[Напишите удобную дату]
    AskCustomDate --> AskCount
    AskCount --> Count{Кол-во}
    Count -->|1–2| AskPhone[Ваш номер телефона]
    Count -->|3–4| AskPhone
    Count -->|5+| AskPhone
    AskPhone --> Confirm[Проверьте данные:\nпрограмма, опыт, дата, кол-во, телефон]
    Confirm --> Decision{Подтверждаете?}
    Decision -->|Подтвердить| Save[Сохранить в SQLite\nПолучить id заявки]
    Decision -->|Отмена| Cancel
    Save --> End([Записал! Номер заявки: id 🔥])
```

## Структура файлов

```
bannoe-remeslo-bot/
├── bot.py            — точка входа: FSM, хэндлеры, планировщик, запуск polling
├── database.py       — работа с SQLite: все таблицы и функции
├── ai_client.py      — ИИ-слой: ask(), два провайдера с фоллбэком
├── system_prompt.md  — системный промпт персонажа Иваныча
├── bot.db            — файл базы данных (в .gitignore)
└── .env              — BOT_TOKEN, CEREBRAS_API_KEY, OPENROUTER_API_KEY, ADMIN_ID (в .gitignore)
```

### database.py

Публичные функции:

- `init_db()` — создаёт `bot.db` и все три таблицы если их нет. Вызывается один раз при старте в `main()`.
- `save_application(user_id, user_name, phone, service, experience, guests, visit_date) -> int` — вставляет заявку, возвращает `id`.
- `upsert_user(chat_id, user_name)` — INSERT OR UPDATE в таблицу `users`. Вызывается при каждом `/start`.
- `set_consent(chat_id, value)` — обновляет поле `consent` (0 или 1).
- `get_subscribers() -> list[int]` — возвращает `chat_id` пользователей с `consent=1` и `is_active=1`.
- `deactivate_user(chat_id)` — ставит `is_active=0` (вызывается если Telegram вернул ошибку при рассылке).
- `add_notification(chat_id, message, send_at)` — добавляет отложенное уведомление.
- `get_pending_notifications() -> list[tuple]` — возвращает `(id, chat_id, message)` где `sent=0` и `send_at <= сейчас`.
- `mark_sent(id)` — помечает уведомление как отправленное.

### Таблица `applications`

| Поле | Тип | Описание |
|---|---|---|
| `id` | INTEGER PK AUTOINCREMENT | Номер заявки |
| `user_id` | INTEGER | Telegram ID пользователя |
| `user_name` | TEXT | Имя клиента (full_name из Telegram) |
| `phone` | TEXT | Номер телефона |
| `service` | TEXT | Программа парения |
| `experience` | TEXT | Уровень опыта с баней |
| `guests` | TEXT | Количество гостей (1–2 / 3–4 / 5+) |
| `visit_date` | TEXT | Дата визита |
| `created_at` | TEXT | Время создания записи (datetime localtime) |

### Таблица `users`

| Поле | Тип | Описание |
|---|---|---|
| `chat_id` | INTEGER PK | Telegram chat ID |
| `user_name` | TEXT | Имя пользователя (full_name) |
| `joined_at` | TEXT | Дата первого `/start` |
| `is_active` | INTEGER | 1 — активен, 0 — заблокировал бота |
| `consent` | INTEGER | 1 — согласен на рассылку, 0 — нет |

### Таблица `scheduled_notifications`

| Поле | Тип | Описание |
|---|---|---|
| `id` | INTEGER PK AUTOINCREMENT | ID уведомления |
| `chat_id` | INTEGER | Кому отправить |
| `message` | TEXT | Текст сообщения |
| `send_at` | TEXT | Время отправки (`YYYY-MM-DD HH:MM:SS`) |
| `sent` | INTEGER | 0 — ожидает, 1 — отправлено |

## Система уведомлений и рассылок

Пятый слой архитектуры. Реализован в `database.py` (таблицы и функции) и `bot.py` (планировщик, команды).

### Сбор согласия при /start

При каждом `/start` бот:
1. Сохраняет/обновляет пользователя в таблице `users` через `upsert_user()`.
2. Отправляет второе сообщение с информацией о сборе данных и inline-кнопками «Да, согласен» / «Нет, спасибо».
3. По нажатию обновляет `consent` через `set_consent()`.

### Команды

| Команда | Доступ | Описание |
|---|---|---|
| `/privacy` | все | Текст политики конфиденциальности |
| `/unsubscribe` | все | Устанавливает `consent=0`, подтверждает отписку |
| `/broadcast <текст>` | только `ADMIN_ID` | Рассылает текст всем с `consent=1` и `is_active=1`; при ошибке Telegram ставит `is_active=0`; в конце отчёт «Отправлено: N, заблокировано: M» |
| `/myid` | все | Возвращает Telegram ID пользователя _(временная, удалить после теста)_ |

### Планировщик (apscheduler)

`AsyncIOScheduler` стартует в `main()` вместе с polling. Каждую минуту выполняет `send_pending_notifications()`:
- Читает `get_pending_notifications()` — строки где `sent=0` и `send_at <= сейчас`.
- Отправляет каждое сообщение через `bot.send_message()`.
- Помечает `mark_sent(id)` вне зависимости от результата (ошибки логируются).

### Отложенные напоминания после записи

После подтверждения заявки (FSM шаг 7) автоматически создаётся уведомление через `add_notification()`. В тестовом режиме — через **2 минуты** с текстом «Напоминание: скоро ваша парная у нас!». В продакшне заменить на «за день» и «за час» до визита.

## ИИ-слой

Реализован в `ai_client.py`. Подключается только к свободному тексту — команды и кнопки ИИ не видят.

**Маршрутизация:**
- Команды (`/start`, `/help` и др.) и нажатия кнопок → обычные хэндлеры aiogram
- Любой свободный текст вне FSM-сценария → `ask()` в `ai_client.py` → ответ Иваныча

**Провайдеры (приоритет по порядку):**

| # | Провайдер | Модель | Ключ в .env |
|---|---|---|---|
| 1 | Cerebras (основной) | `llama3.1-8b` | `CEREBRAS_API_KEY` |
| 2 | OpenRouter (резервный) | `meta-llama/llama-3.3-70b-instruct:free` | `OPENROUTER_API_KEY` |

**Логика фоллбэка:** если Cerebras вернул ошибку API (403, 429, таймаут и др.) — автоматически пробуем OpenRouter. Если оба упали — пользователь получает: «Не получилось ответить, попробуй через минуту».

**Системный промпт** хранится в `system_prompt.md` и читается один раз при старте. Описывает персонажа Иваныча: характер, режим бани, научные факты, ограничения.

**Логирование в консоль:**
```
[ai_reply] пришёл текст от 123456789: 'Как правильно париться?'
[AI] → Cerebras: 'Как правильно париться?'
[Cerebras] ✓ ответ получен
[ai_reply] [Cerebras] готово, отправляю ответ
```

## Архитектура

# Схема бота «Банное ремесло»

```mermaid
flowchart TD
    User([👤 Пользователь]) --> Input{Тип ввода}
    Admin([👤 Администратор]) -->|/broadcast текст| Broadcast["📢 Рассылка\n(только ADMIN_ID)"]

    Input -->|/start| Start["🔥 Приветствие + запрос согласия"]
    Input -->|/help| Help[📋 Список команд]
    Input -->|/about| About["🏠 О комплексе · Тюмень"]
    Input -->|/quote| Quote["💬 Случайная цитата · 6 вар."]
    Input -->|/joke| Joke["😄 Случайная шутка · 6 вар."]
    Input -->|/tip| Tip["💡 Случайный совет · 6 вар."]
    Input -->|/note| NoteChk{"Текст после\nкоманды есть?"}
    Input -->|/notes| NotesChk{"Заметки\nесть?"}
    Input -->|/clear| Clear["🗑️ Все заметки удалены"]
    Input -->|/privacy| Privacy["🔒 Политика конфид."]
    Input -->|/unsubscribe| Unsub["❌ consent=0"]
    Input -->|/myid| MyId["🪪 Telegram ID\n(временная)"]
    Input -->|Свободный текст| AI["🤖 ai_client.ask()"]

    NoteChk -->|Нет| NoteHint["Подсказка: /note ваш текст"]
    NoteChk -->|Да| NoteSave["✅ Сохранено в user_notes[uid]"]

    NotesChk -->|Нет| NoNotes["Нет заметок + подсказка"]
    NotesChk -->|Да| ShowNotes["📝 Нумерованный список"]

    Start --> Menu
    Start --> ConsentMsg["ℹ️ Сбор данных · /privacy\nДа, согласен / Нет, спасибо"]
    ConsentMsg -->|ответ| UsersDB[("👥 SQLite · users\nchat_id, consent, is_active")]

    subgraph Menu["📱 Inline-меню 2×3"]
        BQ["💬 Цитата"] & BJ["😄 Шутка"] & BT["💡 Совет"]
        BN["📝 Заметки"] & BA["ℹ️ О бане"] & BH["❓ Помощь"]
    end

    BQ -->|"callback: quote"| Quote
    BJ -->|"callback: joke"| Joke
    BT -->|"callback: tip"| Tip
    BN -->|"callback: notes"| NotesChk
    BA -->|"callback: about"| About
    BH -->|"callback: help"| Help

    Input -->|/записаться| FSM["📅 FSM-сценарий записи\n7 шагов"]
    FSM -->|Подтверждение| AppDB[("🗄️ SQLite · applications")]
    AppDB -->|id заявки| Reply["✅ Записал! Номер заявки: id"]
    FSM -->|+2 мин| NotifDB[("⏰ SQLite · scheduled_notifications\nsent=0")]

    subgraph Scheduler["⏱️ APScheduler · каждую минуту"]
        Job["send_pending_notifications()"]
    end

    NotifDB -->|pending| Scheduler
    Scheduler -->|send_message| User
    Scheduler -->|ошибка Telegram| UsersDB

    Broadcast --> UsersDB
    UsersDB -->|consent=1 is_active=1| BroadcastSend["📨 bot.send_message × N"]
    BroadcastSend -->|ошибка| UsersDB
    BroadcastSend -->|отчёт| Admin

    subgraph AILayer["🤖 ИИ-слой · ai_client.py"]
        Cerebras["Cerebras\nllama3.1-8b\n(основной)"]
        OpenRouter["OpenRouter\nllama-3.3-70b-instruct:free\n(резерв)"]
        Cerebras -->|ошибка| OpenRouter
    end

    AI --> AILayer
    AILayer -->|ответ Иваныча| UserReply["💬 Ответ пользователю"]
```

## Оплата

**Статус:** реальный приём оплаты отложен до оформления статуса самозанятого.

**Планируемый провайдер:** ЮKassa — поддерживает самозанятых, интегрируется с Telegram Payments.

### Стратегия для России 2026

| Вариант | Описание | Когда использовать |
|---|---|---|
| **Основной** | Telegram Payments с токеном ЮKassa | Стандартная интеграция через aiogram |
| **Запасной** | Внешняя ссылка на страницу оплаты ЮKassa | При ограничениях Telegram на платёжные провайдеры |

Запасной вариант устойчивее: бот отправляет пользователю ссылку на hosted-страницу ЮKassa, оплата происходит вне Telegram.

### Технические нюансы

- Цены передаются в **копейках**: рублей × 100 (например, 3000 ₽ → `300000`).
- Оплата за физические услуги (баня) — через обычного провайдера. **Telegram Stars не нужны** — они предназначены для цифровых товаров и контента внутри Telegram.
- Токен ЮKassa хранить в `.env` под именем `YUKASSA_TOKEN` (не добавлять в код).
