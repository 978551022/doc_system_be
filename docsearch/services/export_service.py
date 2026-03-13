"""
会话导出服务
将对话内容导出为文本文件，并提供下载链接
"""
import os
import uuid
from datetime import datetime, timedelta
from typing import List, Optional
from fastapi import HTTPException
import logging

from ..schemas.intelligent_search_schemas import ExportConversationRequest

logger = logging.getLogger("app.docsearch.export")


class ConversationExportService:
    """会话导出服务"""

    def __init__(self):
        # 导出文件存储目录
        self.export_dir = "static/exports"
        os.makedirs(self.export_dir, exist_ok=True)

        # 文件有效期（默认7天）
        self.expiration_days = 7

    def export_conversation(
        self,
        conversation_id: str,
        messages: List,
        export_request: ExportConversationRequest,
        title: Optional[str] = None,
        base_url: Optional[str] = None
    ) -> dict:
        """
        导出会话内容为文本文件

        Args:
            conversation_id: 会话ID
            messages: 消息列表
            export_request: 导出请求
            title: 会话标题（可选）
            base_url: 基础URL（可选，用于生成完整下载链接）

        Returns:
            dict: 包含下载链接等信息的字典
        """
        try:
            # 生成文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"conversation_{conversation_id}_{timestamp}.{export_request.format}"
            file_path = os.path.join(self.export_dir, filename)

            # 生成文件内容
            content = self._generate_content(
                messages,
                export_request.format,
                export_request.include_metadata,
                export_request.include_references,
                conversation_id,
                title
            )

            # 写入文件
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)

            # 计算过期时间
            expires_at = datetime.now() + timedelta(days=self.expiration_days)

            # 生成下载URL
            # 如果提供了base_url，则生成完整的HTTP链接，否则使用相对路径
            relative_path = f"/static/exports/{filename}"
            download_url = f"{base_url}{relative_path}" if base_url else relative_path

            logger.info(f"会话 {conversation_id} 已导出到 {file_path}")

            return {
                "success": True,
                "conversation_id": conversation_id,
                "download_url": download_url,
                "filename": filename,
                "file_path": file_path,
                "message_count": len(messages),
                "expires_at": expires_at.isoformat()
            }

        except Exception as e:
            logger.error(f"导出会话失败: {str(e)}")
            raise HTTPException(status_code=500, detail=f"导出失败: {str(e)}")

    def _generate_content(
        self,
        messages: List,
        format_type: str,
        include_metadata: bool,
        include_references: bool,
        conversation_id: str,
        title: Optional[str] = None
    ) -> str:
        """
        生成文件内容

        Args:
            messages: 消息列表
            format_type: 格式类型（txt/markdown）
            include_metadata: 是否包含元数据
            include_references: 是否包含引用
            conversation_id: 会话ID
            title: 会话标题

        Returns:
            str: 生成的内容
        """
        if format_type == "markdown":
            return self._generate_markdown(
                messages, include_metadata, include_references, conversation_id, title
            )
        else:
            return self._generate_text(
                messages, include_metadata, include_references, conversation_id, title
            )

    def _generate_text(
        self,
        messages: List,
        include_metadata: bool,
        include_references: bool,
        conversation_id: str,
        title: Optional[str] = None
    ) -> str:
        """生成纯文本格式"""
        lines = []

        # 标题
        lines.append("=" * 60)
        lines.append(f"对话记录")
        if title:
            lines.append(f"标题: {title}")
        lines.append(f"会话ID: {conversation_id}")
        lines.append(f"导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("=" * 60)
        lines.append("")

        # 消息内容
        for i, msg in enumerate(messages, 1):
            role = msg.role if hasattr(msg, 'role') else msg.get('role', 'unknown')
            content = msg.content if hasattr(msg, 'content') else msg.get('content', '')
            timestamp = msg.timestamp if hasattr(msg, 'timestamp') else msg.get('timestamp')

            # 角色名称
            role_name = "用户" if role == "user" else "AI助手"

            # 消息头部
            if include_metadata and timestamp:
                lines.append(f"[{i}] {role_name} - {timestamp}")
            else:
                lines.append(f"[{i}] {role_name}")

            # 消息内容
            lines.append(content)

            # 文档引用
            if include_references:
                doc_id = msg.document_id if hasattr(msg, 'document_id') else msg.get('document_id')
                if doc_id:
                    lines.append(f"[引用文档: {doc_id}]")

            lines.append("")

        # 页脚
        lines.append("=" * 60)
        lines.append(f"共 {len(messages)} 条消息")
        lines.append("本文件由智能文档检索系统生成")
        lines.append("=" * 60)

        return "\n".join(lines)

    def _generate_markdown(
        self,
        messages: List,
        include_metadata: bool,
        include_references: bool,
        conversation_id: str,
        title: Optional[str] = None
    ) -> str:
        """生成Markdown格式"""
        lines = []

        # 标题
        lines.append("# 对话记录\n")
        if title:
            lines.append(f"**标题:** {title}\n")
        lines.append(f"**会话ID:** `{conversation_id}`\n")
        lines.append(f"**导出时间:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        lines.append("---\n")

        # 消息内容
        for i, msg in enumerate(messages, 1):
            role = msg.role if hasattr(msg, 'role') else msg.get('role', 'unknown')
            content = msg.content if hasattr(msg, 'content') else msg.get('content', '')
            timestamp = msg.timestamp if hasattr(msg, 'timestamp') else msg.get('timestamp')

            # 角色名称和样式
            if role == "user":
                lines.append(f"## 👤 用户 {i}\n")
            else:
                lines.append(f"## 🤖 AI助手 {i}\n")

            # 元数据
            if include_metadata and timestamp:
                lines.append(f"*{timestamp}*\n")

            # 消息内容
            lines.append(f"{content}\n")

            # 文档引用
            if include_references:
                doc_id = msg.document_id if hasattr(msg, 'document_id') else msg.get('document_id')
                if doc_id:
                    lines.append(f"> 📄 引用文档: `{doc_id}`\n")

            lines.append("---\n")

        # 页脚
        lines.append(f"\n***\n")
        lines.append(f"**共 {len(messages)} 条消息**\n")
        lines.append("*本文件由智能文档检索系统生成*\n")

        return "\n".join(lines)

    def cleanup_expired_files(self):
        """清理过期的导出文件"""
        try:
            cutoff_time = datetime.now() - timedelta(days=self.expiration_days)
            deleted_count = 0

            for filename in os.listdir(self.export_dir):
                file_path = os.path.join(self.export_dir, filename)
                if os.path.isfile(file_path):
                    file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                    if file_time < cutoff_time:
                        os.remove(file_path)
                        deleted_count += 1
                        logger.info(f"删除过期导出文件: {filename}")

            if deleted_count > 0:
                logger.info(f"清理了 {deleted_count} 个过期导出文件")

        except Exception as e:
            logger.error(f"清理过期文件失败: {str(e)}")


# 全局导出服务实例
export_service = ConversationExportService()
