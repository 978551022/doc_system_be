"""
统计分析路由
"""
from fastapi import APIRouter, Query, HTTPException
import logging

from ..services.statistics_service import statistics_service

logger = logging.getLogger("app.docsearch.statistics")
router = APIRouter()


# ========== API Endpoints ==========

@router.get("/statistics/usage")
async def get_usage_statistics(
    user_id: str = Query(..., description="用户ID"),
    period: str = Query("week", description="统计周期: day, week, month, year")
):
    """
    获取用户使用统计数据

    Args:
        user_id: 用户ID
        period: 统计周期

    Returns:
        使用统计数据
    """
    # 打印请求参数用于调试
    logger.info(f"=== 获取使用统计请求 ===")
    logger.info(f"user_id: {user_id}")
    logger.info(f"period: {period}")

    try:
        return await statistics_service.get_usage_statistics(user_id, period)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取使用统计失败: {str(e)}")


@router.get("/statistics/hot-searches")
async def get_hot_searches(
    user_id: str = Query(..., description="用户ID"),
    limit: int = Query(10, ge=1, le=50, description="返回数量"),
    period: str = Query("week", description="时间周期: week, month")
):
    """
    获取热门搜索关键词

    Args:
        user_id: 用户ID
        limit: 返回数量
        period: 时间周期

    Returns:
        热门搜索列表
    """
    # 打印请求参数用于调试
    logger.info(f"=== 获取热门搜索请求 ===")
    logger.info(f"user_id: {user_id}")
    logger.info(f"limit: {limit}")
    logger.info(f"period: {period}")

    try:
        return await statistics_service.get_hot_searches(user_id, limit, period)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取热门搜索失败: {str(e)}")


@router.get("/statistics/document-report")
async def get_document_report(
    user_id: str = Query(..., description="用户ID")
):
    """
    生成文档分析报告

    Args:
        user_id: 用户ID

    Returns:
        分析报告
    """
    # 打印请求参数用于调试
    logger.info(f"=== 生成文档分析报告请求 ===")
    logger.info(f"user_id: {user_id}")

    try:
        return await statistics_service.get_document_report(user_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成分析报告失败: {str(e)}")
