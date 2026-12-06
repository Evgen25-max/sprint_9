"""Правила пагинации описаны один раз — проверяем их прямо в зависимости."""

import inspect

from api.pagination import PaginationParams


def _default(name: str):
    return inspect.signature(PaginationParams.__init__).parameters[name].default


def test_offset_and_limit():
    p = PaginationParams(page=3, page_size=20)
    assert p.offset == 40
    assert p.limit == 20


def test_first_page_offset_is_zero():
    assert PaginationParams(page=1, page_size=100).offset == 0


def test_defaults():
    assert _default('page').default == 1
    assert _default('page_size').default == 20


def test_bounds():
    assert _default('page').ge == 1
    page_size = _default('page_size')
    assert page_size.ge == 1
    assert page_size.le == 100


def test_descriptions_present():
    assert _default('page').description
    assert _default('page_size').description
