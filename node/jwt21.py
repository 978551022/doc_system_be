from datetime import datetime, timedelta, timezone
from typing import Annotated, Union
import logging

import jwt
from fastapi import Depends, HTTPException, status, APIRouter, Security
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm, SecurityScopes
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from pydantic import BaseModel, ValidationError

from schemas.model import TokenData
from models.model import User as UserModel

router = APIRouter(tags=["jwt"])

# 配置日志
logger = logging.getLogger("app.jwt")

# to get a string like this run:
# openssl rand -hex 32
SECRET_KEY = "29d185dd3a7b3c1d8132d132f60d7b55"
API_KEY = "29d185dd3a7b3c1d8132d132f60d7b55"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_DAYS = 30  # 改为30天


class Token(BaseModel):
    access_token: str
    token_type: str


class UserSchema(BaseModel):
    username: str
    email: Union[str, None] = None
    full_name: Union[str, None] = None
    disabled: Union[bool, None] = None

    # 配置模型以允许字符串类型的None值
    model_config = {"validate_assignment": True}


class UserInDB(UserSchema):
    hashed_password: str


class LoginRequest(BaseModel):
    username: str
    password: str


password_hash = PasswordHash.recommended()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


def verify_password(plain_password, hashed_password):
    return password_hash.verify(plain_password, hashed_password)


def get_password_hash(password):
    return password_hash.hash(password)


async def get_user(username: str):
    try:
        user = await UserModel.get(username=username)
        return user
    except:
        return None


async def get_user_by_id(user_id: str):
    """通过用户ID获取用户（用于JWT验证）"""
    try:
        user = await UserModel.get(id=int(user_id))
        return user
    except:
        return None


async def authenticate_user(username: str, password: str):
    user = await get_user(username)
    if not user:
        return False
    if not verify_password(password, user.hashed_password):
        return False
    return user


def create_access_token(data: dict, expires_delta: Union[timedelta, None] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


async def get_current_user(security_scopes: SecurityScopes,
                           token: Annotated[str, Depends(oauth2_scheme)]):
    if security_scopes.scopes:
        authenticate_value = f'Bearer scope="{security_scopes.scopes}"'
    else:
        authenticate_value = "Bearer"
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")  # sub现在是用户ID
        if user_id is None:
            raise credentials_exception
        scope: str = payload.get("scope", "")
        token_scopes = scope.split()
        token_data = TokenData(scopes=token_scopes, username=user_id)
    except (InvalidTokenError, ValidationError):
        raise credentials_exception
    # 使用ID查询用户而不是username
    user = await get_user_by_id(user_id=token_data.username)
    if user is None:
        raise credentials_exception

    for scope in security_scopes.scopes:
        if scope not in token_data.scopes:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Not enough permissions",
                headers={"WWW-Authenticate": authenticate_value},
            )
    return user


async def get_current_active_user(
        # current_user: Annotated[User, Depends(get_current_user)],
        current_user: UserModel = Security(get_current_user, scopes=["me"])
):
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


@router.post("/token")
async def login_for_access_token(
        form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> Token:
    user = await authenticate_user(form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token_expires = timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS)
    # 在创建token时包含必要的scopes信息
    access_token = create_access_token(
        data={"sub": user.username, "scope": "items read:users write:posts me"}, expires_delta=access_token_expires
    )
    return Token(access_token=access_token, token_type="bearer")


@router.post("/token/json")
async def login_json(login_data: LoginRequest) -> Token:
    """接受JSON格式的登录请求"""
    user = await authenticate_user(login_data.username, login_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
        )
    access_token_expires = timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS)
    access_token = create_access_token(
        data={"sub": user.username, "scope": "items read:users write:posts me"}, expires_delta=access_token_expires
    )
    return Token(access_token=access_token, token_type="bearer")


@router.get("/users/me/", response_model=UserSchema)
async def read_users_me(
        current_user: Annotated[UserModel, Depends(get_current_active_user)],
):
    # 将空字符串转换为None
    return UserSchema(
        username=current_user.username,
        email=current_user.email if current_user.email else None,
        full_name=None,
        disabled=not current_user.is_active
    )


@router.get("/users/me/items/")
async def read_own_items(
        current_user: UserModel = Security(get_current_active_user, scopes=["items", "read:users", "write:posts"])
):
    return [{"item_id": "Foo", "owner": current_user.username}]


class LogoutResponse(BaseModel):
    """登出响应模型"""
    success: bool
    message: str


class LogoutRequest(BaseModel):
    """登出请求模型"""
    token: str


@router.post("/logout", response_model=LogoutResponse)
async def logout(
    logout_data: LogoutRequest,
    current_user: UserModel = Depends(get_current_active_user)
):
    """
    用户登出接口

    将token加入Redis黑名单，使其失效。
    如果Redis不可用，仅返回成功（客户端需自行删除token）。

    Args:
        logout_data: 包含要注销的token
        current_user: 当前登录用户

    Returns:
        登出结果
    """
    try:
        # 尝试将token加入Redis黑名单
        from lib.redis import get_redis
        import aioredis

        redis = None
        try:
            redis = await get_redis()
            # 解码token获取过期时间
            import jwt
            try:
                payload = jwt.decode(
                    logout_data.token,
                    SECRET_KEY,
                    algorithms=[ALGORITHM],
                    options={"verify_exp": False}  # 不验证过期，因为我们要注销可能已过期的token
                )
                exp = payload.get("exp")
                if exp:
                    # 计算token剩余有效时间（秒）
                    from datetime import datetime, timezone
                    now = datetime.now(timezone.utc).timestamp()
                    ttl = int(exp - now)
                    if ttl > 0:
                        # 将token加入黑名单，key格式: blacklisted:token
                        await redis.setex(f"blacklisted:{logout_data.token}", ttl, "1")
                        logger.info(f"用户 {current_user.username} 登出成功，token已加入黑名单")
                        return LogoutResponse(success=True, message="登出成功")
                    else:
                        # Token已过期，直接返回成功
                        return LogoutResponse(success=True, message="登出成功（token已过期）")
                else:
                    # Token没有过期时间，直接返回成功
                    return LogoutResponse(success=True, message="登出成功")
            except jwt.DecodeError:
                # Token格式无效，返回成功让客户端删除
                return LogoutResponse(success=True, message="登出成功")
        except Exception as e:
            # Redis不可用或其他错误，仍然返回成功（客户端删除本地token即可）
            logger.warning(f"Redis不可用，无法加入黑名单: {str(e)}")
            return LogoutResponse(success=True, message="登出成功")

    except Exception as e:
        logger.error(f"登出失败: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"登出失败: {str(e)}"
        )


@router.post("/logout/simple", response_model=LogoutResponse)
async def logout_simple(current_user: UserModel = Depends(get_current_active_user)):
    """
    简单登出接口（不需要传递token）

    客户端调用此接口后，应自行删除本地存储的token。
    此接口主要用于记录登出日志或执行登出相关业务逻辑。

    Args:
        current_user: 当前登录用户

    Returns:
        登出结果
    """
    logger.info(f"用户 {current_user.username} 执行登出操作")
    return LogoutResponse(success=True, message="登出成功，请清除本地token")


async def is_token_blacklisted(token: str) -> bool:
    """
    检查token是否在黑名单中

    Args:
        token: JWT token

    Returns:
        True表示token已被注销
    """
    try:
        from lib.redis import get_redis
        redis = await get_redis()
        blacklisted = await redis.get(f"blacklisted:{token}")
        return blacklisted is not None
    except Exception:
        # Redis不可用时，不验证黑名单
        return False
