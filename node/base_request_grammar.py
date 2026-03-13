import json
from typing import Union, Annotated

from fastapi import APIRouter, Request, Query, HTTPException
from fastapi.encoders import jsonable_encoder
from schemas.model import Item, FilterParams, Items

router = APIRouter()


@router.post("/items12/", deprecated=True)
async def create_item(item: Item):
    return item


@router.get("/")
async def root():
    return {"message": "Hello World wushibo"}


@router.get("/args/{name}/{age}")
def args_1(name: str, age: int):
    return {"message": "Hello " + name + " " + str(age)}


@router.get("/query")
def query_1(page: str, limit: int):
    return {"page": page, "limit": limit}


@router.get("/items/{item_id}")
async def read_item(item_id: str, q: Union[str, None] = None, short: bool = False):
    item = {"item_id": item_id}
    if q:
        item.update({"q": q})
    if not short:
        item.update(
            {"description": "This is an amazing item that has a long description"}
        )
    else:
        item.update({"short": short})
    return item


@router.get("/items/{item_id}/")
async def read_user_item(
        item_id: str, needy: str, skip: int = 0, limit: Union[int, None] = None
):
    item = {"item_id": item_id, "needy": needy, "skip": skip, "limit": limit}
    return item


@router.post("/items/")
async def create_item(item: Item):
    item_dict = item.dict()
    if item.tax:
        price_with_tax = item.price + item.tax
        item_dict.update({"price_with_tax": price_with_tax})
    return item_dict


@router.get("/router")
def read_main(request: Request):
    return {"message": "Hello World", "root_path": request.scope.get("root_path")}


@router.get("/item1/")
async def read_item(
    limit: Annotated[int, Query(gt=0, le=100)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
    order_by: Annotated[str, Query()] = "created_at",
    tags: Annotated[list[str], Query()] = [],
    description: Annotated[Union[str, None], Query(max_length=100)] = None
):
    return {
        "limit": limit,
        "offset": offset,
        "order_by": order_by,
        "tags": tags,
        "description": description
    }


@router.put("/items4/{item_id}")
async def update_item(item_id: int, filterparams: FilterParams):
    results = {"item_id": item_id, "filterparams": filterparams}
    return results


@router.get("/items13/{item_id}",
            tags=["rasie StarletteHTTPException"],
            summary="test StarletteHTTPException",
            response_description="成功捕获异常")
async def read_item(item_id: int):
    """
    Get interface raise HttpException
    - item_id:请求参数
    - tags: 接口标签
    """
    if item_id == 3:
        raise HTTPException(status_code=418, detail="Nope! I don't like 3.")
    return {"item_id": item_id}


@router.put("/items14/{id}")
def update_item(id: str, item: Items):
    json_compatible_item_data = jsonable_encoder(item)
    json_compatible_item_data["id"] = id
    return json.dumps(json_compatible_item_data, ensure_ascii=False)
