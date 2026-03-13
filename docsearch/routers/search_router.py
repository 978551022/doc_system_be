"""
文档检索路由
"""
from fastapi import APIRouter, Query, HTTPException
from typing import Optional, List
from pydantic import BaseModel, Field
import logging

from ..services.search_service import search_service

logger = logging.getLogger("app.docsearch.search")
router = APIRouter()


# ========== Pydantic Models ==========

class FullTextSearchRequest(BaseModel):
    """全文检索请求模型"""
    query: str = Field(..., description="搜索关键词")
    filters: Optional[dict] = Field(None, description="筛选条件")
    page: int = Field(1, ge=1, description="页码")
    pageSize: int = Field(20, ge=1, le=100, description="每页数量")
    highlight: bool = Field(True, description="是否高亮")


class SemanticSearchRequest(BaseModel):
    """语义搜索请求模型"""
    query: str = Field(..., description="搜索查询")
    threshold: float = Field(0.7, ge=0, le=1, description="相似度阈值")
    maxResults: int = Field(10, ge=1, le=50, description="最大结果数")


class AdvancedSearchRequest(BaseModel):
    """高级搜索请求模型"""
    conditions: List[dict] = Field(..., description="搜索条件列表")
    logic: str = Field("AND", description="逻辑关系: AND, OR")
    sortBy: str = Field("relevance", description="排序字段")
    order: str = Field("desc", description="排序方式: asc, desc")
    page: int = Field(1, ge=1, description="页码")
    pageSize: int = Field(20, ge=1, le=100, description="每页数量")


# ========== API Endpoints ==========

@router.post("/search/fulltext")
async def fulltext_search(
    request: FullTextSearchRequest,
    user_id: Optional[str] = None
):
    """
    全文检索

    Args:
        request: 搜索请求
        user_id: 用户ID

    Returns:
        搜索结果
    """
    # 打印请求参数用于调试
    logger.info(f"=== 全文检索请求 ===")
    logger.info(f"query: {request.query}")
    logger.info(f"user_id: {user_id}")
    logger.info(f"filters: {request.filters}")
    logger.info(f"page: {request.page}")
    logger.info(f"pageSize: {request.pageSize}")
    logger.info(f"highlight: {request.highlight}")

    try:
        return await search_service.fulltext_search(
            query=request.query,
            user_id=user_id,
            filters=request.filters,
            page=request.page,
            page_size=request.pageSize,
            highlight=request.highlight
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"搜索失败: {str(e)}")


@router.post("/search/semantic")
async def semantic_search(
    request: SemanticSearchRequest,
    user_id: Optional[str] = None
):
    """
    语义搜索（基于向量嵌入）

    Args:
        request: 搜索请求
        user_id: 用户ID

    Returns:
        搜索结果
    """
    # 打印请求参数用于调试
    logger.info(f"=== 语义搜索请求 ===")
    logger.info(f"query: {request.query}")
    logger.info(f"user_id: {user_id}")
    logger.info(f"threshold: {request.threshold}")
    logger.info(f"maxResults: {request.maxResults}")

    try:
        results = await search_service.semantic_search(
            query=request.query,
            user_id=user_id,
            threshold=request.threshold,
            max_results=request.maxResults
        )
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"语义搜索失败: {str(e)}")


@router.get("/search/by-tag")
async def search_by_tag(
    tag: str = Query(..., description="标签名称"),
    user_id: Optional[str] = None,
    page: int = Query(1, ge=1, description="页码"),
    pageSize: int = Query(20, ge=1, le=100, description="每页数量")
):
    """
    根据标签搜索文档
    
    Args:
        tag: 标签名称
        user_id: 用户ID
        page: 页码
        pageSize: 每页数量
        
    Returns:
        搜索结果
    """
    try:
        return await search_service.tag_search(
            tag=tag,
            user_id=user_id,
            page=page,
            page_size=pageSize
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"标签搜索失败: {str(e)}")


@router.get("/search/suggestions")
async def get_search_suggestions(
    q: str = Query(..., description="输入的关键词"),
    user_id: Optional[str] = None,
    limit: int = Query(5, ge=1, le=20, description="建议数量")
):
    """
    获取搜索关键词建议
    
    Args:
        q: 输入的关键词
        user_id: 用户ID
        limit: 建议数量
        
    Returns:
        建议列表
    """
    try:
        return {"suggestions": await search_service.get_suggestions(q, user_id, limit)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取建议失败: {str(e)}")


@router.post("/search/advanced")
async def advanced_search(
    request: AdvancedSearchRequest,
    user_id: Optional[str] = None
):
    """
    高级搜索（多条件组合）

    Args:
        request: 搜索请求
        user_id: 用户ID

    Returns:
        搜索结果
    """
    # 打印请求参数用于调试
    logger.info(f"=== 高级搜索请求 ===")
    logger.info(f"user_id: {user_id}")
    logger.info(f"conditions: {request.conditions}")
    logger.info(f"logic: {request.logic}")
    logger.info(f"sortBy: {request.sortBy}")
    logger.info(f"order: {request.order}")
    logger.info(f"page: {request.page}")
    logger.info(f"pageSize: {request.pageSize}")

    try:
        return await search_service.advanced_search(
            conditions=request.conditions,
            logic=request.logic,
            user_id=user_id,
            sort_by=request.sortBy,
            order=request.order,
            page=request.page,
            page_size=request.pageSize
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"高级搜索失败: {str(e)}")


@router.get("/statistics/hot-searches")
async def get_hot_searches(
    limit: int = Query(10, ge=1, le=50, description="返回数量"),
    period: str = Query("week", description="时间周期: week, month, all")
):
    """
    获取热门搜索关键词
    
    Args:
        limit: 返回数量
        period: 时间周期
        
    Returns:
        热门搜索列表
    """
    try:
        results = await search_service.get_hot_searches(limit, period)
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取热门搜索失败: {str(e)}")
