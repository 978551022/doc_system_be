# 个人文档系统后端 (Personal Doc System Backend)

> 基于 FastAPI 构建的智能文档管理系统后端服务，集成AI对话、文档RAG检索、简历解析等功能

[![FastAPI](https://img.shields.io/badge/FastAPI-0.122-009688)](https://fastapi.tiangolo.com/)
[![Python](https://img.shields.io/badge/Python-3.9+-3776ab)](https://www.python.org/)
[![LangChain](https://img.shields.io/badge/LangChain-0.3-1a5cff)](https://langchain.com/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

## ✨ 功能亮点

### 🤖 智能对话
- **流式输出**：SSE (Server-Sent Events) 实现流式响应
- **多模型支持**：GLM、DeepSeek、Qwen、Doubao、Llama 等多种AI模型
- **深度推理**：可开启深度推理模式，展示AI思考过程
- **联网搜索**：集成 Tavily API，支持在线搜索增强回答
- **对话管理**：会话历史持久化，支持上下文续传

### 📁 文档管理
- **文档上传**：支持 .doc、.docx、.pdf、.txt 格式，最大500MB
- **智能解析**：集成 PaddleOCR，支持图片/扫描件文字识别
- **全文检索**：Elasticsearch 实现高效全文搜索
- **RAG检索**：基于 ChromaDB 的向量语义检索

### 🧠 简历解析
- **智能解析**：基于 NLP 模型的简历信息提取
- **结构化输出**：自动提取个人信息、工作经历、教育背景等

### 🔐 认证授权
- **多种登录方式**：用户名密码、手机验证码、OAuth2
- **JWT认证**：基于 Token 的身份验证
- **短信验证**：集成阿里云短信服务

### 📊 监控运维
- **Prometheus指标**：内置 /metrics 端点
- **健康检查**：多层级健康检查接口
- **日志系统**：控制台+文件双输出，支持日志轮转

## 🛠️ 技术栈

| 技术 | 说明 |
|------|------|
| FastAPI | 现代异步Web框架 |
| Tortoise ORM | 异步ORM，支持MySQL |
| LangChain | LLM应用开发框架 |
| ChromaDB | 向量数据库，用于RAG |
| Elasticsearch | 全文搜索引擎 |
| Redis | 缓存与会话存储 |
| PaddleOCR | OCR文字识别 |
| PyJWT | JWT令牌处理 |
| Uvicorn | ASGI服务器 |

## 📦 快速开始

```bash
# 克隆项目
git clone <repository-url>
cd FastApi

# 创建虚拟环境
python -m venv fastapi_env
source fastapi_env/bin/activate  # Windows: fastapi_env\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 配置环境变量（可选，使用默认配置）
export DB_HOST=127.0.0.1
export DB_PORT=3306
export DB_USER=root
export DB_PASSWORD=your_password
export DB_NAME=l_fastapi

# 启动服务（HTTP）
fastapi_env/bin/python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload

# 或使用启动脚本（HTTP + HTTPS）
./start_server.sh
```

访问 API 文档：http://localhost:8000/docs

## 📁 项目结构

```
FastApi/
├── main.py                 # 应用入口，中间件配置
├── conf/                   # 配置模块
├── router/                 # 主路由
├── subapi/                 # 子应用API
├── docsearch/              # 文档检索子应用
│   ├── routers/            # 路由模块
│   │   ├── document_router.py      # 文档管理
│   │   ├── intelligent_search_router.py  # 智能对话
│   │   ├── search_router.py        # 搜索服务
│   │   ├── tag_router.py           # 标签管理
│   │   ├── statistics_router.py    # 统计分析
│   │   ├── user_router.py          # 用户资料
│   │   └── resume_router.py        # 简历解析
│   ├── services/           # 业务逻辑
│   │   ├── hybrid_search_service.py   # 混合检索服务
│   │   ├── document_service.py        # 文档处理服务
│   │   ├── search_service.py          # 搜索服务
│   │   ├── resume_parser/             # 简历解析模块
│   │   └── ...
│   ├── models.py           # 数据模型
│   └── schemas.py          # 请求/响应模式
├── lib/                    # 工具库
│   ├── rag/                # RAG相关
│   │   ├── document_rag.py         # 文档RAG
│   │   ├── conversation_manager.py # 会话管理
│   │   ├── structured_prompts.py   # 系统提示词
│   │   └── online_search.py        # 联网搜索
│   └── redis.py            # Redis连接池
├── models/                 # 数据库模型
├── schemas/                # Pydantic模式
├── node/                   # 示例节点（学习用）
├── utils/                  # 工具函数
├── static/                 # 静态文件
├── logs/                   # 日志文件
├── requirements.txt        # 依赖清单
└── start_server.sh         # 启动脚本
```

## 🔌 API 路由

### 认证模块 (`/api/v1/auth`)
| 端点 | 方法 | 说明 |
|------|------|------|
| /register/password | POST | 用户名密码注册 |
| /login/password | POST | 用户名密码登录 |
| /verification/send | POST | 发送验证码 |
| /login/sms | POST | 短信验证码登录 |
| /health | GET | 健康检查 |

### 智能检索 (`/api/v1/docsearch/intelligent-search`)
| 端点 | 方法 | 说明 |
|------|------|------|
| /query | POST | 智能对话查询 |
| /documents/{id} | DELETE | 删除文档 |
| /export | POST | 导出对话记录 |
| /health | GET | 健康检查 |

### 文档管理 (`/api/v1/docsearch/documents`)
| 端点 | 方法 | 说明 |
|------|------|------|
| /upload | POST | 上传文档 |
| / | GET | 获取文档列表 |
| /{id} | GET | 获取文档详情 |
| /{id} | DELETE | 删除文档 |

### 简历解析 (`/api/v1/resume`)
| 端点 | 方法 | 说明 |
|------|------|------|
| /parse | POST | 解析简历文件 |
| /batch | POST | 批量解析 |

## 🔧 配置说明

### 环境变量

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| DB_HOST | 127.0.0.1 | MySQL主机 |
| DB_PORT | 3306 | MySQL端口 |
| DB_USER | root | MySQL用户名 |
| DB_PASSWORD | - | MySQL密码 |
| DB_NAME | l_fastapi | 数据库名称 |

### LLM 模型配置

在 `utils/llm_utils.py` 中配置支持的模型：

```python
BASE_MODEL_CONFIG = {
    "glm": {"model": "GLM-4.5-Flash", ...},
    "deepseek": {"model": "deepseek-chat", ...},
    "qwen2": {"model": "qwen-plus", ...},
    "doubao": {"model": "doubao-seed-2-0-mini-260215", ...},
    "llama3": {"model": "llama3.2:latest", ...},
    "qwen3": {"model": "qwen3-vl:4b", ...},
}
```

## 🎬 最近更新

### v2.0.0 (2026-03)
- 新增深度推理模式开关功能
- 新增简历解析服务
- 新增对话记录导出功能
- 新增多文档同时上传
- 优化RAG检索准确率
- 修复会话上下文丢失问题

## 📝 核心功能说明

### 流式响应实现

使用 SSE (Server-Sent Events) 实现流式输出：

1. 逐块返回LLM生成内容
2. 自动解析推理过程标签
3. 支持断点续传

### 深度推理模式

- 可通过请求参数 `deep_reasoning` 动态开启
- 支持 `<推理过程>` 和 `<最终答案>` 结构化输出
- 会话级别状态管理

### RAG 检索流程

1. 文档上传 → 解析提取 → 分块
2. 文本向量化 → 存入 ChromaDB
3. 用户查询 → 向量检索 → 获取相关片段
4. 构建提示词 → LLM生成回答

## 🚀 部署

### Docker 部署（推荐）

```bash
# 构建镜像
docker build -t personal-doc-backend .

# 运行容器
docker run -d \
  -p 8000:8000 \
  -e DB_HOST=your_db_host \
  -e DB_PASSWORD=your_password \
  personal-doc-backend
```

### 传统部署

```bash
# 安装依赖
pip install -r requirements.txt

# 使用 Gunicorn + Uvicorn
gunicorn main:app \
  --workers 4 \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000
```

## 📄 许可证

MIT License

---

如有问题或建议，欢迎提交 Issue 或 Pull Request。
