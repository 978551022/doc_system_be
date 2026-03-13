"""
短信服务抽象基类
定义短信服务的统一接口
"""
from abc import ABC, abstractmethod
from typing import Optional


class SMSProvider(ABC):
    """短信服务提供者抽象基类"""

    def __init__(self, **kwargs):
        """
        初始化短信服务提供者

        Args:
            **kwargs: 提供商特定配置
        """
        self.config = kwargs

    @abstractmethod
    async def send_code(
        self,
        phone: str,
        code: str,
        sign_name: Optional[str] = None,
        template_code: Optional[str] = None
    ) -> bool:
        """
        发送短信验证码

        Args:
            phone: 手机号
            code: 验证码
            sign_name: 短信签名（可选，部分服务商需要）
            template_code: 短信模板代码（可选，部分服务商需要）

        Returns:
            是否发送成功
        """
        pass

    @abstractmethod
    async def send_message(
        self,
        phone: str,
        message: str
    ) -> bool:
        """
        发送普通短信

        Args:
            phone: 手机号
            message: 短信内容

        Returns:
            是否发送成功
        """
        pass

    def validate_phone(self, phone: str) -> bool:
        """
        验证手机号格式

        Args:
            phone: 手机号

        Returns:
            是否有效
        """
        import re
        # 中国大陆手机号正则
        pattern = r'^1[3-9]\d{9}$'
        return bool(re.match(pattern, phone))
