"""Локальная проверка JWT + auth-redis (blacklist, user_ver). Fail-closed."""

import logging
from dataclasses import dataclass
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.exceptions import RedisError

from core.config import config

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)

BLACKLIST_PREFIX = 'auth:blacklist'
USER_VER_PREFIX = 'auth:user_ver'


@dataclass(frozen=True)
class AuthUser:
    user_id: UUID
    is_superuser: bool = False


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={'WWW-Authenticate': 'Bearer'},
    )


async def optional_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthUser | None:
    """Анонимный режим для публичных чтений. Предъявленный битый токен -> 401."""
    if credentials is None:
        return None

    try:
        payload = jwt.decode(
            credentials.credentials,
            config.JWT_SECRET_KEY,
            algorithms=[config.JWT_ALGORITHM],
        )
    except jwt.PyJWTError as exc:
        raise _unauthorized('Невалидный токен') from exc

    if payload.get('type') != 'access':
        raise _unauthorized('Требуется access-токен')

    jti, sub = payload.get('jti'), payload.get('sub')
    if not jti or not sub:
        raise _unauthorized('Некорректная структура токена')

    redis = request.app.state.auth_redis
    try:
        blacklisted = bool(await redis.exists(f'{BLACKLIST_PREFIX}:{jti}'))
        raw_ver = await redis.get(f'{USER_VER_PREFIX}:{sub}')
    except RedisError as exc:
        logger.warning('Auth-redis недоступен, fail-closed: %s', exc)
        raise _unauthorized('Сервис аутентификации временно недоступен') from exc

    if blacklisted:
        raise _unauthorized('Токен отозван')

    if raw_ver is not None:
        try:
            if int(payload.get('ver', 1)) < int(raw_ver):
                raise _unauthorized('Сессия недействительна: пароль был изменён')
        except (TypeError, ValueError) as exc:
            raise _unauthorized('Некорректная версия токена') from exc

    try:
        user_id = UUID(sub)
    except ValueError as exc:
        raise _unauthorized('Некорректный user_id в токене') from exc

    return AuthUser(user_id=user_id, is_superuser=bool(payload.get('is_superuser', False)))


async def require_user(user: AuthUser | None = Depends(optional_user)) -> AuthUser:
    if user is None:
        raise _unauthorized('Требуется аутентификация')
    return user
