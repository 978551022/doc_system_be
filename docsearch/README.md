# DocSearch - 个人文档检索子应用

## 概述

DocSearch是一个基于FastAPI的个人文档检索后端子应用，提供完整的文档管理、智能检索、OCR处理和标签分类功能。

## 功能特性

### 1. 文档管理模块
- ✅ 上传文档（支持PDF、图片、Word、Excel、PowerPoint、文本等格式）
- ✅ 获取文档列表（支持分页、分类筛选、标签筛选、排序）
- ✅ 获取文档详情
- ✅ 更新文档元数据（文件名、分类、标签、描述）
- ✅ 删除文档
- ✅ 批量操作（删除、移动、更新标签）

### 2. 文档检索模块
- ✅ 全文检索（基于Elasticsearch）
- ✅ 语义搜索（基于向量嵌入）
- ✅ 按标签搜索
- ✅ 搜索建议（历史记录、热门搜索）
- ✅ 高级搜索（多条件组合）
- ✅ 热门搜索统计

### 3. 文档解析与处理模块
- ✅ 获取文档内容（支持分页、长度限制）
- ✅ 重新解析文档
- ✅ 获取文档处理状态
- ✅ OCR文字识别（支持中文和英文）

### 4. 标签与分类管理
- ✅ 获取所有标签（支持按使用次数排序）
- ✅ 创建/更新/删除标签
- ✅ 获取分类列表（支持层级结构）
- ✅ 创建/删除分类

### 5. 统计与分析模块
- ✅ 使用统计（存储、文档、搜索、下载）
- ✅ 热门搜索词
- ✅ 文档分析报告

## 目录结构

```
docsearch/
├── __init__.py                      # 包初始化文件
├── docsearch.py                      # FastAPI子应用主文件
├── models.py                        # Tortoise ORM数据模型
├── schemas.py                      # Pydantic请求/响应模型
├── elasticsearch_config.py          # Elasticsearch配置
├── elasticsearch_service.py          # Elasticsearch服务
├── routers/                        # 路由模块
│   ├── __init__.py
│   ├── document_router.py          # 文档管理接口
│   ├── search_router.py            # 搜索接口
│   ├── tag_router.py               # 标签分类接口
│   └── statistics_router.py        # 统计分析接口
└── services/                       # 业务逻辑服务
    ├── __init__.py
    ├── document_service.py         # 文档管理服务
    ├── search_service.py           # 搜索服务
    ├── parse_service.py           # 文档解析服务
    ├── ocr_service.py            # OCR服务
    ├── tag_service.py            # 标签管理服务
    └── statistics_service.py      # 统计服务
```

## 数据库模型

### 核心模型
- **DocumentTag**: 文档标签
- **DocumentCategory**: 文档分类
- **DocumentTagRelation**: 文档-标签关联（多对多）
- **DocumentExtension**: 文档扩展信息（与lib.rag.document_model.Document关联）
- **SearchHistory**: 搜索历史
- **PopularSearch**: 热门搜索
- **UsageStatistics**: 使用统计

## API接口文档

### 基础路径
所有API的基础路径为：`/api/v1/docsearch`

### 文档管理接口

#### 1. 上传文档
```
POST /api/v1/docsearch/documents/upload
Content-Type: multipart/form-data

参数:
- file: 文档文件（必填）
- category: 分类标签（可选）
- tags: 标签数组JSON字符串（可选）
- description: 文档描述（可选）
- user_id: 用户ID（可选）
```

#### 2. 获取文档列表
```
GET /api/v1/docsearch/documents

查询参数:
- user_id: 用户ID
- page: 页码（默认1）
- pageSize: 每页数量（默认20）
- category: 按分类筛选
- tag: 按标签筛选
- sortBy: 排序字段（upload_time等）
- order: 排序方式（asc/desc）
```

#### 3. 获取文档详情
```
GET /api/v1/docsearch/documents/{documentId}
```

