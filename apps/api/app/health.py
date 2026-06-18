import redis.asyncio as aioredis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.config import settings


async def check_postgres(engine: AsyncEngine) -> tuple[bool, str]:
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True, "ok"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


async def check_redis() -> tuple[bool, str]:
    client = aioredis.from_url(settings.redis_url, decode_responses=True)
    try:
        pong = await client.ping()
        return (True, "ok") if pong else (False, "no pong")
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)
    finally:
        await client.aclose()
