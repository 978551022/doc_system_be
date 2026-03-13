from fastapi import Cookie, HTTPException, status
from datetime import datetime, timedelta, timezone
import jwt
from .models import Student, StudentProfile, StudentProfile_Pydantic
from fastapi import FastAPI, Depends
from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Annotated
from fastapi import Header
import logging
import sys
import os
import json
from fastapi import APIRouter
from pydantic import BaseModel, Field
from typing import List, Dict, Any
from langchain_core.documents import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.chains import RetrievalQA
from langchain.prompts import PromptTemplate
from lib.rag.api_docs_rag import APIDocsRAG, APIConfig

# 导入对话和文档路由
from .conversation_router import router as conversation_router
from .document_router import router as document_router
from .user_router import router as user_router

# 创建日志记录器
logger = logging.getLogger(__name__)
# 设置日志级别为INFO
logger.setLevel(logging.INFO)
# 添加utils目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from langchainlearning.RAG import RAGSystem
from utils.llm_utils import chatmodel

# 创建FastAPI子应用
subapi = FastAPI(
    title="Sub API",
    description="Sub API for student management",
    version="1.0.0",
    tags=["subapi"],
    docs_url="/docs",
    openapi_url="/openapi.json"
)


@subapi.get("/sub")
async def sub_endpoint():
    return {"message": "Sub API is working"}


@subapi.get("/students/profiles")
async def get_all_students():
    """获取所有学生及其档案信息，使用Tortoise ORM"""
    try:
        # 使用Tortoise ORM查询所有学生及其档案信息
        students = await Student.all().prefetch_related("profile")

        # 格式化结果
        result = []
        for student in students:
            result.append({
                "name": student.name,
                "age": student.age,
                "profile__address": student.profile.address if student.profile else None,
                "profile__phone_number": student.profile.phone_number if student.profile else None
            })

        return result
    except Exception as e:
        # 捕获所有异常并返回详细错误信息
        import traceback
        error_trace = traceback.format_exc()
        return {
            "error": str(e),
            "trace": error_trace[:500]  # 限制错误栈长度
        }


# 为StudentProfile创建一个请求模型，包含所有可选字段
class StudentProfileRequest(BaseModel):
    bio: Optional[str] = Field(None, description="学生简介")
    address: Optional[str] = Field(None, description="学生地址")
    phone_number: Optional[str] = Field(None, description="学生电话")
    graduation_year: Optional[int] = Field(None, description="毕业年份")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "bio": "喜欢编程",
                "address": "北京市海淀区",
                "phone_number": "13800138000",
                "graduation_year": 2025
            }
        }
    )


# 创建一个请求模型，用于接收student以及studentprofile嵌套的请求体
# noinspection PyCompatibility
class StudentWithProfileCreateRequest(BaseModel):
    name: str = Field(..., description="学生姓名")
    age: int = Field(..., gt=0, lt=150, description="学生年龄，必须在1-149之间")
    email: Optional[str] = Field(None, description="学生邮箱")
    profile: Optional[StudentProfileRequest] = Field(None, description="学生档案信息")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "张三",
                "age": 18,
                "email": "zhangsan@example.com",
                "profile": {
                    "bio": "喜欢编程",
                    "address": "北京市海淀区",
                    "phone_number": "13800138000",
                    "graduation_year": 2025
                }
            }
        }
    )


@subapi.post("/createStudents", response_model=dict, status_code=status.HTTP_201_CREATED)
async def create_student(student: StudentWithProfileCreateRequest):
    """创建学生及其档案，使用Tortoise ORM"""
    try:
        # 1. 创建StudentProfile对象（如果提供了profile信息）
        profile = None
        if student.profile:
            # 创建学生档案
            profile = await StudentProfile.create(
                bio=student.profile.bio,
                address=student.profile.address,
                phone_number=student.profile.phone_number,
                graduation_year=student.profile.graduation_year
            )

        # 2. 创建Student对象并关联profile
        new_student = await Student.create(
            name=student.name,
            age=student.age,
            email=student.email,
            profile=profile
        )

        # 3. 构建返回结果
        result = {
            "id": new_student.id,
            "name": new_student.name,
            "age": new_student.age,
            "email": new_student.email,
            "created_at": new_student.created_at,
            "updated_at": new_student.updated_at,
            "profile": None,
            "message": "学生创建成功"
        }

        # 如果有档案信息，添加到返回结果中
        if profile:
            result["profile"] = {
                "id": profile.id,
                "bio": profile.bio,
                "address": profile.address,
                "phone_number": profile.phone_number,
                "graduation_year": profile.graduation_year
            }

        return result

    except Exception as e:
        # 捕获所有异常并返回详细错误信息
        logger.error(f"创建学生失败: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"创建学生失败: {str(e)}"
        )


