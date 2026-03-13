"""
智能检索相关Schema定义
用于文档RAG检索和大模型对话的统一请求/响应模型
"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from enum import Enum


class QueryMode(str, Enum):
    """查询模式枚举"""
    DOCUMENT = "document"  # 文档RAG模式
    GENERAL = "general"    # 通用大模型模式
    HYBRID = "hybrid"      # 混合模式（先检索文档，如果没有结果则使用大模型）


class MessageRole(str, Enum):
    """消息角色枚举"""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class QueryRequest(BaseModel):
    """
    智能查询请求模型
    
    支持两种模式：
    1. 文档模式：基于上传文档进行RAG检索
    2. 通用模式：直接与LLM对话
    """
    query: str = Field(
        ..., 
        description="用户查询问题",
        min_length=1,
        max_length=2000
    )
    conversation_id: Optional[str] = Field(
        None, 
        description="会话ID（用于多轮对话），不传则创建新会话"
    )
    user_id: Optional[str] = Field(
        None, 
        description="用户ID（用于用户数据隔离）"
    )
    
    # 模式选择
    mode: QueryMode = Field(
        default=QueryMode.HYBRID,
        description="查询模式：document(文档检索)、general(通用对话)、hybrid(混合)"
    )
    
    # 文档模式专用参数
    document_id: Optional[str] = Field(
        None,
        description="文档ID（mode=document时必须提供，已弃用，建议使用document_ids）"
    )
    document_ids: Optional[List[str]] = Field(
        None,
        description="文档ID列表（支持多文档查询，优先使用）"
    )
    
    # 通用模式专用参数
    model_name: str = Field(
        default="glm",
        description="大模型名称，可选：glm、deepseek、qwen2、llama3"
    )
    
    # 通用配置
    stream: bool = Field(
        default=True,
        description="是否使用流式输出（SSE）"
    )
    online_search: bool = Field(
        default=False,
        description="是否启用联网搜索（补充实时信息）"
    )
    deep_reasoning: bool = Field(
        default=False,
        description="是否启用深度推理（展示AI思考过程）"
    )
    temperature: float = Field(
        default=0.5,
        ge=0.0,
        le=2.0,
        description="LLM温度参数，控制创造性（0-2）"
    )
    max_history: int = Field(
        default=6,
        ge=0,
        le=20,
        description="保留的历史对话轮数"
    )

    # 断点续传参数
    continue_from_content: Optional[str] = Field(
        None,
        description="断点续传：已生成的内容（用于从暂停处继续生成）"
    )
    last_message_id: Optional[str] = Field(
        None,
        description="断点续传：最后一条消息的ID（用于标识要续传的消息）"
    )

    # 注意：文档模式的验证已在服务层处理，这里不再做schema层验证
    # 以便支持更灵活的多文档查询场景

    class Config:
        json_schema_extra = {
            "example": {
                "query": "请总结这份文档的主要内容",
                "mode": "document",
                "document_id": "doc_123",
                "user_id": "user_001",
                "stream": True,
                "online_search": False
            }
        }


class SourceReference(BaseModel):
    """来源引用模型（用于文档RAG模式）"""
    content: str = Field(..., description="引用的文档内容片段")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="文档元数据")
    score: Optional[float] = Field(None, description="相似度分数")
    page_number: Optional[int] = Field(None, description="页码")


class QueryResponse(BaseModel):
    """
    智能查询响应模型
    
    根据mode不同，返回不同格式的数据
    """
    conversation_id: str = Field(..., description="会话ID")
    message_id: str = Field(..., description="消息ID")
    role: MessageRole = Field(default=MessageRole.ASSISTANT, description="消息角色")
    content: str = Field(..., description="回答内容")
    
    # 模式信息
    mode: QueryMode = Field(..., description="本次查询使用的模式")
    model_used: Optional[str] = Field(None, description="使用的大模型名称（通用模式）")
    
    # 文档模式专用
    document_id: Optional[str] = Field(None, description="关联的文档ID")
    sources: List[SourceReference] = Field(default_factory=list, description="文档引用来源")
    
    # 联网搜索专用
    online_search_enabled: bool = Field(default=False, description="是否使用了联网搜索")
    online_search_results: Optional[List[Dict[str, Any]]] = Field(None, description="联网搜索结果")
    
    # 时间戳
    created_at: datetime = Field(default_factory=datetime.utcnow, description="创建时间")
    
    class Config:
        json_schema_extra = {
            "example": {
                "conversation_id": "conv_123",
                "message_id": "msg_456",
                "content": "根据文档内容，主要讨论了...",
                "mode": "document",
                "document_id": "doc_123",
                "sources": [
                    {
                        "content": "相关文档片段...",
                        "page_number": 5,
                        "score": 0.95
                    }
                ]
            }
        }


class StreamChunk(BaseModel):
    """流式响应数据块"""
    type: Literal["content", "metadata", "error", "done"] = Field(
        ..., 
        description="数据块类型"
    )
    data: Any = Field(..., description="数据内容")
    
    class Config:
        json_schema_extra = {
            "example": {
                "type": "content",
                "data": "这是回答的一部分..."
            }
        }


class MessageInfo(BaseModel):
    """消息信息模型"""
    id: str = Field(..., description="消息ID")
    role: MessageRole = Field(..., description="消息角色")
    content: str = Field(..., description="消息内容")
    document_id: Optional[str] = Field(None, description="关联的文档ID")
    timestamp: datetime = Field(..., description="创建时间")
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "msg_123",
                "role": "user",
                "content": "请总结文档",
                "timestamp": "2026-01-27T10:00:00Z"
            }
        }


class ConversationInfo(BaseModel):
    """对话信息模型"""
    id: str = Field(..., description="会话ID")
    user_id: Optional[str] = Field(None, description="用户ID")
    title: Optional[str] = Field(None, description="会话标题（自动生成或用户设置）")
    mode: QueryMode = Field(..., description="会话模式")
    document_id: Optional[str] = Field(None, description="关联的文档ID")
    online_search_enabled: bool = Field(default=False, description="是否启用联网搜索")
    deep_reasoning_enabled: bool = Field(default=False, description="是否启用深度推理")
    message_count: int = Field(default=0, description="消息数量")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="最后更新时间")
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "conv_123",
                "user_id": "user_001",
                "title": "关于文档的讨论",
                "mode": "document",
                "document_id": "doc_456",
                "message_count": 10,
                "created_at": "2026-01-27T10:00:00Z",
                "updated_at": "2026-01-27T10:30:00Z"
            }
        }


class ConversationListResponse(BaseModel):
    """对话列表响应模型"""
    total: int = Field(..., description="总会话数")
    conversations: List[ConversationInfo] = Field(..., description="会话列表")
    
    class Config:
        json_schema_extra = {
            "example": {
                "total": 5,
                "conversations": [
                    {
                        "id": "conv_123",
                        "title": "文档讨论",
                        "mode": "document",
                        "message_count": 10,
                        "created_at": "2026-01-27T10:00:00Z"
                    }
                ]
            }
        }


class ConversationDetailResponse(BaseModel):
    """对话详情响应模型"""
    conversation: ConversationInfo = Field(..., description="会话信息")
    messages: List[MessageInfo] = Field(..., description="消息列表")
    
    class Config:
        json_schema_extra = {
            "example": {
                "conversation": {
                    "id": "conv_123",
                    "title": "文档讨论",
                    "mode": "document",
                    "message_count": 2
                },
                "messages": [
                    {
                        "id": "msg_1",
                        "role": "user",
                        "content": "请总结文档",
                        "timestamp": "2026-01-27T10:00:00Z"
                    },
                    {
                        "id": "msg_2",
                        "role": "assistant",
                        "content": "文档主要讨论了...",
                        "timestamp": "2026-01-27T10:01:00Z"
                    }
                ]
            }
        }


class UpdateConversationRequest(BaseModel):
    """更新会话请求模型"""
    title: Optional[str] = Field(None, description="新标题")
    online_search: Optional[bool] = Field(None, description="是否启用联网搜索")


class CreateConversationRequest(BaseModel):
    """创建会话请求模型"""
    user_id: Optional[str] = Field(None, description="用户ID")
    title: Optional[str] = Field(None, description="会话标题")
    mode: QueryMode = Field(default=QueryMode.GENERAL, description="会话模式")
    document_id: Optional[str] = Field(None, description="关联的文档ID（文档模式必需）")
    online_search: bool = Field(default=False, description="是否启用联网搜索")


class ConversationCreatedResponse(BaseModel):
    """会话创建响应模型"""
    conversation_id: str = Field(..., description="新创建的会话ID")
    mode: QueryMode = Field(..., description="会话模式")
    created_at: datetime = Field(..., description="创建时间")


class ErrorResponse(BaseModel):
    """错误响应模型"""
    error: str = Field(..., description="错误信息")
    detail: Optional[str] = Field(None, description="详细错误信息")
    error_code: Optional[str] = Field(None, description="错误代码")

    class Config:
        json_schema_extra = {
            "example": {
                "error": "文档不存在",
                "detail": "未找到ID为doc_123的文档",
                "error_code": "DOCUMENT_NOT_FOUND"
            }
        }


class DocumentListRequest(BaseModel):
    """文档列表操作请求模型"""
    document_ids: List[str] = Field(..., description="文档ID列表", min_length=1)

    class Config:
        json_schema_extra = {
            "example": {
                "document_ids": ["doc_123", "doc_456", "doc_789"]
            }
        }


class DocumentListResponse(BaseModel):
    """文档列表响应模型"""
    conversation_id: str = Field(..., description="会话ID")
    document_ids: List[str] = Field(..., description="活跃文档ID列表")
    count: int = Field(..., description="文档数量")

    class Config:
        json_schema_extra = {
            "example": {
                "conversation_id": "conv_123",
                "document_ids": ["doc_123", "doc_456"],
                "count": 2
            }
        }


class DocumentOperationResponse(BaseModel):
    """文档操作响应模型"""
    success: bool = Field(..., description="是否成功")
    conversation_id: str = Field(..., description="会话ID")
    document_ids: List[str] = Field(..., description="操作后的文档ID列表")
    message: str = Field(..., description="操作消息")

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "conversation_id": "conv_123",
                "document_ids": ["doc_123", "doc_456"],
                "message": "文档添加成功"
            }
        }

class ExportConversationRequest(BaseModel):
    """导出会话请求模型"""
    format: str = Field(default="txt", description="导出格式：txt, markdown")
    include_metadata: bool = Field(default=True, description="是否包含元数据（时间戳等）")
    include_references: bool = Field(default=False, description="是否包含文档引用")

    class Config:
        json_schema_extra = {
            "example": {
                "format": "txt",
                "include_metadata": True,
                "include_references": False
            }
        }


class ExportConversationResponse(BaseModel):
    """导出会话响应模型"""
    success: bool = Field(..., description="是否成功")
    conversation_id: str = Field(..., description="会话ID")
    download_url: str = Field(..., description="下载链接（完整的HTTP URL，可直接点击访问）")
    filename: str = Field(..., description="文件名")
    file_path: str = Field(..., description="文件路径")
    message_count: int = Field(..., description="消息数量")
    expires_at: str = Field(..., description="链接过期时间")

    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "conversation_id": "conv_123",
                "download_url": "http://127.0.0.1:8000/static/exports/conversation_conv_123_20260129.txt",
                "filename": "conversation_conv_123_20260129.txt",
                "file_path": "static/exports/conversation_conv_123_20260129.txt",
                "message_count": 10,
                "expires_at": "2026-01-30T20:00:00Z"
            }
        }

