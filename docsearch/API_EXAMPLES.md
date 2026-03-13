# 智能检索API使用示例

## API基础信息

- **基础URL**: `http://localhost:8000/api/v1/docsearch`
- **API文档**: `http://localhost:8000/docsearch/docs`
- **OpenAPI JSON**: `http://localhost:8000/docsearch/openapi.json`

## 智能检索接口列表

### 1. 统一查询接口

#### POST `/intelligent-search/query`

核心查询接口，支持文档RAG检索和大模型对话。

**请求参数**:

```json
{
  "query": "请总结这份文档的主要内容",
  "mode": "document",
  "document_id": "doc_123",
  "conversation_id": "conv_456",
  "user_id": "user_001",
  "model_name": "glm",
  "stream": true,
  "online_search": false,
  "temperature": 0.5,
  "max_history": 6
}
```

**参数说明**:

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| query | string | ✅ | 查询问题（1-2000字符） |
| mode | string | ❌ | 模式：document/general/hybrid（默认：hybrid） |
| document_id | string | 条件 | 文档ID（mode=document时必须） |
| conversation_id | string | ❌ | 会话ID（不传则创建新会话） |
| user_id | string | ❌ | 用户ID（用于数据隔离） |
| model_name | string | ❌ | 大模型：glm/deepseek/qwen2/llama3（默认：glm） |
| stream | boolean | ❌ | 是否流式输出（默认：true） |
| online_search | boolean | ❌ | 是否启用联网搜索（默认：false） |
| temperature | float | ❌ | 温度参数0-2（默认：0.5） |
| max_history | int | ❌ | 保留历史轮数0-20（默认：6） |

**响应格式（SSE流式）**:

```
data: {"type": "metadata", "data": {"conversation_id": "conv_789", "mode": "document"}}

data: {"type": "content", "data": "根据文档内容，"}

data: {"type": "content", "data": "主要讨论了..."}

data: {"type": "content", "data": "总结如下："}

data: {"type": "done", "data": null}
```

**cURL示例**:

```bash
# 文档模式
curl -X POST "http://localhost:8000/api/v1/docsearch/intelligent-search/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "请总结这份报告的主要内容",
    "mode": "document",
    "document_id": "e39f566d-262d-41f3-bcf5-b9c01d102def",
    "user_id": "test_user",
    "stream": true
  }'

# 通用模式
curl -X POST "http://localhost:8000/api/v1/docsearch/intelligent-search/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "什么是机器学习？",
    "mode": "general",
    "model_name": "glm",
    "user_id": "test_user",
    "stream": true
  }'

# 混合模式（自动选择）
curl -X POST "http://localhost:8000/api/v1/docsearch/intelligent-search/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "解释一下量子计算",
    "mode": "hybrid",
    "user_id": "test_user",
    "stream": true
  }'
```

---

### 2. 获取对话列表

#### GET `/intelligent-search/conversations`

获取用户的所有对话会话。

**查询参数**:

```
user_id: 用户ID（可选，用于过滤）
```

**响应示例**:

```json
{
  "total": 5,
  "conversations": [
    {
      "id": "conv_123",
      "user_id": "user_001",
      "title": "关于机器学习的讨论",
      "mode": "general",
      "document_id": null,
      "online_search_enabled": false,
      "message_count": 12,
      "created_at": "2026-01-27T10:00:00Z",
      "updated_at": "2026-01-27T10:30:00Z"
    },
    {
      "id": "conv_456",
      "user_id": "user_001",
      "title": "年度报告的总结",
      "mode": "document",
      "document_id": "doc_789",
      "online_search_enabled": true,
      "message_count": 8,
      "created_at": "2026-01-27T09:00:00Z",
      "updated_at": "2026-01-27T09:45:00Z"
    }
  ]
}
```

**cURL示例**:

```bash
curl "http://localhost:8000/api/v1/docsearch/intelligent-search/conversations?user_id=test_user"
```

---

### 3. 获取对话详情

#### GET `/intelligent-search/conversations/{conversation_id}`

获取指定会话的详细信息和完整消息历史。

**路径参数**:

```
conversation_id: 会话ID
```

**响应示例**:

