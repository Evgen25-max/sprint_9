import uuid

import pytest
from conftest import bearer, make_token
from settings import API


@pytest.mark.asyncio
async def test_like_upsert_and_list(client):
    token, sub = make_token()
    film_id = str(uuid.uuid4())

    async with client.put(f'{API}/likes/{film_id}', json={'score': 8}, headers=bearer(token)) as r:
        assert r.status == 200, await r.text()
        data = await r.json()
        assert data['user_id'] == sub
        assert data['score'] == 8

    async with client.put(f'{API}/likes/{film_id}', json={'score': 10}, headers=bearer(token)) as r:
        assert r.status == 200

    async with client.get(f'{API}/likes/me', headers=bearer(token)) as r:
        assert r.status == 200
        items = await r.json()
        assert len(items) == 1
        assert items[0]['score'] == 10


@pytest.mark.asyncio
async def test_like_score_out_of_range(client):
    token, _ = make_token()
    async with client.put(
        f'{API}/likes/{uuid.uuid4()}', json={'score': 11}, headers=bearer(token)
    ) as r:
        assert r.status == 422


@pytest.mark.asyncio
async def test_like_requires_auth(client):
    async with client.put(f'{API}/likes/{uuid.uuid4()}', json={'score': 5}) as r:
        assert r.status == 401


@pytest.mark.asyncio
async def test_like_delete_then_404(client):
    token, _ = make_token()
    film_id = str(uuid.uuid4())
    async with client.put(f'{API}/likes/{film_id}', json={'score': 5}, headers=bearer(token)) as r:
        assert r.status == 200
    async with client.delete(f'{API}/likes/{film_id}', headers=bearer(token)) as r:
        assert r.status == 204
    async with client.delete(f'{API}/likes/{film_id}', headers=bearer(token)) as r:
        assert r.status == 404


@pytest.mark.asyncio
async def test_film_rating_public(client):
    film_id = str(uuid.uuid4())
    for score in (10, 0, 5):
        token, _ = make_token()
        async with client.put(
            f'{API}/likes/{film_id}', json={'score': score}, headers=bearer(token)
        ) as r:
            assert r.status == 200

    async with client.get(f'{API}/films/{film_id}/rating') as r:
        assert r.status == 200
        data = await r.json()
        assert data['votes_count'] == 3
        assert data['likes_count'] == 1
        assert data['dislikes_count'] == 1
        assert data['avg_score'] == 5.0
