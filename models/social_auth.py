"""
第三方登录模型
用于存储第三方平台登录绑定信息
"""
from tortoise import fields
from tortoise.models import Model
from models.model import User


class SocialAuth(Model):
    """第三方登录模型"""
    id = fields.IntField(pk=True)
    user: fields.ForeignKeyRelation[User] = fields.ForeignKeyField(
        "models.User",
        related_name="social_auths",
        on_delete=fields.CASCADE
    )
    provider = fields.CharField(max_length=50, description="第三方平台: wechat/qq/github等")
    provider_user_id = fields.CharField(max_length=100, description="第三方用户ID")
    access_token = fields.TextField(null=True, description="访问令牌")
    refresh_token = fields.TextField(null=True, description="刷新令牌")
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")
    updated_at = fields.DatetimeField(auto_now=True, description="更新时间")

    class Meta:
        table = "social_auth"
        unique_together = [("provider", "provider_user_id")]
        indexes = [
            "user_id",
        ]

    def __str__(self):
        return f"{self.provider} - {self.provider_user_id}"
