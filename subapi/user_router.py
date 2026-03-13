"""
用户管理路由模块
提供用户头像上传、个人信息编辑、密码修改等功能
"""

from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends, status
from typing import Optional
from pydantic import BaseModel, Field, EmailStr
from models.model import User
from passlib.context import CryptContext
import os
import uuid
from datetime import datetime
import logging

logger = logging.getLogger("app")

# 创建路由实例
router = APIRouter()

# 密码加密上下文
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# 头像存储配置
AVATAR_DIR = "./static/avatars"
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

# 确保头像目录存在
os.makedirs(AVATAR_DIR, exist_ok=True)


# ==================== Pydantic 模型 ====================

class UserProfileResponse(BaseModel):
    """用户信息响应模型"""
    id: int
    username: str
    email: Optional[str] = None
    phone: Optional[str] = None
    avatar: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class UserProfileUpdateRequest(BaseModel):
    """用户信息更新请求模型"""
    username: Optional[str] = Field(None, min_length=3, max_length=50, description="用户名，最少3个字符")
    email: Optional[str] = Field(None, max_length=100, description="邮箱地址")
    phone: Optional[str] = Field(None, max_length=11, description="手机号")

    class Config:
        json_schema_extra = {
            "example": {
                "username": "newusername",
                "email": "user@example.com",
                "phone": "13800138000"
            }
        }


class PasswordChangeRequest(BaseModel):
    """修改密码请求模型"""
    old_password: str = Field(..., min_length=6, description="当前密码")
    new_password: str = Field(..., min_length=6, description="新密码，最少6个字符")
    confirm_password: str = Field(..., min_length=6, description="确认新密码")

    class Config:
        json_schema_extra = {
            "example": {
                "old_password": "oldpassword123",
                "new_password": "newpassword123",
                "confirm_password": "newpassword123"
            }
        }


# ==================== 工具函数 ====================

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """验证密码"""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """生成密码哈希"""
    return pwd_context.hash(password)


def validate_file_extension(filename: str) -> bool:
    """验证文件扩展名"""
    if not filename:
        return False
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return ext in ALLOWED_EXTENSIONS


def generate_avatar_filename(user_id: int, original_filename: str) -> str:
    """生成唯一的头像文件名"""
    ext = original_filename.rsplit(".", 1)[-1].lower() if "." in original_filename else "jpg"
    return f"avatar_{user_id}_{uuid.uuid4().hex[:8]}.{ext}"


# ==================== API 接口 ====================

@router.get("/users/{user_id}/profile", response_model=UserProfileResponse)
async def get_user_profile(user_id: int):
    """
    获取用户个人信息
    
    Args:
        user_id: 用户ID
        
    Returns:
        用户个人信息
    """
    user = await User.get_or_none(id=user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    return UserProfileResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        phone=user.phone,
        avatar=user.avatar,
        is_active=user.is_active,
        created_at=user.created_at,
        updated_at=user.updated_at
    )


@router.put("/users/{user_id}/profile", response_model=UserProfileResponse)
async def update_user_profile(user_id: int, request: UserProfileUpdateRequest):
    """
    更新用户个人信息
    
    Args:
        user_id: 用户ID
        request: 更新请求体
        
    Returns:
        更新后的用户信息
    """
    user = await User.get_or_none(id=user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    # 构建更新字典
    update_data = {}
    
    if request.username is not None:
        # 检查用户名是否已被占用
        existing_user = await User.get_or_none(username=request.username)
        if existing_user and existing_user.id != user_id:
            raise HTTPException(status_code=400, detail="用户名已被占用")
        update_data["username"] = request.username
    
    if request.email is not None:
        # 检查邮箱是否已被占用
        if request.email:
            existing_user = await User.get_or_none(email=request.email)
            if existing_user and existing_user.id != user_id:
                raise HTTPException(status_code=400, detail="邮箱已被占用")
        update_data["email"] = request.email
    
    if request.phone is not None:
        # 检查手机号是否已被占用
        if request.phone:
            existing_user = await User.get_or_none(phone=request.phone)
            if existing_user and existing_user.id != user_id:
                raise HTTPException(status_code=400, detail="手机号已被占用")
        update_data["phone"] = request.phone
    
    if update_data:
        await user.update_from_dict(update_data).save()
        # 重新获取更新后的用户信息
        user = await User.get(id=user_id)
    
    logger.info(f"用户信息更新成功: user_id={user_id}")
    
    return UserProfileResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        phone=user.phone,
        avatar=user.avatar,
        is_active=user.is_active,
        created_at=user.created_at,
        updated_at=user.updated_at
    )