#### 4. 更新文档信息
```
PUT /api/v1/docsearch/documents/{documentId}

请求体:
{
  "filename": "新文件名.pdf",
  "category": "新分类",
  "tags": ["标签1", "标签2"],
  "description": "新的描述信息"
}
```

#### 5. 删除文档
```
DELETE /api/v1/docsearch/documents/{documentId}
```

#### 6. 批量操作
```
POST /api/v1/docsearch/documents/batch

请求体:
{
  "action": "delete|move|updateTags",
  "documentIds": ["doc_123", "doc_456"],
  "data": {
    "category": "新分类",
    "tags": ["新标签"]
  }
}
```

### 搜索接口

#### 1. 全文检索
```
POST /api/v1/docsearch/search/fulltext

请求体:
{
  "query": "搜索关键词",
  "filters": {
    "category": "工作",
    "tags": ["重要"],
    "fileType": ["pdf", "docx"],
    "dateRange": {
      "start": "2023-01-01",
      "end": "2023-12-31"
    }
  },
  "page": 1,
  "pageSize": 20,
  "highlight": true
}
```

#### 2. 语义搜索
```
POST /api/v1/docsearch/search/semantic

请求体:
{
  "query": "需要完成的任务和目标",
  "threshold": 0.7,
  "maxResults": 10
}
```

#### 3. 按标签搜索
```
GET /api/v1/docsearch/search/by-tag?tag=标签名称
```

#### 4. 搜索建议
```
GET /api/v1/docsearch/search/suggestions?q=关键词
```

#### 5. 高级搜索
```
POST /api/v1/docsearch/search/advanced

请求体:
{
  "conditions": [
    {
      "field": "content",
      "operator": "contains",
      "value": "关键词1"
    },
    {
      "field": "filename",
      "operator": "startsWith",
      "value": "报告"
    }
  ],
  "logic": "AND",
  "sortBy": "relevance",
  "order": "desc"
}
```

### 标签分类接口

#### 1. 获取所有标签
```
GET /api/v1/docsearch/tags?sort=name|count
```

#### 2. 创建标签
```
POST /api/v1/docsearch/tags

请求体:
{
  "name": "标签名称",
  "color": "#1890ff"
}
```

#### 3. 删除标签
```
DELETE /api/v1/docsearch/tags/{tagName}
```

#### 4. 获取分类列表
```
GET /api/v1/docsearch/categories
```

#### 5. 创建分类
```
POST /api/v1/docsearch/categories

请求体:
{
  "name": "分类名称",
  "icon": "folder",
  "parent": "父分类名称（可选）"
}
```

### 统计分析接口

#### 1. 获取使用统计
```
GET /api/v1/docsearch/statistics/usage?user_id=xxx&period=week|month|year
```

#### 2. 获取热门搜索
```
GET /api/v1/docsearch/statistics/hot-searches?limit=10&period=week|month
```

#### 3. 文档分析报告
```
GET /api/v1/docsearch/statistics/document-report?user_id=xxx
```

## 配置说明

### Elasticsearch配置

在环境变量中配置Elasticsearch连接（可选）：

```bash
export ES_HOST=localhost
export ES_PORT=9200
export ES_SCHEME=http
export ES_USER=
export ES_PASSWORD=
```

或创建`.env`文件：

```
ES_HOST=localhost
ES_PORT=9200
ES_SCHEME=http
```

### 文件上传配置

默认上传目录：`./uploads`

可以通过修改`document_service.py`中的`upload_dir`参数来更改。

## 依赖安装

```bash
pip install -r requirements.txt
```

新增的主要依赖：
- `elasticsearch==8.15.0` - Elasticsearch客户端
- `pytesseract==0.3.10` - Tesseract OCR
- `paddlepaddle==2.6.1` - PaddlePaddle深度学习框架
- `paddleocr==2.7.3` - PaddleOCR（可选，更强大的中文OCR）

