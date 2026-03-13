"""
管理后台路由
提供存储管理、文件清理等功能
"""

from fastapi import APIRouter, Query, HTTPException
from typing import Optional
from lib.rag.file_cleanup_manager import FileCleanupManager
import logging

logger = logging.getLogger("app")

router = APIRouter()


@router.post("/cleanup-files")
async def cleanup_files(
    dry_run: bool = Query(False, description="试运行，不实际删除文件"),
    retain_days: int = Query(7, description="保留天数（默认7天）", ge=1, le=365)
):
    """
    清理过期的原始文件

    Args:
        dry_run: 是否为试运行模式（true=只统计不删除，false=实际删除）
        retain_days: 文件保留天数，超过此天数的文件将被清理

    Returns:
        dict: 清理结果统计

    示例:
        # 试运行，查看会删除哪些文件
        POST /admin/cleanup-files?dry_run=true&retain_days=7

        # 实际执行清理
        POST /admin/cleanup-files?dry_run=false&retain_days=7
    """
    try:
        cleanup_mgr = FileCleanupManager(retain_days=retain_days)
        result = await cleanup_mgr.cleanup_old_files(dry_run=dry_run)

        if not result.get("success"):
            raise HTTPException(status_code=500, detail=result.get("error"))

        # 记录清理日志
        if dry_run:
            logger.info(f"文件清理试运行：预计释放 {result.get('space_freed_mb', 0)} MB 空间")
        else:
            logger.info(f"文件清理完成：删除 {result.get('files_deleted_count', 0)} 个文件，释放 {result.get('space_freed_mb', 0)} MB 空间")

        return result

    except Exception as e:
        logger.error(f"文件清理失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"清理失败: {str(e)}")


@router.get("/storage-stats")
async def get_storage_stats():
    """
    获取存储统计信息

    Returns:
        dict: 存储统计信息，包括：
            - total_files: 文件总数
            - total_size_mb: 总占用空间（MB）
            - processed_docs: 已处理的文档数
            - pending_docs: 待处理的文档数
            - docs_with_files: 有原始文件的文档数
            - docs_without_files: 只有向量数据的文档数

    示例:
        GET /admin/storage-stats
    """
    try:
        cleanup_mgr = FileCleanupManager()
        stats = await cleanup_mgr.get_storage_stats()

        if not stats.get("success"):
            raise HTTPException(status_code=500, detail=stats.get("error"))

        return stats

    except Exception as e:
        logger.error(f"获取存储统计失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"获取统计失败: {str(e)}")


@router.post("/cleanup-single-file/{doc_id}")
async def cleanup_single_file(
    doc_id: str,
    delete_original: bool = Query(True, description="是否删除原始文件")
):
    """
    清理单个文档的原始文件

    Args:
        doc_id: 文档ID
        delete_original: 是否删除原始文件

    Returns:
        dict: 操作结果

    示例:
        POST /admin/cleanup-single-file/abc-123-def?delete_original=true
    """
    try:
        from lib.rag import Document
        import os
        import uuid

        # 验证文档ID格式
        try:
            uuid.UUID(doc_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="无效的文档ID格式")

        # 获取文档信息
        doc = await Document.get_or_none(id=doc_id)
        if not doc:
            raise HTTPException(status_code=404, detail="文档不存在")

        # 检查文档处理状态
        if doc.processing_status != 2:
            raise HTTPException(
                status_code=400,
                detail=f"文档尚未处理完成（当前状态：{doc.processing_status}），无法清理原始文件"
            )

        # 检查是否有原始文件
        if not doc.file_path or not os.path.exists(doc.file_path):
            return {
                "success": True,
                "message": "该文档没有原始文件或已被清理",
                "doc_id": doc_id,
                "filename": doc.filename
            }

        file_size = os.path.getsize(doc.file_path)

        if delete_original:
            # 删除原始文件
            os.remove(doc.file_path)

            # 清空数据库中的文件路径
            await doc.update_from_dict({"file_path": None}).save()

            logger.info(f"已清理文档原始文件: {doc.filename} ({file_size} bytes)")

            return {
                "success": True,
                "message": "原始文件已删除",
                "doc_id": doc_id,
                "filename": doc.filename,
                "file_size": file_size,
                "file_size_mb": round(file_size / 1024 / 1024, 2)
            }
        else:
            return {
                "success": True,
                "message": "原始文件保留",
                "doc_id": doc_id,
                "filename": doc.filename,
                "file_path": doc.file_path,
                "file_size": file_size,
                "file_size_mb": round(file_size / 1024 / 1024, 2)
            }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"清理单个文件失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"清理失败: {str(e)}")
