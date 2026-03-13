from dataclasses import field  #
from typing import List, Union, Annotated
from pydantic import validator

from fastapi import APIRouter, Depends
from pydantic.dataclasses import dataclass  #

from conf import config
from conf.config import Settings


def get_settings():
    return Settings()


router = APIRouter(tags=["dataclass"])


@dataclass
class Item:
    name: str
    description: Union[str, None] = None


@dataclass
class Author:
    name: str
    items: List[Item] = field(default_factory=list)  #

    @validator("name")
    def name_must_be_longer_than_three_characters(cls, value):
        if len(value) < 3:
            raise ValueError("Name must be longer than 3 characters")
        return value

    @validator("items")
    def items_must_be_longer_than_one_item(cls, value):
        if len(value) < 1:
            raise ValueError("Items must be longer than one item")
        return value

    def __post_init__(self):
        if not self.name:
            raise ValueError("Name cannot be empty")


# 移除response_model参数，这样可以返回所有字段
@router.post("/authors/{author_id}/items/")
async def create_author_items(author_id: str, items: List[Item],
                              settings: Annotated[config.Settings, Depends(get_settings)]):
    return {"name": author_id, "items": items, "app_name": settings.app_name, "admin_email": settings.admin_email,
            "items_per_user": settings.items_per_user}


@router.get("/authors/", response_model=List[Author])  #
def get_authors():
    return [
        {
            "name": "Breaters",
            "items": [
                {
                    "name": "Island In The Moon",
                    "description": "A place to be playin' and havin' fun",
                },
                {"name": "Holy Buddies"},
            ],
        },
        {
            "name": "System of an Up",
            "items": [
                {
                    "name": "Salt",
                    "description": "The kombucha mushroom people's favorite",
                },
                {"name": "Pad Thai"},
                {
                    "name": "Lonely Night",
                    "description": "The mostests lonliest nightiest of allest",
                },
            ],
        },
    ]
