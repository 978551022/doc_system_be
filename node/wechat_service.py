"""
微信登录服务
支持微信扫码登录、获取用户信息等
"""
import hashlib
import logging
from typing import Dict, Any, Optional
import time


logger = logging.getLogger("app.wechat")


class WeChatService:
    """微信登录服务"""

    # 微信开放平台API地址
    ACCESS_TOKEN_URL = "https://api.weixin.qq.com/sns/oauth2/access_token"
    USER_INFO_URL = "https://api.weixin.qq.com/sns/userinfo"
    REFRESH_TOKEN_URL = "https://api.weixin.qq.com/sns/oauth2/refresh_token"

    def __init__(self, app_id: str, app_secret: str):
        """
        初始化微信服务

        Args:
            app_id: 微信AppID
            app_secret: 微信AppSecret
        """
        self.app_id = app_id
        self.app_secret = app_secret

    def get_qrcode_url(self, redirect_uri: str, state: Optional[str] = None) -> Dict[str, Any]:
        """
        生成微信扫码登录URL

        Args:
            redirect_uri: 回调地址（需要URL编码）
            state: 状态参数，防止CSRF攻击

        Returns:
            包含授权URL和state的字典
        """
        from urllib.parse import quote

        if state is None:
            import uuid
            state = uuid.uuid4().hex

        # 构建微信OAuth2授权URL
        # 使用sns_login_scope（扫码登录）而不是snsapi_base
        auth_url = (
            f"https://open.weixin.qq.com/connect/qrconnect"
            f"?appid={self.app_id}"
            f"&redirect_uri={quote(redirect_uri)}"
            f"&response_type=code"
            f"&scope=snsapi_login"
            f"&state={state}#wechat_redirect"
        )

        return {
            "success": True,
            "auth_url": auth_url,
            "state": state
        }

    async def get_access_token(self, code: str) -> Dict[str, Any]:
        """
        用授权码换取access_token

        Args:
            code: 微信返回的授权码

        Returns:
            包含access_token等信息的字典
        """
        import httpx

        params = {
            "appid": self.app_id,
            "secret": self.app_secret,
            "code": code,
            "grant_type": "authorization_code"
        }

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(self.ACCESS_TOKEN_URL, params=params, timeout=10.0)
                data = response.json()

                # 检查是否有错误
                if "errcode" in data:
                    error_msg = data.get("errmsg", "获取access_token失败")
                    logger.error(f"微信获取access_token失败: {error_msg}")
                    return {
                        "success": False,
                        "message": error_msg,
                        "error_code": data.get("errcode")
                    }

                return {
                    "success": True,
                    "access_token": data.get("access_token"),
                    "expires_in": data.get("expires_in"),
                    "refresh_token": data.get("refresh_token"),
                    "openid": data.get("openid"),
                    "scope": data.get("scope"),
                    "unionid": data.get("unionid")  # 只有在开放平台绑定后才返回
                }

        except Exception as e:
            logger.error(f"微信获取access_token异常: {e}")
            return {
                "success": False,
                "message": f"网络请求失败: {str(e)}"
            }

    async def get_user_info(self, access_token: str, openid: str) -> Dict[str, Any]:
        """
        获取微信用户信息

        Args:
            access_token: 访问令牌
            openid: 用户OpenID

        Returns:
            用户信息字典
        """
        import httpx

        params = {
            "access_token": access_token,
            "openid": openid
        }

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(self.USER_INFO_URL, params=params, timeout=10.0)
                data = response.json()

                # 检查是否有错误
                if "errcode" in data:
                    error_msg = data.get("errmsg", "获取用户信息失败")
                    logger.error(f"微信获取用户信息失败: {error_msg}")
                    return {
                        "success": False,
                        "message": error_msg,
                        "error_code": data.get("errcode")
                    }

                return {
                    "success": True,
                    "openid": data.get("openid"),
                    "nickname": data.get("nickname"),
                    "sex": data.get("sex"),  # 1男性，2女性，0未知
                    "province": data.get("province"),
                    "city": data.get("city"),
                    "country": data.get("country"),
                    "headimgurl": data.get("headimgurl"),
                    "privilege": data.get("privilege", []),
                    "unionid": data.get("unionid")
                }

        except Exception as e:
            logger.error(f"微信获取用户信息异常: {e}")
            return {
                "success": False,
                "message": f"网络请求失败: {str(e)}"
            }

    async def get_user_info_by_code(self, code: str) -> Dict[str, Any]:
        """
        通过授权码直接获取用户信息（一步完成）

        Args:
            code: 微信授权码

        Returns:
            用户信息字典（包含openid和unionid）
        """
        # 先获取access_token
        token_result = await self.get_access_token(code)

        if not token_result["success"]:
            return {
                "success": False,
                "message": token_result["message"]
            }

        access_token = token_result["access_token"]
        openid = token_result["openid"]
        unionid = token_result.get("unionid")  # 可能有，可能没有

        logger.info(f"微信用户信息获取成功: openid={openid}, unionid={unionid}")

        return {
            "success": True,
            "openid": openid,
            "unionid": unionid,
            "access_token": access_token
        }

    async def refresh_access_token(self, refresh_token: str) -> Dict[str, Any]:
        """
        刷新access_token

        Args:
            refresh_token: 刷新令牌

        Returns:
            新的token信息
        """
        import httpx

        params = {
            "appid": self.app_id,
            "grant_type": "refresh_token",
            "refresh_token": refresh_token
        }

        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(self.REFRESH_TOKEN_URL, params=params, timeout=10.0)
                data = response.json()

                if "errcode" in data:
                    return {
                        "success": False,
                        "message": data.get("errmsg", "刷新token失败")
                    }

                return {
                    "success": True,
                    "access_token": data.get("access_token"),
                    "expires_in": data.get("expires_in"),
                    "refresh_token": data.get("refresh_token"),
                    "openid": data.get("openid"),
                    "scope": data.get("scope")
                }

        except Exception as e:
            logger.error(f"刷新access_token异常: {e}")
            return {
                "success": False,
                "message": f"网络请求失败: {str(e)}"
            }


def generate_wechat_state() -> str:
    """
    生成微信OAuth2 state参数

    Returns:
        state字符串
    """
    import uuid
    return uuid.uuid4().hex[:16]


def validate_wechat_callback(signature: str, timestamp: str, nonce: str) -> bool:
    """
    验证微信回调签名

    Args:
        signature: 微信签名
        timestamp: 时间戳
        nonce: 随机字符串

    Returns:
        是否验证通过
    """
    # TODO: 实现签名验证逻辑
    # 1. 将token、timestamp、nonce三个参数进行字典序排序
    # 2. 将三个参数字符串拼接成一个字符串进行sha1加密
    # 3. 加密后的字符串与signature对比
    return True
