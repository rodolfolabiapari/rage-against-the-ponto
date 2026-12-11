import datetime

import aiosqlite

from ponto_bot.config import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS batidas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo TEXT NOT NULL,
    data TEXT NOT NULL,
    horario_agendado TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pendente',
    criada_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_batidas_data ON batidas(data);
"""


async def init_db():
    async with aiosqlite.connect(config.DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        await db.executescript(SCHEMA)
        await db.commit()


async def criar_agendamento(batidas: list[dict]) -> list[dict]:
    async with aiosqlite.connect(config.DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        for b in batidas:
            cursor = await db.execute(
                "INSERT INTO batidas (tipo, data, horario_agendado, status) VALUES (?, ?, ?, 'pendente')",
                (b["tipo"], b["data"], b["horario_agendado"]),
            )
            b["id"] = cursor.lastrowid
        await db.commit()
    return batidas


async def listar_batidas(data: str) -> list[dict]:
    async with aiosqlite.connect(config.DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM batidas WHERE data = ? ORDER BY horario_agendado",
            (data,),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def tem_agendamento_hoje(data: str) -> bool:
    async with aiosqlite.connect(config.DB_PATH) as db:
        cursor = await db.execute(
            "SELECT 1 FROM batidas WHERE data = ? LIMIT 1", (data,)
        )
        row = await cursor.fetchone()
    return row is not None


async def atualizar_status(batida_id: int, status: str):
    async with aiosqlite.connect(config.DB_PATH) as db:
        await db.execute(
            "UPDATE batidas SET status = ? WHERE id = ?",
            (status, batida_id),
        )
        await db.commit()


async def cancelar_pendentes(data: str) -> list[dict]:
    async with aiosqlite.connect(config.DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM batidas WHERE data = ? AND status = 'pendente'",
            (data,),
        )
        rows = await cursor.fetchall()
        await db.execute(
            "UPDATE batidas SET status = 'cancelada' WHERE data = ? AND status = 'pendente'",
            (data,),
        )
        await db.commit()
    return [dict(r) for r in rows]


async def marcar_vencidas(data: str, hora_atual: str) -> list[dict]:
    async with aiosqlite.connect(config.DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM batidas WHERE data = ? AND status = 'pendente' AND horario_agendado < ?",
            (data, hora_atual),
        )
        rows = await cursor.fetchall()
        if rows:
            ids = tuple(r["id"] for r in rows)
            placeholders = ",".join("?" for _ in ids)
            await db.execute(
                f"UPDATE batidas SET status = 'perdida' WHERE id IN ({placeholders})",
                ids,
            )
            await db.commit()
    return [dict(r) for r in rows]


def hoje() -> str:
    return datetime.date.today().isoformat()


def agora_hhmm() -> str:
    return datetime.datetime.now().strftime("%H:%M")