"""
Elasticsearch配置管理
"""
from pydantic_settings import BaseSettings


class ElasticsearchSettings(BaseSettings):
    """Elasticsearch配置"""
    
    # Elasticsearch连接配置
    elasticsearch_host: str = "localhost"
    elasticsearch_port: int = 9200
    elasticsearch_scheme: str = "http"
    elasticsearch_user: str = ""
    elasticsearch_password: str = ""
    
    # 索引配置
    documents_index: str = "documents"
    
    # 超时配置
    timeout: int = 30
    max_retries: int = 3
    
    class Config:
        env_file = ".env"
        env_prefix = "ES_"
        extra = "ignore"  # 忽略额外的环境变量
    
    @property
    def hosts(self) -> list:
        """构建Elasticsearch主机列表"""
        host = f"{self.elasticsearch_scheme}://{self.elasticsearch_host}:{self.elasticsearch_port}"
        return [host]
    
    @property
    def http_auth(self) -> tuple:
        """构建HTTP认证信息"""
        if self.elasticsearch_user and self.elasticsearch_password:
            return (self.elasticsearch_user, self.elasticsearch_password)
        return None


settings = ElasticsearchSettings()
