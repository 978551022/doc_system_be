from typing import Any, Union
from fastapi import APIRouter
from fastapi.encoders import jsonable_encoder
from schemas.model import Item, UserOut, UserIn, PlaneItem, CarItem, Items, Item1

router = APIRouter()


@router.get("/items9/{item_id}", response_model=Item, response_model_exclude_unset=True)
async def read_item(item_id: str):
    items = {
        "foo": {"name": "Foo", "price": 50.2},
        "bar": {"name": "Bar", "description": "The bartenders", "price": 62, "tax": 20.2},
        "baz": {"name": "Baz", "description": None, "price": 50.2, "tax": 10.5, "tags": []},
    }
    return items[item_id]


@router.post("/user/", response_model=UserOut)
async def create_user(user: UserIn) -> Any:
    return user


@router.get("/items10/{item_id}", response_model=Union[PlaneItem, CarItem])
async def read_item(item_id: str):
    items = {
        "item1": {"description": "All my friends drive a low rider", "type": "car"},
        "item2": {
            "description": "Music is my aeroplane, it's my aeroplane",
            "type": "plane",
            "size": 5,
        },
    }
    return items[item_id]


@router.get("/items11/", response_model=list[Items])
async def read_items():
    items = [
        {"name": "Foo", "description": "There comes my hero"},
        {"name": "Red", "description": "It's my aeroplane"},
    ]
    return items


@router.patch("/items15/{item_id}", response_model=Item1, response_model_exclude_unset=True)
async def update_item(item_id: str, item: Item1):
    items = {
        "foo": {"name": "Foo", "price": 50.2},
        "bar": {"name": "Bar", "description": "The bartenders", "price": 62, "tax": 20.2},
        "baz": {"name": "Baz", "description": None, "price": 50.2, "tax": 10.5, "tags": []},
    }
    stored_item_data = items[item_id]
    stored_item_model = Item1(**stored_item_data)
    update_data = item.dict(exclude_unset=True)
    updated_item = stored_item_model.copy(update=update_data)
    items[item_id] = jsonable_encoder(updated_item)
    return updated_item
