import uuid

import pytest
from conftest import bearer, make_token
from settings import API


async def _create_review(client, token, film_id, text='Отличный фильм'):
    async with client.post(
        f'{API}/films/{film_id}/reviews', json={'text': text}, headers=bearer(token)
    ) as r:
        assert r.status == 201, await r.text()
        return await r.json()


async def _vote(client, token, review_id, value):
    async with client.post(
        f'{API}/reviews/{review_id}/vote', json={'value': value}, headers=bearer(token)
    ) as r:
        assert r.status == 200, await r.text()
        data = await r.json()
        return data['likes_count'], data['dislikes_count']


@pytest.mark.asyncio
async def test_create_review_and_duplicate(client):
    token, _ = make_token()
    film_id = str(uuid.uuid4())
    await _create_review(client, token, film_id)
    async with client.post(
        f'{API}/films/{film_id}/reviews', json={'text': 'ещё раз'}, headers=bearer(token)
    ) as r:
        assert r.status == 409


@pytest.mark.asyncio
async def test_body_user_id_forbidden(client):
    """user_id берётся только из JWT: лишнее поле в теле -> 422."""
    token, _ = make_token()
    async with client.post(
        f'{API}/films/{uuid.uuid4()}/reviews',
        json={'text': 'x', 'user_id': str(uuid.uuid4())},
        headers=bearer(token),
    ) as r:
        assert r.status == 422


@pytest.mark.asyncio
async def test_vote_counters_all_transitions(client):
    """Все переходы голоса: None->+1, +1->+1, +1->-1, -1->None."""
    author, _ = make_token()
    film_id = str(uuid.uuid4())
    review = await _create_review(client, author, film_id)
    review_id = review['id']

    voter_a, _ = make_token()
    voter_b, _ = make_token()

    # первый +1 от A -> 1/0
    assert await _vote(client, voter_a, review_id, 1) == (1, 0)
    # первый +1 от B -> 2/0
    assert await _vote(client, voter_b, review_id, 1) == (2, 0)
    # повторный +1 от A -> 2/0 (идемпотентность, old == new)
    assert await _vote(client, voter_a, review_id, 1) == (2, 0)
    # смена +1 -> -1 у A -> 1/1
    assert await _vote(client, voter_a, review_id, -1) == (1, 1)
    # смена -1 -> +1 у A -> 2/0
    assert await _vote(client, voter_a, review_id, 1) == (2, 0)

    # снятие голоса A -> 1/0
    async with client.delete(f'{API}/reviews/{review_id}/vote', headers=bearer(voter_a)) as r:
        assert r.status == 200, await r.text()
        data = await r.json()
        assert (data['likes_count'], data['dislikes_count']) == (1, 0)

    # повторное снятие -> 404
    async with client.delete(f'{API}/reviews/{review_id}/vote', headers=bearer(voter_a)) as r:
        assert r.status == 404

    # снятие голоса B -> 0/0
    async with client.delete(f'{API}/reviews/{review_id}/vote', headers=bearer(voter_b)) as r:
        assert r.status == 200
        data = await r.json()
        assert (data['likes_count'], data['dislikes_count']) == (0, 0)


@pytest.mark.asyncio
async def test_sorting_by_likes_and_author_score(client):
    film_id = str(uuid.uuid4())
    a_token, _ = make_token()
    b_token, _ = make_token()
    a_review = await _create_review(client, a_token, film_id, 'A')
    await _create_review(client, b_token, film_id, 'B')

    # оценка автора из смежной таблицы likes
    for token, score in ((a_token, 10), (b_token, 2)):
        async with client.put(
            f'{API}/likes/{film_id}', json={'score': score}, headers=bearer(token)
        ) as r:
            assert r.status == 200

    async with client.get(
        f'{API}/films/{film_id}/reviews', params={'sort': 'author_score', 'order': 'desc'}
    ) as r:
        items = (await r.json())['items']
        assert items[0]['text'] == 'A'
        assert items[0]['author_score'] == 10
        assert items[1]['author_score'] == 2

    voter, _ = make_token()
    await _vote(client, voter, a_review['id'], 1)

    async with client.get(
        f'{API}/films/{film_id}/reviews', params={'sort': 'likes_count', 'order': 'desc'}
    ) as r:
        items = (await r.json())['items']
        assert items[0]['likes_count'] == 1
        assert items[0]['text'] == 'A'


@pytest.mark.asyncio
async def test_author_score_null_without_like(client):
    """Автор написал рецензию, но не оценивал фильм -> LEFT JOIN даёт null."""
    token, _ = make_token()
    film_id = str(uuid.uuid4())
    await _create_review(client, token, film_id)
    async with client.get(f'{API}/films/{film_id}/reviews') as r:
        items = (await r.json())['items']
        assert items[0]['author_score'] is None


@pytest.mark.asyncio
async def test_update_and_delete_permissions(client):
    author, _ = make_token()
    stranger, _ = make_token()
    film_id = str(uuid.uuid4())
    review = await _create_review(client, author, film_id)

    async with client.patch(
        f'{API}/reviews/{review["id"]}',
        json={'text': 'чужая правка'},
        headers=bearer(stranger),
    ) as r:
        assert r.status == 403

    async with client.patch(
        f'{API}/reviews/{review["id"]}', json={'text': 'своя правка'}, headers=bearer(author)
    ) as r:
        assert r.status == 200
        assert (await r.json())['text'] == 'своя правка'

    async with client.delete(f'{API}/reviews/{review["id"]}', headers=bearer(author)) as r:
        assert r.status == 204

    async with client.get(f'{API}/films/{film_id}/reviews') as r:
        assert (await r.json())['total'] == 0
