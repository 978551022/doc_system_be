from typing import Dict, List, Optional, AsyncGenerator
from dataclasses import dataclass
from datetime import datetime
import uuid
from lib.rag import Document


@dataclass
class Message:
    """消息数据类"""
    id: str
    role: str  # "user" 或 "assistant"
    content: str
    timestamp: datetime
    document_id: Optional[str] = None


class ConversationManager:
    """对话管理器，用于管理多轮对话历史和文档列表"""

    def __init__(self):
        # 存储对话历史，key为会话ID，value为消息列表
        self.conversations: Dict[str, List[Message]] = {}
        # 存储会话配置，key为会话ID，value为配置字典
        self.conversation_configs: Dict[str, dict] = {}

    def create_conversation(self, online_search: bool = False, deep_reasoning: bool = False, document_ids: Optional[List[str]] = None) -> str:
        """
        创建新的对话会话

        Args:
            online_search: 是否启用联网搜索
            deep_reasoning: 是否启用深度推理（展示AI思考过程）
            document_ids: 关联的文档ID列表（多文档检索）

        Returns:
            str: 会话ID
        """
        conversation_id = str(uuid.uuid4())
        self.conversations[conversation_id] = []
        self.conversation_configs[conversation_id] = {
            "online_search": online_search,
            "deep_reasoning": deep_reasoning,
            "document_ids": document_ids or [],  # 会话关联的文档列表
            "created_at": datetime.now()
        }
        return conversation_id

    def add_message(self, conversation_id: str, role: str, content: str, document_id: Optional[str] = None) -> str:
        """向对话中添加消息

        Args:
            conversation_id: 会话ID
            role: 消息角色 ("user" 或 "assistant")
            content: 消息内容
            document_id: 关联的文档ID（可选）

        Returns:
            str: 消息ID
        """
        if conversation_id not in self.conversations:
            raise ValueError(f"会话ID {conversation_id} 不存在")

        message_id = str(uuid.uuid4())
        message = Message(
            id=message_id,
            role=role,
            content=content,
            timestamp=datetime.now(),
            document_id=document_id
        )
        self.conversations[conversation_id].append(message)
        return message_id

    def get_conversation_history(self, conversation_id: str, limit: Optional[int] = None) -> List[Message]:
        """获取对话历史

        Args:
            conversation_id: 会话ID
            limit: 限制返回的消息数量（最近的几条）

        Returns:
            List[Message]: 消息列表
        """
        if conversation_id not in self.conversations:
            return []

        history = self.conversations[conversation_id]
        if limit:
            return history[-limit:]
        return history

    def clear_conversation(self, conversation_id: str):
        """清空指定会话的对话历史

        Args:
            conversation_id: 会话ID
        """
        if conversation_id in self.conversations:
            self.conversations[conversation_id].clear()

    def delete_conversation(self, conversation_id: str):
        """删除指定会话

        Args:
            conversation_id: 会话ID
        """
        if conversation_id in self.conversations:
            del self.conversations[conversation_id]
        if conversation_id in self.conversation_configs:
            del self.conversation_configs[conversation_id]

    def get_conversation_config(self, conversation_id: str) -> dict:
        """
        获取会话配置

        Args:
            conversation_id: 会话ID

        Returns:
            dict: 会话配置，如果会话不存在返回空字典
        """
        return self.conversation_configs.get(conversation_id, {})

    def update_conversation_config(self, conversation_id: str, config: dict):
        """
        更新会话配置

        Args:
            conversation_id: 会话ID
            config: 配置字典（例如：{"online_search": true}）
        """
        if conversation_id in self.conversation_configs:
            self.conversation_configs[conversation_id].update(config)
        else:
            self.conversation_configs[conversation_id] = config

    def is_online_search_enabled(self, conversation_id: str) -> bool:
        """
        检查会话是否启用了联网搜索

        Args:
            conversation_id: 会话ID

        Returns:
            bool: 是否启用联网搜索
        """
        config = self.get_conversation_config(conversation_id)
        return config.get("online_search", False)

    def conversation_exists(self, conversation_id: str) -> bool:
        """
        检查会话是否存在

        Args:
            conversation_id: 会话ID

        Returns:
            bool: 会话是否存在
        """
        return conversation_id in self.conversations

    def ensure_conversation_exists(self, conversation_id: Optional[str], online_search: bool = False) -> str:
        """
        确保会话存在，如果不存在则创建

        Args:
            conversation_id: 会话ID（可选）
            online_search: 是否启用联网搜索

        Returns:
            str: 会话ID（如果传入的ID不存在，返回新创建的ID）
        """
        if conversation_id and conversation_id in self.conversations:
            return conversation_id

        if conversation_id:
            # 会话ID存在但会话数据丢失，恢复会话
            self.conversations[conversation_id] = []
            self.conversation_configs[conversation_id] = {
                "online_search": online_search,
                "document_ids": [],
                "created_at": datetime.now()
            }
            return conversation_id
        else:
            # 没有提供conversation_id，创建新会话
            return self.create_conversation(online_search=online_search)

    # ========== 文档管理方法 ==========

    def set_active_documents(self, conversation_id: str, document_ids: List[str]) -> bool:
        """
        设置会话的活跃文档列表（替换现有列表）

        Args:
            conversation_id: 会话ID
            document_ids: 文档ID列表

        Returns:
            bool: 是否成功设置
        """
        if conversation_id not in self.conversation_configs:
            return False

        self.conversation_configs[conversation_id]["document_ids"] = document_ids
        return True

    def add_documents(self, conversation_id: str, document_ids: List[str]) -> bool:
        """
        向会话添加文档（不重复添加）

        Args:
            conversation_id: 会话ID
            document_ids: 要添加的文档ID列表

        Returns:
            bool: 是否成功添加
        """
        if conversation_id not in self.conversation_configs:
            return False

        current_docs = set(self.conversation_configs[conversation_id].get("document_ids", []))
        new_docs = set(document_ids)
        # 合并去重
        updated_docs = list(current_docs | new_docs)
        self.conversation_configs[conversation_id]["document_ids"] = updated_docs
        return True

    def remove_documents(self, conversation_id: str, document_ids: List[str]) -> bool:
        """
        从会话移除文档

        Args:
            conversation_id: 会话ID
            document_ids: 要移除的文档ID列表

        Returns:
            bool: 是否成功移除
        """
        if conversation_id not in self.conversation_configs:
            return False

        current_docs = set(self.conversation_configs[conversation_id].get("document_ids", []))
        docs_to_remove = set(document_ids)
        # 移除指定文档
        updated_docs = list(current_docs - docs_to_remove)
        self.conversation_configs[conversation_id]["document_ids"] = updated_docs
        return True

    def get_active_documents(self, conversation_id: str) -> List[str]:
        """
        获取会话的活跃文档列表

        Args:
            conversation_id: 会话ID

        Returns:
            List[str]: 文档ID列表，如果会话不存在返回空列表
        """
        if conversation_id not in self.conversation_configs:
            return []

        return self.conversation_configs[conversation_id].get("document_ids", [])

    def clear_active_documents(self, conversation_id: str) -> bool:
        """
        清空会话的活跃文档列表

        Args:
            conversation_id: 会话ID

        Returns:
            bool: 是否成功清空
        """
        if conversation_id not in self.conversation_configs:
            return False

        self.conversation_configs[conversation_id]["document_ids"] = []
        return True

    # ========== 深度推理管理方法 ==========

    def is_deep_reasoning_enabled(self, conversation_id: str) -> bool:
        """
        检查会话是否启用了深度推理

        Args:
            conversation_id: 会话ID

        Returns:
            bool: 是否启用深度推理
        """
        config = self.get_conversation_config(conversation_id)
        return config.get("deep_reasoning", False)

    def update_deep_reasoning(self, conversation_id: str, enabled: bool) -> bool:
        """
        更新会话的深度推理配置

        Args:
            conversation_id: 会话ID
            enabled: 是否启用深度推理

        Returns:
            bool: 是否成功更新
        """
        if conversation_id in self.conversation_configs:
            self.conversation_configs[conversation_id]["deep_reasoning"] = enabled
            return True
        return False

    # ========== 断点续传管理方法 ==========

    def set_partial_response(self, conversation_id: str, partial_content: str, message_id: Optional[str] = None) -> bool:
        """
        保存部分生成的响应内容（用于断点续传）

        Args:
            conversation_id: 会话ID
            partial_content: 部分生成的内容
            message_id: 消息ID（可选）

        Returns:
            bool: 是否成功保存
        """
        if conversation_id not in self.conversation_configs:
            return False

        self.conversation_configs[conversation_id]["partial_response"] = {
            "content": partial_content,
            "message_id": message_id,
            "timestamp": datetime.now()
        }
        return True

    def get_partial_response(self, conversation_id: str) -> Optional[dict]:
        """
        获取部分生成的响应内容

        Args:
            conversation_id: 会话ID

        Returns:
            dict: 包含 content, message_id, timestamp 的字典，如果不存在返回 None
        """
        if conversation_id not in self.conversation_configs:
            return None

        return self.conversation_configs[conversation_id].get("partial_response")

    def clear_partial_response(self, conversation_id: str) -> bool:
        """
        清除部分生成的响应内容（完成生成后调用）

        Args:
            conversation_id: 会话ID

        Returns:
            bool: 是否成功清除
        """
        if conversation_id in self.conversation_configs:
            if "partial_response" in self.conversation_configs[conversation_id]:
                del self.conversation_configs[conversation_id]["partial_response"]
            return True
        return False

    def has_partial_response(self, conversation_id: str) -> bool:
        """
        检查会话是否有未完成的部分响应

        Args:
            conversation_id: 会话ID

        Returns:
            bool: 是否有未完成的部分响应
        """
        partial = self.get_partial_response(conversation_id)
        return partial is not None and partial.get("content", "").strip() != ""

    def update_last_message_content(self, conversation_id: str, content: str) -> bool:
        """
        更新最后一条消息的内容（用于续传完成后合并内容）

        Args:
            conversation_id: 会话ID
            content: 完整的内容

        Returns:
            bool: 是否成功更新
        """
        if conversation_id not in self.conversations:
            return False

        messages = self.conversations[conversation_id]
        if messages and messages[-1].role == "assistant":
            # 更新最后一条助手消息的内容
            messages[-1].content = content
            return True
        return False

    def get_last_message(self, conversation_id: str) -> Optional[Message]:
        """
        获取会话中的最后一条消息

        Args:
            conversation_id: 会话ID

        Returns:
            Message: 最后一条消息，如果会话不存在或无消息返回 None
        """
        if conversation_id not in self.conversations:
            return None

        messages = self.conversations[conversation_id]
        return messages[-1] if messages else None
