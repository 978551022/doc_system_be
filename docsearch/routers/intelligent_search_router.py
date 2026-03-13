"""
智能检索路由
整合文档RAG和大模型对话的统一接口
"""
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Query, Depends, Request
from typing import Optional
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse
import json
import logging

from ..services.hybrid_search_service import get_hybrid_search_service
from ..schemas.intelligent_search_schemas import (
    QueryRequest, QueryResponse, ConversationListResponse,
    ConversationDetailResponse, UpdateConversationRequest,
    ErrorResponse, DocumentListRequest, DocumentListResponse,
    DocumentOperationResponse, ExportConversationRequest,
    ExportConversationResponse
)
from lib.rag.document_processor import get_document_processor

logger = logging.getLogger("app.docsearch.intelligent_search")

router = APIRouter()


def get_hybrid_service():
    """
    获取混合检索服务的依赖函数
    使用单例模式，每次请求复用同一个DocumentProcessor实例
    """
    document_processor = get_document_processor()
    return get_hybrid_search_service(document_processor)


class QueryRequestWrapper(BaseModel):
    """查询请求包装器（用于文档上传后自动查询）"""
    query: str = Field(..., description="查询问题")
    conversation_id: Optional[str] = Field(None, description="会话ID")
    user_id: Optional[str] = Field(None, description="用户ID")
    mode: str = Field(default="hybrid", description="查询模式: document/general/hybrid")
    document_id: Optional[str] = Field(None, description="文档ID")
    model_name: str = Field(default="glm", description="大模型名称")
    stream: bool = Field(default=True, description="是否流式输出")
    online_search: bool = Field(default=False, description="是否启用联网搜索")


