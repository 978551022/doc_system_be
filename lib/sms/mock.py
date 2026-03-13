"""
Mock短信服务
用于开发测试环境，将验证码打印到日志
"""
import logging
from typing import Optional
from .base import SMSProvider


logger = logging.getLogger("app.sms.mock")


class MockSMS(SMSProvider):
    """Mock短信服务提供者，用于开发测试"""

    async def send_code(
        self,
        phone: str,
        code: str,
        sign_name: Optional[str] = None,
        template_code: Optional[str] = None
    ) -> bool:
        """
        发送短信验证码（Mock版本，打印到日志）

        Args:
            phone: 手机号
            code: 验证码
            sign_name: 短信签名（忽略）
            template_code: 短信模板代码（忽略）

        Returns:
            始终返回True
        """
        # 验证手机号
        if not self.validate_phone(phone):
            logger.warning(f"手机号格式无效: {phone}")
            return False

        # 打印验证码到日志
        logger.info(f"📱 [MockSMS] 发送验证码到 {phone}: {code}")
        print(f"\n{'='*50}")
        print(f"📱 Mock短信验证码")
        print(f"手机号: {phone}")
        print(f"验证码: {code}")
        print(f"{'='*50}\n")

        return True

    async def send_message(
        self,
        phone: str,
        message: str
    ) -> bool:
        """
        发送普通短信（Mock版本，打印到日志）

        Args:
            phone: 手机号
            message: 短信内容

        Returns:
            始终返回True
        """
        logger.info(f"📱 [MockSMS] 发送短信到 {phone}: {message}")
        print(f"\n{'='*50}")
        print(f"📱 Mock短信")
        print(f"手机号: {phone}")
        print(f"内容: {message}")
        print(f"{'='*50}\n")

        return True
