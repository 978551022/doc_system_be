from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends, BackgroundTasks
from typing import List, Optional
from pydantic import BaseModel
import uuid
from lib.rag import Document, DocumentProcessor, DocumentRAG
from utils.llm_utils import chatmodel
from sse_starlette.sse import EventSourceResponse

# 创建路由实例
router = APIRouter()

# 初始化文档处理器和RAG系统
document_processor = DocumentProcessor()
# 使用从llm_utils导入的chatmodel实例
document_rag = DocumentRAG(document_processor, chatmodel)


class DocumentQueryRequest(BaseModel):
    """文档查询请求模型"""
    query: str
    user_id: Optional[str] = None


class DocumentResponse(BaseModel):
    """文档信息响应模型"""
    id: str
    filename: str
    file_size: int
    content_type: Optional[str]
    upload_time: str
    processing_status: int
    summary: Optional[str]


@router.post("/documents/upload")
async def upload_document(
        file: UploadFile = File(...),
        user_id: Optional[str] = Form(None),
        background_tasks: BackgroundTasks = None
):
    """
    上传文档接口
    
    Args:
        file: 上传的文件
        user_id: 用户ID（可选）
        
    Returns:
        dict: 上传结果和文档信息
    """
    try:
        # 读取文件内容
        file_content = await file.read()

        # 保存文档
        doc = await document_processor.save_document(
            file_content=file_content,
            filename=file.filename,
            content_type=file.content_type,
            user_id=user_id
        )

        # 异步处理文档（切分和向量化）
        background_tasks.add_task(document_processor.process_document, str(doc.id))

        return {
            "message": "文档上传成功",
            "document": DocumentResponse(
                id=str(doc.id),
                filename=doc.filename,
                file_size=doc.file_size,
                content_type=doc.content_type,
                upload_time=doc.upload_time.isoformat(),
                processing_status=doc.processing_status,
                summary=doc.summary
            )
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文档上传失败: {str(e)}")


@router.post("/documents/{doc_id}/query")
async def query_document(
        doc_id: str,
        request: DocumentQueryRequest
):
    """
    查询文档内容接口
    
    Args:
        doc_id: 文档ID
        request: 查询请求
        
    Returns:
        dict: 查询结果
    """
    try:
        # 验证文档ID格式
        uuid.UUID(doc_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="无效的文档ID格式")

    # 执行查询
    result = await document_rag.query_document(
        query=request.query,
        doc_id=doc_id,
        user_id=request.user_id
    )

    return result


@router.get("/documents/{doc_id}/summary")
async def get_document_summary(doc_id: str):
    """
    获取文档摘要接口

    Args:
        doc_id: 文档ID

    Returns:
        dict: 文档摘要信息
    """
    try:
        # 验证文档ID格式
        uuid.UUID(doc_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="无效的文档ID格式")

    # 获取文档信息
    doc = await Document.get_or_none(id=doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")

    return {
        "id": str(doc.id),
        "filename": doc.filename,
        "summary": doc.summary
    }


@router.get("/documents/{doc_id}")
async def get_document_detail(doc_id: str):
    """
    获取单个文档详情接口

    Args:
        doc_id: 文档ID

    Returns:
        dict: 文档详细信息
    """
    try:
        # 验证文档ID格式
        uuid.UUID(doc_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="无效的文档ID格式")

    # 获取文档信息
    doc = await Document.get_or_none(id=doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")

    return {
        "id": str(doc.id),
        "filename": doc.filename,
        "file_size": doc.file_size,
        "content_type": doc.content_type,
        "upload_time": doc.upload_time.isoformat(),
        "processing_status": doc.processing_status,
        "summary": doc.summary,
        "file_path": doc.file_path,
        "collection_name": doc.collection_name,
        "chunk_count": doc.chunk_count if hasattr(doc, 'chunk_count') else 0,
        "user_id": doc.user_id
    }


@router.get("/documents")
async def list_documents(user_id: Optional[str] = None):
    """
    列出所有文档接口
    
    Args:
        user_id: 用户ID（可选，用于过滤）
        
    Returns:
        list: 文档列表
    """
    # 构建查询条件
    query = Document.all()
    if user_id:
        query = query.filter(user_id=user_id)

    # 执行查询
    documents = await query.order_by("-upload_time")

    # 转换为响应模型
    return [
        DocumentResponse(
            id=str(doc.id),
            filename=doc.filename,
            file_size=doc.file_size,
            content_type=doc.content_type,
            upload_time=doc.upload_time.isoformat(),
            processing_status=doc.processing_status,
            summary=doc.summary
        )
        for doc in documents
    ]


@router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str):
    """
    删除文档接口
    
    Args:
        doc_id: 文档ID
        
    Returns:
        dict: 删除结果
    """
    try:
        # 验证文档ID格式
        uuid.UUID(doc_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="无效的文档ID格式")

    # 获取文档信息
    doc = await Document.get_or_none(id=doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")

    # 删除文件
    import os
    if os.path.exists(doc.file_path):
        os.remove(doc.file_path)

    # 删除数据库记录
    await doc.delete()

    return {"message": "文档删除成功"}


@router.get("/documents/{doc_id}/query-stream")
async def query_document_stream(
        doc_id: str,
        query: str,
        conversation_id: Optional[str] = None,
        online_search: bool = False,
        user_id: Optional[str] = None
):
    """
    流式查询文档内容接口

    Args:
        doc_id: 文档ID
        query: 查询问题
        conversation_id: 会话ID（可选，用于多轮对话）
        online_search: 是否启用联网搜索（默认false）
        user_id: 用户ID（可选）

    Returns:
        EventSourceResponse: SSE流式响应
    """
    try:
        # 验证文档ID格式
        uuid.UUID(doc_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="无效的文档ID格式")

    # 确保会话存在，如果不存在则创建或恢复
    conversation_id = document_rag.conversation_manager.ensure_conversation_exists(
        conversation_id,
        online_search=online_search
    )
    
    # 如果启用了联网搜索，更新会话配置
    if online_search:
        document_rag.conversation_manager.update_conversation_config(
            conversation_id,
            {"online_search": True}
        )

    # 执行流式查询
    async def event_generator():
        async for chunk in document_rag.query_document_stream(
                query=query,
                doc_id=doc_id,
                conversation_id=conversation_id,
                user_id=user_id
        ):
            yield chunk

    return EventSourceResponse(event_generator())
