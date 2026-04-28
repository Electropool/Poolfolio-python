import aiosqlite
import json
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "poolfolio.db")

CREATE_TABLES = """
CREATE TABLE IF NOT EXISTS guild_config (
    guild_id TEXT PRIMARY KEY,
    portfolio_channel_id TEXT,
    instruction_message_id TEXT,
    admin_roles TEXT,
    created_at INTEGER DEFAULT (strftime('%s','now')),
    updated_at INTEGER DEFAULT (strftime('%s','now'))
);

CREATE TABLE IF NOT EXISTS fields (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id TEXT NOT NULL,
    label TEXT NOT NULL,
    field_key TEXT NOT NULL,
    required INTEGER NOT NULL DEFAULT 1,
    field_type TEXT NOT NULL DEFAULT 'text',
    field_order INTEGER NOT NULL DEFAULT 0,
    UNIQUE(guild_id, field_key)
);

CREATE TABLE IF NOT EXISTS whitelist_roles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id TEXT NOT NULL,
    role_id TEXT NOT NULL,
    UNIQUE(guild_id, role_id)
);

CREATE TABLE IF NOT EXISTS portfolios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    message_id TEXT,
    data TEXT NOT NULL,
    created_at INTEGER DEFAULT (strftime('%s','now')),
    UNIQUE(guild_id, user_id)
);
"""


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(CREATE_TABLES)
        await db.commit()
    print("[DB] Database initialized.")


# Guild Config
async def get_guild_config(guild_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM guild_config WHERE guild_id = ?", (guild_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def set_guild_config(guild_id: str, channel_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO guild_config (guild_id, portfolio_channel_id, updated_at)
            VALUES (?, ?, strftime('%s','now'))
            ON CONFLICT(guild_id) DO UPDATE SET
                portfolio_channel_id = excluded.portfolio_channel_id,
                updated_at = excluded.updated_at
            """,
            (guild_id, channel_id),
        )
        await db.commit()


async def set_instruction_message_id(guild_id: str, message_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE guild_config SET instruction_message_id = ?, updated_at = strftime('%s','now') WHERE guild_id = ?",
            (message_id, guild_id),
        )
        await db.commit()


async def set_admin_roles(guild_id: str, role_ids: list):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE guild_config SET admin_roles = ?, updated_at = strftime('%s','now') WHERE guild_id = ?",
            (json.dumps(role_ids), guild_id),
        )
        await db.commit()


async def get_admin_roles(guild_id: str):
    config = await get_guild_config(guild_id)
    if config and config.get("admin_roles"):
        return json.loads(config["admin_roles"])
    return []


# Fields
async def get_fields(guild_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM fields WHERE guild_id = ? ORDER BY field_order ASC", (guild_id,)
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]


async def add_field(guild_id: str, label: str, field_key: str, required: bool, field_type: str, field_order: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT OR REPLACE INTO fields (guild_id, label, field_key, required, field_type, field_order)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (guild_id, label, field_key, 1 if required else 0, field_type, field_order),
        )
        await db.commit()


async def remove_field(guild_id: str, field_key: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM fields WHERE guild_id = ? AND field_key = ?", (guild_id, field_key)
        )
        await db.commit()


async def clear_fields(guild_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM fields WHERE guild_id = ?", (guild_id,))
        await db.commit()


# Whitelist Roles
async def get_whitelist_roles(guild_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT role_id FROM whitelist_roles WHERE guild_id = ?", (guild_id,)
        ) as cursor:
            rows = await cursor.fetchall()
            return [r[0] for r in rows]


async def add_whitelist_role(guild_id: str, role_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO whitelist_roles (guild_id, role_id) VALUES (?, ?)",
            (guild_id, role_id),
        )
        await db.commit()


async def remove_whitelist_role(guild_id: str, role_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "DELETE FROM whitelist_roles WHERE guild_id = ? AND role_id = ?", (guild_id, role_id)
        )
        await db.commit()


async def clear_whitelist_roles(guild_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM whitelist_roles WHERE guild_id = ?", (guild_id,))
        await db.commit()


# Portfolios
async def get_portfolio(guild_id: str, user_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM portfolios WHERE guild_id = ? AND user_id = ?", (guild_id, user_id)
        ) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def save_portfolio(guild_id: str, user_id: str, message_id: str, data: dict):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO portfolios (guild_id, user_id, message_id, data)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(guild_id, user_id) DO UPDATE SET
                message_id = excluded.message_id,
                data = excluded.data
            """,
            (guild_id, user_id, message_id, json.dumps(data)),
        )
        await db.commit()
