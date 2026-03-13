from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional, AsyncIterator
from utils.llm_utils import chatmodel, get_chatmodel
from lib.rag.conversation_manager import ConversationManager
from sse_starlette.sse import EventSourceResponse
import logging

logger = logging.getLogger("app")

# 创建路由实例
router = APIRouter()

# 初始化对话管理器
conversation_manager = ConversationManager()

class ConversationRequest(BaseModel):
    """对话请求模型"""
    message: str
    conversation_id: Optional[str] = None
    user_id: Optional[str] = None
    model_name: Optional[str] = "glm"  # 添加模型名称参数，默认使用glm

class ConversationResponse(BaseModel):
    """对话响应模型"""
    conversation_id: str
    message: str

@router.post("/conversation")
async def conversation(request: ConversationRequest):
    """
    通用多轮对话接口
    
    Args:
        request: 对话请求
        
    Returns:
        dict: 对话结果
    """
    try:
        # 处理会话逻辑
        if not request.conversation_id:
            # 创建新的会话
            conversation_id = conversation_manager.create_conversation()
        else:
            conversation_id = request.conversation_id
            
        # 添加用户消息到会话历史
        conversation_manager.add_message(conversation_id, "user", request.message)
        
        # 获取会话历史
        history = conversation_manager.get_conversation_history(conversation_id, limit=10)  # 限制最近10条消息
        
        # 构建带历史的上下文
        history_context = "\n".join([f"{msg.role}: {msg.content}" for msg in history[:-1]])  # 排除当前问题
        enhanced_query = f"会话历史：\n{history_context}\n\n当前问题：{request.message}" if history_context else request.message
        
        # 根据参数获取对应的模型实例
        try:
            model = get_chatmodel(request.model_name)
        except ValueError as e:
            logger.error(f"模型选择错误: {str(e)}")
            return {"error": str(e)}
        
        # 调用聊天模型，传递stream和enable_thinking参数
        result = await model.ainvoke(
            enhanced_query,
            extra_body={
                "enable_thinking": True
            }
        )
        answer = result.content if hasattr(result, 'content') else str(result)
        
        # 将助手的回答添加到会话历史
        conversation_manager.add_message(conversation_id, "assistant", answer)
        
        return {
            "conversation_id": conversation_id,
            "answer": answer
        }
        
    except Exception as e:
        logger.error(f"对话处理失败: {str(e)}")
        return {"error": f"对话处理失败: {str(e)}"}

@router.post("/conversation/stream")
async def conversation_stream(request: ConversationRequest):
    """
    流式通用多轮对话接口
    
    Args:
        request: 对话请求
        
    Returns:
        EventSourceResponse: SSE流式响应
    """
    async def event_generator():
        try:
            # 处理会话逻辑
            if not request.conversation_id:
                # 创建新的会话
                conversation_id = conversation_manager.create_conversation()
            else:
                conversation_id = request.conversation_id
                
            # 添加用户消息到会话历史
            conversation_manager.add_message(conversation_id, "user", request.message)
            
            # 获取会话历史
            history = conversation_manager.get_conversation_history(conversation_id, limit=10)  # 限制最近10条消息
            
            # 构建带历史的上下文
            history_context = "\n".join([f"{msg.role}: {msg.content}" for msg in history[:-1]])  # 排除当前问题
            enhanced_query = f"会话历史：\n{history_context}\n\n当前问题：{request.message}" if history_context else request.message
            
            # 根据参数获取对应的模型实例
            try:
                model = get_chatmodel(request.model_name)
            except ValueError as e:
                logger.error(f"模型选择错误: {str(e)}")
                yield f'data: {{"error": "{str(e)}"}}\n\n'
                return
            
            # 流式调用语言模型，传递stream和enable_thinking参数
            answer = ""
            async for chunk in model.astream(
                enhanced_query,
                extra_body={
                    "enable_thinking": True,
                    "stream": True
                }
            ):
                if hasattr(chunk, 'content'):
                    content = chunk.content
                    answer += content
                    yield f"data: {content}\n\n"
                else:
                    content = str(chunk)
                    answer += content
                    yield f"data: {content}\n\n"
            
            # 将助手的回答添加到会话历史
            conversation_manager.add_message(conversation_id, "assistant", answer)
            
            # 发送会话ID和结束标记
            yield f"data: {{\"conversation_id\": \"{conversation_id}\"}}\n\n"
            yield "data: [DONE]\n\n"
            
        except Exception as e:
            logger.error(f"对话流处理失败: {str(e)}")
            yield f"data: {{\"error\": \"对话处理失败: {str(e)}\"}}\n\n"
    
    return EventSourceResponse(event_generator())

@router.delete("/conversation/{conversation_id}")
async def clear_conversation(conversation_id: str):
    """
    清空会话历史
    
    Args:
        conversation_id: 会话ID
        
    Returns:
        dict: 操作结果
    """
    try:
        conversation_manager.clear_conversation(conversation_id)
        return {"message": "会话历史已清空"}
    except Exception as e:
        return {"error": f"清空会话失败: {str(e)}"}

@router.get("/conversation/{conversation_id}/history")
async def get_conversation_history(conversation_id: str):
    """
    获取会话历史
    
    Args:
        conversation_id: 会话ID
        
    Returns:
        list: 会话历史记录
    """
    try:
        history = conversation_manager.get_conversation_history(conversation_id)
        return [
            {
                "role": msg.role,
                "content": msg.content,
                "timestamp": msg.timestamp.isoformat() if msg.timestamp else None
            }
            for msg in history
        ]
    except Exception as e:
        return {"error": f"获取会话历史失败: {str(e)}"}