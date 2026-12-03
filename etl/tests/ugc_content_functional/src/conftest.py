import time
import uuid

import aiohttp
import asyncpg
import jwt
import pytest_asyncio
from settings import (
    JWT_SECRET_KEY,
    PG_DB,
    PG_HOST,
    PG_PASSWORD,
    PG_PORT,
    PG_SCHEMA,
    PG_USER,
)


def make_token(sub: str | None = None, is_superuser: bool = False) -> tuple[str, str]:
    sub = sub or str(uuid.uuid4())
    payload = {
        'sub': sub,
        'jti': str(uuid.uuid4()),
        'type': 'access',
        'is_superuser': is_superuser,
        'ver': 1,
        'iat': int(time.time()),
        'exp': int(time.time()) + 3600,
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm='HS256'), sub


def bearer(token: str) -> dict[str, str]:
    return {'Authorization': f'Bearer {token}'}


@pytest_asyncio.fixture
async def client():
    async with aiohttp.ClientSession() as session:
        yield session


@pytest_asyncio.fixture(autouse=True)
async def clean_db():
    conn = await asyncpg.connect(
        host=PG_HOST, port=PG_PORT, user=PG_USER, password=PG_PASSWORD, database=PG_DB
    )
    await conn.execute(
        f'TRUNCATE TABLE {PG_SCHEMA}.review_votes, {PG_SCHEMA}.reviews, '
        f'{PG_SCHEMA}.likes, {PG_SCHEMA}.bookmarks RESTART IDENTITY CASCADE'
    )
    await conn.close()
    yield
