# Telegram Moderator Bot

Telegram-бот для модерации групп на `aiogram` + `aiosqlite`.

- Система 4 уровней доступа:
  - 1: `mute`, `unmute`, `warn`, `warns`, `snick`, `rnick`, `gnick`, `nlist`
  - 2: уровень 1 + `kick`
  - 3: уровень 2 + `ban`, `unban`
  - 4: владелец чата (автоматически), может назначать уровни

- `/ban [reply|user_id|@username] [причина]`
- `/unban [reply|user_id|@username]`
- `/kick [reply|user_id|@username] [причина]`
- `/mute [reply|user_id|@username] <10m|2h|1d|число_минут> [причина]`
- `/unmute [reply|user_id|@username]`
- `/warn [reply|user_id|@username] [причина]`
- `/warns [reply|user_id|@username]`
- `/snick [reply|user_id|@username] [ник]`
- `/rnick [reply|user_id|@username]`
- `/gnick [reply|user_id|@username]`
- `/nlist`
- `/setlevel [reply|user_id|@username] <0|1|2|3>`
- `/mylevel`
- `/id`
- `/help`

## Стек

- Python 3.11+
- aiogram 3
- aiosqlite

## Запуск

1. Установите Python 3.11+.
2. Установите зависимости:

```bash
pip install -r requirements.txt
```

3. Создайте `.env` из примера:

```bash
copy .env.example .env
```

4. Впишите токен бота в `.env`:

```env
BOT_TOKEN=ваш_токен
```

5. Запустите бота:

```bash
python main.py
```