## OCR配置

### Tesseract OCR（默认）

1. 安装Tesseract：
   - macOS: `brew install tesseract`
   - Ubuntu: `sudo apt-get install tesseract-ocr`
   - Windows: 从https://github.com/UB-Mannheim/tesseract/wiki下载安装

2. 下载中文语言包：
   - 简体中文：`chi_sim`

### PaddleOCR（推荐，更准确）

```bash
pip install paddlepaddle paddleocr
```

PaddleOCR会自动下载所需的模型文件。

## 数据库迁移

新增的数据库表会自动在应用启动时创建（Tortoise ORM的`generate_schemas`功能）。

如果需要使用Aerich进行数据库迁移：

```bash
# 初始化Aerich
aerich init -t tortoise_orm.TORTOISE_ORM

# 生成迁移文件
aerich migrate --name add_docsearch_models

# 执行迁移
aerich upgrade
```

## 使用示例

### 1. 上传文档

```bash
curl -X POST "http://localhost:8000/api/v1/docsearch/documents/upload" \
  -F "file=@example.pdf" \
  -F "category=工作" \
  -F 'tags=["重要","报告"]' \
  -F "description=月度工作报告"
```

### 2. 全文搜索

```bash
curl -X POST "http://localhost:8000/api/v1/docsearch/search/fulltext" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "工作报告",
    "page": 1,
    "pageSize": 20
  }'
```

### 3. 获取文档列表

```bash
curl -X GET "http://localhost:8000/api/v1/docsearch/documents?page=1&pageSize=20"
```

### 4. 创建标签

```bash
curl -X POST "http://localhost:8000/api/v1/docsearch/tags" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "重要",
    "color": "#ff0000"
  }'
```

## 访问API文档

启动应用后，访问以下地址查看API文档：

- Swagger UI: `http://localhost:8000/docsearch/docs`
- OpenAPI JSON: `http://localhost:8000/docsearch/openapi.json`

## 注意事项

1. **Elasticsearch依赖**：Elasticsearch是可选的，如果未安装，全文检索功能将不可用，但其他功能正常工作。

2. **OCR功能**：OCR需要系统安装Tesseract或PaddleOCR，并配置正确的路径。

3. **文件权限**：确保应用有权限读写`./uploads`目录。

4. **数据库连接**：确保MySQL数据库已启动，并且连接配置正确。

5. **用户隔离**：所有操作都支持`user_id`参数，用于多用户数据隔离。

## 性能优化建议

1. **Elasticsearch优化**：
   - 配置合适的分片和副本数量
   - 使用索引模板统一管理
   - 定期清理过期数据

2. **OCR优化**：
   - 使用PaddleOCR获得更好的中文识别效果
   - 对大文档进行分页处理
   - 缓存已识别的结果

3. **数据库优化**：
   - 为常用查询字段添加索引
   - 定期清理搜索历史
   - 使用连接池管理数据库连接

## 故障排查

### Elasticsearch连接失败

```python
# 检查Elasticsearch是否运行
curl http://localhost:9200

# 查看日志
tail -f logs/app/app.log
```

### OCR识别失败

```bash
# 检查Tesseract是否安装
tesseract --version

# 测试识别
tesseract image.jpg output -l chi_sim+eng
```

### 数据库表未创建

```bash
# 检查Tortoise ORM配置
# 确保docsearch应用已在TORTOISE_ORM中配置
```

## 扩展开发

### 添加新的搜索方式

1. 在`search_service.py`中添加新方法
2. 在`search_router.py`中添加新端点
3. 更新`schemas.py`中的请求/响应模型

### 添加新的文档处理器

1. 在`parse_service.py`中添加处理逻辑
2. 支持新的文件类型
3. 添加到文档处理流程中

## 许可证

本项目采用与主项目相同的许可证。

## 联系方式

如有问题或建议，请提交Issue或联系项目维护者。
