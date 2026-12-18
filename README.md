# Telegram-бот народного голосования ЭКСПО

Бот для голосования гостей выставки студенческих стартапов (ТЗ v0.2).

## Возможности

- Один голос на Telegram-аккаунт: одна номинация + один проект
- Админ-меню `/admin` (allowlist Telegram ID)
- Управление проектами, CSV-импорт, открытие/закрытие голосования
- Защита от повторного голоса через HMAC-хэш + UNIQUE в БД
- Excel-выгрузка результатов
- Docker Compose: `bot` + PostgreSQL

## Быстрый старт

1. Скопируйте `.env.example` в `.env` и заполните:
   - `BOT_TOKEN` — токен от @BotFather
   - `HMAC_SECRET` — длинная случайная строка
   - `ADMIN_TELEGRAM_IDS` — ваши Telegram ID через запятую
   - `POSTGRES_PASSWORD` — длинный пароль PostgreSQL без символов, требующих URL-кодирования
2. Запуск:

```bash
docker compose up --build -d
```

3. В Telegram: `/start` у гостя, `/admin` у организатора.

Локально без Docker (нужен PostgreSQL и переменные из `.env`):

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
python -m app.main
```

## Админ-сценарий на мероприятии

1. Импортировать/добавить проекты
2. Проверить `/admin` → статистика
3. Открыть голосование
4. Показать QR (`https://t.me/<bot>?start=expo`)
5. Закрыть голосование
6. Выгрузить Excel
7. При необходимости — «Завершить (finished)»

## CSV-импорт

Колонки:

```text
name,short_description,table_number
```

## Тесты

Нужен **Python 3.12+** (рекомендуется 3.12; на 3.14 часть пакетов пока не ставится). В Docker уже Python 3.12:

```bash
docker build -t expo-voting-bot .
docker run --rm expo-voting-bot pytest -q
```

Локально (если есть Python 3.12):

```bash
pip install -r requirements-dev.txt
pytest
```

## Структура

См. каталог `app/` — handlers Telegram, services, database.
