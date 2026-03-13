"""
文档管理路由
"""
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, BackgroundTasks
from typing import Optional, List
from pydantic import BaseModel, Field
import logging

from ..services.document_service import document_service
from ..services.parse_service import parse_service

logger = logging.getLogger("app.docsearch.document")
router = APIRouter()


# ========== Pydantic Models ==========

class UpdateDocumentRequest(BaseModel):
    """更新文档请求模型"""
    filename: Optional[str] = Field(None, description="新文件名")
    category: Optional[str] = Field(None, description="新分类")
    tags: Optional[List[str]] = Field(None, description="新标签列表")
    description: Optional[str] = Field(None, description="新描述")


class BatchOperationRequest(BaseModel):
    """批量操作请求模型"""
    action: str = Field(..., description="操作类型: delete, move, updateTags")
    documentIds: List[str] = Field(..., description="文档ID列表")
    data: Optional[dict] = Field(None, description="操作数据")


# ========== API Endpoints ==========

@router.post("/documents/upload")
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    category: Optional[str] = Form(None),
    tags: Optional[str] = Form(None),  # JSON字符串
    description: Optional[str] = Form(None),
    user_id: Optional[str] = Form(None)
):
    """
    上传文档

    Args:
        file: 文档文件
        category: 分类标签
        tags: 标签数组（JSON字符串）
        description: 文档描述
        user_id: 用户ID
        background_tasks: 后台任务

    Returns:
        上传结果
    """
    # 打印请求参数用于调试
    logger.info(f"=== 文档上传请求 ===")
    logger.info(f"filename: {file.filename}")
    logger.info(f"content_type: {file.content_type}")
    logger.info(f"category: {category}")
    logger.info(f"tags: {tags}")
    logger.info(f"description: {description}")
    logger.info(f"user_id: {user_id}")

    import json
    
    # 解析标签
    tag_list = None
    if tags:
        try:
            tag_list = json.loads(tags)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="tags格式错误，应为JSON数组")
    
    result = await document_service.create_document(
        file=file,
        user_id=user_id,
        category=category,
        tags=tag_list,
        description=description
    )

    # 添加后台处理任务
    from lib.rag.document_model import Document
    from lib.rag.document_processor import DocumentProcessor
    doc_id = result["documentId"]

    async def process_document_bg():
        try:
            # 初始化文档处理器
            processor = DocumentProcessor()

            # 处理文档：切分并创建向量索引
            success = await processor.process_document(doc_id)

            if success:
                print(f"文档处理成功: {doc_id}")
            else:
                print(f"文档处理失败: {doc_id}")
        except Exception as e:
            print(f"后台处理失败: {e}")
            import traceback
            traceback.print_exc()

    background_tasks.add_task(process_document_bg)

    return result


@router.get("/documents")
async def get_documents(
    user_id: Optional[str] = None,
    page: int = 1,
    pageSize: int = 20,
    category: Optional[str] = None,
    tag: Optional[str] = None,
    sortBy: str = "upload_time",
    order: str = "desc"
):
    """
    获取文档列表

    Args:
        user_id: 用户ID
        page: 页码
        pageSize: 每页数量
        category: 按分类筛选
        tag: 按标签筛选
        sortBy: 排序字段
        order: 排序方式

    Returns:
        文档列表
    """
    # 打印请求参数用于调试
    logger.info(f"=== 获取文档列表请求 ===")
    logger.info(f"user_id: {user_id}")
    logger.info(f"page: {page}")
    logger.info(f"pageSize: {pageSize}")
    logger.info(f"category: {category}")
    logger.info(f"tag: {tag}")
    logger.info(f"sortBy: {sortBy}")
    logger.info(f"order: {order}")

    try:
        return await document_service.get_document_list(
            user_id=user_id,
            page=page,
            page_size=pageSize,
            category=category,
            tag=tag,
            sort_by=sortBy,
            order=order
        )
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"获取文档列表失败: {str(e)}")


@router.get("/documents/{documentId}")
async def get_document_detail(documentId: str):
    """
    获取文档详情
    
    Args:
        documentId: 文档ID
        
    Returns:
        文档详情
    """
    try:
        return await document_service.get_document_detail(documentId)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.put("/documents/{documentId}")
async def update_document(documentId: str, request: UpdateDocumentRequest):
    """
    更新文档信息
    
    Args:
        documentId: 文档ID
        request: 更新请求数据
        
    Returns:
        更新结果
    """
    return await document_service.update_document(
        document_id=documentId,
        filename=request.filename,
        category=request.category,
        tags=request.tags,
        description=request.description
    )


@router.delete("/documents/{documentId}")
async def delete_document(documentId: str):
    """
    删除文档
    
    Args:
        documentId: 文档ID
        
    Returns:
        删除结果
    """
    return await document_service.delete_document(documentId)


@router.post("/documents/batch")
async def batch_operation(request: BatchOperationRequest):
    """
    批量操作文档
    
    Args:
        request: 批量操作请求
        
    Returns:
        操作结果
    """
    return await document_service.batch_operation(
        action=request.action,
        document_ids=request.documentIds,
        data=request.data
    )


@router.get("/documents/{documentId}/content")
async def get_document_content(
    documentId: str,
    page: Optional[int] = None,
    maxLength: Optional[int] = None
):
    """
    获取文档内容
    
    Args:
        documentId: 文档ID
        page: 指定页码
        maxLength: 最大返回长度
        
    Returns:
        文档内容
    """
    try:
        return await parse_service.get_document_content(
            document_id=documentId,
            page=page,
            max_length=maxLength
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/documents/{documentId}/reparse")
async def reparse_document(documentId: str):
    """
    重新解析文档
    
    Args:
        documentId: 文档ID
        
    Returns:
        解析任务信息
    """
    try:
        return await parse_service.reparse_document(documentId)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/documents/{documentId}/process-status")
async def get_process_status(documentId: str):
    """
    获取文档处理状态
    
    Args:
        documentId: 文档ID
        
    Returns:
        处理状态
    """
    try:
        return await parse_service.get_process_status(documentId)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
