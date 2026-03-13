"""
DocSearch - 个人文档检索子应用主文件
"""
from fastapi import FastAPI
import logging

from .routers.document_router import router as document_router
from .routers.search_router import router as search_router
from .routers.tag_router import router as tag_router
from .routers.statistics_router import router as statistics_router
from .routers.intelligent_search_router import router as intelligent_search_router
from .routers.user_router import router as user_router

logger = logging.getLogger("app.docsearch")

# 创建FastAPI子应用实例
docsearch = FastAPI(
    title="Document Search API",
    description="个人文档检索和智能搜索服务API，支持文档RAG检索和大模型对话",
    version="2.0.0",
    tags=["docsearch"],
    docs_url="/docs",
    openapi_url="/openapi.json"
)


# ========== 基础端点 ==========

@docsearch.get("/")
async def root():
    """根路径"""
    return {
        "message": "Document Search API is running",
        "version": "1.0.0",
        "docs": "/docs"
    }


@docsearch.get("/health")
async def health_check():
    """健康检查"""
    return {
        "status": "healthy",
        "service": "docsearch"
    }


# ========== 注册路由 ==========

# 文档管理路由
docsearch.include_router(document_router, tags=["文档管理"])

# 搜索服务路由
docsearch.include_router(search_router, tags=["搜索服务"])

# 标签分类路由
docsearch.include_router(tag_router, tags=["标签分类"])

# 统计分析路由
docsearch.include_router(statistics_router, tags=["统计分析"])

# 智能检索路由（RAG + 大模型对话）
docsearch.include_router(intelligent_search_router, tags=["智能检索"])

# 用户资料管理路由
docsearch.include_router(user_router, tags=["用户资料管理"])


# ========== 启动和关闭事件 ==========

@docsearch.on_event("startup")
async def startup_event():
    """应用启动时执行"""
    logger.info("DocSearch应用启动中...")
    
    # 初始化Elasticsearch连接
    from .elasticsearch_service import elasticsearch_service
    try:
        await elasticsearch_service.connect()
        await elasticsearch_service.create_index()
        logger.info("Elasticsearch连接成功")
    except Exception as e:
        logger.warning(f"Elasticsearch连接失败（部分功能可能不可用）: {str(e)}")
    
    # 初始化搜索服务
    from .services.search_service import init_search_service
    from lib.rag.document_processor import DocumentProcessor
    document_processor = DocumentProcessor()
    init_search_service(document_processor)
    
    logger.info("DocSearch应用启动完成")


@docsearch.on_event("shutdown")
async def shutdown_event():
    """应用关闭时执行"""
    logger.info("DocSearch应用关闭中...")
    
    # 关闭Elasticsearch连接
    from .elasticsearch_service import elasticsearch_service
    try:
        await elasticsearch_service.disconnect()
    except Exception as e:
        logger.error(f"关闭Elasticsearch连接失败: {str(e)}")
    
    logger.info("DocSearch应用关闭完成")
