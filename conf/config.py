from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Awesome API"
    admin_email: str
    items_per_user: int = 50

    # ============ 认证系统配置 ============
    # 短信服务配置
    SMS_PROVIDER: str = "mock"  # mock/aliyun/tencent
    ALIYUN_ACCESS_KEY: str = ""  # 从环境变量或 .env 文件读取
    ALIYUN_ACCESS_SECRET: str = ""  # 从环境变量或 .env 文件读取
    ALIYUN_SIGN_NAME: str = ""  # 需要在阿里云配置
    ALIYUN_TEMPLATE_CODE: str = ""  # 需要在阿里云配置

    # 微信开放平台配置
    WECHAT_APP_ID: str = ""  # 从环境变量或 .env 文件读取
    WECHAT_APP_SECRET: str = ""  # 从环境变量或 .env 文件读取
    WECHAT_REDIRECT_URI: str = "https://your-domain.com/api/v1/auth/wechat/callback"

    # 验证码配置
    VERIFICATION_CODE_EXPIRE_MINUTES: int = 5
    VERIFICATION_CODE_LENGTH: int = 6
    SMS_RATE_LIMIT_PER_MINUTE: int = 1
    SMS_RATE_LIMIT_PER_HOUR: int = 5

    # JWT配置（与jwt21.py保持一致）
    JWT_SECRET_KEY: str = "29d185dd3a7b3c1d8132d132f60d7b55"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_DAYS: int = 30

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


# 全局设置实例
settings = Settings()
