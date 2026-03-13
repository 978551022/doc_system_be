"""
认证路由
提供登录、注册、验证码、密码重置等API端点
"""
import logging
from typing import Dict, Any

from fastapi import APIRouter, HTTPException, status, Query
from fastapi.responses import RedirectResponse

from node.auth_service import get_auth_service
from node.wechat_service import WeChatService
from lib.verification_service import get_verification_service
from schemas.auth import (
    PasswordLoginRequest, SMSLoginRequest, WechatLoginRequest,
    PasswordRegisterRequest, PhoneRegisterRequest,
    SendVerificationRequest, VerifyCodeRequest,
    PasswordResetRequest, PasswordResetConfirmRequest,
    TokenResponse, RegisterResponse, SendVerificationResponse,
    VerifyCodeResponse, PasswordResetResponse,
    WechatQRCodeResponse, GuestLoginResponse
)
from conf.config import settings


logger = logging.getLogger("app.auth")
router = APIRouter(prefix="/auth", tags=["认证"])


# ==================== 登录端点 ====================

@router.post("/login/password", response_model=TokenResponse)
async def login_with_password(request: PasswordLoginRequest):
    """
    多方式密码登录

    支持手机号/邮箱/用户名 + 密码登录
    """
    auth_service = get_auth_service()
    result = await auth_service.login_with_password(
        identifier=request.identifier,
        password=request.password
    )

    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=result.get("message", "登录失败")
        )

    return result


@router.post("/login/sms", response_model=TokenResponse)
async def login_with_sms(request: SMSLoginRequest):
    """
    手机验证码登录

    使用手机号和验证码进行登录
    """
    auth_service = get_auth_service()
    result = await auth_service.login_with_sms(
        phone=request.phone,
        code=request.code
    )

    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=result.get("message", "登录失败")
        )

    return result


@router.post("/login/wechat", response_model=TokenResponse)
async def login_with_wechat(request: WechatLoginRequest):
    """
    微信扫码登录

    使用微信OAuth2授权码登录
    """
    auth_service = get_auth_service()
    result = await auth_service.login_with_wechat(code=request.code)

    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=result.get("message", "微信登录失败")
        )

    return result


@router.post("/login/guest", response_model=GuestLoginResponse)
async def login_guest():
    """
    访客登录

    创建临时访客账号并自动登录
    """
    auth_service = get_auth_service()
    result = await auth_service.create_guest_session()

    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="访客登录失败"
        )

    return result


# ==================== 注册端点 ====================

@router.post("/register/password", response_model=RegisterResponse)
async def register_with_password(request: PasswordRegisterRequest):
    """
    用户名密码注册

    支持用户名+密码注册，可选填邮箱和手机号
    """
    auth_service = get_auth_service()
    result = await auth_service.register_with_password(
        username=request.username,
        password=request.password,
        email=request.email,
        phone=request.phone
    )

    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("message", "注册失败")
        )

    return result


@router.post("/register/phone", response_model=RegisterResponse)
async def register_with_phone(request: PhoneRegisterRequest):
    """
    手机验证码注册

    使用手机号+验证码+密码进行注册
    """
    auth_service = get_auth_service()
    result = await auth_service.register_with_phone(
        phone=request.phone,
        code=request.code,
        password=request.password,
        username=request.username
    )

    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("message", "注册失败")
        )

    return result


# ==================== 验证码端点 ====================

@router.post("/verification/send", response_model=SendVerificationResponse)
async def send_verification_code(request: SendVerificationRequest):
    """
    发送验证码

    发送短信或邮箱验证码
    - type: register(注册), login(登录), reset_password(重置密码)
    - target: 手机号或邮箱
    """
    verification_service = get_verification_service()
    result = await verification_service.send_code(
        target=request.target,
        type=request.type
    )

    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("message", "发送失败")
        )

    return result


@router.post("/verification/verify", response_model=VerifyCodeResponse)
async def verify_code(request: VerifyCodeRequest):
    """
    验证验证码

    验证短信或邮箱验证码是否正确
    """
    verification_service = get_verification_service()
    result = await verification_service.verify_code(
        target=request.target,
        code=request.code,
        type=request.type
    )

    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("message", "验证失败")
        )

    return result


# ==================== 密码重置端点 ====================

@router.post("/password/request-reset", response_model=SendVerificationResponse)
async def request_password_reset(request: PasswordResetRequest):
    """
    请求密码重置

    发送密码重置验证码到手机号或邮箱
    """
    auth_service = get_auth_service()
    result = await auth_service.send_reset_code(request.identifier)

    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("message", "发送失败")
        )

    return result


@router.post("/password/reset", response_model=PasswordResetResponse)
async def reset_password(request: PasswordResetConfirmRequest):
    """
    重置密码

    使用验证码重置密码
    """
    auth_service = get_auth_service()
    result = await auth_service.reset_password(
        code=request.code,
        new_password=request.new_password,
        identifier=request.identifier
    )

    if not result["success"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("message", "重置失败")
        )

    return result


# ==================== 微信登录辅助端点 ====================

@router.get("/wechat/qrcode-url", response_model=WechatQRCodeResponse)
async def get_wechat_qrcode_url(
    redirect_uri: str = Query(None, description="回调地址")
):
    """
    获取微信扫码登录URL

    返回微信授权页面URL，用户扫码后回调到指定地址
    """
    if redirect_uri is None:
        redirect_uri = settings.WECHAT_REDIRECT_URI

    wechat_service = WeChatService(
        app_id=settings.WECHAT_APP_ID,
        app_secret=settings.WECHAT_APP_SECRET
    )

    result = wechat_service.get_qrcode_url(redirect_uri)

    return {
        "success": True,
        "qr_url": result["auth_url"],
        "state": result["state"]
    }


@router.get("/wechat/callback")
async def wechat_callback(
    code: str = Query(..., description="微信授权码"),
    state: str = Query(..., description="状态参数")
):
    """
    微信回调地址

    微信扫码授权后的回调处理
    """
    # 记录回调
    logger.info(f"微信回调: code={code[:10]}..., state={state}")

    # 这里可以处理回调，然后重定向到前端页面
    # 例如将code作为参数传递给前端
    frontend_url = f"/wechat/login?code={code}&state={state}"
    return RedirectResponse(url=frontend_url)


# ==================== 健康检查 ====================

@router.get("/health")
async def health_check():
    """认证服务健康检查"""
    return {
        "service": "auth",
        "status": "healthy",
        "features": {
            "password_login": True,
            "sms_login": True,
            "wechat_login": True,
            "guest_login": True,
            "password_register": True,
            "phone_register": True,
            "password_reset": True
        }
    }
