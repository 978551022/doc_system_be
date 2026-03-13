"""
请求和响应Schema定义
使用Pydantic进行数据验证
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


# ========== 文档相关Schema ==========

class DocumentUploadResponse(BaseModel):
    """文档上传响应"""
    documentId: str = Field(..., description="文档ID")
    filename: str = Field(..., description="文件名")
    fileSize: int = Field(..., description="文件大小（字节）")
    fileType: str = Field(..., description="文件类型")
    status: str = Field(..., description="处理状态")
    uploadedAt: str = Field(..., description="上传时间")
    category: Optional[str] = Field(None, description="分类")
    tags: Optional[List[str]] = Field(None, description="标签列表")
    description: Optional[str] = Field(None, description="描述")
    
    class Config:
        json_schema_extra = {
            "example": {
                "documentId": "doc_123",
                "filename": "报告.pdf",
                "fileSize": 1024000,
                "fileType": "pdf",
                "status": "processing",
                "uploadedAt": "2023-01-01T10:00:00Z",
                "category": "工作",
                "tags": ["月度", "总结"],
                "description": "月度工作报告"
            }
        }


class DocumentListItem(BaseModel):
    """文档列表项"""
    documentId: str
    filename: str
    fileType: str
    fileSize: int
    category: Optional[str] = None
    tags: Optional[List[str]] = None
    description: Optional[str] = None
    thumbnailUrl: Optional[str] = None
    status: str
    createdAt: str
    updatedAt: str


class DocumentListResponse(BaseModel):
    """文档列表响应"""
    total: int = Field(..., description="总文档数")
    page: int = Field(..., description="当前页码")
    pageSize: int = Field(..., description="每页数量")
    documents: List[DocumentListItem] = Field(..., description="文档列表")


class DocumentDetail(BaseModel):
    """文档详情"""
    documentId: str
    filename: str
    fileType: str
    fileSize: int
    category: Optional[str] = None
    tags: Optional[List[str]] = None
    description: Optional[str] = None
    storageKey: str
    previewUrl: Optional[str] = None
    downloadUrl: str
    status: str
    pageCount: Optional[int] = None
    extractedText: bool
    ocrProcessed: bool
    vectorized: bool
    createdAt: str
    updatedAt: str


class DocumentUpdateResponse(BaseModel):
    """文档更新响应"""
    success: bool
    updatedAt: str


class DocumentDeleteResponse(BaseModel):
    """文档删除响应"""
    success: bool
    deletedAt: str


class BatchOperationResponse(BaseModel):
    """批量操作响应"""
    action: str
    total: int
    success: int
    failed: int
    results: List[Dict[str, Any]]


# ========== 搜索相关Schema ==========

class SearchHighlight(BaseModel):
    """搜索高亮"""
    page: int
    text: str
    score: float


class SearchResultItem(BaseModel):
    """搜索结果项"""
    documentId: str
    filename: str
    relevance: float
    highlights: List[SearchHighlight]
    metadata: Dict[str, Any]


class SearchResponse(BaseModel):
    """搜索响应"""
    total: int
    page: int
    pageSize: int
    results: List[SearchResultItem]


class SearchSuggestion(BaseModel):
    """搜索建议"""
    text: str
    type: str  # history, popular, related
    count: int


class SearchSuggestionsResponse(BaseModel):
    """搜索建议响应"""
    suggestions: List[SearchSuggestion]


class HotSearchItem(BaseModel):
    """热门搜索项"""
    keyword: str
    count: int
    period: Optional[str] = None


# ========== 文档内容相关Schema ==========

class PageContent(BaseModel):
    """页面内容"""
    pageNumber: int
    content: str
    hasImage: bool
    imageUrl: Optional[str] = None


class DocumentContentResponse(BaseModel):
    """文档内容响应"""
    documentId: str
    totalPages: int
    pages: List[PageContent]


class ProcessStep(BaseModel):
    """处理步骤"""
    name: str
    status: str  # pending, processing, completed, failed
    time: Optional[str] = None


class ProcessStatusResponse(BaseModel):
    """处理状态响应"""
    status: str  # pending, processing, completed, failed
    progress: int
    steps: List[ProcessStep]
    error: Optional[str] = None


class ReparseResponse(BaseModel):
    """重新解析响应"""
    jobId: str
    status: str
    estimatedTime: int


# ========== 标签相关Schema ==========

class TagItem(BaseModel):
    """标签项"""
    name: str
    count: int
    color: str
    createdAt: str


class TagsResponse(BaseModel):
    """标签列表响应"""
    tags: List[TagItem]


class CreateTagResponse(BaseModel):
    """创建标签响应"""
    name: str
    color: str
    createdAt: str
    message: Optional[str] = None


class UpdateTagResponse(BaseModel):
    """更新标签响应"""
    success: bool
    updatedAt: str


class DeleteTagResponse(BaseModel):
    """删除标签响应"""
    success: bool
    deletedAt: str


# ========== 分类相关Schema ==========

class CategoryItem(BaseModel):
    """分类项"""
    name: str
    icon: Optional[str] = None
    documentCount: int
    createdAt: str
    children: Optional[List["CategoryItem"]] = None


class CategoriesResponse(BaseModel):
    """分类列表响应"""
    categories: List[CategoryItem]


class CreateCategoryResponse(BaseModel):
    """创建分类响应"""
    name: str
    icon: str
    createdAt: str


class DeleteCategoryResponse(BaseModel):
    """删除分类响应"""
    success: bool
    deletedAt: str


# ========== 统计相关Schema ==========

class StorageInfo(BaseModel):
    """存储信息"""
    total: int
    used: int
    byType: Dict[str, int]


class DocumentStatistics(BaseModel):
    """文档统计"""
    total: int
    byMonth: List[Dict[str, Any]]


class SearchStatistics(BaseModel):
    """搜索统计"""
    total: int
    successful: int
    successRate: float


class DownloadStatistics(BaseModel):
    """下载统计"""
    total: int


class UsageStatisticsResponse(BaseModel):
    """使用统计响应"""
    storage: StorageInfo
    documents: DocumentStatistics
    searches: SearchStatistics
    downloads: DownloadStatistics
    period: str


class RecentActivity(BaseModel):
    """最近活动"""
    uploads: int
    searches: int
    updates: int
    period: str


class ReportSummary(BaseModel):
    """报告摘要"""
    totalDocuments: int
    totalPages: int
    totalWords: int
    averageLength: Dict[str, Any]


class DocumentReportResponse(BaseModel):
    """文档分析报告响应"""
    summary: ReportSummary
    recentActivity: RecentActivity
    recommendations: List[str]