```json
{
  "conversation": {
    "id": "conv_123",
    "user_id": "user_001",
    "title": "关于机器学习的讨论",
    "mode": "general",
    "document_id": null,
    "online_search_enabled": false,
    "message_count": 2,
    "created_at": "2026-01-27T10:00:00Z",
    "updated_at": "2026-01-27T10:30:00Z"
  },
  "messages": [
    {
      "id": "msg_1",
      "role": "user",
      "content": "什么是机器学习？",
      "document_id": null,
      "timestamp": "2026-01-27T10:00:00Z"
    },
    {
      "id": "msg_2",
      "role": "assistant",
      "content": "机器学习是人工智能的一个分支...",
      "document_id": null,
      "timestamp": "2026-01-27T10:01:00Z"
    }
  ]
}
```

**cURL示例**:

```bash
curl "http://localhost:8000/api/v1/docsearch/intelligent-search/conversations/conv_123"
```

---

### 4. 删除对话

#### DELETE `/intelligent-search/conversations/{conversation_id}`

删除指定的对话会话。

**路径参数**:

```
conversation_id: 会话ID
```

**查询参数**:

```
user_id: 用户ID（用于权限检查）
```

**响应示例**:

```json
{
  "success": true,
  "message": "会话已删除"
}
```

**cURL示例**:

```bash
curl -X DELETE "http://localhost:8000/api/v1/docsearch/intelligent-search/conversations/conv_123?user_id=test_user"
```

---

### 5. 切换联网搜索

#### PUT `/intelligent-search/conversations/{conversation_id}/online-search`

为指定会话启用或禁用联网搜索功能。

**路径参数**:

```
conversation_id: 会话ID
```

**查询参数**:

```
enabled: true/false（是否启用）
```

**响应示例**:

```json
{
  "success": true,
  "conversation_id": "conv_123",
  "online_search_enabled": true
}
```

**cURL示例**:

```bash
# 启用联网搜索
curl -X PUT "http://localhost:8000/api/v1/docsearch/intelligent-search/conversations/conv_123/online-search?enabled=true"

# 禁用联网搜索
curl -X PUT "http://localhost:8000/api/v1/docsearch/intelligent-search/conversations/conv_123/online-search?enabled=false"
```

---

### 6. 获取会话消息列表

#### GET `/intelligent-search/conversations/{conversation_id}/messages`

获取指定会话的消息列表。

**路径参数**:

```
conversation_id: 会话ID
```

**查询参数**:

```
limit: 返回消息数量限制（默认50，最大100）
```

**响应示例**:

```json
{
  "conversation_id": "conv_123",
  "messages": [
    {
      "id": "msg_1",
      "role": "user",
      "content": "什么是机器学习？",
      "document_id": null,
      "timestamp": "2026-01-27T10:00:00Z"
    },
    {
      "id": "msg_2",
      "role": "assistant",
      "content": "机器学习是人工智能的一个分支...",
      "document_id": null,
      "timestamp": "2026-01-27T10:01:00Z"
    }
  ],
  "total": 2
}
```

**cURL示例**:

```bash
curl "http://localhost:8000/api/v1/docsearch/intelligent-search/conversations/conv_123/messages?limit=20"
```

---

### 7. 快速查询接口（GET）

#### GET `/intelligent-search/quick-query`

简化版的查询接口，适用于简单的单次查询。

**查询参数**:

```
query: 查询问题（必填）
mode: 查询模式（默认：general）
document_id: 文档ID（文档模式必需）
user_id: 用户ID
model_name: 大模型名称（默认：glm）
```

**响应**: 流式SSE响应

**cURL示例**:

```bash
curl "http://localhost:8000/api/v1/docsearch/intelligent-search/quick-query?query=什么是AI&mode=general&model_name=glm"
```

---

### 8. 获取可用模型列表

#### GET `/intelligent-search/models`

返回系统支持的所有大模型。

**响应示例**:

```json
{
  "models": [
    {
      "name": "glm",
      "model": "GLM-4.5-Flash",
      "description": "智谱AI GLM-4.5-Flash，高性能中文大模型"
    },
    {
      "name": "deepseek",
      "model": "deepseek-chat",
      "description": "DeepSeek-V2，国产开源大模型"
    },
    {
      "name": "qwen2",
      "model": "qwen-plus",
      "description": "通义千问Plus，阿里云大模型"
    },
    {
      "name": "llama3",
      "model": "llama3.2:latest",
      "description": "Llama 3.2，Meta开源大模型"
    }
  ],
  "default": "glm"
}
```

