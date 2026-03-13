"""
认证服务
支持多种登录注册方式：密码登录、验证码登录、微信登录、访客登录等
"""
import uuid
import logging
import re
from typing import Optional, Dict, Any
from datetime import datetime, timezone, timedelta

from pwdlib import PasswordHash
from models.model import User
from models.social_auth import SocialAuth
from lib.verification_service import get_verification_service, VerificationService


logger = logging.getLogger("app.auth")
password_hash = PasswordHash.recommended()


class AuthService:
    """认证服务"""

    def __init__(self, verification_service: Optional[VerificationService] = None):
        """
        初始化认证服务

        Args:
            verification_service: 验证码服务实例
        """
        self.verification_service = verification_service or get_verification_service()

    # ==================== 登录相关 ====================

    async def login_with_password(self, identifier: str, password: str) -> Dict[str, Any]:
        """
        多方式密码登录（支持手机号/邮箱/用户名）

        Args:
            identifier: 手机号/邮箱/用户名
            password: 密码

        Returns:
            登录结果，包含access_token和用户信息
        """
        # 判断identifier类型并查找用户
        user = await self._find_user_by_identifier(identifier)

        if not user:
            return {
                "success": False,
                "message": "用户不存在"
            }

        # 验证密码
        if not password_hash.verify(password, user.hashed_password):
            return {
                "success": False,
                "message": "密码错误"
            }

        # 检查用户是否激活
        if not user.is_active:
            return {
                "success": False,
                "message": "账号已被禁用"
            }

        # 更新最后登录时间
        user.last_login_at = datetime.now(timezone.utc)
        await user.save()

        # 生成JWT token
        from node.jwt21 import create_access_token
        access_token = create_access_token(
            data={
                "sub": str(user.id),
                "username": user.username,
                "scope": "items read:users write:posts me",
                "login_type": "password",
                "is_guest": user.is_guest
            },
            expires_delta=timedelta(days=30)
        )

        logger.info(f"用户登录成功: {user.username} (密码登录)")

        return {
            "success": True,
            "access_token": access_token,
            "token_type": "bearer",
            "user_info": await self._get_user_info(user)
        }

    async def login_with_sms(self, phone: str, code: str) -> Dict[str, Any]:
        """
        手机验证码登录

        Args:
            phone: 手机号
            code: 验证码

        Returns:
            登录结果
        """
        # 验证手机号格式
        if not self._is_valid_phone(phone):
            return {
                "success": False,
                "message": "手机号格式不正确"
            }

        # 验证验证码
        verify_result = await self.verification_service.verify_code(
            target=phone,
            code=code,
            type=VerificationService.TYPE_LOGIN
        )

        if not verify_result["success"]:
            return {
                "success": False,
                "message": verify_result["message"]
            }

        # 查找或创建用户
        user = await User.get_or_none(phone=phone)

        if not user:
            # 首次登录，自动创建用户
            username = f"user_{phone[-4:]}"
            # 确保用户名唯一
            existing = await User.get_or_none(username=username)
            if existing:
                username = f"user_{phone[-4:]}_{uuid.uuid4().hex[:6]}"

            user = await User.create(
                username=username,
                phone=phone,
                phone_verified=True,
                hashed_password=password_hash.hash(uuid.uuid4().hex),  # 随机密码
                register_method="phone",
                is_active=True
            )
            logger.info(f"新用户通过验证码登录自动创建: {username}")
        else:
            # 更新手机验证状态
            if not user.phone_verified:
                user.phone_verified = True
                await user.save()

        # 更新最后登录时间
        user.last_login_at = datetime.now(timezone.utc)
        await user.save()

        # 生成JWT token
        from node.jwt21 import create_access_token
        access_token = create_access_token(
            data={
                "sub": str(user.id),
                "username": user.username,
                "scope": "items read:users write:posts me",
                "login_type": "phone",
                "is_guest": user.is_guest
            },
            expires_delta=timedelta(days=30)
        )

        logger.info(f"用户登录成功: {user.username} (验证码登录)")

        return {
            "success": True,
            "access_token": access_token,
            "token_type": "bearer",
            "user_info": await self._get_user_info(user)
        }

    async def create_guest_session(self) -> Dict[str, Any]:
        """
        创建访客会话

        Returns:
            登录结果
        """
        # 生成随机用户名
        guest_id = uuid.uuid4().hex[:8]
        username = f"guest_{guest_id}"

        # 创建访客用户
        user = await User.create(
            username=username,
            phone=None,
            email=None,
            hashed_password=password_hash.hash(uuid.uuid4().hex),
            is_guest=True,
            register_method="guest",
            is_active=True
        )

        # 生成JWT token
        from node.jwt21 import create_access_token
        access_token = create_access_token(
            data={
                "sub": str(user.id),
                "username": user.username,
                "scope": "items read:users write:posts me",
                "login_type": "guest",
                "is_guest": True
            },
            expires_delta=timedelta(days=30)
        )

        logger.info(f"访客会话创建成功: {username}")

        return {
            "success": True,
            "access_token": access_token,
            "token_type": "bearer",
            "user_info": await self._get_user_info(user)
        }

    async def login_with_wechat(self, code: str) -> Dict[str, Any]:
        """
        微信扫码登录

        Args:
            code: 微信OAuth2授权码

        Returns:
            登录结果
        """
        from node.wechat_service import WeChatService
        from conf.config import settings

        wechat_service = WeChatService(
            app_id=settings.WECHAT_APP_ID,
            app_secret=settings.WECHAT_APP_SECRET
        )

        # 获取微信用户信息
        wechat_user_info = await wechat_service.get_user_info_by_code(code)

        if not wechat_user_info["success"]:
            return {
                "success": False,
                "message": wechat_user_info.get("message", "微信登录失败")
            }

        openid = wechat_user_info["openid"]
        unionid = wechat_user_info.get("unionid")

        # 查找已绑定的用户
        social_auth = await SocialAuth.get_or_none(
            provider="wechat",
            provider_user_id=unionid or openid
        ).prefetch_related("user")

        if social_auth:
            # 已绑定用户，直接登录
            user = social_auth.user
            if not user.is_active:
                return {
                    "success": False,
                    "message": "账号已被禁用"
                }
        else:
            # 首次微信登录，创建新用户
            username = f"wechat_{uuid.uuid4().hex[:8]}"
            user = await User.create(
                username=username,
                wechat_openid=openid,
                wechat_unionid=unionid,
                hashed_password=password_hash.hash(uuid.uuid4().hex),
                register_method="wechat",
                is_active=True
            )

            # 创建第三方登录绑定
            await SocialAuth.create(
                user=user,
                provider="wechat",
                provider_user_id=unionid or openid
            )

            logger.info(f"新用户通过微信登录自动创建: {username}")

        # 更新最后登录时间
        user.last_login_at = datetime.now(timezone.utc)
        await user.save()

        # 生成JWT token
        from node.jwt21 import create_access_token
        access_token = create_access_token(
            data={
                "sub": str(user.id),
                "username": user.username,
                "scope": "items read:users write:posts me",
                "login_type": "wechat",
                "is_guest": user.is_guest
            },
            expires_delta=timedelta(days=30)
        )

        logger.info(f"用户登录成功: {user.username} (微信登录)")

        return {
            "success": True,
            "access_token": access_token,
            "token_type": "bearer",
            "user_info": await self._get_user_info(user)
        }

    # ==================== 注册相关 ====================

    async def register_with_password(
        self,
        username: str,
        password: str,
        email: Optional[str] = None,
        phone: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        用户名密码注册

        Args:
            username: 用户名
            password: 密码
            email: 邮箱（可选）
            phone: 手机号（可选）

        Returns:
            注册结果
        """
        # 验证用户名
        if len(username) < 3:
            return {
                "success": False,
                "message": "用户名长度不能小于3"
            }

        # 检查用户名是否已存在
        existing_user = await User.get_or_none(username=username)
        if existing_user:
            return {
                "success": False,
                "message": "用户名已存在"
            }

        # 检查邮箱是否已存在
        if email:
            existing_email = await User.get_or_none(email=email)
            if existing_email:
                return {
                    "success": False,
                    "message": "邮箱已被注册"
                }

        # 检查手机号是否已存在
        if phone:
            existing_phone = await User.get_or_none(phone=phone)
            if existing_phone:
                return {
                    "success": False,
                    "message": "手机号已被注册"
                }

        # 创建用户
        user = await User.create(
            username=username,
            email=email,
            phone=phone,
            hashed_password=password_hash.hash(password),
            register_method="password",
            is_active=True
        )

        # 生成JWT token
        from node.jwt21 import create_access_token
        access_token = create_access_token(
            data={
                "sub": str(user.id),
                "username": user.username,
                "scope": "items read:users write:posts me",
                "login_type": "password",
                "is_guest": False
            },
            expires_delta=timedelta(days=30)
        )

        logger.info(f"用户注册成功: {username} (密码注册)")

        return {
            "success": True,
            "user_id": str(user.id),
            "access_token": access_token,
            "token_type": "bearer",
            "user_info": await self._get_user_info(user)
        }

    async def register_with_phone(
        self,
        phone: str,
        code: str,
        password: str,
        username: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        手机验证码注册

        Args:
            phone: 手机号
            code: 验证码
            password: 密码
            username: 用户名（可选，默认生成）

        Returns:
            注册结果
        """
        # 验证手机号格式
        if not self._is_valid_phone(phone):
            return {
                "success": False,
                "message": "手机号格式不正确"
            }

        # 检查手机号是否已注册
        existing_user = await User.get_or_none(phone=phone)
        if existing_user:
            return {
                "success": False,
                "message": "手机号已被注册"
            }

        # 验证验证码
        verify_result = await self.verification_service.verify_code(
            target=phone,
            code=code,
            type=VerificationService.TYPE_REGISTER
        )

        if not verify_result["success"]:
            return {
                "success": False,
                "message": verify_result["message"]
            }

        # 生成用户名
        if not username:
            username = f"user_{phone[-4:]}_{uuid.uuid4().hex[:4]}"

        # 检查用户名是否已存在
        existing = await User.get_or_none(username=username)
        if existing:
            username = f"user_{phone[-4:]}_{uuid.uuid4().hex[:8]}"

        # 创建用户
        user = await User.create(
            username=username,
            phone=phone,
            phone_verified=True,
            hashed_password=password_hash.hash(password),
            register_method="phone",
            is_active=True
        )

        # 生成JWT token
        from node.jwt21 import create_access_token
        access_token = create_access_token(
            data={
                "sub": str(user.id),
                "username": user.username,
                "scope": "items read:users write:posts me",
                "login_type": "phone",
                "is_guest": False
            },
            expires_delta=timedelta(days=30)
        )

        logger.info(f"用户注册成功: {username} (手机号注册)")

        return {
            "success": True,
            "user_id": str(user.id),
            "access_token": access_token,
            "token_type": "bearer",
            "user_info": await self._get_user_info(user)
        }

    # ==================== 密码重置相关 ====================

    async def send_reset_code(self, identifier: str) -> Dict[str, Any]:
        """
        发送密码重置验证码

        Args:
            identifier: 手机号或邮箱

        Returns:
            发送结果
        """
        # 判断是手机号还是邮箱
        is_phone = self._is_valid_phone(identifier)

        # 查找用户
        if is_phone:
            user = await User.get_or_none(phone=identifier)
        else:
            user = await User.get_or_none(email=identifier)

        if not user:
            return {
                "success": False,
                "message": "用户不存在"
            }

        # 发送验证码
        send_result = await self.verification_service.send_code(
            target=identifier,
            type=VerificationService.TYPE_RESET_PASSWORD,
            phone=identifier if is_phone else None
        )

        return send_result

    async def reset_password(self, code: str, new_password: str, identifier: str) -> Dict[str, Any]:
        """
        通过验证码重置密码

        Args:
            code: 验证码
            new_password: 新密码
            identifier: 手机号或邮箱

        Returns:
            重置结果
        """
        # 验证验证码
        verify_result = await self.verification_service.verify_code(
            target=identifier,
            code=code,
            type=VerificationService.TYPE_RESET_PASSWORD
        )

        if not verify_result["success"]:
            return {
                "success": False,
                "message": verify_result["message"]
            }

        # 查找用户
        is_phone = self._is_valid_phone(identifier)
        if is_phone:
            user = await User.get_or_none(phone=identifier)
        else:
            user = await User.get_or_none(email=identifier)

        if not user:
            return {
                "success": False,
                "message": "用户不存在"
            }

        # 更新密码
        user.hashed_password = password_hash.hash(new_password)
        await user.save()

        logger.info(f"用户密码重置成功: {user.username}")

        return {
            "success": True,
            "message": "密码重置成功"
        }

    # ==================== 私有辅助方法 ====================

    async def _find_user_by_identifier(self, identifier: str) -> Optional[User]:
        """
        根据标识符查找用户（支持手机号/邮箱/用户名）

        Args:
            identifier: 手机号/邮箱/用户名

        Returns:
            用户对象或None
        """
        # 判断类型
        is_phone = self._is_valid_phone(identifier)
        is_email = self._is_valid_email(identifier)

        if is_phone:
            return await User.get_or_none(phone=identifier)
        elif is_email:
            return await User.get_or_none(email=identifier)
        else:
            return await User.get_or_none(username=identifier)

    async def _get_user_info(self, user: User) -> Dict[str, Any]:
        """
        获取用户信息

        Args:
            user: 用户对象

        Returns:
            用户信息字典
        """
        return {
            "user_id": str(user.id),
            "username": user.username,
            "phone": user.phone,
            "phone_verified": user.phone_verified,
            "email": user.email,
            "email_verified": user.email_verified,
            "avatar": user.avatar,
            "is_guest": user.is_guest,
            "register_method": user.register_method,
            "created_at": user.created_at.isoformat() if user.created_at else None
        }

    def _is_valid_phone(self, phone: str) -> bool:
        """验证手机号格式"""
        return bool(re.match(r'^1[3-9]\d{9}$', phone))

    def _is_valid_email(self, email: str) -> bool:
        """验证邮箱格式"""
        return bool(re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email))


# 全局认证服务实例
_auth_service: Optional[AuthService] = None


def get_auth_service() -> AuthService:
    """获取认证服务实例"""
    global _auth_service
    if _auth_service is None:
        _auth_service = AuthService()
    return _auth_service
