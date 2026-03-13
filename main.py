import os
from contextlib import asynccontextmanager
from functools import lru_cache
from fastapi.staticfiles import StaticFiles
from conf import config
from fastapi import FastAPI, Request
from lib.redis import RedisPool
from tortoise.contrib.fastapi import register_tortoise
from tortoise import Tortoise
from fastapi.exception_handlers import (
    request_validation_exception_handler,
)
import logging.config
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.wsgi import WSGIMiddleware
from node.flask_app30 import flask_app30
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.cors import CORSMiddleware
from fastapi.templating import Jinja2Templates
from router.router import total_router
from subapi.subapi import subapi
from docsearch.docsearch import docsearch
from prometheus_fastapi_instrumentator import Instrumentator
from router.auth_router import router as auth_router


@lru_cache
def get_settings():
    return config.Settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup - 应用启动时执行
    try:
        # 1. 初始化Redis连接（容错处理）
        app.state.redis_pool = RedisPool()
        try:
            app.state.redis = await app.state.redis_pool.create()
            print("Redis连接初始化成功")

            # 2. 预热缓存（只有Redis连接成功时才执行）
            app.state.cache = await app.state.redis_pool.load_frequent_data_to_cache()
            print("缓存预热完成")
        except Exception as redis_error:
            print(f"Redis连接初始化失败，但应用仍会继续启动: {redis_error}")
            app.state.redis = None
            app.state.cache = {}

        # 3. 初始化Tortoise ORM
        await Tortoise.init(config=TORTOISE_ORM)
        await Tortoise.generate_schemas()
        print("Tortoise ORM初始化成功")

        print("应用启动成功")

        yield  # 这里应用正常运行

    finally:
        # Shutdown - 应用关闭时执行
        # 按相反顺序关闭资源
        try:
            # 1. 关闭Tortoise ORM连接
            await Tortoise.close_connections()
            print("Tortoise ORM连接关闭成功")
        except Exception as e:
            print(f"Tortoise ORM连接关闭失败: {e}")

        try:
            # 2. 缓存持久化（只有Redis连接成功时才执行）
            if hasattr(app.state, 'cache') and hasattr(app.state, 'redis_pool') and app.state.redis:
                await app.state.redis_pool.save_cache_to_disk(app.state.cache)
                print("缓存持久化完成")
        except Exception as e:
            print(f"缓存持久化失败: {e}")

        try:
            # 3. 关闭Redis连接
            if hasattr(app.state, 'redis_pool'):
                await app.state.redis_pool.close()
                print("Redis连接关闭成功")
        except Exception as e:
            print(f"Redis连接关闭失败: {e}")

        print("应用关闭完成")


app = FastAPI(
    title="Fastapi API",
    description="API with routers",
    version="1.0.0",
    docs_url="/docs",
    openapi_url="/openapi.json",
    root_path="/api/v1",
    lifespan=lifespan,
)

# Initialize Prometheus instrumentation
instrumentator = Instrumentator()
instrumentator.instrument(app).expose(app, endpoint="/metrics", include_in_schema=True)

TORTOISE_ORM = {
    "connections": {
        "default": {
            "engine": "tortoise.backends.mysql",
            "credentials": {
                "host": os.environ.get("DB_HOST", "127.0.0.1"),
                "port": int(os.environ.get("DB_PORT", 3306)),
                "user": os.environ.get("DB_USER", "root"),
                "password": os.environ.get("DB_PASSWORD", "wsb5858."),
                "database": os.environ.get("DB_NAME", "l_fastapi"),
            }
        }
    },
    "apps": {
        "models": {
            "models": ["models.model", "models.verification", "models.social_auth", "aerich.models"],
            "default_connection": "default"
        },
        "subapi": {
            "models": ["subapi.models"],
            "default_connection": "default",
        },
        "documents": {
            "models": ["lib.rag.document_model"],
            "default_connection": "default",
        },
        "docsearch": {
            "models": ["docsearch.models"],
            "default_connection": "default",
        }
    },
    "use_tz": True,
    "timezone": "Asia/Shanghai",
    "db_pool": {
        "max_connections": 10,
        "min_connections": 1,
        "idle_timeout": 30
    }
}

# Tortoise ORM已集成到lifespan管理器中

# 注册认证路由
app.include_router(auth_router)
app.include_router(total_router)
app.mount("/subapi", subapi)
app.mount("/docsearch", docsearch)
# 简历解析路由已经在resume_router中定义了prefix="/resume"，所以这里不需要再添加prefix
from docsearch.services.resume_parser.api import router as resume_router
app.include_router(resume_router)
app.mount("/static", StaticFiles(directory="static"), name="static")
# 挂载flask_app30，使用/flask路径避免与FastAPI根路径冲突
app.mount("/flask", WSGIMiddleware(flask_app30))

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# 受信任主机中间件
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["*.com", "127.0.0.1", "localhost", "0.0.0.0"]
)

# Gzip压缩中间件
app.add_middleware(
    GZipMiddleware,
    minimum_size=1000,
    compresslevel=5
)

templates = Jinja2Templates(directory="templates")


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """
    实际生效的请求验证异常处理器
    
    这个处理器会：
    1. 打印错误日志，便于调试和监控
    2. 调用FastAPI默认的异常处理逻辑
    
    它会覆盖上面同名的函数，成为真正的异常处理器。
    
    调用时机与上面相同：当请求数据验证失败时自动触发。
    """
    print(f"OMG! The client sent invalid data!: {exc}")
    return await request_validation_exception_handler(request, exc)


LOGGING_CONFIG = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "default": {
            "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        },
        "detailed": {
            "format": "%(asctime)s | %(levelname)-8s | %(name)-15s | %(message)s"
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "level": "INFO",
            "formatter": "default",
            "stream": "ext://sys.stdout",
        },
        "file": {
            "class": "logging.handlers.RotatingFileHandler",
            "level": "INFO",
            "formatter": "detailed",
            "filename": "logs/app/app.log",
            "maxBytes": 10485760,  # 10MB
            "backupCount": 5,
            "encoding": "utf8",
        },
    },
    "loggers": {
        "app": {
            "level": "INFO",
            "handlers": ["console", "file"],
            "propagate": False,
        },
        "uvicorn": {
            "level": "INFO",
            "handlers": ["console", "file"],
            "propagate": False,
        },
        "uvicorn.error": {
            "level": "INFO",
            "handlers": ["console", "file"],
            "propagate": False,
        },
    },
    "root": {
        "level": "INFO",
        "handlers": ["console"]
    }
}

logging.config.dictConfig(LOGGING_CONFIG)
logger = logging.getLogger("app")