**cURL示例**:

```bash
curl "http://localhost:8000/api/v1/docsearch/intelligent-search/models"
```

---

### 9. 健康检查

#### GET `/intelligent-search/health`

检查智能检索服务状态。

**响应示例**:

```json
{
  "status": "healthy",
  "services": {
    "document_rag": "healthy",
    "conversation_manager": "healthy",
    "llm": "healthy"
  },
  "timestamp": "2026-01-27T10:00:00Z"
}
```

**cURL示例**:

```bash
curl "http://localhost:8000/api/v1/docsearch/intelligent-search/health"
```

---

## 完整使用流程示例

### 场景1：上传文档后进行RAG检索

```bash
# 1. 上传文档（使用已有的文档上传接口）
UPLOAD_RESPONSE=$(curl -s -X POST "http://localhost:8000/api/v1/docsearch/documents/upload" \
  -F "file=@report.pdf" \
  -F "user_id=test_user")

# 提取文档ID
DOCUMENT_ID=$(echo $UPLOAD_RESPONSE | python3 -c "import sys, json; print(json.load(sys.stdin)['documentId'])")

# 2. 使用文档模式进行查询
curl -X POST "http://localhost:8000/api/v1/docsearch/intelligent-search/query" \
  -H "Content-Type: application/json" \
  -d "{
    \"query\": \"请总结这份报告的主要内容\",
    \"mode\": \"document\",
    \"document_id\": \"$DOCUMENT_ID\",
    \"user_id\": \"test_user\",
    \"stream\": true
  }"

# 3. 继续多轮对话（带上conversation_id）
curl -X POST "http://localhost:8000/api/v1/docsearch/intelligent-search/query" \
  -H "Content-Type: application/json" \
  -d "{
    \"query\": \"报告中的财务数据如何？\",
    \"mode\": \"document\",
    \"document_id\": \"$DOCUMENT_ID\",
    \"conversation_id\": \"conv_xxx\",
    \"user_id\": \"test_user\",
    \"stream\": true
  }"
```

### 场景2：纯大模型对话

```bash
# 1. 开始通用对话
curl -X POST "http://localhost:8000/api/v1/docsearch/intelligent-search/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "什么是深度学习？",
    "mode": "general",
    "model_name": "glm",
    "user_id": "test_user",
    "stream": true
  }'

# 2. 多轮对话（带上conversation_id）
curl -X POST "http://localhost:8000/api/v1/docsearch/intelligent-search/query" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "它和机器学习有什么区别？",
    "mode": "general",
    "conversation_id": "conv_xxx",
    "model_name": "glm",
    "user_id": "test_user",
    "stream": true
  }'
```

### 场景3：查看对话历史

```bash
# 1. 获取对话列表
curl "http://localhost:8000/api/v1/docsearch/intelligent-search/conversations?user_id=test_user"

# 2. 查看特定对话详情
curl "http://localhost:8000/api/v1/docsearch/intelligent-search/conversations/conv_xxx"

# 3. 删除不需要的对话
curl -X DELETE "http://localhost:8000/api/v1/docsearch/intelligent-search/conversations/conv_xxx?user_id=test_user"
```

---

## 错误处理

### 常见错误码

| 状态码 | 含义 | 处理建议 |
|--------|------|----------|
| 400 | 请求参数错误 | 检查参数是否符合规范 |
| 404 | 资源不存在 | 检查会话ID或文档ID是否正确 |
| 500 | 服务器内部错误 | 稍后重试或联系管理员 |

### 错误响应示例

```json
{
  "detail": "文档不存在"
}
```

### SSE错误消息

```
data: {"type": "error", "data": "查询失败: 文档不存在"}

data: {"type": "done", "data": null}
```

---

## 注意事项

1. **流式输出**: 默认启用SSE流式输出，实时显示回答内容
2. **会话管理**: 保留conversation_id可实现多轮对话
3. **用户隔离**: 不同用户的对话数据相互隔离
4. **文档处理**: 文档上传后需要等待处理完成（processing_status=2）才能进行RAG检索
5. **联网搜索**: 启用后可能会增加响应时间，但可获得实时信息
6. **模型选择**: 支持glm、deepseek、qwen2、llama3等多种模型

---

**更多示例**: 请参考 `INTEGRATION_GUIDE.md` 获取前端集成示例代码。
