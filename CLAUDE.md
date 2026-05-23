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
- Хранение данных: пока в памяти (словари Python), база данных — следующие уроки

## Правила
- Токен НИКОГДА не попадает в код — только через .env
- В этом модуле только локальные коммиты, без push на GitHub
- Все изменения вносить через Claude Code, не вручную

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
    Input -->|Любой текст| Echo["Эхо + подсказка /start"]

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
```
