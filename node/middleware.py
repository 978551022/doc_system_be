import logging
from subapi.subapi import subapi

# 创建日志记录器
logger = logging.getLogger("app")


@subapi.middleware("http")
async def middleware_process_request(request, call_next, *args):
    # 不要直接返回字符串，而是继续处理请求
    logger.info("处理业务之前")
    response = await call_next(request)
    logger.info("处理业务之后")
    return response


@subapi.middleware("http")
async def middleware_process_request1(request, call_next):
    logger.info("处理响应之前middleawre1")
    response = await call_next(request)
    return response


class LogMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        # logger.info("处理响应之前middleawre2")
        await self.app(scope, receive, send)
        # logger.info("处理响应之后middleawre2")


subapi.add_middleware(LogMiddleware)
