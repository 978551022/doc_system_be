from tortoise.models import Model
from tortoise import fields
from typing import Optional
import uuid


class Document(Model):
    """文档模型，用于存储上传的文档信息"""
    
    # 文档唯一标识符
    id = fields.UUIDField(pk=True, default=uuid.uuid4)
    
    # 文档原始文件名
    filename = fields.CharField(max_length=255)
    
    # 文档存储路径
    file_path = fields.CharField(max_length=500)
    
    # 文档大小（字节）
    file_size = fields.BigIntField()
    
    # 文档类型（MIME类型）
    content_type = fields.CharField(max_length=100, null=True)
    
    # 文档上传时间
    upload_time = fields.DatetimeField(auto_now_add=True)
    
    # 文档处理状态
    # 0: 上传完成, 1: 处理中, 2: 处理完成, 3: 处理失败
    processing_status = fields.IntField(default=0)
    
    # 向量数据库中的集合名称
    collection_name = fields.CharField(max_length=100, null=True)
    
    # 文档摘要
    summary = fields.TextField(null=True)
    
    # 关联的用户ID（如果需要用户隔离）
    user_id = fields.CharField(max_length=100, null=True)
    
    class Meta:
        table = "documents"
        ordering = ["-upload_time"]
        app_label = "documents"
        default_connection = "default"