import aiosqlite

CREATE_MUTES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS mutes (
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    until_ts INTEGER NOT NULL,
    reason TEXT,
    created_by INTEGER NOT NULL,
    created_at INTEGER NOT NULL,
    PRIMARY KEY (chat_id, user_id)
);
"""

CREATE_WARNS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS warns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    reason TEXT,
    created_by INTEGER NOT NULL,
    created_at INTEGER NOT NULL
);
"""

CREATE_ACCESS_LEVELS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS access_levels (
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    level INTEGER NOT NULL CHECK(level BETWEEN 1 AND 3),
    assigned_by INTEGER NOT NULL,
    assigned_at INTEGER NOT NULL,
    PRIMARY KEY (chat_id, user_id)
);
"""

CREATE_USER_PROFILES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS user_profiles (
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    username TEXT,
    updated_at INTEGER NOT NULL,
    PRIMARY KEY (chat_id, user_id)
);
"""

CREATE_NICKS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS nicks (
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    nick TEXT NOT NULL,
    updated_by INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    PRIMARY KEY (chat_id, user_id)
);
"""

CREATE_ACTION_LOGS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS action_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    actor_id INTEGER NOT NULL,
    target_id INTEGER NOT NULL,
    action TEXT NOT NULL,
    details TEXT,
    created_at INTEGER NOT NULL
);
"""

CREATE_COINS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS coins (
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    balance INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (chat_id, user_id)
);
"""

CREATE_BONUS_CLAIMS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS bonus_claims (
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    claimed_at INTEGER NOT NULL,
    PRIMARY KEY (chat_id, user_id)
);
"""

async def init_db(db_path: str) -> None:
    async with aiosqlite.connect(db_path) as db:
        await db.execute(CREATE_MUTES_TABLE_SQL)
        await db.execute(CREATE_WARNS_TABLE_SQL)
        await db.execute(CREATE_ACCESS_LEVELS_TABLE_SQL)
        await db.execute(CREATE_USER_PROFILES_TABLE_SQL)
        await db.execute(CREATE_NICKS_TABLE_SQL)
        await db.execute(CREATE_ACTION_LOGS_TABLE_SQL)
        await db.execute(CREATE_COINS_TABLE_SQL)
        await db.execute(CREATE_BONUS_CLAIMS_TABLE_SQL)
        await db.commit()

async def upsert_mute(
    db_path: str,
    chat_id: int,
    user_id: int,
    until_ts: int,
    reason: str | None,
    created_by: int,
    created_at: int,
) -> None:
    sql = """
    INSERT INTO mutes (chat_id, user_id, until_ts, reason, created_by, created_at)
    VALUES (?, ?, ?, ?, ?, ?)
    ON CONFLICT(chat_id, user_id) DO UPDATE SET
        until_ts = excluded.until_ts,
        reason = excluded.reason,
        created_by = excluded.created_by,
        created_at = excluded.created_at;
    """
    async with aiosqlite.connect(db_path) as db:
        await db.execute(sql, (chat_id, user_id, until_ts, reason, created_by, created_at))
        await db.commit()

async def delete_mute(db_path: str, chat_id: int, user_id: int) -> None:
    sql = "DELETE FROM mutes WHERE chat_id = ? AND user_id = ?;"
    async with aiosqlite.connect(db_path) as db:
        await db.execute(sql, (chat_id, user_id))
        await db.commit()

async def get_expired_mutes(db_path: str, now_ts: int) -> list[tuple[int, int]]:
    sql = "SELECT chat_id, user_id FROM mutes WHERE until_ts <= ?;"
    async with aiosqlite.connect(db_path) as db:
        cursor = await db.execute(sql, (now_ts,))
        rows = await cursor.fetchall()
    return [(int(row[0]), int(row[1])) for row in rows]

