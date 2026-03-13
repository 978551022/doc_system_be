from typing import Annotated, List, Union
from fastapi import APIRouter, Query

router = APIRouter()


@router.get("/item/")
async def read_items(q: List[str] = Query([], 
                title="Query string",
                deprecated=True,
                alias="alias",
                description="Query string for the items search in the database that have a good match")):
    query_items = {"q": q}
    return query_items


@router.get("/search/")
async def search_products(
        q: str = Query(
            ...,
            title="搜索关键词",
            description="输入要搜索的商品名称、品牌或描述信息，支持模糊匹配",
            min_length=2,
            max_length=50,
            example="无线耳机"
        ),
        sort_by: str = Query(
            "price",
            title="排序方式",
            description="搜索结果排序字段，可选值: 'price'(价格), 'sales'(销量), 'rating'(评分)"
        ),
        in_stock: bool = Query(
            True,
            title="仅显示有货",
            description="勾选后只显示库存大于0的商品，取消勾选则显示所有商品"
        )
):
    return {"query": q, "sort_by": sort_by, "in_stock": in_stock}
