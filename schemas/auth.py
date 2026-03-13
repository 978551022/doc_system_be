"""
认证相关的Pydantic模型
定义请求和响应的数据结构
"""
from pydantic import BaseModel, Field, EmailStr, field_validator
from typing import Optional


# ==================== 请求模型 ====================

class PasswordLoginRequest(BaseModel):
    """密码登录请求"""
    identifier: str = Field(..., description="手机号/邮箱/用户名", min_length=1)
    password: str = Field(..., description="密码", min_length=1)


class SMSLoginRequest(BaseModel):
    """短信验证码登录请求"""
    phone: str = Field(..., description="手机号")
    code: str = Field(..., description="验证码", min_length=4, max_length=8)

    @field_validator('phone')
    @classmethod
    def validate_phone(cls, v):
        import re
        if not re.match(r'^1[3-9]\d{9}$', v):
            raise ValueError('手机号格式不正确')
        return v


class WechatLoginRequest(BaseModel):
    """微信登录请求"""
    code: str = Field(..., description="微信OAuth2授权码")


class PasswordRegisterRequest(BaseModel):
    """用户名密码注册请求"""
    username: str = Field(..., description="用户名", min_length=3, max_length=50)
    password: str = Field(..., description="密码", min_length=1)
    email: Optional[EmailStr] = Field(None, description="邮箱")
    phone: Optional[str] = Field(None, description="手机号")

    @field_validator('phone')
    @classmethod
    def validate_phone(cls, v):
        if v is not None:
            import re
            if not re.match(r'^1[3-9]\d{9}$', v):
                raise ValueError('手机号格式不正确')
        return v


class PhoneRegisterRequest(BaseModel):
    """手机验证码注册请求"""
    phone: str = Field(..., description="手机号")
    code: str = Field(..., description="验证码", min_length=4, max_length=8)
    password: str = Field(..., description="密码", min_length=1)
    username: Optional[str] = Field(None, description="用户名（可选）")

    @field_validator('phone')
    @classmethod
    def validate_phone(cls, v):
        import re
        if not re.match(r'^1[3-9]\d{9}$', v):
            raise ValueError('手机号格式不正确')
        return v


class SendVerificationRequest(BaseModel):
    """发送验证码请求"""
    target: str = Field(..., description="手机号或邮箱")
    type: str = Field(..., description="验证码类型: register/login/reset_password")

    @field_validator('type')
    @classmethod
    def validate_type(cls, v):
        valid_types = ['register', 'login', 'reset_password']
        if v not in valid_types:
            raise ValueError(f'验证码类型必须是: {", ".join(valid_types)}')
        return v


class VerifyCodeRequest(BaseModel):
    """验证验证码请求"""
    target: str = Field(..., description="手机号或邮箱")
    code: str = Field(..., description="验证码")
    type: str = Field(..., description="验证码类型: register/login/reset_password")


class PasswordResetRequest(BaseModel):
    """请求密码重置"""
    identifier: str = Field(..., description="手机号或邮箱")


class PasswordResetConfirmRequest(BaseModel):
    """确认密码重置"""
    code: str = Field(..., description="验证码")
    new_password: str = Field(..., description="新密码", min_length=1)
    identifier: str = Field(..., description="手机号或邮箱")


# ==================== 响应模型 ====================

class UserInfo(BaseModel):
    """用户信息"""
    user_id: str
    username: str
    phone: Optional[str] = None
    phone_verified: bool = False
    email: Optional[str] = None
    email_verified: bool = False
    avatar: Optional[str] = None
    is_guest: bool = False
    register_method: str = "password"
    created_at: Optional[str] = None


class TokenResponse(BaseModel):
    """Token响应"""
    success: bool
    access_token: Optional[str] = None
    token_type: str = "bearer"
    user_info: Optional[UserInfo] = None
    message: Optional[str] = None


class RegisterResponse(BaseModel):
    """注册响应"""
    success: bool
    user_id: Optional[str] = None
    access_token: Optional[str] = None
    token_type: str = "bearer"
    user_info: Optional[UserInfo] = None
    message: Optional[str] = None


class SendVerificationResponse(BaseModel):
    """发送验证码响应"""
    success: bool
    message: str
    expire_minutes: Optional[int] = None


class VerifyCodeResponse(BaseModel):
    """验证验证码响应"""
    success: bool
    message: str


class PasswordResetResponse(BaseModel):
    """密码重置响应"""
    success: bool
    message: str


class WechatQRCodeResponse(BaseModel):
    """微信二维码响应"""
    success: bool
    qr_url: Optional[str] = None
    state: Optional[str] = None
    message: Optional[str] = None


class GuestLoginResponse(BaseModel):
    """访客登录响应"""
    success: bool
    access_token: Optional[str] = None
    token_type: str = "bearer"
    user_info: Optional[UserInfo] = None
    message: Optional[str] = None
