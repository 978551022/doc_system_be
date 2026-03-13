# FastApi 项目结构

**最后更新**: 2026-01-28
**项目状态**: ✅ 清理完成，已部署

---

## 📁 核心目录

```
FastApi/
├── main.py                    # FastAPI主应用入口
├── requirements.txt            # Python依赖管理
├── start_server.sh           # 服务启动脚本
├── API_DOCUMENTATION.md       # 原有API文档
├── 需求.txt               # 项目需求说明
├── CLEANUP_REPORT.md        # 项目清理报告
│
├── docsearch/               # ⭐ 文档检索子应用（新增）
│   ├── __init__.py
│   ├── docsearch.py         # FastAPI子应用入口
│   ├── models.py           # 7个数据库模型
│   ├── schemas/           # Pydantic请求/响应模型
│   │   ├── __init__.py
│   │   └── intelligent_search_schemas.py
│   ├── routers/           # API路由模块（5个）
│   │   ├── __init__.py
│   │   ├── document_router.py       # 文档管理（9个端点）
│   │   ├── search_router.py         # 搜索服务（6个端点）
│   │   ├── tag_router.py            # 标签分类（6个端点）
│   │   ├── statistics_router.py     # 统计分析（3个端点）
│   │   └── intelligent_search_router.py  # 智能检索（9个端点）
│   ├── services/          # 业务逻辑服务（7个）
│   │   ├── __init__.py
│   │   ├── document_service.py      # 文档管理服务
│   │   ├── search_service.py        # 搜索服务
│   │   ├── parse_service.py       # 文档解析服务
│   │   ├── ocr_service.py         # OCR处理服务
│   │   ├── tag_service.py         # 标签分类服务
│   │   ├── statistics_service.py  # 统计分析服务
│   │   └── hybrid_search_service.py  # 混合检索服务（RAG+LLM）
│   ├── elasticsearch_config.py  # Elasticsearch配置
│   ├── elasticsearch_service.py  # Elasticsearch服务
│   ├── README.md          # 使用文档（10.5KB）
│   ├── API_EXAMPLES.md   # API使用示例（11.8KB）
│   ├── API_REFERENCE.md   # API接口参考（9.3KB）
│   └── INTEGRATION_GUIDE.md  # 前端集成指南（16.3KB）
│
├── subapi/                 # 子应用（现有）
│   ├── subapi.py
│   ├── models.py
│   ├── conversation_router.py
│   └── document_router.py
│
├── router/                 # 主路由
│   ├── __init__.py
│   └── router.py
│
├── models/                 # 数据库模型
│   ├── __init__.py
│   └── model.py
│
├── lib/                    # 核心库
│   ├── rag/              # RAG检索系统
│   │   ├── __init__.py
│   │   ├── document_model.py     # Document模型
│   │   ├── document_rag.py      # DocumentRAG类（向量检索）
│   │   ├── document_processor.py # 文档处理器
│   │   └── conversation_manager.py  # 对话管理（多轮对话）
│   └── redis/            # Redis连接池
│
├── utils/                  # 工具函数
│   └── llm_utils.py     # LLM大模型工具（GLM/Qwen/DeepSeek等）
│
├── conf/                   # 配置文件
│   ├── config.toml
│   └── __init__.py
│
├── uploads/                # 文档上传目录
├── logs/                   # 应用日志目录
├── static/                 # 静态文件目录
├── migrations/             # 数据库迁移
├── node/                  # Flask应用（现有）
├── docsearch/             # 向量数据库（现有）
├── chroma_db/            # Chroma向量库（现有）
├── chroma_docs/           # Chroma文档存储（现有）
├── chroma_api_docs/      # Chroma API文档（现有）
├── lanceDB/              # LanceDB向量库（现有）
├── fastapi_env/          # Python虚拟环境
├── k8s/                 # Kubernetes部署配置
└── ssl_certs/            # SSL证书
```

---

## 🎯 核心功能模块

### 1. DocSearch 子应用（新增）⭐

**功能**: 个人文档检索和智能问答系统

**核心接口**: 27个API端点

#### 文档管理 (9个端点)
- `POST /documents/upload` - 上传文档
- `GET /documents` - 获取文档列表
- `GET /documents/{id}` - 获取文档详情
- `PUT /documents/{id}` - 更新文档
- `DELETE /documents/{id}` - 删除文档
- `POST /documents/batch` - 批量操作
- `GET /documents/{id}/content` - 获取文档内容
- `POST /documents/{id}/reparse` - 重新解析
- `GET /documents/{id}/process-status` - 处理状态

#### 智能检索 (9个端点) ⭐
- `POST /intelligent-search/query` - 统一查询接口（核心）
  - 支持3种模式：`document`（RAG）|`general`（LLM对话）|`hybrid`（自动）
  - 支持流式SSE输出
  - 支持多轮对话
- `GET /intelligent-search/conversations` - 获取对话列表
- `GET /intelligent-search/conversations/{id}` - 获取对话详情
- `DELETE /intelligent-search/conversations/{id}` - 删除对话
- `PUT /intelligent-search/conversations/{id}/online-search` - 切换联网搜索
- `GET /intelligent-search/models` - 获取可用模型
- `GET /intelligent-search/health` - 健康检查
- `POST /intelligent-search/suggestions` - 搜索建议

