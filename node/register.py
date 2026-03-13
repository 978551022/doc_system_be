"""
用户注册接口
"""
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, field_validator
import re
from typing import Optional, Union

from models.model import User
from node.jwt21 import get_password_hash, create_access_token
from datetime import timedelta

router = APIRouter(tags=["user register"])


class UserRegister(BaseModel):
    """用户注册模型"""
    username: str
    password: str
    email: Union[str, None] = None
    phone: Union[str, None] = None

    @field_validator('username')
    @classmethod
    def validate_username(cls, v):
        if len(v) < 3:
            raise ValueError('用户名长度不能小于3位')
        if len(v) > 50:
            raise ValueError('用户名长度不能超过50位')
        if not re.match(r'^[a-zA-Z0-9_]+$', v):
            raise ValueError('用户名只能包含字母、数字和下划线')
        return v

    @field_validator('password')
    @classmethod
    def validate_password_strength(cls, v):
        if len(v) < 6:
            raise ValueError('密码长度至少6位')
        return v

    @field_validator('email')
    @classmethod
    def validate_email(cls, v):
        # 将空字符串转为None
        if v is not None and isinstance(v, str) and v.strip() == '':
            return None
        # 验证邮箱格式
        if v is not None and isinstance(v, str):
            if not re.match(r'^[^@]+@[^@]+\.[^@]+$', v):
                raise ValueError('请输入有效的邮箱地址')
        return v

    @field_validator('phone')
    @classmethod
    def validate_phone(cls, v):
        # 将空字符串转为None
        if v is not None and isinstance(v, str) and v.strip() == '':
            return None
        # 验证手机号格式
        if v is not None and isinstance(v, str):
            cleaned = re.sub(r'\D', '', v)
            if not re.match(r'^1[3-9]\d{9}$', cleaned):
                raise ValueError('请输入有效的手机号码')
        return v


class Token(BaseModel):
    """Token响应模型"""
    access_token: str
    token_type: str
    username: str


@router.post("/register", response_model=Token)
async def register_user(user_data: UserRegister):
    """
    用户注册接口

    Args:
        user_data: 用户注册信息

    Returns:
        Token: 包含访问令牌和用户信息

    Raises:
        HTTPException: 用户名已存在或其他错误
    """
    try:
        # 检查用户名是否已存在
        existing_user = await User.get_or_none(username=user_data.username)
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="用户名已存在"
            )

        # 将空字符串转换为None
        email = user_data.email if user_data.email and user_data.email.strip() else None
        phone = user_data.phone if user_data.phone and user_data.phone.strip() else None

        # 检查手机号是否已被使用
        if phone:
            existing_phone = await User.get_or_none(phone=phone)
            if existing_phone:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="该手机号已被注册"
                )

        # 检查邮箱是否已被使用
        if email:
            existing_email = await User.get_or_none(email=email)
            if existing_email:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="该邮箱已被注册"
                )

        # 创建新用户
        hashed_password = get_password_hash(user_data.password)

        # 准备用户数据，设置默认空字符串
        user_dict = {
            'username': user_data.username,
            'hashed_password': hashed_password,
            'email': email or '',
            'phone': phone or '',
            'is_active': True,
            'is_superuser': False
        }

        new_user = await User.create(**user_dict)

        # 生成访问令牌（30天有效期）
        access_token_expires = timedelta(days=30)
        access_token = create_access_token(
            data={"sub": new_user.username, "scope": "me"},
            expires_delta=access_token_expires
        )

        return Token(
            access_token=access_token,
            token_type="bearer",
            username=new_user.username
        )

    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"注册失败: {str(e)}"
        )
