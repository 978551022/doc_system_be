"""
标签管理服务
处理标签和分类的创建、删除、查询等
"""
from typing import List, Dict, Any, Optional
import logging
from datetime import datetime, timezone

from ..models import DocumentTag, DocumentCategory, DocumentTagRelation
from lib.rag.document_model import Document

logger = logging.getLogger("app.docsearch.tag_service")


class TagService:
    """标签管理服务"""
    
    async def get_all_tags(
        self,
        user_id: Optional[str] = None,
        sort: str = "name"
    ) -> List[Dict[str, Any]]:
        """
        获取所有标签
        
        Args:
            user_id: 用户ID
            sort: 排序方式（name, count）
            
        Returns:
            标签列表
        """
        try:
            query = DocumentTag.all()
            
            # 用户过滤
            if user_id:
                query = query.filter(user_id=user_id)
            
            # 排序
            if sort == "count":
                # 按使用次数排序（需要关联查询）
                tags = await query.all()
                tags_with_count = []
                for tag in tags:
                    count = await DocumentTagRelation.filter(tag=tag).count()
                    tags_with_count.append({
                        "name": tag.name,
                        "count": count,
                        "color": tag.color,
                        "createdAt": tag.created_at.isoformat()
                    })
                
                # 排序
                tags_with_count.sort(key=lambda x: x["count"], reverse=True)
                return tags_with_count
            else:
                # 按名称排序
                tags = await query.order_by("name").all()
                return [
                    {
                        "name": tag.name,
                        "count": await DocumentTagRelation.filter(tag=tag).count(),
                        "color": tag.color,
                        "createdAt": tag.created_at.isoformat()
                    }
                    for tag in tags
                ]
            
        except Exception as e:
            logger.error(f"获取标签列表失败: {str(e)}")
            raise
    
    async def create_tag(
        self,
        name: str,
        color: str = "#1890ff",
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        创建标签
        
        Args:
            name: 标签名称
            color: 标签颜色
            user_id: 用户ID
            
        Returns:
            创建的标签
        """
        try:
            # 检查标签是否已存在
            existing = await DocumentTag.get_or_none(name=name, user_id=user_id)
            if existing:
                return {
                    "name": existing.name,
                    "color": existing.color,
                    "createdAt": existing.created_at.isoformat(),
                    "message": "标签已存在"
                }
            
            # 创建新标签
            tag = await DocumentTag.create(
                name=name,
                color=color,
                user_id=user_id
            )
            
            return {
                "name": tag.name,
                "color": tag.color,
                "createdAt": tag.created_at.isoformat()
            }
            
        except Exception as e:
            logger.error(f"创建标签失败: {str(e)}")
            raise
    
    async def update_tag(
        self,
        name: str,
        color: str,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        更新标签
        
        Args:
            name: 标签名称
            color: 新颜色
            user_id: 用户ID
            
        Returns:
            更新结果
        """
        try:
            tag = await DocumentTag.get_or_none(name=name, user_id=user_id)
            if not tag:
                raise ValueError("标签不存在")
            
            await DocumentTag.filter(id=tag.id).update(color=color)
            
            return {
                "success": True,
                "updatedAt": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"更新标签失败: {str(e)}")
            raise
    
    async def delete_tag(self, name: str, user_id: Optional[str] = None) -> Dict[str, Any]:
        """
        删除标签
        
        Args:
            name: 标签名称
            user_id: 用户ID
            
        Returns:
            删除结果
        """
        try:
            tag = await DocumentTag.get_or_none(name=name, user_id=user_id)
            if not tag:
                raise ValueError("标签不存在")
            
            # 删除标签关联
            await DocumentTagRelation.filter(tag=tag).delete()
            
            # 删除标签
            await tag.delete()
            
            return {
                "success": True,
                "deletedAt": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"删除标签失败: {str(e)}")
            raise
    
    async def get_all_categories(
        self,
        user_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        获取所有分类
        
        Args:
            user_id: 用户ID
            
        Returns:
            分类列表
        """
        try:
            query = DocumentCategory.filter(parent=None)  # 只获取顶级分类
            
            # 用户过滤
            if user_id:
                query = query.filter(user_id=user_id)
            
            categories = await query.order_by("name").all()
            
            result = []
            for category in categories:
                # 获取该分类下的文档数量
                doc_count = await Document.filter(
                    extension__category=category
                ).count()
                
                # 获取子分类
                children = await self._get_category_children(category.id, user_id)
                
                result.append({
                    "name": category.name,
                    "icon": category.icon,
                    "documentCount": doc_count,
                    "createdAt": category.created_at.isoformat(),
                    "children": children
                })
            
            return result
            
        except Exception as e:
            logger.error(f"获取分类列表失败: {str(e)}")
            raise
    
    async def create_category(
        self,
        name: str,
        icon: str = "folder",
        parent: Optional[str] = None,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        创建分类
        
        Args:
            name: 分类名称
            icon: 分类图标
            parent: 父分类名称
            user_id: 用户ID
            
        Returns:
            创建的分类
        """
        try:
            # 获取父分类
            parent_obj = None
            if parent:
                parent_obj = await DocumentCategory.get_or_none(
                    name=parent,
                    user_id=user_id
                )
                if not parent_obj:
                    raise ValueError("父分类不存在")
            
            # 创建新分类
            category = await DocumentCategory.create(
                name=name,
                icon=icon,
                parent=parent_obj,
                user_id=user_id
            )
            
            return {
                "name": category.name,
                "icon": category.icon,
                "createdAt": category.created_at.isoformat()
            }
            
        except Exception as e:
            logger.error(f"创建分类失败: {str(e)}")
            raise
    
    async def delete_category(self, name: str, user_id: Optional[str] = None) -> Dict[str, Any]:
        """
        删除分类
        
        Args:
            name: 分类名称
            user_id: 用户ID
            
        Returns:
            删除结果
        """
        try:
            category = await DocumentCategory.get_or_none(name=name, user_id=user_id)
            if not category:
                raise ValueError("分类不存在")
            
            # 将使用该分类的文档的分类设置为None
            await Document.filter(
                extension__category=category
            ).update(extension=None)
            
            # 删除分类
            await category.delete()
            
            return {
                "success": True,
                "deletedAt": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"删除分类失败: {str(e)}")
            raise
    
    # 私有辅助方法
    
    async def _get_category_children(
        self,
        parent_id: str,
        user_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """获取子分类"""
        try:
            children = await DocumentCategory.filter(
                parent_id=parent_id,
                user_id=user_id
            ).order_by("name").all()
            
            result = []
            for child in children:
                doc_count = await Document.filter(
                    extension__category=child
                ).count()
                
                result.append({
                    "name": child.name,
                    "icon": child.icon,
                    "documentCount": doc_count,
                    "createdAt": child.created_at.isoformat()
                })
            
            return result
            
        except Exception as e:
            logger.error(f"获取子分类失败: {str(e)}")
            return []


# 创建全局标签服务实例
tag_service = TagService()
