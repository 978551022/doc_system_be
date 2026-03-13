"""
阿里云短信服务
使用阿里云SMS API发送短信
"""
import logging
from typing import Optional
from .base import SMSProvider


logger = logging.getLogger("app.sms.aliyun")


class AliyunSMS(SMSProvider):
    """阿里云短信服务提供者"""

    def __init__(self, access_key_id: str, access_key_secret: str,
                 sign_name: str = None, **kwargs):
        """
        初始化阿里云短信服务

        Args:
            access_key_id: 阿里云AccessKey ID
            access_key_secret: 阿里云AccessKey Secret
            sign_name: 默认短信签名
            **kwargs: 其他配置
        """
        super().__init__(**kwargs)
        self.access_key_id = access_key_id
        self.access_key_secret = access_key_secret
        self.sign_name = sign_name

        # 延迟导入，避免未安装依赖时启动失败
        self._client = None
        self._init_client()

    def _init_client(self):
        """初始化阿里云客户端"""
        try:
            from alibabacloud_dysmsapi20170525.client import Client as DysmsClient
            from alibabacloud_tea_openapi import models as open_api_models
            from alibabacloud_dysmsapi20170525 import models as dysms_models

            self.DysmsClient = DysmsClient
            self.open_api_models = open_api_models
            self.dysms_models = dysms_models

            config = open_api_models.Config(
                access_key_id=self.access_key_id,
                access_key_secret=self.access_key_secret
            )
            config.endpoint = f'dysmsapi.aliyuncs.com'
            self._client = DysmsClient(config)

            logger.info("阿里云短信服务客户端初始化成功")
        except ImportError as e:
            logger.warning(f"阿里云SDK未安装，使用Mock模式: {e}")
            self._client = None
        except Exception as e:
            logger.error(f"阿里云短信服务初始化失败: {e}")
            self._client = None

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
            sign_name: 短信签名（可选，使用默认签名）
            template_code: 短信模板代码

        Returns:
            是否发送成功
        """
        # 验证手机号
        if not self.validate_phone(phone):
            logger.warning(f"手机号格式无效: {phone}")
            return False

        # 如果客户端未初始化，降级到Mock模式
        if self._client is None:
            logger.warning("阿里云客户端未初始化，使用Mock模式")
            from .mock import MockSMS
            mock = MockSMS()
            return await mock.send_code(phone, code)

        try:
            sign_name = sign_name or self.sign_name
            if not sign_name:
                logger.error("短信签名未配置")
                return False

            if not template_code:
                logger.error("短信模板代码未配置")
                return False

            # 构建发送请求
            send_sms_request = self.dysms_models.SendSmsRequest(
                sign_name=sign_name,
                template_code=template_code,
                phone_numbers=phone,
                template_param=f'{{"code":"{code}"}}'
            )

            # 发送短信
            response = await self._send_sms_async(send_sms_request)

            if response.body.code == 'OK':
                logger.info(f"验证码发送成功: {phone}")
                return True
            else:
                logger.error(f"验证码发送失败: {response.body.message}")
                return False

        except Exception as e:
            logger.error(f"发送验证码异常: {e}")
            return False

    async def _send_sms_async(self, request):
        """异步发送短信"""
        import asyncio
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._client.send_sms, request)

    async def send_message(
        self,
        phone: str,
        message: str
    ) -> bool:
        """
        发送普通短信
        注意：阿里云短信服务需要使用模板，直接发送内容可能不支持

        Args:
            phone: 手机号
            message: 短信内容

        Returns:
            是否发送成功
        """
        logger.warning("阿里云短信需要使用模板，直接发送内容不支持")
        return False
