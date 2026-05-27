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
- Заметки пользователей — по-прежнему в памяти (словарь `user_notes`)

## Правила
- Токен НИКОГДА не попадает в код — только через .env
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
├── bot.py            — точка входа: FSM, хэндлеры, запуск polling
├── database.py       — работа с SQLite: init_db(), save_application()
├── ai_client.py      — ИИ-слой: ask(), два провайдера с фоллбэком
├── system_prompt.md  — системный промпт персонажа Иваныча
├── bot.db            — файл базы данных (в .gitignore)
└── .env              — BOT_TOKEN, CEREBRAS_API_KEY, OPENROUTER_API_KEY (в .gitignore)
```

### database.py

Две публичные функции:

- `init_db()` — создаёт `bot.db` и таблицу `applications` если их нет. Вызывается один раз при старте бота в `main()`.
- `save_application(user_id, user_name, phone, service, experience, guests, visit_date) -> int` — вставляет строку и возвращает `id` новой записи.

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

    Input -->|/start| Start["🔥 Приветствие с именем"]
    Input -->|/help| Help[📋 Список 9 команд]
    Input -->|/about| About["🏠 О комплексе · Тюмень"]
    Input -->|/quote| Quote["💬 Случайная цитата · 6 вар."]
    Input -->|/joke| Joke["😄 Случайная шутка · 6 вар."]
    Input -->|/tip| Tip["💡 Случайный совет · 6 вар."]
    Input -->|/note| NoteChk{"Текст после\nкоманды есть?"}
    Input -->|/notes| NotesChk{"Заметки\nесть?"}
    Input -->|/clear| Clear["🗑️ Все заметки удалены"]
    Input -->|Свободный текст| AI["🤖 ai_client.ask()"]

    NoteChk -->|Нет| NoteHint["Подсказка: /note ваш текст"]
    NoteChk -->|Да| NoteSave["✅ Сохранено в user_notes[uid]"]

    NotesChk -->|Нет| NoNotes["Нет заметок + подсказка"]
    NotesChk -->|Да| ShowNotes["📝 Нумерованный список"]

    Start --> Menu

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
    FSM -->|Подтверждение| DB[("🗄️ SQLite · bot.db\ntable: applications")]
    DB -->|id заявки| Reply["✅ Записал! Номер заявки: id"]

    subgraph AILayer["🤖 ИИ-слой · ai_client.py"]
        Cerebras["Cerebras\nllama3.1-8b\n(основной)"]
        OpenRouter["OpenRouter\nllama-3.3-70b-instruct:free\n(резерв)"]
        Cerebras -->|ошибка| OpenRouter
    end

    AI --> AILayer
    AILayer -->|ответ Иваныча| UserReply["💬 Ответ пользователю"]
```
