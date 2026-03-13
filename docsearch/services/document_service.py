"""
文档管理服务
处理文档的CRUD操作、批量操作等
"""
from typing import List, Optional, Dict, Any
from fastapi import UploadFile, HTTPException
import os
import uuid
import logging
from datetime import datetime, timezone

from lib.rag.document_model import Document as DocModel, Document
from ..models import DocumentExtension, DocumentTag, DocumentTagRelation, DocumentCategory
from ..elasticsearch_service import elasticsearch_service

logger = logging.getLogger("app.docsearch.document_service")


class DocumentService:
    """文档管理服务"""
    
    def __init__(self, upload_dir: str = "./uploads"):
        """初始化文档服务
        
        Args:
            upload_dir: 文件上传目录
        """
        self.upload_dir = upload_dir
        os.makedirs(self.upload_dir, exist_ok=True)
    
    async def create_document(
        self,
        file: UploadFile,
        user_id: Optional[str] = None,
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
        description: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        创建文档（上传文件）
        
        Args:
            file: 上传的文件
            user_id: 用户ID
            category: 分类
            tags: 标签列表
            description: 文档描述
            
        Returns:
            文档信息
        """
        try:
            # 读取文件内容
            file_content = await file.read()
            file_size = len(file_content)
            
            # 生成唯一文件名
            file_extension = os.path.splitext(file.filename)[1]
            unique_filename = f"{uuid.uuid4()}{file_extension}"
            file_path = os.path.join(self.upload_dir, unique_filename)
            
            # 保存文件
            with open(file_path, "wb") as f:
                f.write(file_content)
            
            # 创建Document记录（复用现有模型）
            doc = await DocModel.create(
                filename=file.filename,
                file_path=file_path,
                file_size=file_size,
                content_type=file.content_type,
                user_id=user_id,
                processing_status=0  # 0: 上传完成
            )
            
            # 获取或创建分类
            category_obj = None
            if category:
                category_obj = await self._get_or_create_category(category, user_id)
            
            # 创建DocumentExtension记录
            extension = await DocumentExtension.create(
                document=doc,
                category=category_obj,
                description=description
            )
            
            # 添加标签
            if tags:
                await self._add_tags_to_document(doc, tags, user_id)
            
            # 异步索引到Elasticsearch
            await self._index_document(doc, extension, tags, user_id)
            
            logger.info(f"文档创建成功: {doc.filename} (ID: {doc.id})")
            
            return {
                "documentId": str(doc.id),
                "filename": doc.filename,
                "fileSize": doc.file_size,
                "fileType": self._get_file_type(file.filename),
                "status": "processing",
                "uploadedAt": doc.upload_time.isoformat(),
                "category": category,
                "tags": tags,
                "description": description
            }
            
        except Exception as e:
            logger.error(f"文档创建失败: {str(e)}")
            raise HTTPException(status_code=500, detail=f"文档上传失败: {str(e)}")
    
    async def get_document_list(
        self,
        user_id: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
        category: Optional[str] = None,
        tag: Optional[str] = None,
        sort_by: str = "upload_time",
        order: str = "desc"
    ) -> Dict[str, Any]:
        """
        获取文档列表
        
        Args:
            user_id: 用户ID
            page: 页码
            page_size: 每页数量
            category: 分类筛选
            tag: 标签筛选
            sort_by: 排序字段
            order: 排序方式
            
        Returns:
            文档列表
        """
        try:
            # 构建查询
            logger.info(f"开始查询文档列表, user_id={user_id}, page={page}")
            query = DocModel.all()
            
            # 用户过滤
            if user_id:
                query = query.filter(user_id=user_id)
            
            # 分类过滤
            if category:
                category_obj = await DocumentCategory.get_or_none(name=category, user_id=user_id)
                if category_obj:
                    query = query.filter(extension__category_id=category_obj.id)
            
            # 标签过滤
            if tag:
                tag_obj = await DocumentTag.get_or_none(name=tag, user_id=user_id)
                if tag_obj:
                    relations = await DocumentTagRelation.filter(tag=tag_obj).all()
                    doc_ids = [r.document_id for r in relations]
                    query = query.filter(id__in=doc_ids)
            
            # 排序
            order_field = f"-{sort_by}" if order == "desc" else sort_by
            query = query.order_by(order_field)
            
            # 分页
            total = await query.count()
            offset = (page - 1) * page_size
            documents = await query.offset(offset).limit(page_size)
            
            # 格式化结果
            formatted_docs = []
            for doc in documents:
                # 获取扩展信息
                extension = await DocumentExtension.get_or_none(document=doc).prefetch_related("category")
                tags = await self._get_document_tags(doc)

                # 获取分类名称
                category_name = None
                if extension and extension.category:
                    category_name = extension.category.name

                formatted_doc = {
                    "documentId": str(doc.id),
                    "filename": doc.filename,
                    "fileType": self._get_file_type(doc.filename),
                    "fileSize": doc.file_size,
                    "category": category_name,
                    "tags": tags,
                    "description": extension.description if extension else None,
                    "thumbnailUrl": extension.thumbnail_url if extension else None,
                    "status": self._get_status_text(doc.processing_status),
                    "createdAt": doc.upload_time.isoformat(),
                    "updatedAt": extension.updated_at.isoformat() if extension else doc.upload_time.isoformat()
                }
                formatted_docs.append(formatted_doc)
            
            return {
                "total": total,
                "page": page,
                "pageSize": page_size,
                "documents": formatted_docs
            }
            
        except Exception as e:
            logger.error(f"获取文档列表失败: {str(e)}")
            raise HTTPException(status_code=500, detail=f"获取文档列表失败: {str(e)}")
    
    async def get_document_detail(self, document_id: str) -> Dict[str, Any]:
        """
        获取文档详情
        
        Args:
            document_id: 文档ID
            
        Returns:
            文档详情
        """
        try:
            # 获取文档
            doc = await Document.get_or_none(id=document_id)
            if not doc:
                raise HTTPException(status_code=404, detail="文档不存在")
            
            # 获取扩展信息
            extension = await DocumentExtension.get_or_none(document=doc)
            
            tags = await self._get_document_tags(doc)
            category_name = extension.category.name if extension and extension.category else None
            
            return {
                "documentId": str(doc.id),
                "filename": doc.filename,
                "fileType": self._get_file_type(doc.filename),
                "fileSize": doc.file_size,
                "category": category_name,
                "tags": tags,
                "description": extension.description if extension else None,
                "storageKey": doc.file_path,
                "previewUrl": extension.preview_url if extension else None,
                "downloadUrl": f"/docsearch/documents/{document_id}/download",
                "status": self._get_status_text(doc.processing_status),
                "pageCount": extension.page_count if extension else None,
                "extractedText": extension.extracted_text if extension else False,
                "ocrProcessed": extension.ocr_status == 2 if extension else False,
                "vectorized": extension.vectorized if extension else False,
                "createdAt": doc.upload_time.isoformat(),
                "updatedAt": extension.updated_at.isoformat() if extension else doc.upload_time.isoformat()
            }
            
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"获取文档详情失败: {str(e)}")
            raise HTTPException(status_code=500, detail=f"获取文档详情失败: {str(e)}")
    
    async def update_document(
        self,
        document_id: str,
        filename: Optional[str] = None,
        category: Optional[str] = None,
        tags: Optional[List[str]] = None,
        description: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        更新文档信息
        
        Args:
            document_id: 文档ID
            filename: 新文件名
            category: 新分类
            tags: 新标签
            description: 新描述
            
        Returns:
            更新结果
        """
        try:
            # 获取文档
            doc = await Document.get_or_none(id=document_id)
            if not doc:
                raise HTTPException(status_code=404, detail="文档不存在")
            
            # 更新Document记录
            if filename:
                await Document.filter(id=document_id).update(filename=filename)
            
            # 更新DocumentExtension记录
            if description is not None or category:
                extension = await DocumentExtension.get_or_none(document=doc)
                if extension:
                    update_data = {}
                    if description is not None:
                        update_data["description"] = description
                    if category:
                        category_obj = await self._get_or_create_category(category, doc.user_id)
                        update_data["category"] = category_obj
                    
                    if update_data:
                        await DocumentExtension.filter(id=extension.id).update(**update_data)
            
            # 更新标签
            if tags is not None:
                # 删除旧标签关联
                await DocumentTagRelation.filter(document=doc).delete()
                # 添加新标签
                if tags:
                    await self._add_tags_to_document(doc, tags, doc.user_id)
            
            # 更新Elasticsearch索引
            await elasticsearch_service.update_document(document_id, {
                "filename": filename or doc.filename,
                "category": category,
                "tags": tags,
                "updated_at": datetime.now(timezone.utc).isoformat()
            })
            
            logger.info(f"文档更新成功: {document_id}")
            return {
                "success": True,
                "updatedAt": datetime.now(timezone.utc).isoformat()
            }
            
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"更新文档失败: {str(e)}")
            raise HTTPException(status_code=500, detail=f"更新文档失败: {str(e)}")
    
    async def delete_document(self, document_id: str) -> Dict[str, Any]:
        """
        删除文档
        
        Args:
            document_id: 文档ID
            
        Returns:
            删除结果
        """
        try:
            # 获取文档
            doc = await Document.get_or_none(id=document_id)
            if not doc:
                raise HTTPException(status_code=404, detail="文档不存在")
            
            # 删除物理文件
            if os.path.exists(doc.file_path):
                os.remove(doc.file_path)
                logger.info(f"文件已删除: {doc.file_path}")
            
            # 删除Elasticsearch索引
            await elasticsearch_service.delete_document(document_id)
            
            # 删除文档扩展
            await DocumentExtension.filter(document=doc).delete()
            
            # 删除数据库记录（会级联删除相关记录）
            await doc.delete()
            
            logger.info(f"文档删除成功: {document_id}")
            return {
                "success": True,
                "deletedAt": datetime.now(timezone.utc).isoformat()
            }
            
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"删除文档失败: {str(e)}")
            raise HTTPException(status_code=500, detail=f"删除文档失败: {str(e)}")
    
    async def batch_operation(
        self,
        action: str,
        document_ids: List[str],
        data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        批量操作文档
        
        Args:
            action: 操作类型（delete, move, updateTags）
            document_ids: 文档ID列表
            data: 操作数据
            
        Returns:
            操作结果
        """
        try:
            results = []
            
            for doc_id in document_ids:
                if action == "delete":
                    result = await self.delete_document(doc_id)
                    results.append({"documentId": doc_id, "success": True})
                
                elif action == "move":
                    if data and "category" in data:
                        category = data["category"]
                        category_obj = await self._get_or_create_category(category)
                        await DocumentExtension.filter(document_id=doc_id).update(category=category_obj)
                        results.append({"documentId": doc_id, "success": True})
                    else:
                        results.append({"documentId": doc_id, "success": False, "error": "缺少category参数"})
                
                elif action == "updateTags":
                    if data and "tags" in data:
                        tags = data["tags"]
                        doc = await Document.get_or_none(id=doc_id)
                        if doc:
                            await DocumentTagRelation.filter(document=doc).delete()
                            if tags:
                                await self._add_tags_to_document(doc, tags, doc.user_id)
                            results.append({"documentId": doc_id, "success": True})
                        else:
                            results.append({"documentId": doc_id, "success": False, "error": "文档不存在"})
                    else:
                        results.append({"documentId": doc_id, "success": False, "error": "缺少tags参数"})
                
                else:
                    results.append({"documentId": doc_id, "success": False, "error": "不支持的操作类型"})
            
            return {
                "action": action,
                "total": len(document_ids),
                "success": len([r for r in results if r["success"]]),
                "failed": len([r for r in results if not r["success"]]),
                "results": results
            }
            
        except Exception as e:
            logger.error(f"批量操作失败: {str(e)}")
            raise HTTPException(status_code=500, detail=f"批量操作失败: {str(e)}")
    
    # 私有辅助方法
    
    async def _get_or_create_category(
        self,
        name: str,
        user_id: Optional[str] = None
    ) -> DocumentCategory:
        """获取或创建分类"""
        category = await DocumentCategory.get_or_none(name=name, user_id=user_id)
        if not category:
            category = await DocumentCategory.create(name=name, user_id=user_id)
        return category
    
    async def _add_tags_to_document(
        self,
        doc: DocModel,
        tag_names: List[str],
        user_id: Optional[str] = None
    ):
        """为文档添加标签"""
        for tag_name in tag_names:
            # 获取或创建标签
            tag = await DocumentTag.get_or_none(name=tag_name, user_id=user_id)
            if not tag:
                tag = await DocumentTag.create(name=tag_name, user_id=user_id)
            
            # 创建关联
            await DocumentTagRelation.get_or_create(
                document=doc,
                tag=tag
            )
    
    async def _get_document_tags(self, doc: DocModel) -> List[str]:
        """获取文档的标签"""
        # 不使用select_related，直接查询
        relations = await DocumentTagRelation.filter(document=doc).prefetch_related("tag").all()
        return [rel.tag.name for rel in relations]
    
    async def _index_document(
        self,
        doc: DocModel,
        extension: DocumentExtension,
        tags: Optional[List[str]],
        user_id: Optional[str]
    ):
        """索引文档到Elasticsearch"""
        # 这里会在文档处理完成后调用
        # 暂时只索引基本信息
        document_data = {
            "document_id": str(doc.id),
            "filename": doc.filename,
            "file_type": self._get_file_type(doc.filename),
            "user_id": user_id,
            "file_size": doc.file_size,
            "category": extension.category.name if extension and extension.category else None,
            "tags": tags or [],
            "created_at": doc.upload_time.isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat()
        }
        
        try:
            await elasticsearch_service.index_document(document_data)
        except Exception as e:
            logger.warning(f"文档索引失败（将在处理完成后重试）: {str(e)}")
    
    def _get_file_type(self, filename: str) -> str:
        """根据文件名获取文件类型"""
        ext = os.path.splitext(filename)[1].lower()
        type_map = {
            ".pdf": "pdf",
            ".docx": "docx",
            ".doc": "doc",
            ".xlsx": "xlsx",
            ".xls": "xls",
            ".pptx": "pptx",
            ".ppt": "ppt",
            ".txt": "txt",
            ".md": "md",
            ".jpg": "image",
            ".jpeg": "image",
            ".png": "image"
        }
        return type_map.get(ext, "unknown")
    
    def _get_status_text(self, status: int) -> str:
        """获取状态文本"""
        status_map = {
            0: "uploaded",
            1: "processing",
            2: "processed",
            3: "failed"
        }
        return status_map.get(status, "unknown")


# 创建全局文档服务实例
document_service = DocumentService()
