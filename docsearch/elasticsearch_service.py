"""
Elasticsearch服务
处理文档索引、全文检索等功能
"""
from typing import Dict, List, Optional, Any
from elasticsearch import AsyncElasticsearch, NotFoundError
from elasticsearch.helpers import async_bulk
import logging
from .elasticsearch_config import settings

logger = logging.getLogger("app.docsearch.elasticsearch")


class ElasticsearchService:
    """Elasticsearch服务类"""
    
    def __init__(self):
        """初始化Elasticsearch客户端"""
        self.client = None
        self.index_name = settings.documents_index
    
    async def connect(self):
        """连接到Elasticsearch"""
        try:
            self.client = AsyncElasticsearch(
                hosts=settings.hosts,
                http_auth=settings.http_auth,
                timeout=settings.timeout,
                max_retries=settings.max_retries
            )
            # 测试连接
            await self.client.ping()
            logger.info("Elasticsearch连接成功")
        except Exception as e:
            logger.error(f"Elasticsearch连接失败: {str(e)}")
            raise
    
    async def disconnect(self):
        """断开Elasticsearch连接"""
        if self.client:
            await self.client.close()
            logger.info("Elasticsearch连接已关闭")
    
    async def create_index(self):
        """创建文档索引"""
        if await self.client.indices.exists(index=self.index_name):
            logger.info(f"索引 {self.index_name} 已存在")
            return
        
        # 定义索引mapping
        mapping = {
            "mappings": {
                "properties": {
                    "document_id": {"type": "keyword"},
                    "filename": {
                        "type": "text",
                        "fields": {
                            "keyword": {"type": "keyword"}
                        }
                    },
                    "file_type": {"type": "keyword"},
                    "content": {
                        "type": "text",
                        "analyzer": "ik_max_word"
                    },
                    "ocr_text": {
                        "type": "text",
                        "analyzer": "ik_max_word"
                    },
                    "category": {"type": "keyword"},
                    "tags": {"type": "keyword"},
                    "user_id": {"type": "keyword"},
                    "file_size": {"type": "long"},
                    "created_at": {"type": "date"},
                    "updated_at": {"type": "date"}
                }
            },
            "settings": {
                "number_of_shards": 1,
                "number_of_replicas": 1,
                "analysis": {
                    "analyzer": {
                        "ik_max_word": {
                            "type": "standard"
                        }
                    }
                }
            }
        }
        
        await self.client.indices.create(index=self.index_name, body=mapping)
        logger.info(f"索引 {self.index_name} 创建成功")
    
    async def index_document(self, document_data: Dict[str, Any]):
        """索引单个文档"""
        try:
            await self.client.index(
                index=self.index_name,
                id=document_data["document_id"],
                body=document_data,
                refresh=True
            )
            logger.info(f"文档 {document_data['document_id']} 索引成功")
        except Exception as e:
            logger.error(f"文档索引失败: {str(e)}")
            raise
    
    async def bulk_index_documents(self, documents: List[Dict[str, Any]]):
        """批量索引文档"""
        try:
            actions = [
                {
                    "_index": self.index_name,
                    "_id": doc["document_id"],
                    "_source": doc
                }
                for doc in documents
            ]
            
            success, failed = await async_bulk(
                self.client,
                actions,
                refresh=True
            )
            
            logger.info(f"批量索引完成: 成功 {success}, 失败 {len(failed)}")
            return success, failed
        except Exception as e:
            logger.error(f"批量索引失败: {str(e)}")
            raise
    
    async def search_documents(
        self,
        query: str,
        user_id: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None,
        page: int = 1,
        size: int = 20,
        highlight: bool = True
    ) -> Dict[str, Any]:
        """
        全文检索文档
        
        Args:
            query: 搜索关键词
            user_id: 用户ID（用于权限过滤）
            filters: 筛选条件（category, tags, file_type等）
            page: 页码
            size: 每页数量
            highlight: 是否高亮
            
        Returns:
            搜索结果
        """
        try:
            # 构建查询
            es_query = {
                "query": {
                    "bool": {
                        "must": [
                            {
                                "multi_match": {
                                    "query": query,
                                    "fields": [
                                        "filename^2",  # 文件名权重2倍
                                        "content",
                                        "ocr_text^1.5"  # OCR文本权重1.5倍
                                    ],
                                    "type": "best_fields",
                                    "operator": "and"
                                }
                            }
                        ],
                        "filter": []
                    }
                },
                "from": (page - 1) * size,
                "size": size,
                "sort": [{"_score": {"order": "desc"}}]
            }
            
            # 添加高亮配置
            if highlight:
                es_query["highlight"] = {
                    "pre_tags": ["<b>"],
                    "post_tags": ["</b>"],
                    "fields": {
                        "content": {"fragment_size": 150, "number_of_fragments": 3},
                        "ocr_text": {"fragment_size": 150, "number_of_fragments": 3}
                    }
                }
            
            # 添加用户ID过滤
            if user_id:
                es_query["query"]["bool"]["filter"].append({
                    "term": {"user_id": user_id}
                })
            
            # 添加其他过滤条件
            if filters:
                if "category" in filters:
                    es_query["query"]["bool"]["filter"].append({
                        "term": {"category": filters["category"]}
                    })
                
                if "tags" in filters and filters["tags"]:
                    es_query["query"]["bool"]["filter"].append({
                        "terms": {"tags": filters["tags"]}
                    })
                
                if "file_type" in filters and filters["file_type"]:
                    es_query["query"]["bool"]["filter"].append({
                        "terms": {"file_type": filters["file_type"]}
                    })
                
                if "date_range" in filters and filters["date_range"]:
                    es_query["query"]["bool"]["filter"].append({
                        "range": {
                            "created_at": {
                                "gte": filters["date_range"]["start"],
                                "lte": filters["date_range"]["end"]
                            }
                        }
                    })
            
            # 执行搜索
            result = await self.client.search(index=self.index_name, body=es_query)
            
            # 格式化结果
            return self._format_search_result(result)
            
        except Exception as e:
            logger.error(f"搜索失败: {str(e)}")
            raise
    
    async def advanced_search(
        self,
        conditions: List[Dict[str, Any]],
        logic: str = "AND",
        sort_by: str = "_score",
        order: str = "desc",
        page: int = 1,
        size: int = 20
    ) -> Dict[str, Any]:
        """
        高级搜索
        
        Args:
            conditions: 搜索条件列表
            logic: 逻辑关系（AND/OR）
            sort_by: 排序字段
            order: 排序方式
            page: 页码
            size: 每页数量
            
        Returns:
            搜索结果
        """
        try:
            # 构建bool查询
            bool_query = {"must": [] if logic == "AND" else []}
            
            for condition in conditions:
                field = condition["field"]
                operator = condition["operator"]
                value = condition["value"]
                
                # 根据操作符构建查询条件
                if operator == "contains":
                    bool_query["must"].append({
                        "match": {field: value}
                    })
                elif operator == "startsWith":
                    bool_query["must"].append({
                        "prefix": {field: value}
                    })
                elif operator == "equals":
                    bool_query["must"].append({
                        "term": {field: value}
                    })
                elif operator == "after":
                    bool_query["must"].append({
                        "range": {field: {"gt": value}}
                    })
                elif operator == "before":
                    bool_query["must"].append({
                        "range": {field: {"lt": value}}
                    })
            
            es_query = {
                "query": {"bool": bool_query},
                "from": (page - 1) * size,
                "size": size,
                "sort": [{sort_by: {"order": order}}]
            }
            
            # 执行搜索
            result = await self.client.search(index=self.index_name, body=es_query)
            
            # 格式化结果
            return self._format_search_result(result)
            
        except Exception as e:
            logger.error(f"高级搜索失败: {str(e)}")
            raise
    
    async def delete_document(self, document_id: str):
        """删除文档索引"""
        try:
            await self.client.delete(index=self.index_name, id=document_id)
            logger.info(f"文档 {document_id} 索引删除成功")
        except NotFoundError:
            logger.warning(f"文档 {document_id} 索引不存在")
        except Exception as e:
            logger.error(f"删除索引失败: {str(e)}")
            raise
    
    async def update_document(self, document_id: str, update_data: Dict[str, Any]):
        """更新文档索引"""
        try:
            await self.client.update(
                index=self.index_name,
                id=document_id,
                body={"doc": update_data},
                refresh=True
            )
            logger.info(f"文档 {document_id} 索引更新成功")
        except Exception as e:
            logger.error(f"更新索引失败: {str(e)}")
            raise
    
    async def get_suggestions(
        self,
        query: str,
        limit: int = 5
    ) -> List[str]:
        """获取搜索建议"""
        try:
            # 使用completion suggester或prefix查询
            result = await self.client.search(
                index=self.index_name,
                body={
                    "size": limit,
                    "_source": ["filename"],
                    "query": {
                        "prefix": {
                            "filename.keyword": {
                                "value": query,
                                "case_insensitive": True
                            }
                        }
                    }
                }
            )
            
            suggestions = [
                hit["_source"]["filename"]
                for hit in result["hits"]["hits"]
            ]
            
            return suggestions[:limit]
            
        except Exception as e:
            logger.error(f"获取搜索建议失败: {str(e)}")
            return []
    
    def _format_search_result(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """格式化搜索结果"""
        hits = result["hits"]["hits"]
        total = result["hits"]["total"]["value"]
        
        formatted_results = []
        for hit in hits:
            formatted_hit = {
                "document_id": hit["_id"],
                "score": hit["_score"],
                "source": hit["_source"],
                "highlights": hit.get("highlight", {})
            }
            formatted_results.append(formatted_hit)
        
        return {
            "total": total,
            "results": formatted_results
        }


# 创建全局Elasticsearch服务实例
elasticsearch_service = ElasticsearchService()