async def add_warn(
    db_path: str,
    chat_id: int,
    user_id: int,
    reason: str | None,
    created_by: int,
    created_at: int,
) -> None:
    sql = """
    INSERT INTO warns (chat_id, user_id, reason, created_by, created_at)
    VALUES (?, ?, ?, ?, ?);
    """
    async with aiosqlite.connect(db_path) as db:
        await db.execute(sql, (chat_id, user_id, reason, created_by, created_at))
        await db.commit()

async def count_warns(db_path: str, chat_id: int, user_id: int) -> int:
    sql = "SELECT COUNT(*) FROM warns WHERE chat_id = ? AND user_id = ?;"
    async with aiosqlite.connect(db_path) as db:
        cursor = await db.execute(sql, (chat_id, user_id))
        row = await cursor.fetchone()
    return int(row[0]) if row else 0

async def set_access_level(
    db_path: str,
    chat_id: int,
    user_id: int,
    level: int,
    assigned_by: int,
    assigned_at: int,
) -> None:
    sql = """
    INSERT INTO access_levels (chat_id, user_id, level, assigned_by, assigned_at)
    VALUES (?, ?, ?, ?, ?)
    ON CONFLICT(chat_id, user_id) DO UPDATE SET
        level = excluded.level,
        assigned_by = excluded.assigned_by,
        assigned_at = excluded.assigned_at;
    """
    async with aiosqlite.connect(db_path) as db:
        await db.execute(sql, (chat_id, user_id, level, assigned_by, assigned_at))
        await db.commit()

async def remove_access_level(db_path: str, chat_id: int, user_id: int) -> None:
    sql = "DELETE FROM access_levels WHERE chat_id = ? AND user_id = ?;"
    async with aiosqlite.connect(db_path) as db:
        await db.execute(sql, (chat_id, user_id))
        await db.commit()

async def get_access_level(db_path: str, chat_id: int, user_id: int) -> int | None:
    sql = "SELECT level FROM access_levels WHERE chat_id = ? AND user_id = ?;"
    async with aiosqlite.connect(db_path) as db:
        cursor = await db.execute(sql, (chat_id, user_id))
        row = await cursor.fetchone()
    if not row:
        return None
    return int(row[0])

async def upsert_user_profile(
    db_path: str,
    chat_id: int,
    user_id: int,
    username: str | None,
    updated_at: int,
) -> None:
    normalized = username.lower().strip() if username else None
    sql = """
    INSERT INTO user_profiles (chat_id, user_id, username, updated_at)
    VALUES (?, ?, ?, ?)
    ON CONFLICT(chat_id, user_id) DO UPDATE SET
        username = excluded.username,
        updated_at = excluded.updated_at;
    """
    async with aiosqlite.connect(db_path) as db:
        await db.execute(sql, (chat_id, user_id, normalized, updated_at))
        await db.commit()

def _normalize_username(username: str) -> str:
    return username.lower().strip().lstrip("@").rstrip(".,:;!?)]}>\"'")


async def get_user_id_by_username(db_path: str, chat_id: int, username: str) -> int | None:
    normalized = _normalize_username(username)
    sql = """
    SELECT user_id
    FROM user_profiles
    WHERE chat_id = ? AND username = ?
    ORDER BY updated_at DESC
    LIMIT 1;
    """
    async with aiosqlite.connect(db_path) as db:
        cursor = await db.execute(sql, (chat_id, normalized))
        row = await cursor.fetchone()
    if not row:
        return None
    return int(row[0])


async def get_user_id_by_username_global(db_path: str, username: str) -> int | None:
    normalized = _normalize_username(username)
    sql = """
    SELECT user_id
    FROM user_profiles
    WHERE username = ?
    ORDER BY updated_at DESC
    LIMIT 1;
    """
    async with aiosqlite.connect(db_path) as db:
        cursor = await db.execute(sql, (normalized,))
        row = await cursor.fetchone()
    if not row:
        return None
    return int(row[0])

