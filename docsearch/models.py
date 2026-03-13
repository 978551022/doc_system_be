"""
数据库模型定义
包含标签、分类、搜索历史、文档扩展等模型
"""
from tortoise.models import Model
from tortoise import fields
from tortoise.fields import CASCADE
from typing import Optional
import uuid


class DocumentTag(Model):
    """文档标签模型"""
    
    id = fields.UUIDField(pk=True, default=uuid.uuid4)
    name = fields.CharField(max_length=100, unique=True)
    color = fields.CharField(max_length=7, default="#1890ff")  # 标签颜色（十六进制）
    user_id = fields.CharField(max_length=100, null=True, index=True)  # 用户隔离
    created_at = fields.DatetimeField(auto_now_add=True)
    
    class Meta:
        table = "document_tags"
        app_label = "docsearch"
        db_table = "document_tags"
        default_connection = "default"
        indexes = [
            ("user_id",),
        ]
    
    def __str__(self):
        return self.name


class DocumentCategory(Model):
    """文档分类模型"""
    
    id = fields.UUIDField(pk=True, default=uuid.uuid4)
    name = fields.CharField(max_length=100)
    icon = fields.CharField(max_length=50, null=True)  # 分类图标
    parent = fields.ForeignKeyField("docsearch.DocumentCategory", related_name="children", null=True, on_delete=CASCADE)
    user_id = fields.CharField(max_length=100, null=True, index=True)  # 用户隔离
    created_at = fields.DatetimeField(auto_now_add=True)
    
    class Meta:
        table = "document_categories"
        app_label = "docsearch"
        db_table = "document_categories"
        default_connection = "default"
        indexes = [
            ("user_id",),
        ]
    
    def __str__(self):
        return self.name


class DocumentTagRelation(Model):
    """文档-标签关联模型（多对多关系）"""
    
    id = fields.UUIDField(pk=True, default=uuid.uuid4)
    document = fields.ForeignKeyField("documents.Document", related_name="tag_relations", on_delete=CASCADE)
    tag = fields.ForeignKeyField("docsearch.DocumentTag", related_name="document_relations", on_delete=CASCADE)
    created_at = fields.DatetimeField(auto_now_add=True)
    
    class Meta:
        table = "document_tag_relations"
        app_label = "docsearch"
        db_table = "document_tag_relations"
        default_connection = "default"
        unique_together = (("document", "tag"),)
    
    def __str__(self):
        return f"{self.document.filename} - {self.tag.name}"


class DocumentExtension(Model):
    """文档扩展信息模型"""
    
    id = fields.UUIDField(pk=True, default=uuid.uuid4)
    document = fields.OneToOneField("documents.Document", related_name="extension", on_delete=CASCADE)
    category = fields.ForeignKeyField("docsearch.DocumentCategory", related_name="documents", null=True, on_delete=CASCADE)
    description = fields.TextField(null=True)  # 文档描述
    
    # OCR相关字段
    ocr_text = fields.TextField(null=True)  # OCR识别的文本
    ocr_status = fields.IntField(default=0)  # 0: 未处理, 1: 处理中, 2: 完成, 3: 失败
    ocr_processed_at = fields.DatetimeField(null=True)  # OCR处理时间
    
    # 统计字段
    view_count = fields.IntField(default=0)  # 查看次数
    download_count = fields.IntField(default=0)  # 下载次数
    last_viewed_at = fields.DatetimeField(null=True)  # 最后查看时间
    
    # 解析状态
    page_count = fields.IntField(null=True)  # 文档页数
    extracted_text = fields.BooleanField(default=False)  # 是否已提取文本
    vectorized = fields.BooleanField(default=False)  # 是否已向量化
    
    # 预览相关
    preview_url = fields.CharField(max_length=500, null=True)  # 预览图URL
    thumbnail_url = fields.CharField(max_length=500, null=True)  # 缩略图URL
    
    updated_at = fields.DatetimeField(auto_now=True)
    
    class Meta:
        table = "document_extensions"
        app_label = "docsearch"
        db_table = "document_extensions"
        default_connection = "default"
        indexes = [
            ("category",),
            ("ocr_status",),
            ("view_count",),
        ]
    
    def __str__(self):
        return f"Extension for {self.document.filename}"


class SearchHistory(Model):
    """搜索历史模型"""
    
    id = fields.UUIDField(pk=True, default=uuid.uuid4)
    query = fields.CharField(max_length=500)
    search_type = fields.CharField(max_length=20)  # fulltext, semantic, tag, advanced
    results_count = fields.IntField(default=0)  # 搜索结果数量
    user_id = fields.CharField(max_length=100, null=True, index=True)  # 用户隔离
    
    # 高级搜索条件（JSON格式存储）
    filters = fields.JSONField(null=True)  # 存储筛选条件
    
    created_at = fields.DatetimeField(auto_now_add=True)
    
    class Meta:
        table = "search_history"
        app_label = "docsearch"
        db_table = "search_history"
        default_connection = "default"
        indexes = [
            ("user_id",),
            ("search_type",),
            ("created_at",),
        ]
        ordering = ["-created_at"]
    
    def __str__(self):
        return f"{self.search_type}: {self.query[:50]}"


class PopularSearch(Model):
    """热门搜索词模型（缓存热门搜索）"""
    
    id = fields.IntField(pk=True)
    keyword = fields.CharField(max_length=200, unique=True)
    search_count = fields.IntField(default=0)  # 搜索次数
    period = fields.CharField(max_length=20)  # week, month, all
    updated_at = fields.DatetimeField(auto_now=True)
    
    class Meta:
        table = "popular_searches"
        app_label = "docsearch"
        db_table = "popular_searches"
        default_connection = "default"
        indexes = [
            ("period",),
            ("search_count",),
        ]
        ordering = ["-search_count"]
    
    def __str__(self):
        return f"{self.keyword} ({self.search_count})"


class UsageStatistics(Model):
    """使用统计模型"""
    
    id = fields.IntField(pk=True)
    user_id = fields.CharField(max_length=100, index=True)
    
    # 统计维度
    period = fields.CharField(max_length=20)  # day, week, month, year
    date = fields.DateField()
    
    # 统计指标
    upload_count = fields.IntField(default=0)  # 上传文档数
    download_count = fields.IntField(default=0)  # 下载次数
    search_count = fields.IntField(default=0)  # 搜索次数
    view_count = fields.IntField(default=0)  # 查看次数
    
    # 存储统计（字节）
    storage_used = fields.BigIntField(default=0)
    
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)
    
    class Meta:
        table = "usage_statistics"
        app_label = "docsearch"
        db_table = "usage_statistics"
        default_connection = "default"
        unique_together = (("user_id", "period", "date"),)
        indexes = [
            ("user_id", "period"),
            ("date",),
        ]
        ordering = ["-date"]
    
    def __str__(self):
        return f"{self.user_id} - {self.period} - {self.date}"