@router.post("/intelligent-search/query")
async def intelligent_query(
    request: QueryRequest,
    service=Depends(get_hybrid_service)
):
    """
    智能检索统一查询接口

    支持三种模式：
    1. **document** - 文档RAG模式：基于上传文档进行向量检索，结合LLM生成答案
    2. **general** - 通用大模型模式：直接与LLM对话，支持多轮对话
    3. **hybrid** - 混合模式：先尝试文档检索，无结果则使用通用模式
    
    ## 请求参数说明
    
    - **query**: 用户查询问题（必填）
    - **mode**: 查询模式，可选值："document", "general", "hybrid"（默认：hybrid）
    - **document_id**: 文档ID（mode=document时必须提供）
    - **conversation_id**: 会话ID（不传则创建新会话）
    - **user_id**: 用户ID（用于数据隔离）
    - **model_name**: 大模型名称，可选：glm、deepseek、qwen2、llama3（默认：glm）
    - **stream**: 是否使用流式输出（默认：true）
    - **online_search**: 是否启用联网搜索（默认：false）
    - **deep_reasoning**: 是否启用深度推理，展示AI思考过程（默认：false）
    
    ## 响应格式
    
    流式响应（SSE格式）：
    - type=content: 回答内容片段
    - type=metadata: 元数据（会话ID、模式、模型等）
    - type=error: 错误信息
    - type=done: 完成标记
    
    ## 使用示例
    
    ### 文档模式
    ```json
    {
        "query": "请总结这份报告的主要内容",
        "mode": "document",
        "document_id": "doc_123",
        "user_id": "user_001",
        "stream": true
    }
    ```
    
    ### 通用模式
    ```json
    {
        "query": "什么是机器学习？",
        "mode": "general",
        "model_name": "glm",
        "user_id": "user_001",
        "stream": true
    }
    ```
    
    ### 混合模式
    ```json
    {
        "query": "解释这个技术方案",
        "mode": "hybrid",
        "document_id": "doc_123",
        "user_id": "user_001",
        "stream": true,
        "online_search": false,
        "deep_reasoning": false
    }
    ```

    ### 深度推理模式（展示AI思考过程）
    ```json
    {
        "query": "分析这份报告的核心观点",
        "mode": "document",
        "document_id": "doc_123",
        "deep_reasoning": true,
        "stream": true
    }
    ```
    """
    try:
        # 打印请求参数用于调试
        logger.info(f"=== 智能查询请求 ===")
        logger.info(f"query: {request.query}")
        logger.info(f"mode: {request.mode}")
        logger.info(f"document_id: {request.document_id}")
        logger.info(f"document_ids: {request.document_ids}")
        logger.info(f"user_id: {request.user_id}")
        logger.info(f"model_name: {request.model_name}")
        logger.info(f"online_search: {request.online_search}")
        logger.info(f"deep_reasoning: {request.deep_reasoning}")

        async def event_generator():
            async for chunk in service.query(request):
                yield chunk

        return EventSourceResponse(event_generator())

    except Exception as e:
        logger.error(f"智能查询失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.get("/intelligent-search/conversations")
async def get_conversations(
    user_id: Optional[str] = Query(None, description="用户ID（用于过滤）"),
    service=Depends(get_hybrid_service)
):
    """
    获取对话列表
    
    返回用户的所有对话会话，按更新时间倒序排列。
    """
    try:
        conversations = service.get_conversations(user_id=user_id)
        
        return ConversationListResponse(
            total=len(conversations),
            conversations=conversations
        )
        
    except Exception as e:
        logger.error(f"获取对话列表失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取对话列表失败: {str(e)}")


@router.get("/intelligent-search/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    service=Depends(get_hybrid_service)
):
    """
    获取对话详情
    
    返回指定会话的详细信息和完整消息历史。
    """
    try:
        detail = service.get_conversation_detail(conversation_id)
        
        if not detail:
            raise HTTPException(status_code=404, detail="会话不存在")
        
        return ConversationDetailResponse(**detail)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取对话详情失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取对话详情失败: {str(e)}")


@router.delete("/intelligent-search/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    user_id: Optional[str] = Query(None, description="用户ID（用于权限检查）"),
    service=Depends(get_hybrid_service)
):
    """
    删除对话
    
    删除指定的对话会话及其所有消息历史。
    """
    try:
        success = service.delete_conversation(conversation_id, user_id=user_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="会话不存在或无权限删除")
        
        return {"success": True, "message": "会话已删除"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除对话失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"删除对话失败: {str(e)}")


@router.put("/intelligent-search/conversations/{conversation_id}/online-search")
async def toggle_online_search(
    conversation_id: str,
    enabled: bool = Query(..., description="是否启用联网搜索"),
    service=Depends(get_hybrid_service)
):
    """
    切换联网搜索功能

    为指定会话启用或禁用联网搜索功能。
    """
    try:
        success = service.update_conversation_online_search(conversation_id, enabled)

        if not success:
            raise HTTPException(status_code=404, detail="会话不存在")

        return {
            "success": True,
            "conversation_id": conversation_id,
            "online_search_enabled": enabled
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"更新联网搜索配置失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"更新配置失败: {str(e)}")


@router.put("/intelligent-search/conversations/{conversation_id}/deep-reasoning")
async def toggle_deep_reasoning(
    conversation_id: str,
    enabled: bool = Query(..., description="是否启用深度推理"),
    service=Depends(get_hybrid_service)
):
    """
    切换深度推理功能

    为指定会话启用或禁用深度推理功能。
    开启后，AI会在回答前展示详细的推理思考过程。
    """
    try:
        success = service.update_conversation_deep_reasoning(conversation_id, enabled)

        if not success:
            raise HTTPException(status_code=404, detail="会话不存在")

        return {
            "success": True,
            "conversation_id": conversation_id,
            "deep_reasoning_enabled": enabled
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"更新深度推理配置失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"更新配置失败: {str(e)}")


@router.get("/intelligent-search/conversations/{conversation_id}/messages")
async def get_conversation_messages(
    conversation_id: str,
    limit: Optional[int] = Query(50, ge=1, le=100, description="返回消息数量限制"),
    service=Depends(get_hybrid_service)
):
    """
    获取会话消息列表
    
    返回指定会话的消息列表，支持分页。
    """
    try:
        if not service.conversation_manager.conversation_exists(conversation_id):
            raise HTTPException(status_code=404, detail="会话不存在")
        
        messages = service.get_conversation_messages(conversation_id, limit=limit)
        
        return {
            "conversation_id": conversation_id,
            "messages": [msg.dict() for msg in messages],
            "total": len(messages)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取消息列表失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取消息列表失败: {str(e)}")


@router.post("/intelligent-search/quick-query")
async def quick_query(
    query: str = Query(..., description="查询问题"),
    mode: str = Query("general", description="查询模式: document/general/hybrid"),
    document_id: Optional[str] = Query(None, description="文档ID（文档模式必需）"),
    user_id: Optional[str] = Query(None, description="用户ID"),
    model_name: str = Query("glm", description="大模型名称"),
    service=Depends(get_hybrid_service)
):
    """
    快速查询接口（GET方式）
    
    简化版的查询接口，适用于简单的单次查询场景。
    注意：此接口不支持多轮对话，每次调用都会创建新会话。
    
    ## 使用场景
    
    - 简单的单次问答
    - 不需要保留对话历史的场景
    - 前端快速测试
    
    ## 示例
    
    ```
    GET /intelligent-search/quick-query?query=什么是AI&mode=general&model_name=glm
    ```
    """
    try:
        from ..schemas.intelligent_search_schemas import QueryMode
        
        # 构建请求
        request = QueryRequest(
            query=query,
            mode=QueryMode(mode),
            document_id=document_id,
            user_id=user_id,
            model_name=model_name,
            stream=True,
            online_search=False
        )
        
        async def event_generator():
            async for chunk in service.query(request):
                yield chunk
        
        return EventSourceResponse(event_generator())
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"无效的参数: {str(e)}")
    except Exception as e:
        logger.error(f"快速查询失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"查询失败: {str(e)}")


@router.get("/intelligent-search/models")
async def get_available_models():
    """
    获取可用的大模型列表
    
    返回系统支持的所有大模型及其配置信息。
    """
    try:
        from utils.llm_utils import BASE_MODEL_CONFIG
        
        models = []
        for name, config in BASE_MODEL_CONFIG.items():
            models.append({
                "name": name,
                "model": config.get("model"),
                "description": get_model_description(name)
            })
        
        return {
            "models": models,
            "default": "glm"
        }
        
    except Exception as e:
        logger.error(f"获取模型列表失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取模型列表失败: {str(e)}")


def get_model_description(model_name: str) -> str:
    """获取模型描述"""
    descriptions = {
        "glm": "智谱AI GLM-4.5-Flash，高性能中文大模型",
        "deepseek": "DeepSeek-V2，国产开源大模型",
        "qwen2": "通义千问Plus，阿里云大模型",
        "llama3": "Llama 3.2，Meta开源大模型",
        "qwen3": "通义千问VL，多模态大模型"
    }
    return descriptions.get(model_name, "未知模型")


@router.get("/intelligent-search/health")
async def health_check(service=Depends(get_hybrid_service)):
    """
    智能检索服务健康检查
    
    检查服务状态和各组件连接情况。
    """
    try:
        # 检查DocumentRAG
        rag_status = "healthy" if service.document_rag else "unhealthy"
        
        # 检查ConversationManager
        conv_status = "healthy" if service.conversation_manager else "unhealthy"
        
        # 检查LLM连接（简单测试）
        llm_status = "healthy" if service.default_chatmodel else "unhealthy"
        
        overall_status = "healthy" if all([
            rag_status == "healthy",
            conv_status == "healthy",
            llm_status == "healthy"
        ]) else "degraded"
        
        return {
            "status": overall_status,
            "services": {
                "document_rag": rag_status,
                "conversation_manager": conv_status,
                "llm": llm_status
            },
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except Exception as e:
        logger.error(f"健康检查失败: {str(e)}")
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }


# ========== 会话文档管理API ==========

@router.get("/intelligent-search/conversations/{conversation_id}/documents")
async def get_conversation_documents(
    conversation_id: str,
    service=Depends(get_hybrid_service)
):
    """
    获取会话的活跃文档列表

    返回当前会话关联的所有文档ID。

    Args:
        conversation_id: 会话ID

    Returns:
        DocumentListResponse: 文档列表响应
    """
    try:
        # 检查会话是否存在
        if not service.conversation_manager.conversation_exists(conversation_id):
            raise HTTPException(status_code=404, detail="会话不存在")

        # 获取活跃文档列表
        document_ids = service.conversation_manager.get_active_documents(conversation_id)

        logger.info(f"获取会话 {conversation_id} 的文档列表，共 {len(document_ids)} 个文档")

        return DocumentListResponse(
            conversation_id=conversation_id,
            document_ids=document_ids,
            count=len(document_ids)
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取文档列表失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取文档列表失败: {str(e)}")


@router.post("/intelligent-search/conversations/{conversation_id}/documents/set")
async def set_conversation_documents(
    conversation_id: str,
    request: DocumentListRequest,
    service=Depends(get_hybrid_service)
):
    """
    设置会话的活跃文档列表（替换现有列表）

    使用新的文档列表完全替换会话当前的文档列表。

    Args:
        conversation_id: 会话ID
        request: 文档列表请求

    Returns:
        DocumentOperationResponse: 操作结果
    """
    try:
        # 检查会话是否存在
        if not service.conversation_manager.conversation_exists(conversation_id):
            raise HTTPException(status_code=404, detail="会话不存在")

        # 设置文档列表
        success = service.conversation_manager.set_active_documents(
            conversation_id,
            request.document_ids
        )

        if not success:
            raise HTTPException(status_code=500, detail="设置文档列表失败")

        logger.info(f"设置会话 {conversation_id} 的文档列表，共 {len(request.document_ids)} 个文档")

        return DocumentOperationResponse(
            success=True,
            conversation_id=conversation_id,
            document_ids=request.document_ids,
            message=f"成功设置 {len(request.document_ids)} 个文档"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"设置文档列表失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"设置文档列表失败: {str(e)}")


@router.post("/intelligent-search/conversations/{conversation_id}/documents/add")
async def add_conversation_documents(
    conversation_id: str,
    request: DocumentListRequest,
    service=Depends(get_hybrid_service)
):
    """
    向会话添加文档

    将指定的文档添加到会话的文档列表中（不重复添加）。

    Args:
        conversation_id: 会话ID
        request: 文档列表请求

    Returns:
        DocumentOperationResponse: 操作结果
    """
    try:
        # 检查会话是否存在
        if not service.conversation_manager.conversation_exists(conversation_id):
            raise HTTPException(status_code=404, detail="会话不存在")

        # 获取当前文档列表
        current_docs = service.conversation_manager.get_active_documents(conversation_id)
        original_count = len(current_docs)

        # 添加文档
        success = service.conversation_manager.add_documents(
            conversation_id,
            request.document_ids
        )

        if not success:
            raise HTTPException(status_code=500, detail="添加文档失败")

        # 获取更新后的文档列表
        updated_docs = service.conversation_manager.get_active_documents(conversation_id)
        added_count = len(updated_docs) - original_count

        logger.info(f"向会话 {conversation_id} 添加 {added_count} 个文档")

        return DocumentOperationResponse(
            success=True,
            conversation_id=conversation_id,
            document_ids=updated_docs,
            message=f"成功添加 {added_count} 个文档（共 {len(updated_docs)} 个）"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"添加文档失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"添加文档失败: {str(e)}")


@router.post("/intelligent-search/conversations/{conversation_id}/documents/remove")
async def remove_conversation_documents(
    conversation_id: str,
    request: DocumentListRequest,
    service=Depends(get_hybrid_service)
):
    """
    从会话移除文档

    从会话的文档列表中移除指定的文档。

    Args:
        conversation_id: 会话ID
        request: 文档列表请求

    Returns:
        DocumentOperationResponse: 操作结果
    """
    try:
        # 检查会话是否存在
        if not service.conversation_manager.conversation_exists(conversation_id):
            raise HTTPException(status_code=404, detail="会话不存在")

        # 获取当前文档列表
        current_docs = service.conversation_manager.get_active_documents(conversation_id)
        original_count = len(current_docs)

        # 移除文档
        success = service.conversation_manager.remove_documents(
            conversation_id,
            request.document_ids
        )

        if not success:
            raise HTTPException(status_code=500, detail="移除文档失败")

        # 获取更新后的文档列表
        updated_docs = service.conversation_manager.get_active_documents(conversation_id)
        removed_count = original_count - len(updated_docs)

        logger.info(f"从会话 {conversation_id} 移除 {removed_count} 个文档")

        return DocumentOperationResponse(
            success=True,
            conversation_id=conversation_id,
            document_ids=updated_docs,
            message=f"成功移除 {removed_count} 个文档（剩余 {len(updated_docs)} 个）"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"移除文档失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"移除文档失败: {str(e)}")


@router.delete("/intelligent-search/conversations/{conversation_id}/documents")
async def clear_conversation_documents(
    conversation_id: str,
    service=Depends(get_hybrid_service)
):
    """
    清空会话的活跃文档列表

    移除会话的所有文档，使其变为普通对话模式。

    Args:
        conversation_id: 会话ID

    Returns:
        DocumentOperationResponse: 操作结果
    """
    try:
        # 检查会话是否存在
        if not service.conversation_manager.conversation_exists(conversation_id):
            raise HTTPException(status_code=404, detail="会话不存在")

        # 清空文档列表
        success = service.conversation_manager.clear_active_documents(conversation_id)

        if not success:
            raise HTTPException(status_code=500, detail="清空文档列表失败")

        logger.info(f"清空会话 {conversation_id} 的文档列表")

        return DocumentOperationResponse(
            success=True,
            conversation_id=conversation_id,
            document_ids=[],
            message="已清空所有文档"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"清空文档列表失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"清空文档列表失败: {str(e)}")


# ========== 会话导出API ==========

from fastapi import Response
from ..services.export_service import export_service
import os


@router.post("/intelligent-search/conversations/{conversation_id}/export")
async def export_conversation(
    conversation_id: str,
    export_request: ExportConversationRequest,
    http_request: Request,
    service=Depends(get_hybrid_service)
):
    """
    导出会话对话内容为文本文件

    将会话的所有对话内容导出为可下载的文本文件，支持分享和保存。

    Args:
        conversation_id: 会话ID
        export_request: 导出配置
        http_request: HTTP请求对象（用于获取完整的base URL）

    Returns:
        ExportConversationResponse: 包含下载链接等信息
    """
    try:
        # 检查会话是否存在
        if not service.conversation_manager.conversation_exists(conversation_id):
            raise HTTPException(status_code=404, detail="会话不存在")

        # 获取会话历史
        messages = service.conversation_manager.get_conversation_history(conversation_id)

        if not messages:
            raise HTTPException(status_code=400, detail="会话没有消息记录")

        # 获取会话标题（从配置中）
        config = service.conversation_manager.get_conversation_config(conversation_id)
        title = config.get("title", None)

        # 获取完整的base URL（用于生成下载链接）
        # 从请求中获取scheme和host，构建完整的base URL
        scheme = http_request.url.scheme
        host = http_request.url.netloc
        # 获取root_path（通常是/api/v1）
        root_path = http_request.scope.get('root_path', '')
        base_url = f"{scheme}://{host}{root_path}"

        # 导出会话
        result = export_service.export_conversation(
            conversation_id=conversation_id,
            messages=messages,
            export_request=export_request,
            title=title,
            base_url=base_url
        )

        logger.info(f"导出会话 {conversation_id}，格式: {export_request.format}")

        return ExportConversationResponse(**result)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"导出会话失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"导出失败: {str(e)}")


@router.get("/intelligent-search/exports/{filename}")
async def download_exported_file(filename: str):
    """
    下载导出的会话文件

    提供导出文件的下载访问。

    Args:
        filename: 文件名

    Returns:
        FileResponse: 文件下载响应
    """
    try:
        from fastapi.responses import FileResponse

        # 安全检查：确保文件名不包含路径遍历
        if ".." in filename or "/" in filename:
            raise HTTPException(status_code=400, detail="无效的文件名")

        file_path = os.path.join(export_service.export_dir, filename)

        # 检查文件是否存在
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail="文件不存在")

        # 检查文件是否在导出目录中
        real_path = os.path.realpath(file_path)
        export_dir_real = os.path.realpath(export_service.export_dir)
        if not real_path.startswith(export_dir_real):
            raise HTTPException(status_code=403, detail="无权访问此文件")

        logger.info(f"下载导出文件: {filename}")

        # 返回文件
        return FileResponse(
            path=file_path,
            filename=filename,
            media_type='text/plain; charset=utf-8'
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"下载文件失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"下载失败: {str(e)}")