async def get_coins(db_path: str, chat_id: int, user_id: int) -> int:
    sql = "SELECT balance FROM coins WHERE chat_id = ? AND user_id = ?;"
    async with aiosqlite.connect(db_path) as db:
        cursor = await db.execute(sql, (chat_id, user_id))
        row = await cursor.fetchone()
    return int(row[0]) if row else 0

async def add_coins(db_path: str, chat_id: int, user_id: int, amount: int) -> int:
    sql = """
    INSERT INTO coins (chat_id, user_id, balance) VALUES (?, ?, ?)
    ON CONFLICT(chat_id, user_id) DO UPDATE SET balance = balance + excluded.balance;
    """
    async with aiosqlite.connect(db_path) as db:
        await db.execute(sql, (chat_id, user_id, amount))
        await db.commit()
    return await get_coins(db_path, chat_id, user_id)

async def remove_coins(db_path: str, chat_id: int, user_id: int, amount: int) -> int | None:
    current = await get_coins(db_path, chat_id, user_id)
    if current < amount:
        return None
    new_balance = current - amount
    sql = "UPDATE coins SET balance = ? WHERE chat_id = ? AND user_id = ?;"
    async with aiosqlite.connect(db_path) as db:
        await db.execute(sql, (new_balance, chat_id, user_id))
        await db.commit()
    return new_balance

async def transfer_coins(db_path: str, chat_id: int, from_id: int, to_id: int, amount: int) -> tuple[bool, int, int | None]:
    from_balance = await remove_coins(db_path, chat_id, from_id, amount)
    if from_balance is None:
        return False, 0, None
    to_balance = await add_coins(db_path, chat_id, to_id, amount)
    return True, from_balance, to_balance

async def get_username_by_user_id(db_path: str, chat_id: int, user_id: int) -> str | None:
    sql = "SELECT username FROM user_profiles WHERE chat_id = ? AND user_id = ? LIMIT 1;"
    async with aiosqlite.connect(db_path) as db:
        cursor = await db.execute(sql, (chat_id, user_id))
        row = await cursor.fetchone()
    if not row or not row[0]:
        return None
    return str(row[0])

async def set_nick(
    db_path: str,
    chat_id: int,
    user_id: int,
    nick: str,
    updated_by: int,
    updated_at: int,
) -> None:
    sql = """
    INSERT INTO nicks (chat_id, user_id, nick, updated_by, updated_at)
    VALUES (?, ?, ?, ?, ?)
    ON CONFLICT(chat_id, user_id) DO UPDATE SET
        nick = excluded.nick,
        updated_by = excluded.updated_by,
        updated_at = excluded.updated_at;
    """
    async with aiosqlite.connect(db_path) as db:
        await db.execute(sql, (chat_id, user_id, nick, updated_by, updated_at))
        await db.commit()

async def remove_nick(db_path: str, chat_id: int, user_id: int) -> None:
    sql = "DELETE FROM nicks WHERE chat_id = ? AND user_id = ?;"
    async with aiosqlite.connect(db_path) as db:
        await db.execute(sql, (chat_id, user_id))
        await db.commit()

async def get_nick(db_path: str, chat_id: int, user_id: int) -> str | None:
    sql = "SELECT nick FROM nicks WHERE chat_id = ? AND user_id = ? LIMIT 1;"
    async with aiosqlite.connect(db_path) as db:
        cursor = await db.execute(sql, (chat_id, user_id))
        row = await cursor.fetchone()
    if not row:
        return None
    return str(row[0])

async def list_nicks(db_path: str, chat_id: int, limit: int = 100) -> list[tuple[int, str]]:
    sql = """
    SELECT user_id, nick
    FROM nicks
    WHERE chat_id = ?
    ORDER BY updated_at DESC
    LIMIT ?;
    """
    async with aiosqlite.connect(db_path) as db:
        cursor = await db.execute(sql, (chat_id, limit))
        rows = await cursor.fetchall()
    return [(int(row[0]), str(row[1])) for row in rows]

