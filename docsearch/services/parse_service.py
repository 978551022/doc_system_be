"""
文档解析服务
处理文档内容提取、OCR处理等
"""
from typing import Optional, List, Dict, Any
import os
import logging
from datetime import datetime, timezone

from lib.rag.document_model import Document
from ..models import DocumentExtension
from .ocr_service import ocr_service

logger = logging.getLogger("app.docsearch.parse_service")


class ParseService:
    """文档解析服务"""
    
    def __init__(self):
        """初始化解析服务"""
        self.ocr_service = ocr_service
    
    async def get_document_content(
        self,
        document_id: str,
        page: Optional[int] = None,
        max_length: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        获取文档内容
        
        Args:
            document_id: 文档ID
            page: 指定页码
            max_length: 最大返回长度
            
        Returns:
            文档内容
        """
        try:
            # 获取文档
            doc = await Document.get_or_none(id=document_id)
            if not doc:
                raise ValueError("文档不存在")
            
            # 获取扩展信息
            extension = await DocumentExtension.get_or_none(document=doc)
            
            # 根据文件类型提取内容
            if doc.content_type == "application/pdf":
                content_pages = await self._extract_pdf_content(doc.file_path)
            elif doc.content_type in ["text/plain", "text/markdown"]:
                with open(doc.file_path, "r", encoding="utf-8") as f:
                    content = f.read()
                content_pages = [{
                    "pageNumber": 1,
                    "content": content,
                    "hasImage": False
                }]
            else:
                # 其他类型，返回OCR文本
                content = extension.ocr_text if extension else ""
                content_pages = [{
                    "pageNumber": 1,
                    "content": content,
                    "hasImage": True
                }]
            
            # 处理分页
            if page is not None:
                if 1 <= page <= len(content_pages):
                    content_pages = [content_pages[page - 1]]
                else:
                    content_pages = []
            
            # 处理长度限制
            if max_length is not None:
                for page_content in content_pages:
                    if len(page_content["content"]) > max_length:
                        page_content["content"] = page_content["content"][:max_length] + "..."
            
            return {
                "documentId": str(doc.id),
                "totalPages": len(content_pages),
                "pages": content_pages
            }
            
        except Exception as e:
            logger.error(f"获取文档内容失败: {str(e)}")
            raise
    
    async def reparse_document(self, document_id: str) -> Dict[str, Any]:
        """
        重新解析文档
        
        Args:
            document_id: 文档ID
            
        Returns:
            解析任务信息
        """
        try:
            # 获取文档
            doc = await Document.get_or_none(id=document_id)
            if not doc:
                raise ValueError("文档不存在")
            
            # 更新状态为处理中
            await DocumentExtension.filter(document=doc).update(
                ocr_status=1
            )
            
            # 生成任务ID
            job_id = f"reparse_{doc.id}_{datetime.now(timezone.utc).timestamp()}"
            
            # 异步处理（在实际应用中应该使用后台任务）
            # 这里同步处理
            await self._process_document(doc)
            
            return {
                "jobId": job_id,
                "status": "processing",
                "estimatedTime": 30
            }
            
        except Exception as e:
            logger.error(f"重新解析文档失败: {str(e)}")
            raise
    
    async def get_process_status(self, document_id: str) -> Dict[str, Any]:
        """
        获取文档处理状态
        
        Args:
            document_id: 文档ID
            
        Returns:
            处理状态
        """
        try:
            # 获取文档和扩展信息
            doc = await Document.get_or_none(id=document_id)
            if not doc:
                raise ValueError("文档不存在")
            
            extension = await DocumentExtension.get_or_none(document=doc)
            
            # 确定整体状态
            if doc.processing_status == 2 and extension and extension.ocr_status == 2:
                overall_status = "completed"
            elif doc.processing_status == 1 or (extension and extension.ocr_status == 1):
                overall_status = "processing"
            elif doc.processing_status == 3 or (extension and extension.ocr_status == 3):
                overall_status = "failed"
            else:
                overall_status = "pending"
            
            # 计算进度
            progress = 0
            steps = []
            
            if doc.processing_status == 2:
                progress += 40
                steps.append({
                    "name": "text_extraction",
                    "status": "completed",
                    "time": doc.upload_time.isoformat()
                })
            elif doc.processing_status == 1:
                steps.append({
                    "name": "text_extraction",
                    "status": "processing",
                    "time": None
                })
            else:
                steps.append({
                    "name": "text_extraction",
                    "status": "pending",
                    "time": None
                })
            
            if extension:
                if extension.ocr_status == 2:
                    progress += 40
                    steps.append({
                        "name": "ocr_processing",
                        "status": "completed",
                        "time": extension.ocr_processed_at.isoformat() if extension.ocr_processed_at else None
                    })
                elif extension.ocr_status == 1:
                    progress += 20
                    steps.append({
                        "name": "ocr_processing",
                        "status": "processing",
                        "time": None
                    })
                else:
                    steps.append({
                        "name": "ocr_processing",
                        "status": "pending",
                        "time": None
                    })
            
            if extension and extension.vectorized:
                progress += 20
                steps.append({
                    "name": "vectorization",
                    "status": "completed",
                    "time": extension.updated_at.isoformat()
                })
            else:
                steps.append({
                    "name": "vectorization",
                    "status": "pending",
                    "time": None
                })
            
            return {
                "status": overall_status,
                "progress": progress,
                "steps": steps,
                "error": None
            }
            
        except Exception as e:
            logger.error(f"获取处理状态失败: {str(e)}")
            raise
    
    async def _extract_pdf_content(self, pdf_path: str) -> List[Dict[str, Any]]:
        """提取PDF内容"""
        try:
            from PyPDF2 import PdfReader
            
            reader = PdfReader(pdf_path)
            pages = []
            
            for i, page in enumerate(reader.pages):
                content = page.extract_text()
                pages.append({
                    "pageNumber": i + 1,
                    "content": content,
                    "hasImage": False  # 简化处理，实际可以检测图片
                })
            
            return pages
            
        except Exception as e:
            logger.error(f"提取PDF内容失败: {str(e)}")
            raise
    
    async def _process_document(self, doc: Document):
        """处理文档（文本提取和OCR）"""
        try:
            extension = await DocumentExtension.get_or_none(document=doc)
            if not extension:
                extension = await DocumentExtension.create(document=doc)
            
            # 如果是图片文件，进行OCR
            if doc.content_type and doc.content_type.startswith("image/"):
                ocr_text = await self.ocr_service.process_image(doc.file_path)
                await DocumentExtension.filter(id=extension.id).update(
                    ocr_text=ocr_text,
                    ocr_status=2,
                    ocr_processed_at=datetime.now(timezone.utc),
                    extracted_text=True
                )
            
            # 如果是PDF，提取文本
            elif doc.content_type == "application/pdf":
                content_pages = await self._extract_pdf_content(doc.file_path)
                total_content = "\n\n".join([p["content"] for p in content_pages])
                
                await DocumentExtension.filter(id=extension.id).update(
                    page_count=len(content_pages),
                    extracted_text=True
                )
                
                # 更新Document状态
                await Document.filter(id=doc.id).update(processing_status=2)
            
            logger.info(f"文档处理完成: {doc.filename}")
            
        except Exception as e:
            logger.error(f"文档处理失败: {str(e)}")
            await Document.filter(id=doc.id).update(processing_status=3)
            if extension:
                await DocumentExtension.filter(id=extension.id).update(ocr_status=3)


# 创建全局解析服务实例
parse_service = ParseService()
