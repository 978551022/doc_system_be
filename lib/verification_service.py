"""
验证码服务
处理短信验证码和邮箱验证码的发送、验证、限流等
"""
import random
import string
import logging
from typing import Tuple, Optional, Dict, Any
from datetime import datetime, timezone, timedelta

from lib.redis import get_redis
from lib.sms import get_sms_provider
from models.verification import VerificationCode


logger = logging.getLogger("app.verification")


class VerificationService:
    """验证码服务"""

    # 验证码类型
    TYPE_REGISTER = "register"
    TYPE_LOGIN = "login"
    TYPE_RESET_PASSWORD = "reset_password"

    # 限流配置
    RATE_LIMIT_PER_MINUTE = 3  # 每分钟最多1次
    RATE_LIMIT_PER_HOUR = 15    # 每小时最多5次

    # 验证码配置
    CODE_LENGTH = 6            # 验证码长度
    CODE_EXPIRE_MINUTES = 2    # 验证码有效期（分钟）

    def __init__(
        self,
        sms_provider: str = "mock",
        sms_config: Optional[Dict[str, Any]] = None
    ):
        """
        初始化验证码服务

        Args:
            sms_provider: 短信服务提供商
            sms_config: 短信服务配置
        """
        sms_config = sms_config or {}
        self.sms_provider = get_sms_provider(sms_provider, **sms_config)

    def generate_code(self) -> str:
        """
        生成随机验证码

        Returns:
            6位数字验证码
        """
        return ''.join(random.choices(string.digits, k=self.CODE_LENGTH))

    async def check_rate_limit(self, target: str, type: str) -> Tuple[bool, str]:
        """
        检查发送频率限制

        Args:
            target: 目标手机号或邮箱
            type: 验证码类型

        Returns:
            (是否允许发送, 错误信息)
        """
        try:
            redis = await get_redis()

            # Redis key
            minute_key = f"verify_limit:{target}:{type}:minute"
            hour_key = f"verify_limit:{target}:{type}:hour"

            # 检查分钟级限制
            minute_count = await redis.get(minute_key)
            if minute_count and int(minute_count) >= self.RATE_LIMIT_PER_MINUTE:
                return False, "发送过于频繁，请1分钟后重试"

            # 检查小时级限制
            hour_count = await redis.get(hour_key)
            if hour_count and int(hour_count) >= self.RATE_LIMIT_PER_HOUR:
                return False, "今日发送次数已达上限"

            return True, ""

        except Exception as e:
            logger.warning(f"限流检查失败，允许发送: {e}")
            return True, ""

    async def record_send(self, target: str, type: str):
        """
        记录发送次数

        Args:
            target: 目标手机号或邮箱
            type: 验证码类型
        """
        try:
            redis = await get_redis()

            minute_key = f"verify_limit:{target}:{type}:minute"
            hour_key = f"verify_limit:{target}:{type}:hour"

            # 增加计数
            pipe = redis.pipeline()
            pipe.incr(minute_key)
            pipe.expire(minute_key, 60)  # 1分钟过期
            pipe.incr(hour_key)
            pipe.expire(hour_key, 3600)  # 1小时过期
            await pipe.execute()

        except Exception as e:
            logger.warning(f"记录发送次数失败: {e}")

    async def send_code(
        self,
        target: str,
        type: str,
        phone: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        发送验证码

        Args:
            target: 目标手机号或邮箱
            type: 验证码类型 (register/login/reset_password)
            phone: 手机号（如果是邮箱验证码，可以不传）

        Returns:
            发送结果
        """
        # 验证类型
        valid_types = [self.TYPE_REGISTER, self.TYPE_LOGIN, self.TYPE_RESET_PASSWORD]
        if type not in valid_types:
            return {"success": False, "message": "无效的验证码类型"}

        # 检查限流
        allowed, error_msg = await self.check_rate_limit(target, type)
        if not allowed:
            return {"success": False, "message": error_msg}

        # 生成验证码
        code = self.generate_code()

        # 判断是手机号还是邮箱
        is_phone = self._is_phone(target)
        send_phone = phone or target if is_phone else None

        # 发送验证码
        if is_phone and send_phone:
            success = await self.sms_provider.send_code(send_phone, code)
            if not success:
                return {"success": False, "message": "验证码发送失败"}
        else:
            # TODO: 实现邮箱验证码发送
            logger.warning(f"邮箱验证码暂未实现: {target}")
            # 临时处理：打印验证码
            logger.info(f"📧 邮箱验证码: {target} -> {code}")
            print(f"\n{'='*50}")
            print(f"📧 邮箱验证码: {code}")
            print(f"{'='*50}\n")

        # 记录发送次数
        await self.record_send(target, type)

        # 保存到数据库
        expired_at = datetime.now(timezone.utc) + timedelta(minutes=self.CODE_EXPIRE_MINUTES)
        await VerificationCode.create(
            target=target,
            code=code,
            type=type,
            expired_at=expired_at
        )

        logger.info(f"验证码发送成功: {target}, 类型: {type}")

        return {
            "success": True,
            "message": "验证码已发送",
            "expire_minutes": self.CODE_EXPIRE_MINUTES
        }

    async def verify_code(
        self,
        target: str,
        code: str,
        type: str
    ) -> Dict[str, Any]:
        """
        验证验证码

        Args:
            target: 目标手机号或邮箱
            code: 验证码
            type: 验证码类型

        Returns:
            验证结果
        """
        # 查询最新的未使用验证码
        verify_record = await VerificationCode.filter(
            target=target,
            type=type,
            used=False
        ).order_by("-created_at").first()

        if not verify_record:
            return {"success": False, "message": "验证码不存在或已失效"}

        # 检查是否过期
        if verify_record.is_expired:
            return {"success": False, "message": "验证码已过期"}

        # 验证码比对
        if verify_record.code != code:
            return {"success": False, "message": "验证码错误"}

        # 标记为已使用
        verify_record.used = True
        await verify_record.save()

        logger.info(f"验证码验证成功: {target}, 类型: {type}")

        return {"success": True, "message": "验证成功"}

    def _is_phone(self, target: str) -> bool:
        """
        判断目标是否为手机号

        Args:
            target: 目标字符串

        Returns:
            是否为手机号
        """
        import re
        return bool(re.match(r'^1[3-9]\d{9}$', target))


# 全局验证码服务实例
_verification_service: Optional[VerificationService] = None


def get_verification_service() -> VerificationService:
    """获取验证码服务实例"""
    global _verification_service
    if _verification_service is None:
        # 从配置中获取短信服务配置
        try:
            from conf.config import settings
            _verification_service = VerificationService(
                sms_provider=getattr(settings, 'SMS_PROVIDER', 'mock'),
                sms_config={
                    'access_key_id': getattr(settings, 'ALIYUN_ACCESS_KEY', ''),
                    'access_key_secret': getattr(settings, 'ALIYUN_ACCESS_SECRET', ''),
                    'sign_name': getattr(settings, 'ALIYUN_SIGN_NAME', ''),
                }
            )
        except ImportError:
            _verification_service = VerificationService()
    return _verification_service
