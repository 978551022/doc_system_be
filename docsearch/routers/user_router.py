"""
用户资料管理路由
集成到 docsearch 子应用中，提供用户头像上传、个人资料编辑等功能
参考 node/user_profile.py 实现
"""
from typing import Optional, Annotated, Union
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from pydantic import BaseModel, field_validator
import os
import uuid
from PIL import Image
import io
import re
import logging

from models.model import User
from node.jwt21 import get_current_active_user, verify_password, get_password_hash

logger = logging.getLogger("app.docsearch.user")

router = APIRouter(prefix="/user", tags=["用户资料管理"])

# 确保头像存储目录存在
AVATAR_DIR = "static/avatars"
os.makedirs(AVATAR_DIR, exist_ok=True)


class UserProfileUpdate(BaseModel):
    """用户资料更新模型"""
    email: Optional[str] = None
    phone: Optional[str] = None

    @field_validator('email', 'phone')
    @classmethod
    def validate_optional_fields(cls, v):
        # 允许None、空字符串或空格
        if v is not None and v.strip() == '':
            return None
        return v

    @field_validator('email')
    @classmethod
    def validate_email_format(cls, v):
        if v is not None and v.strip():
            # 使用简单的邮箱验证
            if not re.match(r'^[^@]+@[^@]+\.[^@]+$', v):
                raise ValueError('请输入有效的邮箱地址')
        return v

    @field_validator('phone')
    @classmethod
    def validate_phone_format(cls, v):
        if v is not None and v.strip():
            # 去除空格和特殊字符，只保留数字
            cleaned = re.sub(r'\D', '', v)
            # 验证手机号码格式（这里以中国大陆手机号为例）
            if not re.match(r'^1[3-9]\d{9}$', cleaned):
                raise ValueError('请输入有效的手机号码')
        return v


class UserProfileResponse(BaseModel):
    """用户资料响应模型"""
    username: str
    email: Optional[str] = None
    phone: Optional[str] = None
    avatar: Optional[str] = None


class PasswordUpdate(BaseModel):
    """密码更新模型"""
    old_password: str
    new_password: str

    @field_validator('new_password')
    @classmethod
    def validate_password_strength(cls, v):
        if len(v) < 8:
            raise ValueError('密码长度至少8位')
        if not re.search(r'[A-Z]', v):
            raise ValueError('密码必须包含至少一个大写字母')
        if not re.search(r'[a-z]', v):
            raise ValueError('密码必须包含至少一个小写字母')
        if not re.search(r'\d', v):
            raise ValueError('密码必须包含至少一个数字')
        if not re.search(r'[!@#$%^&*(),.?":{}|<>]', v):
            raise ValueError('密码必须包含至少一个特殊字符')
        return v


def validate_image(file: UploadFile) -> bool:
    """
    验证上传的文件是否为有效的图片

    Args:
        file: 上传的文件对象

    Returns:
        bool: 是否为有效图片
    """
    if not file:
        return False

    if file.content_type not in ["image/jpeg", "image/png", "image/jpg"]:
        return False

    # 获取文件大小
    file.file.seek(0, 2)  # 移动到文件末尾
    file_size = file.file.tell()  # 获取文件大小
    file.file.seek(0)  # 重置文件指针

    if file_size > 10 * 1024 * 1024:  # 10MB
        return False

    # 尝试打开图片以验证其有效性
    try:
        image = Image.open(io.BytesIO(file.file.read()))
        image.verify()
        file.file.seek(0)  # 重置文件指针供后续使用
        return True
    except Exception:
        file.file.seek(0)  # 重置文件指针
        return False


def save_avatar_image(file: UploadFile) -> str:
    """
    保存头像图片并返回相对路径

    Args:
        file: 上传的文件对象

    Returns:
        str: 头像相对路径

    Raises:
        HTTPException: 保存失败时抛出异常
    """
    try:
        # 生成唯一文件名
        ext = file.filename.split('.')[-1] if '.' in file.filename else 'jpg'
        # 确保扩展名是允许的格式
        if ext.lower() not in ['jpg', 'jpeg', 'png']:
            ext = 'jpg'
        filename = f"{uuid.uuid4()}.{ext}"
        filepath = os.path.join(AVATAR_DIR, filename)

        # 检查目录是否存在，如果不存在则创建
        os.makedirs(os.path.dirname(filepath), exist_ok=True)

        # 保存文件
        with open(filepath, "wb") as buffer:
            content = file.file.read()
            buffer.write(content)

        # 返回完整路径（包含 /api/v1 前缀）
        return f"/api/v1/{AVATAR_DIR}/{filename}"
    except Exception as e:
        logger.error(f"保存头像失败: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"保存头像失败: {str(e)}"
        )


@router.get("/me", response_model=UserProfileResponse)
async def get_user_profile(current_user: User = Depends(get_current_active_user)):
    """
    获取当前用户信息

    Args:
        current_user: 当前登录用户

    Returns:
        UserProfileResponse: 用户资料信息
    """
    try:
        logger.info(f"获取用户信息: {current_user.username}")
        return UserProfileResponse(
            username=current_user.username,
            email=current_user.email or None,
            phone=current_user.phone or None,
            avatar=current_user.avatar or None
        )
    except Exception as e:
        logger.error(f"获取用户信息失败: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取用户信息失败: {str(e)}"
        )


