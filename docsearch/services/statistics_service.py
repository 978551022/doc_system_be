"""
统计分析服务
处理使用统计、热门搜索、文档分析报告等
"""
from typing import List, Dict, Any, Optional
import logging
from datetime import datetime, timedelta, timezone
from collections import defaultdict

from ..models import UsageStatistics, SearchHistory, DocumentExtension
from lib.rag.document_model import Document

logger = logging.getLogger("app.docsearch.statistics_service")


class StatisticsService:
    """统计分析服务"""
    
    async def get_usage_statistics(
        self,
        user_id: str,
        period: str = "week"
    ) -> Dict[str, Any]:
        """
        获取使用统计
        
        Args:
            user_id: 用户ID
            period: 统计周期（day, week, month, year）
            
        Returns:
            使用统计数据
        """
        try:
            # 计算日期范围
            end_date = datetime.now(timezone.utc).date()
            if period == "day":
                start_date = end_date - timedelta(days=1)
            elif period == "week":
                start_date = end_date - timedelta(days=7)
            elif period == "month":
                start_date = end_date - timedelta(days=30)
            else:  # year
                start_date = end_date - timedelta(days=365)
            
            # 存储统计
            storage_used = 0
            storage_by_type = defaultdict(int)
            
            documents = await Document.filter(user_id=user_id).all()
            for doc in documents:
                storage_used += doc.file_size
                file_type = self._get_file_type(doc.filename)
                storage_by_type[file_type] += doc.file_size
            
            # 文档统计
            documents_count = len(documents)
            documents_by_month = defaultdict(int)
            
            for doc in documents:
                month_key = doc.upload_time.strftime("%Y-%m")
                documents_by_month[month_key] += 1
            
            # 搜索统计
            search_records = await SearchHistory.filter(
                user_id=user_id,
                created_at__gte=datetime.combine(start_date, datetime.min.time())
            ).all()
            
            total_searches = len(search_records)
            successful_searches = sum(
                1 for record in search_records if record.results_count > 0
            )
            
            # 下载统计
            download_count = 0
            for doc in documents:
                ext = await DocumentExtension.get_or_none(document=doc)
                if ext:
                    download_count += ext.download_count or 0
            
            return {
                "storage": {
                    "total": 1073741824,  # 1GB
                    "used": storage_used,
                    "byType": dict(storage_by_type)
                },
                "documents": {
                    "total": documents_count,
                    "byMonth": [
                        {
                            "month": month,
                            "count": count
                        }
                        for month, count in sorted(documents_by_month.items())
                    ]
                },
                "searches": {
                    "total": total_searches,
                    "successful": successful_searches,
                    "successRate": successful_searches / total_searches if total_searches > 0 else 0
                },
                "downloads": {
                    "total": download_count
                },
                "period": period
            }
            
        except Exception as e:
            logger.error(f"获取使用统计失败: {str(e)}")
            raise
    
    async def get_hot_searches(
        self,
        user_id: Optional[str] = None,
        limit: int = 10,
        period: str = "week"
    ) -> List[Dict[str, Any]]:
        """
        获取热门搜索
        
        Args:
            user_id: 用户ID（None表示全局）
            limit: 返回数量
            period: 时间周期
            
        Returns:
            热门搜索列表
        """
        try:
            from .models import PopularSearch
            
            # 计算日期范围
            end_date = datetime.now(timezone.utc)
            if period == "week":
                start_date = end_date - timedelta(days=7)
            elif period == "month":
                start_date = end_date - timedelta(days=30)
            else:
                start_date = None
            
            if user_id:
                # 获取用户搜索历史
                query = SearchHistory.filter(user_id=user_id)
                if start_date:
                    query = query.filter(created_at__gte=start_date)
                
                history = await query.all()
                
                # 统计搜索词频率
                search_counts = defaultdict(int)
                for record in history:
                    search_counts[record.query] += record.results_count
                
                # 排序
                sorted_searches = sorted(
                    search_counts.items(),
                    key=lambda x: x[1],
                    reverse=True
                )[:limit]
                
                return [
                    {
                        "keyword": keyword,
                        "count": count
                    }
                    for keyword, count in sorted_searches
                ]
            else:
                # 获取全局热门搜索
                popular_searches = await PopularSearch.filter(
                    period=period
                ).order_by("-search_count").limit(limit).all()
                
                return [
                    {
                        "keyword": ps.keyword,
                        "count": ps.search_count
                    }
                    for ps in popular_searches
                ]
            
        except Exception as e:
            logger.error(f"获取热门搜索失败: {str(e)}")
            return []
    
    async def get_document_report(
        self,
        user_id: str
    ) -> Dict[str, Any]:
        """
        生成文档分析报告
        
        Args:
            user_id: 用户ID
            
        Returns:
            分析报告
        """
        try:
            # 获取所有文档
            documents = await Document.filter(user_id=user_id).all()
            
            # 基本统计
            total_documents = len(documents)
            total_pages = 0
            total_words = 0
            total_size = 0
            
            extensions = await DocumentExtension.filter(
                document__user_id=user_id
            ).all()
            
            for ext in extensions:
                doc = await Document.get_or_none(id=ext.document_id)
                if not doc:
                    continue
                    
                if ext.page_count:
                    total_pages += ext.page_count
                
                # 估算字数（简化处理）
                if ext.ocr_text:
                    total_words += len(ext.ocr_text.split())
                
                total_size += doc.file_size
            
            # 计算平均值
            avg_pages = total_pages / total_documents if total_documents > 0 else 0
            avg_words = total_words / total_documents if total_documents > 0 else 0
            avg_size = total_size / total_documents if total_documents > 0 else 0
            
            # 最近活动（简化处理）
            recent_uploads = await Document.filter(
                user_id=user_id,
                upload_time__gte=datetime.now(timezone.utc) - timedelta(days=7)
            ).count()
            
            recent_searches = await SearchHistory.filter(
                user_id=user_id,
                created_at__gte=datetime.now(timezone.utc) - timedelta(days=7)
            ).count()
            
            recent_updates = await DocumentExtension.filter(
                document__user_id=user_id,
                updated_at__gte=datetime.now(timezone.utc) - timedelta(days=7)
            ).count()
            
            # 生成建议
            recommendations = []
            
            # 检查未加标签的文档
            from .models import DocumentTagRelation
            untagged_count = 0
            for doc in documents:
                count = await DocumentTagRelation.filter(document=doc).count()
                if count == 0:
                    untagged_count += 1
            
            if untagged_count > 0:
                recommendations.append(
                    f"您有{untagged_count}个文档未添加标签，建议补充以便更好地组织文档"
                )
            
            # 检查文档分类
            from .models import DocumentCategory
            categories = await DocumentCategory.filter(user_id=user_id).count()
            if categories > 10:
                recommendations.append(
                    "分类数量较多，建议合并相似分类或使用标签来细化管理"
                )
            
            # 检查存储空间
            storage_used_mb = total_size / (1024 * 1024)
            if storage_used_mb > 500:
                recommendations.append(
                    f"当前已使用{storage_used_mb:.1f}MB存储空间，建议清理不常用的文档"
                )
            
            # 检查未处理的文档
            # 暂时跳过此检查，避免数据库查询复杂
            # unprocessed_count = await Document.filter(
            #     user_id=user_id,
            #     processing_status__in=[0, 1]
            # ).count()
            # if unprocessed_count > 0:
            #     recommendations.append(
            #         f"有{unprocessed_count}个文档尚未完成处理，请耐心等待"
            #     )
            
            return {
                "summary": {
                    "totalDocuments": total_documents,
                    "totalPages": total_pages,
                    "totalWords": total_words,
                    "averageLength": {
                        "pages": round(avg_pages, 1),
                        "words": round(avg_words, 0),
                        "sizeMB": round(avg_size / (1024 * 1024), 2)
                    }
                },
                "recentActivity": {
                    "uploads": recent_uploads,
                    "searches": recent_searches,
                    "updates": recent_updates,
                    "period": "last_7_days"
                },
                "recommendations": recommendations
            }
            
        except Exception as e:
            logger.error(f"生成文档分析报告失败: {str(e)}")
            raise
    
    async def update_daily_statistics(self, user_id: str):
        """
        更新每日统计数据（应该由定时任务调用）
        
        Args:
            user_id: 用户ID
        """
        try:
            today = datetime.now(timezone.utc).date()
            
            # 获取今日统计数据
            documents = await Document.filter(
                user_id=user_id,
                upload_time__date=today
            ).all()
            
            search_history = await SearchHistory.filter(
                user_id=user_id,
                created_at__date=today
            ).all()
            
            storage_used = sum(doc.file_size for doc in documents)
            
            # 更新或创建统计记录
            stats = await UsageStatistics.get_or_none(
                user_id=user_id,
                period="day",
                date=today
            )
            
            if stats:
                await UsageStatistics.filter(id=stats.id).update(
                    upload_count=len(documents),
                    search_count=len(search_history),
                    storage_used=storage_used
                )
            else:
                await UsageStatistics.create(
                    user_id=user_id,
                    period="day",
                    date=today,
                    upload_count=len(documents),
                    search_count=len(search_history),
                    storage_used=storage_used
                )
            
        except Exception as e:
            logger.error(f"更新每日统计失败: {str(e)}")
    
    # 私有辅助方法
    
    def _get_file_type(self, filename: str) -> str:
        """根据文件名获取文件类型"""
        import os
        ext = os.path.splitext(filename)[1].lower()
        type_map = {
            ".pdf": "pdf",
            ".docx": "docx",
            ".doc": "doc",
            ".xlsx": "xlsx",
            ".xls": "xls",
            ".pptx": "pptx",
            ".ppt": "ppt",
            ".txt": "txt",
            ".md": "md",
            ".jpg": "image",
            ".jpeg": "image",
            ".png": "image"
        }
        return type_map.get(ext, "unknown")


# 创建全局统计服务实例
statistics_service = StatisticsService()
