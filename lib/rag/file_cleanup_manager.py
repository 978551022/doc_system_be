"""
文件清理管理器
自动清理处理完成超过指定天数的原始文件
"""

import os
import time
import logging
from datetime import datetime, timedelta
from tortoise import connections
from .document_model import Document

logger = logging.getLogger("app")


class FileCleanupManager:
    """文件清理管理器"""

    def __init__(self, upload_dir: str = "./uploads", retain_days: int = 7):
        """
        初始化文件清理管理器

        Args:
            upload_dir: 上传文件目录
            retain_days: 保留天数（默认7天）
        """
        self.upload_dir = upload_dir
        self.retain_days = retain_days

    async def cleanup_old_files(self, dry_run: bool = False) -> dict:
        """
        清理超过保留期的原始文件

        Args:
            dry_run: 是否为试运行（不实际删除）

        Returns:
            dict: 清理统计信息
        """
        try:
            # 获取所有处理完成的文档
            processed_docs = await Document.filter(
                processing_status=2  # 已处理完成
            ).all()

            cutoff_time = datetime.now() - timedelta(days=self.retain_days)
            files_deleted = []
            space_freed = 0
            files_kept = []

            for doc in processed_docs:
                # 检查文件是否存在
                if not doc.file_path or not os.path.exists(doc.file_path):
                    continue

                file_stat = os.stat(doc.file_path)
                file_mod_time = datetime.fromtimestamp(file_stat.st_mtime)

                # 检查文件是否超过保留期
                if file_mod_time < cutoff_time:
                    file_size = file_stat.st_size

                    if dry_run:
                        # 试运行：只记录不删除
                        files_deleted.append({
                            "doc_id": str(doc.id),
                            "filename": doc.filename,
                            "file_path": doc.file_path,
                            "size": file_size,
                            "modified_time": file_mod_time
                        })
                        space_freed += file_size
                    else:
                        # 实际删除文件
                        os.remove(doc.file_path)
                        # 清空数据库中的文件路径
                        await doc.update_from_dict({"file_path": None}).save()

                        files_deleted.append({
                            "doc_id": str(doc.id),
                            "filename": doc.filename,
                            "size": file_size
                        })
                        space_freed += file_size

                        logger.info(f"已清理过期文件: {doc.filename} ({file_size} bytes)")
                else:
                    files_kept.append({
                        "doc_id": str(doc.id),
                        "filename": doc.filename,
                        "days_remaining": (cutoff_time - file_mod_time).days + self.retain_days
                    })

            return {
                "success": True,
                "dry_run": dry_run,
                "files_deleted_count": len(files_deleted),
                "files_kept_count": len(files_kept),
                "space_freed": space_freed,
                "space_freed_mb": round(space_freed / 1024 / 1024, 2),
                "deleted_files": files_deleted[:10],  # 只返回前10个
                "retain_days": self.retain_days
            }

        except Exception as e:
            logger.error(f"文件清理失败: {str(e)}")
            return {
                "success": False,
                "error": str(e)
            }

    async def get_storage_stats(self) -> dict:
        """
        获取存储统计信息

        Returns:
            dict: 存储统计
        """
        try:
            # 统计uploads目录大小
            total_size = 0
            file_count = 0

            for root, dirs, files in os.walk(self.upload_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    if os.path.isfile(file_path):
                        total_size += os.path.getsize(file_path)
                        file_count += 1

            # 统计数据库中的文档
            total_docs = await Document.all().count()
            processed_docs = await Document.filter(processing_status=2).count()
            pending_docs = await Document.filter(processing_status__in=[0, 1]).count()

            return {
                "success": True,
                "upload_directory": self.upload_dir,
                "total_files": file_count,
                "total_size_bytes": total_size,
                "total_size_mb": round(total_size / 1024 / 1024, 2),
                "total_docs_in_db": total_docs,
                "processed_docs": processed_docs,
                "pending_docs": pending_docs,
                "docs_with_files": file_count,  # 有原始文件的文档数
                "docs_without_files": total_docs - file_count  # 只有向量数据的文档数
            }

        except Exception as e:
            logger.error(f"获取存储统计失败: {str(e)}")
            return {
                "success": False,
                "error": str(e)
            }


# 使用示例
async def cleanup_example():
    """清理示例"""
    cleanup_mgr = FileCleanupManager(retain_days=7)

    # 先试运行，看看会删除哪些文件
    result = await cleanup_mgr.cleanup_old_files(dry_run=True)
    print("试运行结果:", result)

    # 如果确认没问题，实际执行清理
    if result["space_freed_mb"] > 0:
        result = await cleanup_mgr.cleanup_old_files(dry_run=False)
        print(f"清理完成，释放空间: {result['space_freed_mb']} MB")

    # 查看存储统计
    stats = await cleanup_mgr.get_storage_stats()
    print("存储统计:", stats)
