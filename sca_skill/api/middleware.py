"""
API认证和速率限制

提供基于API Key的认证和基于滑动窗口的速率限制中间件。
"""

import os
import time
import logging
from collections import defaultdict
from typing import Optional, Dict, Tuple

from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)


# ─── API Key 认证中间件 ────────────────────────────────────────────────


class APIKeyAuthMiddleware(BaseHTTPMiddleware):
    """
    基于API Key的认证中间件

    API Key可通过环境变量 SCA_API_KEY 配置，也可传入构造函数。
    如果未配置API Key，则跳过认证（开发模式）。

    客户端通过以下方式传递API Key：
    - Header: X-API-Key: <key>
    - Query参数: ?api_key=<key>
    """

    # 不需要认证的路径
    EXEMPT_PATHS = {"/", "/health", "/docs", "/redoc", "/openapi.json"}

    def __init__(self, app, api_key: Optional[str] = None):
        super().__init__(app)
        self.api_key = api_key or os.environ.get("SCA_API_KEY", "")
        self.enabled = bool(self.api_key)
        if self.enabled:
            logger.info("API Key认证已启用")
        else:
            logger.info("API Key认证未启用（未配置SCA_API_KEY）")

    async def dispatch(self, request: Request, call_next):
        # 跳过认证的路径
        if not self.enabled or request.url.path in self.EXEMPT_PATHS:
            return await call_next(request)

        # 从Header或Query参数获取API Key
        provided_key = (
            request.headers.get("X-API-Key")
            or request.query_params.get("api_key")
        )

        if not provided_key:
            raise HTTPException(
                status_code=401,
                detail="缺少API Key，请通过 X-API-Key 头部或 api_key 查询参数提供"
            )

        if provided_key != self.api_key:
            raise HTTPException(
                status_code=403,
                detail="无效的API Key"
            )

        return await call_next(request)


# ─── 速率限制中间件 ────────────────────────────────────────────────────


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    基于滑动窗口的速率限制中间件

    配置参数：
    - max_requests: 窗口内最大请求数（默认60）
    - window_seconds: 时间窗口秒数（默认60）

    基于客户端IP进行限流。
    """

    def __init__(self, app, max_requests: int = 60, window_seconds: int = 60):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        # 存储格式: {client_ip: [(timestamp, ...), ...]}
        self._request_log: Dict[str, list] = defaultdict(list)

    async def dispatch(self, request: Request, call_next):
        client_ip = self._get_client_ip(request)
        now = time.time()

        # 清理过期记录
        cutoff = now - self.window_seconds
        self._request_log[client_ip] = [
            ts for ts in self._request_log[client_ip] if ts > cutoff
        ]

        # 检查是否超过限制
        if len(self._request_log[client_ip]) >= self.max_requests:
            retry_after = int(self._request_log[client_ip][0] + self.window_seconds - now) + 1
            raise HTTPException(
                status_code=429,
                detail=f"请求过于频繁，请在 {retry_after} 秒后重试",
                headers={"Retry-After": str(retry_after)}
            )

        # 记录本次请求
        self._request_log[client_ip].append(now)

        # 添加速率限制响应头
        response = await call_next(request)
        remaining = self.max_requests - len(self._request_log[client_ip])
        response.headers["X-RateLimit-Limit"] = str(self.max_requests)
        response.headers["X-RateLimit-Remaining"] = str(max(0, remaining))
        response.headers["X-RateLimit-Reset"] = str(int(now + self.window_seconds))

        return response

    @staticmethod
    def _get_client_ip(request: Request) -> str:
        """获取客户端IP"""
        # 支持代理
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        return request.client.host if request.client else "unknown"