#### 标签分类 (6个端点)
- `GET /tags` - 获取标签列表
- `POST /tags` - 创建标签
- `DELETE /tags/{name}` - 删除标签
- `GET /categories` - 获取分类列表

#### 统计分析 (3个端点)
- `GET /statistics/usage` - 使用统计
- `GET /statistics/hot-searches` - 热门搜索
- `GET /statistics/document-report` - 文档分析报告

### 2. SubAPI 子应用（现有）

**功能**: API文档RAG检索系统

### 3. LLM 大模型支持

**支持的模型** (来自 `utils/llm_utils.py`):
- GLM（智谱AI）
- Qwen（通义千问）
- DeepSeek
- Llama3
- 通义千问VL（多模态）

### 4. RAG 检索系统

**组件**:
- `DocumentRAG` - 向量检索
- `ConversationManager` - 对话管理
- `DocumentProcessor` - 文档处理

---

## 📚 文档体系

### DocSearch 文档 (位于 `docsearch/`)

| 文档 | 用途 | 大小 |
|------|------|------|
| `README.md` | 快速开始和基本说明 | 10.5KB |
| `API_EXAMPLES.md` | API使用示例（cURL + JS） | 11.8KB |
| `API_REFERENCE.md` | 完整的API接口参考 | 9.3KB |
| `INTEGRATION_GUIDE.md` | 详细的前端集成指南 | 16.3KB |

### 项目文档 (根目录)

| 文档 | 用途 |
|------|------|
| `API_DOCUMENTATION.md` | 原有API文档 |
| `需求.txt` | 项目需求说明 |
| `CLEANUP_REPORT.md` | 项目清理报告 |
| `PROJECT_STRUCTURE.md` | 本文档 |

---

## 🚀 快速开始

### 1. 安装依赖
```bash
cd /Users/wushibo/some_code/BE/Demo/FastApi
source fastapi_env/bin/activate
pip install -r requirements.txt
```

### 2. 启动服务
```bash
# 方式1: 使用启动脚本
./start_server.sh

# 方式2: 使用uvicorn
uvicorn main:app --host 0.0.0.0 --port 8000
```

### 3. 访问服务
- API文档: http://localhost:8000/docs
- DocSearch文档: `docsearch/README.md`
- API参考: `docsearch/API_REFERENCE.md`
- 集成指南: `docsearch/INTEGRATION_GUIDE.md`

### 4. 测试接口
```bash
# 健康检查
curl http://localhost:8000/api/v1/docsearch/health

# 获取文档列表
curl "http://localhost:8000/api/v1/docsearch/documents?page=1&pageSize=5"

# 通用对话模式
curl -N -X POST "http://localhost:8000/api/v1/docsearch/intelligent-search/query" \
  -H "Content-Type: application/json" \
  -d '{"query":"你好","mode":"general","user_id":"test"}'
```

---

## 📊 项目统计

### 代码文件
| 类型 | 数量 | 说明 |
|------|--------|------|
| Python文件 | 100+ | 核心代码 |
| 配置文件 | 5+ | TOML/YAML/INI |
| Shell脚本 | 3+ | 启动和部署 |
| Markdown文档 | 8+ | 项目和API文档 |

### API端点
| 子应用 | 端点数 | 说明 |
|--------|--------|------|
| DocSearch | 27 | 文档管理、智能检索、标签、统计 |
| SubAPI | ~10 | API文档RAG检索 |
| **总计** | **37+** | |

### 数据库模型
| 应用 | 模型数 | 说明 |
|------|--------|------|
| DocSearch | 7 | Tag, Category, Extension, History等 |
| Documents | 1 | Document模型 |
| SubAPI | ~3 | Conversation等 |

---

## ✨ 核心特性

### DocSearch 核心功能
✅ **文档管理** - 上传、列表、详情、更新、删除、批量操作
✅ **智能检索** - RAG向量检索 + LLM对话，支持3种模式
✅ **多轮对话** - 完整的历史上下文管理
✅ **流式输出** - SSE实时响应
✅ **标签分类** - 支持层级分类和多标签
✅ **统计分析** - 使用统计、热门搜索、分析报告
✅ **OCR处理** - 支持图片文字识别
✅ **用户隔离** - 完全的数据隔离

### 技术栈
- **后端框架**: FastAPI
- **ORM**: Tortoise ORM
- **数据库**: MySQL
- **向量数据库**: ChromaDB
- **全文检索**: Elasticsearch（可选）
- **LLM**: GLM/Qwen/DeepSeek/Llama3
- **OCR**: Tesseract + PaddleOCR

---

## 📝 维护说明

### 日常开发
1. 激活虚拟环境: `source fastapi_env/bin/activate`
2. 启动服务: `./start_server.sh` 或 `uvicorn main:app --port 8000`
3. 查看日志: `tail -f logs/app/app.log`
4. 测试接口: 参考 `docsearch/API_EXAMPLES.md`

### 部署建议
- Docker: 参考 `Dockerfile` 和 `docker-compose.yml`
- Kubernetes: 参考 `k8s/` 目录
- 环境变量: 参考 `conf/config.toml`

---

**项目结构清晰，文档完善，已准备好开发和部署！** 🎊
