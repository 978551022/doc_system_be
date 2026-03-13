import aioredis
import configparser
import os, json
from typing import Dict, Any, Optional, Union
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def load_redis_config(config_path: str = "conf/db.conf") -> Dict[str, Any]:
    """
    从配置文件或环境变量加载Redis配置
    优先使用环境变量，如果环境变量不存在则使用配置文件
    
    Args:
        config_path: 配置文件路径，默认为conf/db.conf
    
    Returns:
        包含Redis配置的字典
    """
    # 从环境变量获取配置（优先使用）
    redis_host = os.getenv('REDIS_HOST', '127.0.0.1')
    redis_port = int(os.getenv('REDIS_PORT', '6379'))
    redis_db = int(os.getenv('REDIS_DB', '0'))
    redis_password = os.getenv('REDIS_PASSWORD', '')
    
    # 如果Redis主机环境变量已设置，直接返回环境变量配置
    if os.getenv('REDIS_HOST'):
        logger.info("使用环境变量配置Redis连接")
        return {
            "redis": {
                "host": redis_host,
                "port": redis_port,
                "db": redis_db,
                "password": redis_password,
                "timeout": 5,
                "max_connections": 50,
                "min_connections": 5
            }
        }
    
    # 否则尝试从配置文件加载
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    full_config_path = os.path.join(project_root, config_path)

    parser = configparser.ConfigParser()

    try:
        with open(full_config_path, 'r', encoding='utf-8') as f:
            parser.read_file(f)

        config = {}

        if parser.has_section('redis'):
            redis_config = {}
            for key, value in parser.items('redis'):
                if key in ['port', 'db', 'timeout', 'max_connections', 'min_connections']:
                    redis_config[key] = int(value)
                else:
                    redis_config[key] = value
            config['redis'] = redis_config

        return config
    except Exception as e:
        logger.error(f"加载Redis配置文件失败: {e}")
        # 返回默认配置作为备选
        return {
            "redis": {
                "host": redis_host,
                "port": redis_port,
                "db": redis_db,
                "password": redis_password,
                "timeout": 5,
                "max_connections": 50,
                "min_connections": 5
            }
        }


class RedisPool:
    """
    Redis连接池管理类（异步实现）
    """
    _pool: Optional[aioredis.ConnectionPool] = None
    _redis: Optional[aioredis.Redis] = None
    _config: Optional[Dict[str, Any]] = None

    def __init__(self, host: str = "127.0.0.1", port: int = 6379, db: int = 0, password: str = ""):
        """
        初始化Redis连接池
        
        Args:
            host: Redis主机地址
            port: Redis端口
            db: Redis数据库索引
            password: Redis密码（如果有）
        """
        self.host = host
        self.port = port
        self.db = db
        self.password = password

    async def create(self) -> aioredis.Redis:
        """
        创建异步Redis连接
        
        Returns:
            aioredis.Redis实例
        """
        try:
            # 加载配置
            config = load_redis_config()['redis']

            # 使用配置中的值，如果没有则使用构造函数传入的值
            host = config.get('host', self.host)
            port = config.get('port', self.port)
            db = config.get('db', self.db)
            password = config.get('password', self.password) if config.get('password') else self.password
            timeout = config.get('timeout', 5)
            max_connections = config.get('max_connections', 50)

            logger.info(f"正在创建Redis连接，连接到 {host}:{port}, db={db}")

            # 创建连接池
            RedisPool._pool = aioredis.ConnectionPool(
                host=host,
                port=port,
                db=db,
                password=password,
                max_connections=max_connections,
                # timeout=timeout
            )

            # 创建Redis实例
            RedisPool._redis = aioredis.Redis(connection_pool=RedisPool._pool)

            # 测试连接
            await RedisPool._redis.ping()
            logger.info("Redis连接创建成功")

            return RedisPool._redis
        except Exception as e:
            logger.error(f"创建Redis连接失败: {e}")
            # 确保资源被清理
            if RedisPool._pool:
                await RedisPool._pool.disconnect()
                RedisPool._pool = None
                RedisPool._redis = None
            raise

    async def load_frequent_data_to_cache(self) -> Dict[str, Any]:
        """
        加载频繁使用的数据到缓存
        
        Returns:
            加载的缓存数据
        """
        try:
            if not RedisPool._redis:
                await self.create()

            # 获取缓存数据
            data = await RedisPool._redis.get("frequent_data")

            if data:
                return json.loads(data)
            else:
                # 如果没有数据，初始化一个空字典
                default_cache = {
                    "last_updated": datetime.now().isoformat(),
                    "cached_items": [
                        {"engine": ["wax-delivery", "wax-dsp", "wax-index", "wax-log-center", "wax-mssage-center"],
                         "version": "0.0.1"}
                    ]
                }
                # 保存默认缓存
                await RedisPool._redis.set("frequent_data", json.dumps(default_cache))
                return default_cache
        except Exception as e:
            logger.error(f"加载缓存数据失败: {e}")
            return {"error": str(e)}

    async def save_cache_to_disk(self, cache_data: Optional[Dict[str, Any]] = None) -> bool:
        """
        将缓存数据保存到Redis
        
        Args:
            cache_data: 要保存的缓存数据，如果为None则使用当前缓存
        
        Returns:
            是否保存成功
        """
        try:
            if not RedisPool._redis:
                await self.create()

            import json

            if cache_data is None:
                # 如果没有提供数据，则获取当前缓存
                print("当前缓存:", cache_data)
                current_data = await self.load_frequent_data_to_cache()
                result = await RedisPool._redis.set("frequent_data", json.dumps(current_data))
            else:
                # 更新最后保存时间
                print("当前缓存非空:", cache_data)
                cache_data["last_updated"] = datetime.now().isoformat()
                result = await RedisPool._redis.set("frequent_data", json.dumps(cache_data))

            logger.info("缓存数据保存成功")
            return result
        except Exception as e:
            logger.error(f"保存缓存数据失败: {e}")
            return False

    async def close(self) -> None:
        """
        关闭Redis连接池
        """
        if RedisPool._pool:
            logger.info("正在关闭Redis连接池")
            await RedisPool._pool.disconnect()
            RedisPool._pool = None
            RedisPool._redis = None
            logger.info("Redis连接池已关闭")


# 添加datetime导入
from datetime import datetime


async def get_redis() -> aioredis.Redis:
    """
    获取Redis实例的辅助函数
    
    Returns:
        Redis实例
    """
    if not RedisPool._redis:
        redis_pool = RedisPool()
        await redis_pool.create()
    return RedisPool._redis


async def close_redis() -> None:
    """
    关闭Redis连接的辅助函数
    """
    if RedisPool._pool:
        await RedisPool._pool.disconnect()
        RedisPool._pool = None
        RedisPool._redis = None
