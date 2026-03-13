"""
搜索服务
处理全文检索、语义搜索、高级搜索等
"""
from typing import List, Dict, Any, Optional
import logging
from datetime import datetime, timezone

from ..models import SearchHistory, PopularSearch, DocumentTagRelation
from ..elasticsearch_service import elasticsearch_service
from lib.rag.document_processor import DocumentProcessor

logger = logging.getLogger("app.docsearch.search_service")


class SearchService:
    """搜索服务"""
    
    def __init__(self, document_processor: DocumentProcessor):
        """
        初始化搜索服务
        
        Args:
            document_processor: 文档处理器实例
        """
        self.document_processor = document_processor
    
    async def fulltext_search(
        self,
        query: str,
        user_id: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None,
        page: int = 1,
        page_size: int = 20,
        highlight: bool = True
    ) -> Dict[str, Any]:
        """
        全文检索
        
        Args:
            query: 搜索关键词
            user_id: 用户ID
            filters: 筛选条件
            page: 页码
            page_size: 每页数量
            highlight: 是否高亮
            
        Returns:
            搜索结果
        """
        try:
            # 执行Elasticsearch搜索
            es_result = await elasticsearch_service.search_documents(
                query=query,
                user_id=user_id,
                filters=filters,
                page=page,
                size=page_size,
                highlight=highlight
            )
            
            # 记录搜索历史
            await self._record_search_history(
                query=query,
                search_type="fulltext",
                results_count=es_result["total"],
                user_id=user_id,
                filters=filters
            )
            
            # 更新热门搜索
            await self._update_popular_search(query)
            
            # 格式化结果
            results = []
            for hit in es_result["results"]:
                source = hit["source"]
                highlights = hit.get("highlights", {})
                
                # 构建高亮列表
                highlight_list = []
                if "content" in highlights:
                    for hl in highlights["content"]:
                        highlight_list.append({
                            "page": 1,  # 默认第1页
                            "text": hl,
                            "score": hit["score"]
                        })
                if "ocr_text" in highlights:
                    for hl in highlights["ocr_text"]:
                        highlight_list.append({
                            "page": 1,
                            "text": f"[OCR] {hl}",
                            "score": hit["score"]
                        })
                
                result_item = {
                    "documentId": source["document_id"],
                    "filename": source["filename"],
                    "relevance": hit["score"],
                    "highlights": highlight_list,
                    "metadata": {
                        "category": source.get("category"),
                        "fileType": source.get("file_type"),
                        "createdAt": source.get("created_at")
                    }
                }
                results.append(result_item)
            
            return {
                "total": es_result["total"],
                "page": page,
                "pageSize": page_size,
                "results": results
            }
            
        except Exception as e:
            logger.error(f"全文检索失败: {str(e)}")
            raise
    
    async def semantic_search(
        self,
        query: str,
        user_id: Optional[str] = None,
        threshold: float = 0.7,
        max_results: int = 10
    ) -> List[Dict[str, Any]]:
        """
        语义搜索（基于向量）
        
        Args:
            query: 搜索查询
            user_id: 用户ID
            threshold: 相似度阈值
            max_results: 最大结果数
            
        Returns:
            搜索结果
        """
        try:
            # TODO: 实现语义搜索
            # 这里需要基于用户的文档collection进行向量搜索
            # 暂时返回空列表
            
            logger.info(f"语义搜索: {query}, 用户: {user_id}")
            
            # 记录搜索历史
            await self._record_search_history(
                query=query,
                search_type="semantic",
                results_count=0,
                user_id=user_id
            )
            
            return []
            
        except Exception as e:
            logger.error(f"语义搜索失败: {str(e)}")
            raise
    
    async def tag_search(
        self,
        tag: str,
        user_id: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """
        按标签搜索文档
        
        Args:
            tag: 标签名称
            user_id: 用户ID
            page: 页码
            page_size: 每页数量
            
        Returns:
            搜索结果
        """
        try:
            from .models import DocumentTag, Document
            
            # 获取标签
            tag_obj = await DocumentTag.get_or_none(name=tag, user_id=user_id)
            if not tag_obj:
                return {
                    "total": 0,
                    "page": page,
                    "pageSize": page_size,
                    "documents": []
                }
            
            # 获取该标签下的文档
            offset = (page - 1) * page_size
            relations = await DocumentTagRelation.filter(
                tag=tag_obj
            ).prefetch_related("document").offset(offset).limit(page_size).all()
            
            # 获取总数
            total = await DocumentTagRelation.filter(tag=tag_obj).count()
            
            # 格式化结果
            documents = []
            for rel in relations:
                doc = rel.document
                documents.append({
                    "documentId": str(doc.id),
                    "filename": doc.filename,
                    "fileType": document_service._get_file_type(doc.filename),
                    "fileSize": doc.file_size,
                    "createdAt": doc.upload_time.isoformat()
                })
            
            return {
                "total": total,
                "page": page,
                "pageSize": page_size,
                "documents": documents
            }
            
        except Exception as e:
            logger.error(f"标签搜索失败: {str(e)}")
            raise
    
    async def get_suggestions(
        self,
        query: str,
        user_id: Optional[str] = None,
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        获取搜索建议
        
        Args:
            query: 输入的关键词
            user_id: 用户ID
            limit: 建议数量
            
        Returns:
            建议列表
        """
        try:
            suggestions = []
            
            # 1. 从Elasticsearch获取文件名建议
            filename_suggestions = await elasticsearch_service.get_suggestions(query, limit)
            for filename in filename_suggestions:
                suggestions.append({
                    "text": filename,
                    "type": "document",
                    "count": 1
                })
            
            # 2. 从搜索历史获取建议
            if user_id:
                history_suggestions = await SearchHistory.filter(
                    user_id=user_id,
                    query__icontains=query
                ).order_by("-created_at").limit(limit).all()
                
                for hist in history_suggestions:
                    # 避免重复
                    if not any(s["text"] == hist.query for s in suggestions):
                        suggestions.append({
                            "text": hist.query,
                            "type": "history",
                            "count": hist.results_count
                        })
            
            # 3. 从热门搜索获取建议
            popular_suggestions = await PopularSearch.filter(
                keyword__icontains=query
            ).order_by("-search_count").limit(limit).all()
            
            for popular in popular_suggestions:
                if not any(s["text"] == popular.keyword for s in suggestions):
                    suggestions.append({
                        "text": popular.keyword,
                        "type": "popular",
                        "count": popular.search_count
                    })
            
            # 限制数量
            return suggestions[:limit]
            
        except Exception as e:
            logger.error(f"获取搜索建议失败: {str(e)}")
            return []
    
    async def advanced_search(
        self,
        conditions: List[Dict[str, Any]],
        logic: str = "AND",
        user_id: Optional[str] = None,
        sort_by: str = "relevance",
        order: str = "desc",
        page: int = 1,
        page_size: int = 20
    ) -> Dict[str, Any]:
        """
        高级搜索
        
        Args:
            conditions: 搜索条件列表
            logic: 逻辑关系（AND/OR）
            user_id: 用户ID
            sort_by: 排序字段
            order: 排序方式
            page: 页码
            page_size: 每页数量
            
        Returns:
            搜索结果
        """
        try:
            # 执行高级搜索
            es_result = await elasticsearch_service.advanced_search(
                conditions=conditions,
                logic=logic,
                sort_by=sort_by,
                order=order,
                page=page,
                size=page_size
            )
            
            # 记录搜索历史
            await self._record_search_history(
                query="|".join([f"{c['field']}{c['operator']}{c['value']}" for c in conditions]),
                search_type="advanced",
                results_count=es_result["total"],
                user_id=user_id,
                filters={"conditions": conditions}
            )
            
            # 格式化结果
            results = []
            for hit in es_result["results"]:
                source = hit["source"]
                results.append({
                    "documentId": source["document_id"],
                    "filename": source["filename"],
                    "relevance": hit["score"],
                    "metadata": {
                        "category": source.get("category"),
                        "fileType": source.get("file_type"),
                        "createdAt": source.get("created_at")
                    }
                })
            
            return {
                "total": es_result["total"],
                "page": page,
                "pageSize": page_size,
                "results": results
            }
            
        except Exception as e:
            logger.error(f"高级搜索失败: {str(e)}")
            raise
    
    async def get_hot_searches(
        self,
        limit: int = 10,
        period: str = "week"
    ) -> List[Dict[str, Any]]:
        """
        获取热门搜索
        
        Args:
            limit: 返回数量
            period: 时间周期（week, month, all）
            
        Returns:
            热门搜索列表
        """
        try:
            popular_searches = await PopularSearch.filter(
                period=period
            ).order_by("-search_count").limit(limit).all()
            
            return [
                {
                    "keyword": ps.keyword,
                    "count": ps.search_count,
                    "period": period
                }
                for ps in popular_searches
            ]
            
        except Exception as e:
            logger.error(f"获取热门搜索失败: {str(e)}")
            return []
    
    # 私有辅助方法
    
    async def _record_search_history(
        self,
        query: str,
        search_type: str,
        results_count: int,
        user_id: Optional[str],
        filters: Optional[Dict[str, Any]] = None
    ):
        """记录搜索历史"""
        try:
            await SearchHistory.create(
                query=query,
                search_type=search_type,
                results_count=results_count,
                user_id=user_id,
                filters=filters
            )
        except Exception as e:
            logger.warning(f"记录搜索历史失败: {str(e)}")
    
    async def _update_popular_search(self, query: str):
        """更新热门搜索"""
        try:
            # 获取或创建记录
            popular = await PopularSearch.get_or_none(keyword=query, period="week")
            if popular:
                await PopularSearch.filter(id=popular.id).update(
                    search_count=popular.search_count + 1,
                    updated_at=datetime.now(timezone.utc)
                )
            else:
                await PopularSearch.create(
                    keyword=query,
                    search_count=1,
                    period="week"
                )
        except Exception as e:
            logger.warning(f"更新热门搜索失败: {str(e)}")


# 创建全局搜索服务实例（延迟初始化，避免循环依赖）
search_service = None


def init_search_service(document_processor: DocumentProcessor):
    """初始化搜索服务"""
    global search_service
    search_service = SearchService(document_processor)
    return search_service
