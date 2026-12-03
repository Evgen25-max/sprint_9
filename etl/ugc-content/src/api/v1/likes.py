from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from api.deps import get_ugc_service
from core.auth import AuthUser, require_user
from models.schemas import FilmRatingOut, LikeOut, LikeUpsert
from services.ugc import UGCService

router = APIRouter(tags=['Likes'])


@router.put('/likes/{film_id}', response_model=LikeOut, summary='Поставить/изменить оценку')
async def set_like(
    film_id: UUID,
    body: LikeUpsert,
    user: AuthUser = Depends(require_user),
    service: UGCService = Depends(get_ugc_service),
) -> LikeOut:
    return await service.set_like(user.user_id, film_id, body.score)


@router.delete('/likes/{film_id}', status_code=status.HTTP_204_NO_CONTENT, summary='Удалить оценку')
async def delete_like(
    film_id: UUID,
    user: AuthUser = Depends(require_user),
    service: UGCService = Depends(get_ugc_service),
) -> None:
    await service.delete_like(user.user_id, film_id)


@router.get('/likes/me', response_model=list[LikeOut], summary='Мои лайки')
async def my_likes(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: AuthUser = Depends(require_user),
    service: UGCService = Depends(get_ugc_service),
) -> list[LikeOut]:
    return await service.list_likes(user.user_id, page, page_size)


@router.get(
    '/films/{film_id}/rating', response_model=FilmRatingOut, summary='Рейтинг фильма (публично)'
)
async def film_rating(
    film_id: UUID,
    service: UGCService = Depends(get_ugc_service),
) -> FilmRatingOut:
    return await service.film_rating(film_id)
