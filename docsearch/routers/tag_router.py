"""
标签和分类管理路由
"""
from fastapi import APIRouter, HTTPException
from typing import Optional, List
from pydantic import BaseModel, Field
import logging

from ..services.tag_service import tag_service

logger = logging.getLogger("app.docsearch.tag")
router = APIRouter()


# ========== Pydantic Models ==========

class CreateTagRequest(BaseModel):
    """创建标签请求模型"""
    name: str = Field(..., description="标签名称")
    color: str = Field("#1890ff", description="标签颜色")


class UpdateTagRequest(BaseModel):
    """更新标签请求模型"""
    name: str = Field(..., description="标签名称")
    color: str = Field(..., description="新颜色")


class CreateCategoryRequest(BaseModel):
    """创建分类请求模型"""
    name: str = Field(..., description="分类名称")
    icon: str = Field("folder", description="分类图标")
    parent: Optional[str] = Field(None, description="父分类名称")


# ========== API Endpoints ==========

@router.get("/tags")
async def get_all_tags(
    user_id: Optional[str] = None,
    sort: str = "name"
):
    """
    获取用户的所有标签
    
    Args:
        user_id: 用户ID
        sort: 排序方式 (count, name)
        
    Returns:
        标签列表
    """
    try:
        return {"tags": await tag_service.get_all_tags(user_id, sort)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取标签列表失败: {str(e)}")


@router.post("/tags")
async def create_tag(
    request: CreateTagRequest,
    user_id: Optional[str] = None
):
    """
    创建或更新标签

    Args:
        request: 创建请求
        user_id: 用户ID

    Returns:
        创建的标签
    """
    # 打印请求参数用于调试
    logger.info(f"=== 创建标签请求 ===")
    logger.info(f"name: {request.name}")
    logger.info(f"color: {request.color}")
    logger.info(f"user_id: {user_id}")

    try:
        return await tag_service.create_tag(
            name=request.name,
            color=request.color,
            user_id=user_id
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建标签失败: {str(e)}")


@router.put("/tags")
async def update_tag(
    request: UpdateTagRequest,
    user_id: Optional[str] = None
):
    """
    更新标签
    
    Args:
        request: 更新请求
        user_id: 用户ID
        
    Returns:
        更新结果
    """
    try:
        return await tag_service.update_tag(
            name=request.name,
            color=request.color,
            user_id=user_id
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新标签失败: {str(e)}")


@router.delete("/tags/{tagName}")
async def delete_tag(
    tagName: str,
    user_id: Optional[str] = None
):
    """
    删除标签（不影响已标记文档）
    
    Args:
        tagName: 标签名称
        user_id: 用户ID
        
    Returns:
        删除结果
    """
    try:
        return await tag_service.delete_tag(tagName, user_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除标签失败: {str(e)}")


@router.get("/categories")
async def get_all_categories(
    user_id: Optional[str] = None
):
    """
    获取所有分类
    
    Args:
        user_id: 用户ID
        
    Returns:
        分类列表
    """
    try:
        return {"categories": await tag_service.get_all_categories(user_id)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取分类列表失败: {str(e)}")


@router.post("/categories")
async def create_category(
    request: CreateCategoryRequest,
    user_id: Optional[str] = None
):
    """
    创建分类

    Args:
        request: 创建请求
        user_id: 用户ID

    Returns:
        创建的分类
    """
    # 打印请求参数用于调试
    logger.info(f"=== 创建分类请求 ===")
    logger.info(f"name: {request.name}")
    logger.info(f"icon: {request.icon}")
    logger.info(f"parent: {request.parent}")
    logger.info(f"user_id: {user_id}")

    try:
        return await tag_service.create_category(
            name=request.name,
            icon=request.icon,
            parent=request.parent,
            user_id=user_id
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建分类失败: {str(e)}")


@router.delete("/categories/{categoryName}")
async def delete_category(
    categoryName: str,
    user_id: Optional[str] = None
):
    """
    删除分类
    
    Args:
        categoryName: 分类名称
        user_id: 用户ID
        
    Returns:
        删除结果
    """
    try:
        return await tag_service.delete_category(categoryName, user_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除分类失败: {str(e)}")
