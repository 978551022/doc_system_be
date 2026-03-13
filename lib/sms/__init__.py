"""
短信服务模块
支持多种短信服务商：阿里云、腾讯云、Mock（开发测试）
"""
from .base import SMSProvider
from .mock import MockSMS
from .aliyun import AliyunSMS

__all__ = ["SMSProvider", "MockSMS", "AliyunSMS"]


def get_sms_provider(provider: str = "mock", **kwargs) -> "SMSProvider":
    """
    获取短信服务提供者实例

    Args:
        provider: 提供商名称 (mock/aliyun/tencent)
        **kwargs: 提供商配置参数

    Returns:
        SMSProvider实例
    """
    providers = {
        "mock": MockSMS,
        "aliyun": AliyunSMS,
    }

    provider_class = providers.get(provider, MockSMS)
    return provider_class(**kwargs)
