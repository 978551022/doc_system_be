from typing import Union, Annotated

from fastapi import APIRouter, Path, Body, Query

from schemas.model import Item

router = APIRouter()


@router.put("/items/{item_id}")
async def update_item(
        *,
        item: Union[Item, None] = None,
        item_id: Annotated[int, Path(title="The ID of the item to get", ge=0, le=1000)],
        rquestbody: Annotated[Item, Body(embed=True)],
        importance: Annotated[int, Body(gt=0)],
        t: Annotated[Union[str, None], Query(alias="t", max_length=50)] = None,
        q: Union[str, None] = Query(default=None, max_length=100),
):
    results = {"item_id": item_id, "item": item, "importance": importance, "rquestbody": rquestbody, "t": t}
    if q:
        results.update({"q": q})
    return results