@router.post("/users/{user_id}/avatar")
async def upload_avatar(
    user_id: int,
    file: UploadFile = File(..., description="头像文件，支持JPG、PNG格式，大小不超过10MB")
):
    """
    上传用户头像
    
    Args:
        user_id: 用户ID
        file: 头像文件
        
    Returns:
        上传结果和头像URL
    """
    # 验证用户存在
    user = await User.get_or_none(id=user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    # 验证文件类型
    if not validate_file_extension(file.filename):
        raise HTTPException(
            status_code=400, 
            detail=f"不支持的文件格式，仅支持 {', '.join(ALLOWED_EXTENSIONS).upper()} 格式"
        )
    
    # 读取文件内容
    file_content = await file.read()
    
    # 验证文件大小
    if len(file_content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="文件大小超过10MB限制")
    
    # 删除旧头像文件（如果存在）
    if user.avatar:
        old_avatar_path = os.path.join(".", user.avatar.lstrip("/"))
        if os.path.exists(old_avatar_path):
            try:
                os.remove(old_avatar_path)
                logger.info(f"已删除旧头像: {old_avatar_path}")
            except Exception as e:
                logger.warning(f"删除旧头像失败: {e}")
    
    # 生成新文件名并保存
    new_filename = generate_avatar_filename(user_id, file.filename)
    file_path = os.path.join(AVATAR_DIR, new_filename)
    
    with open(file_path, "wb") as f:
        f.write(file_content)
    
    # 更新用户头像路径
    avatar_url = f"/static/avatars/{new_filename}"
    await user.update_from_dict({"avatar": avatar_url}).save()
    
    logger.info(f"头像上传成功: user_id={user_id}, path={avatar_url}")
    
    return {
        "message": "头像上传成功",
        "avatar": avatar_url
    }


@router.post("/users/{user_id}/password")
async def change_password(user_id: int, request: PasswordChangeRequest):
    """
    修改用户密码
    
    Args:
        user_id: 用户ID
        request: 密码修改请求
        
    Returns:
        操作结果
    """
    # 验证用户存在
    user = await User.get_or_none(id=user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    # 验证新密码与确认密码一致
    if request.new_password != request.confirm_password:
        raise HTTPException(status_code=400, detail="新密码与确认密码不一致")
    
    # 验证旧密码正确
    if not verify_password(request.old_password, user.hashed_password):
        raise HTTPException(status_code=400, detail="当前密码错误")
    
    # 验证新密码与旧密码不同
    if request.old_password == request.new_password:
        raise HTTPException(status_code=400, detail="新密码不能与旧密码相同")
    
    # 更新密码
    new_hashed_password = get_password_hash(request.new_password)
    await user.update_from_dict({"hashed_password": new_hashed_password}).save()
    
    logger.info(f"密码修改成功: user_id={user_id}")
    
    return {"message": "密码修改成功"}


@router.delete("/users/{user_id}/avatar")
async def delete_avatar(user_id: int):
    """
    删除用户头像
    
    Args:
        user_id: 用户ID
        
    Returns:
        操作结果
    """
    # 验证用户存在
    user = await User.get_or_none(id=user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    if not user.avatar:
        raise HTTPException(status_code=400, detail="用户暂无头像")
    
    # 删除头像文件
    avatar_path = os.path.join(".", user.avatar.lstrip("/"))
    if os.path.exists(avatar_path):
        try:
            os.remove(avatar_path)
            logger.info(f"已删除头像文件: {avatar_path}")
        except Exception as e:
            logger.warning(f"删除头像文件失败: {e}")
    
    # 清空头像字段
    await user.update_from_dict({"avatar": None}).save()
    
    return {"message": "头像删除成功"}
