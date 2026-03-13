from typing import Annotated, Union, Optional

from fastapi import APIRouter, FastAPI, Query, Cookie
from fastapi import Depends, Header, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="", tags=["dependencies"])


async def verify_token(x_token: Annotated[str, Header()]):
    if x_token != "fake-super-secret-token":
        raise HTTPException(status_code=400, detail="X-Token header invalid")


async def verify_key(x_key: Annotated[str, Header()]):
    if x_key != "fake-super-secret-key":
        raise HTTPException(status_code=400, detail="X-Key header invalid")
    return x_key


# 全局依赖项 这里只作用于当前文件


@router.get("/items18/", dependencies=[Depends(verify_token), Depends(verify_key)])
async def read_items():
    '''
    路径操作装饰器依赖项
    '''
    return [{"item": "Foo"}, {"item": "Bar"}]


@router.get("/users1/")
async def read_users():
    return [{"username": "Rick"}, {"username": "Morty"}]


class CommonQueryParams(BaseModel):
    q: Optional[str] = None
    skip: int = 0
    limit: int = 100


fake_items_db = [{"item_name": "Foo"}, {"item_name": "Bar"}, {"item_name": "Baz"}]


@router.get("/items16/")
async def read_items(commons: Annotated[CommonQueryParams, Depends()]):
    responses = {}
    if commons.q:
        responses["q"] = commons.q
    items = fake_items_db[commons.skip:commons.skip + commons.limit]
    responses.update({"items": items})
    return responses


@router.get("/users/")
async def read_users(commons: Annotated[CommonQueryParams, Depends(CommonQueryParams)]):
    return commons


def query_extractor(q: Union[str, None] = None):
    return q


def query_or_cookie_extractor(
        q: Annotated[str, Depends(query_extractor)],
        last_query: Annotated[Union[str, None], Cookie()] = None,
):
    if not q:
        return last_query
    return q


@router.get("/items17/")
async def read_query(
        query_or_default: Annotated[str, Depends(query_or_cookie_extractor)],
):
    return {"q_or_cookie": query_or_default}


def pagination_params(
        page: int = Query(1, ge=1, description="页码"),
        size: int = Query(10, ge=1, le=100, description="每页数量")
):
    return {"page": page, "size": size}


@router.get("/items2/")
async def read_items(pagination: dict = Depends(pagination_params)):
    return pagination
