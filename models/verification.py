"""
验证码模型
用于存储手机验证码和邮箱验证码
"""
from tortoise import fields
from tortoise.models import Model
from datetime import datetime, timezone


class VerificationCode(Model):
    """验证码模型"""
    id = fields.IntField(pk=True)
    target = fields.CharField(max_length=100, description="手机号或邮箱")
    code = fields.CharField(max_length=10, description="验证码")
    type = fields.CharField(max_length=20, description="验证码类型: register/login/reset_password")
    expired_at = fields.DatetimeField(description="过期时间")
    used = fields.BooleanField(default=False, description="是否已使用")
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")

    class Meta:
        table = "verification_code"
        indexes = [
            ("target", "type"),
            ("expired_at",),
        ]

    def __str__(self):
        return f"{self.target} - {self.type}"

    @property
    def is_expired(self) -> bool:
        """检查验证码是否已过期"""
        return datetime.now(timezone.utc) > self.expired_at

    @property
    def is_valid(self) -> bool:
        """检查验证码是否有效（未使用且未过期）"""
        return not self.used and not self.is_expired