@subapi.post("/createprofile")
async def create_profile(profile: StudentProfile_Pydantic):
    profile_obj = await StudentProfile.create(**profile.dict(exclude_unset=True))
    return await StudentProfile_Pydantic.from_tortoise_orm(profile_obj)


# JWT配置
SECRET_KEY = "29d185dd3a7b3c1d8132d132f60d7b55"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30


# 创建JWT token的函数
def create_access_token(data: dict, expires_delta: timedelta = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


async def get_session_id(session_id: Annotated[Optional[str], Cookie(description="会话ID，从Cookie中获取")] = None,
                         authorization: Annotated[
                             Optional[str], Header(description="JWT Token，格式：Bearer <token>")] = None):
    """从Cookie或Authorization头中获取JWT token并验证，提取session_id"""
    token = None

    # 从Cookie中获取token
    if session_id:
        token = session_id
    # 从Authorization头中获取token
    elif authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ")[1]

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未提供有效的JWT Token，请通过Cookie或Authorization头传递",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        # 解码JWT token，验证其有效性
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM], options={"verify_exp": True})

        # 检查payload中的必要字段
        if "session_id" not in payload:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="JWT Token中缺少session_id字段",
                headers={"WWW-Authenticate": "Bearer"},
            )

        return payload["session_id"]
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="JWT Token已过期",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="JWT Token签名无效",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.DecodeError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="JWT Token格式无效",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的JWT Token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"验证JWT Token时发生错误：{str(e)}",
            headers={"WWW-Authenticate": "Bearer"},
        )


