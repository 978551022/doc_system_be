from tortoise import fields
from tortoise.models import Model
from tortoise.validators import Validator
from datetime import datetime, timezone


class UsernameValidator(Validator):
    def __call__(self, value: str):
        if len(value) < 3:
            raise ValueError("用户名长度不能小于3")


class User(Model):
    """用户模型"""
    id = fields.IntField(pk=True)
    username = fields.CharField(max_length=50, unique=True, validators=[UsernameValidator()])
    phone = fields.CharField(max_length=20, unique=True, null=True, default=None)  # 修改：允许NULL
    phone_verified = fields.BooleanField(default=False)  # 新增：手机号是否已验证
    email = fields.CharField(max_length=100, index=True, null=True, default=None)  # 修改：允许NULL
    email_verified = fields.BooleanField(default=False)  # 新增：邮箱是否已验证
    avatar = fields.CharField(max_length=255, null=True, default='')  # 存储头像文件路径
    is_active = fields.BooleanField(default=True)
    is_superuser = fields.BooleanField(default=False)
    is_guest = fields.BooleanField(default=False)  # 新增：是否为访客账号
    wechat_openid = fields.CharField(max_length=100, unique=True, null=True, default=None)  # 新增：微信OpenID
    wechat_unionid = fields.CharField(max_length=100, null=True, default=None)  # 新增：微信UnionID
    register_method = fields.CharField(max_length=20, default='password')  # 新增：注册方式
    last_login_at = fields.DatetimeField(null=True, default=None)  # 新增：最后登录时间
    hashed_password = fields.CharField(max_length=255)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    class Meta:
        table = "users"
        ordering = ["-created_at"]

    def __str__(self):
        return self.username


class Event(Model):
    name = fields.CharField(max_length=50)
    description = fields.TextField()
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)
    location = fields.CharField(max_length=100)

    class Meta:
        table = "events"
        ordering = ["-created_at"]
        indexes = [
            ("name", ),
        ]
        unique_together = [
            ("name", "updated_at"),
        ]