async def add_action_log(
    db_path: str,
    chat_id: int,
    actor_id: int,
    target_id: int,
    action: str,
    details: str | None,
    created_at: int,
) -> None:
    sql = """
    INSERT INTO action_logs (chat_id, actor_id, target_id, action, details, created_at)
    VALUES (?, ?, ?, ?, ?, ?);
    """
    async with aiosqlite.connect(db_path) as db:
        await db.execute(sql, (chat_id, actor_id, target_id, action, details, created_at))
        await db.commit()

async def get_actor_logs(
    db_path: str,
    chat_id: int,
    actor_id: int,
    limit: int = 30,
) -> list[tuple[int, int, int, str, str | None, int]]:
    sql = """
    SELECT id, actor_id, target_id, action, details, created_at
    FROM action_logs
    WHERE chat_id = ? AND actor_id = ?
    ORDER BY id DESC
    LIMIT ?;
    """
    async with aiosqlite.connect(db_path) as db:
        cursor = await db.execute(sql, (chat_id, actor_id, limit))
        rows = await cursor.fetchall()
    return [
        (int(r[0]), int(r[1]), int(r[2]), str(r[3]), str(r[4]) if r[4] is not None else None, int(r[5]))
        for r in rows
    ]

async def get_target_logs(
    db_path: str,
    chat_id: int,
    target_id: int,
    limit: int = 30,
) -> list[tuple[int, int, int, str, str | None, int]]:
    sql = """
    SELECT id, actor_id, target_id, action, details, created_at
    FROM action_logs
    WHERE chat_id = ? AND target_id = ?
    ORDER BY id DESC
    LIMIT ?;
    """
    async with aiosqlite.connect(db_path) as db:
        cursor = await db.execute(sql, (chat_id, target_id, limit))
        rows = await cursor.fetchall()
    return [
        (int(r[0]), int(r[1]), int(r[2]), str(r[3]), str(r[4]) if r[4] is not None else None, int(r[5]))
        for r in rows
    ]

async def get_bonus_claim_ts(db_path: str, chat_id: int, user_id: int) -> int | None:
    sql = "SELECT claimed_at FROM bonus_claims WHERE chat_id = ? AND user_id = ?;"
    async with aiosqlite.connect(db_path) as db:
        cursor = await db.execute(sql, (chat_id, user_id))
        row = await cursor.fetchone()
    return int(row[0]) if row else None

async def set_bonus_claim_ts(db_path: str, chat_id: int, user_id: int, claimed_at: int) -> None:
    sql = """
    INSERT INTO bonus_claims (chat_id, user_id, claimed_at) VALUES (?, ?, ?)
    ON CONFLICT(chat_id, user_id) DO UPDATE SET claimed_at = excluded.claimed_at;
    """
    async with aiosqlite.connect(db_path) as db:
        await db.execute(sql, (chat_id, user_id, claimed_at))
        await db.commit()

async def ensure_user_has_coins(db_path: str, chat_id: int, user_id: int) -> bool:
    sql = "SELECT 1 FROM coins WHERE chat_id = ? AND user_id = ?;"
    async with aiosqlite.connect(db_path) as db:
        cursor = await db.execute(sql, (chat_id, user_id))
        row = await cursor.fetchone()
    if not row:
        await add_coins(db_path, chat_id, user_id, 200)
        return True
    return False


async def get_top_coins(db_path: str, chat_id: int, limit: int = 10) -> list[tuple[int, int]]:
    sql = """
    SELECT user_id, balance
    FROM coins
    WHERE chat_id = ?
    ORDER BY balance DESC, user_id ASC
    LIMIT ?;
    """
    async with aiosqlite.connect(db_path) as db:
        cursor = await db.execute(sql, (chat_id, limit))
        rows = await cursor.fetchall()
    return [(int(row[0]), int(row[1])) for row in rows]