# 生成测试用的JWT Token
@subapi.get("/get_token", tags=["测试"])
async def get_test_session(username: str):
    """生成测试用的JWT Token，返回包含token和session_id的JSON响应
    
    Args:
        username: 可选参数，用于指定生成的Token中的用户名
    """
    # 使用用户名作为session_id，方便用户识别
    session_id = username

    # 创建JWT payload
    payload = {
        "sub": username,
        "scopes": ["items", "read:users"],
        "session_id": session_id,
        "exp": datetime.now(timezone.utc) + timedelta(hours=24)  # Token有效期24小时
    }

    # 生成JWT token
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

    return {
        "message": "测试Session生成成功",
        "token": token,
        "session_id": session_id,
        "expires_in": 24 * 60 * 60,  # 有效期（秒）
        "expires_at": (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat(),
        "usage_example": {
            "cookie": f"curl -X POST https://0.0.0.0:8443/subapi/rag/query -d '{{\"query\":\"测试问题\"}}' -b 'session_id={token}'",
            "bearer": f"curl -X POST https://0.0.0.0:8443/subapi/rag/query -d '{{\"query\":\"测试问题\"}}' -H 'Authorization: Bearer {token}'"
        }
    }


# RAG相关模型
class RAGQuery(BaseModel):
    question: str = Field(..., description="要查询的问题")
    # session_id不再从请求体获取，而是从Cookie中获取


class DocumentReference(BaseModel):
    content: str = Field(..., description="文档内容片段")


class RAGResponse(BaseModel):
    answer: str = Field(..., description="AI回答")
    references: List[DocumentReference] = Field(..., description="参考文档列表")


@subapi.post("/rag/query", response_model=RAGResponse)
async def rag_query(query: RAGQuery, session_id: Annotated[str, Depends(get_session_id)]):
    """使用RAG系统回答问题，需要从Cookie或Authorization头中获取有效的JWT token"""
    # 初始化RAG系统
    rag_system = RAGSystem()
    # 提供初始化所需的URL列表
    urls = [
        "https://www.kepuchina.cn/article/articleinfo?business_type=100&classify=0&ar_id=637113",
        "http://www.rcees.cas.cn/kx/kxpj/kpwz/202412/t20241230_7511906.html",
        "https://cloud.kepuchina.cn/newSearch/imgText?id=7370569018039435264"
    ]
    rag_system.initialize(urls)
    try:
        result = rag_system.ask_question(query.question, session_id)

        # 检查result格式，确保包含必要的键
        if isinstance(result, dict) and "answer" in result and "context" in result:
            # 去重处理 references
            unique_docs = {}
            for doc in result["context"]:
                content = doc.page_content[:200] + "..." if len(doc.page_content) > 200 else doc.page_content
                if content not in unique_docs:
                    unique_docs[content] = True

            # 优化 answer 格式，去除多余换行符和空格
            cleaned_answer = result["answer"].strip()

            return RAGResponse(
                answer=cleaned_answer,
                references=[DocumentReference(content=content) for content in unique_docs.keys()]
            )
        else:
            # 处理RAG返回格式不符合预期的情况
            logger.warning(f"RAG返回格式不符合预期: {result}")
            return RAGResponse(
                answer="抱歉，RAG系统当前无法处理您的请求，请稍后再试。",
                references=[]
            )
    except Exception as e:
        logger.error(f"RAG查询失败: {str(e)}", exc_info=True)
        return RAGResponse(
            answer=f"查询过程中发生错误: {str(e)}",
            references=[]
        )


# 注册对话路由
subapi.include_router(conversation_router, tags=["对话"])
# 注册文档路由
subapi.include_router(document_router, tags=["文档"])
# 注册用户路由
subapi.include_router(user_router, tags=["用户管理"])

# API文档RAG相关路由

# 初始化API文档RAG
# 注意：应用实际运行在8443端口，且使用HTTPS协议
api_config = APIConfig(
    base_url=os.environ.get("API_BASE_URL", "https://host.docker.internal:8443"),
    main_docs_path="/api/v1/openapi.json",
    subapi_docs_path="/subapi/openapi.json",
    refresh_interval=0  # 设置为0，允许立即刷新
)
api_docs_rag = APIDocsRAG(config=api_config, chatmodel=chatmodel)


class APIDocsQuery(BaseModel):
    """API文档查询模型"""
    query: str = Field(..., description="要查询的API相关问题")


class APIDocsResponse(BaseModel):
    """API文档查询响应模型"""
    answer: str = Field(..., description="AI回答")
    references: List[str] = Field(default_factory=list, description="参考文档列表")


@subapi.post("/rag/docs/refresh")
async def refresh_api_docs():
    """刷新API文档"""
    try:
        # 直接从本地文件系统读取API文档，而不是通过HTTP请求
        logger.info("开始刷新API文档...")
        
        # 读取主应用的OpenAPI文档
        main_openapi_path = os.path.join(os.path.dirname(__file__), "..", "openapi.json")
        if os.path.exists(main_openapi_path):
            with open(main_openapi_path, "r", encoding="utf-8") as f:
                main_openapi_data = json.load(f)
        else:
            # 如果文件不存在，则动态生成
            from main import app as main_app
            main_openapi_data = main_app.openapi()
        
        # 读取子应用的OpenAPI文档
        subapi_openapi_data = subapi.openapi()
        
        # 直接调用APIDocsRAG的refresh_docs方法，传入文档数据
        result = api_docs_rag.refresh_docs(main_openapi_data, subapi_openapi_data)
        
        if result:
            logger.info("API文档刷新成功")
            return {
                "message": "API文档刷新成功",
                "details": True
            }
        else:
            logger.error("API文档刷新失败")
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="文档刷新失败")
    except Exception as e:
        logger.error(f"刷新API文档失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@subapi.post("/rag/docs/query", response_model=APIDocsResponse)
async def query_api_docs(query: APIDocsQuery):
    """查询API文档"""
    try:
        result = api_docs_rag.query(query.query)
        return APIDocsResponse(
            answer=result["answer"],
            references=result["references"]
        )
    except Exception as e:
        logger.error(f"查询API文档失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))