@router.put("/me/profile", response_model=UserProfileResponse)
async def update_user_profile(
        profile_update: UserProfileUpdate,
        current_user: User = Depends(get_current_active_user)
):
    """
    更新用户基本信息（邮箱、手机号）

    Args:
        profile_update: 用户资料更新数据
        current_user: 当前登录用户

    Returns:
        UserProfileResponse: 更新后的用户资料信息
    """
    try:
        logger.info(f"用户 {current_user.username} 请求更新资料: {profile_update.model_dump(exclude_unset=True)}")

        # 更新数据库中的用户信息
        updated_data = profile_update.model_dump(exclude_unset=True)
        for key, value in updated_data.items():
            setattr(current_user, key, value)

        await current_user.save()

        logger.info(f"用户 {current_user.username} 资料更新成功")

        return UserProfileResponse(
            username=current_user.username,
            email=current_user.email or None,
            phone=current_user.phone or None,
            avatar=current_user.avatar or None
        )
    except ValueError as e:
        logger.error(f"更新用户信息失败(验证错误): {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"更新用户信息失败: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"更新用户信息失败: {str(e)}"
        )


@router.post("/me/avatar")
async def update_user_avatar(
        file: Annotated[UploadFile, File(description="用户头像图片，支持jpg/png格式，最大10MB")],
        current_user: User = Depends(get_current_active_user)
):
    """
    更新用户头像

    Args:
        file: 上传的图片文件
        current_user: 当前登录用户

    Returns:
        dict: 包含消息和头像路径的响应
    """
    try:
        logger.info(f"用户 {current_user.username} 开始上传头像: {file.filename}")

        # 检查是否有文件上传
        if not file:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="请选择要上传的图片文件"
            )

        # 验证文件
        if not validate_image(file):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="无效的图片文件。请上传jpg/png格式且大小不超过10MB的图片。"
            )

        # 更新头像前检查
        if current_user.avatar and os.path.exists(current_user.avatar.split("v1/")[-1]):
            os.remove(current_user.avatar.split("v1/")[-1])
            logger.info(f"用户 {current_user.username} 删除旧头像: {current_user.avatar.split('v1/')[-1]}")
            current_user.avatar = None
            await current_user.save()

        # 保存头像
        avatar_path = save_avatar_image(file)

        # 更新数据库中的用户头像路径
        current_user.avatar = avatar_path
        await current_user.save()

        logger.info(f"用户 {current_user.username} 头像上传成功: {avatar_path}")

        return {"message": "头像更新成功", "avatar": avatar_path}
    except HTTPException:
        # 重新抛出已经定义的HTTP异常
        raise
    except Exception as e:
        logger.error(f"更新头像失败: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"更新头像失败: {str(e)}"
        )


@router.put("/me/password")
async def update_user_password(
        password_update: PasswordUpdate,
        current_user: User = Depends(get_current_active_user)
):
    """
    更新用户密码

    Args:
        password_update: 密码更新数据（包含旧密码和新密码）
        current_user: 当前登录用户

    Returns:
        dict: 包含消息的响应
    """
    try:
        logger.info(f"用户 {current_user.username} 请求更新密码")

        # 验证旧密码
        if not verify_password(password_update.old_password, current_user.hashed_password):
            logger.warning(f"用户 {current_user.username} 旧密码验证失败")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="旧密码不正确"
            )

        # 验证新密码强度
        # 这里会触发PasswordUpdate模型中的验证器
        password_update.validate_password_strength(password_update.new_password)

        # 更新密码
        current_user.hashed_password = get_password_hash(password_update.new_password)
        await current_user.save()

        logger.info(f"用户 {current_user.username} 密码更新成功")

        return {"message": "密码更新成功"}
    except ValueError as e:
        logger.error(f"更新密码失败(验证错误): {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except HTTPException:
        # 重新抛出已经定义的HTTP异常
        raise
    except Exception as e:
        logger.error(f"更新密码失败: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"更新密码失败: {str(e)}"
        )


@router.delete("/me/delete/avatar")
async def delete_user_avatar(
        current_user: User = Depends(get_current_active_user)
):
    """
    删除用户头像

    Args:
        current_user: 当前登录用户

    Returns:
        dict: 删除结果
    """
    try:
        logger.info(f"用户 {current_user.username} 删除头像")
        # 判断用户头像是否存在且有效，不存在则返回错误，存在则删除
        if not current_user.avatar or not os.path.exists(current_user.avatar.split("v1/")[-1]):
            logger.warning(f"用户 {current_user.username} 头像不存在")
            return {"message": "头像不存在", "code": 400}
        os.remove(current_user.avatar.split("v1/")[-1])
        current_user.avatar = None
        await current_user.save()
        logger.info(f"用户 {current_user.username} 头像删除成功")
        return {"message": "头像删除成功", "code": 200}
    except Exception as e:
        logger.error(f"删除头像失败: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除头像失败: {str(e)}"
        )
