# DocSearch API 接口汇总

## 📋 快速开始

**服务地址**: `http://localhost:8000`
**API基础路径**: `/api/v1/docsearch`

---

## 🔥 核心接口

### 1. 文档上传
```
POST /api/v1/docsearch/documents/upload
Content-Type: multipart/form-data
```

**请求参数**:
- `file`: 文档文件（必填）
- `category`: 分类标签
- `tags`: 标签数组（JSON字符串）
- `description`: 文档描述
- `user_id`: 用户ID

**响应示例**:
```json
{
  "documentId": "doc_12345678-abcd-1234",
  "filename": "报告.pdf",
  "fileSize": 1024000,
  "fileType": "pdf",
  "status": "processing",
  "uploadedAt": "2025-01-27T10:00:00Z"
}
```

---

### 2. 智能检索 ⭐ (核心接口)
```
POST /api/v1/docsearch/intelligent-search/query
Content-Type: application/json
```

**请求参数**:
```json
{
  "query": "用户问题",              // 必填
  "mode": "document",              // 必填: document|general|hybrid
  "document_id": "doc_xxx",        // 文档模式时必填
  "user_id": "user_001",          // 必填
  "conversation_id": "conv_xxx",    // 多轮对话时使用
  "model": "qwen",                // 可选: qwen|deepseek|glm|llama3
  "online_search": false,           // 可选: 是否联网搜索
  "stream": true                   // 可选: 是否流式输出（默认true）
}
```

**响应模式** (Server-Sent Events):
```
data: {"type": "metadata", "data": {"conversation_id": "xxx", "mode": "document"}}
data: {"type": "content", "data": "回答片段"}
data: {"type": "content", "data": "更多回答"}
data: {"type": "sources", "sources": [{"documentId": "xxx", "page": 5}]}
data: {"type": "message_end", "metadata": {"tokensUsed": 150}}
```

**三种模式说明**:

| 模式 | 说明 | 适用场景 |
|------|------|---------|
| `document` | 基于上传文档的RAG检索 | 已上传文档，需要AI基于文档回答 |
| `general` | 直接与AI对话 | 没有文档，纯聊天 |
| `hybrid` | 自动选择最佳模式 | 系统自动判断 |

---

### 3. 获取文档列表
```
GET /api/v1/docsearch/documents?page=1&pageSize=20&category=工作&tag=重要&sortBy=upload_time&order=desc
```

**查询参数**:
- `page`: 页码（默认1）
- `pageSize`: 每页数量（默认20）
- `category`: 按分类筛选
- `tag`: 按标签筛选
- `sortBy`: 排序字段（upload_time, filename, etc）
- `order`: 排序方式（asc, desc）

**响应示例**:
```json
{
  "total": 38,
  "page": 1,
  "pageSize": 20,
  "documents": [
    {
      "documentId": "doc_123",
      "filename": "报告.pdf",
      "fileType": "pdf",
      "fileSize": 1024000,
      "category": "工作文档",
      "tags": ["重要"],
      "description": "月度报告",
      "status": "processed",
      "createdAt": "2025-01-27T10:00:00Z",
      "updatedAt": "2025-01-27T10:05:00Z"
    }
  ]
}
```

---

## 📚 辅助接口

### 对话管理
```
GET    /api/v1/docsearch/intelligent-search/conversations?user_id=user_xxx
GET    /api/v1/docsearch/intelligent-search/conversations/{conversationId}
DELETE /api/v1/docsearch/intelligent-search/conversations/{conversationId}
PUT    /api/v1/docsearch/intelligent-search/conversations/{conversationId}/online-search
```

### 模型管理
```
GET /api/v1/docsearch/intelligent-search/models
```

**响应**:
```json
{
  "models": [
    {"name": "llama3", "model": "llama3.2:latest", "description": "Llama 3.2"},
    {"name": "deepseek", "model": "deepseek-chat", "description": "DeepSeek-V2"},
    {"name": "qwen2", "model": "qwen-plus", "description": "通义千问Plus"},
    {"name": "glm", "model": "GLM-4.5-Flash", "description": "智谱AI GLM-4.5-Flash"},
    {"name": "qwen3", "model": "qwen3-vl:4b", "description": "通义千问VL"}
  ],
  "default": "glm"
}
```

### 标签分类管理
```
GET    /api/v1/docsearch/tags?sort=count
POST   /api/v1/docsearch/tags
DELETE /api/v1/docsearch/tags/{tagName}
GET    /api/v1/docsearch/categories
```

### 文档管理
```
GET    /api/v1/docsearch/documents/{documentId}
PUT    /api/v1/docsearch/documents/{documentId}
DELETE /api/v1/docsearch/documents/{documentId}
POST   /api/v1/docsearch/documents/batch
```

### 文档处理
```
GET /api/v1/docsearch/documents/{documentId}/content?page=1
POST /api/v1/docsearch/documents/{documentId}/reparse
GET /api/v1/docsearch/documents/{documentId}/process-status
```

### 统计分析
```
GET /api/v1/docsearch/statistics/usage?period=week
GET /api/v1/docsearch/statistics/hot-searches?limit=10&period=week
GET /api/v1/docsearch/statistics/document-report
```

### 健康检查
```
GET /api/v1/docsearch/health
```

---

## 🔧 前端集成示例

### 完整的封装类

```javascript
class DocSearchClient {
  constructor(baseUrl = 'http://localhost:8000/api/v1/docsearch') {
    this.baseUrl = baseUrl;
  }

  // 上传文档
  async uploadDocument(file, options = {}) {
    const formData = new FormData();
    formData.append('file', file);
    if (options.category) formData.append('category', options.category);
    if (options.tags) formData.append('tags', JSON.stringify(options.tags));
    if (options.description) formData.append('description', options.description);
    if (options.user_id) formData.append('user_id', options.user_id);

    const response = await fetch(`${this.baseUrl}/documents/upload`, {
      method: 'POST',
      body: formData
    });
    return await response.json();
  }

  // 智能检索（流式输出）
  async intelligentQuery(query, mode, options = {}, onData, onComplete) {
    const response = await fetch(`${this.baseUrl}/intelligent-search/query`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        query,
        mode, // 'document' | 'general' | 'hybrid'
        document_id: options.documentId,
        user_id: options.userId,
        conversation_id: options.conversationId,
        model: options.model,
        online_search: options.onlineSearch,
        stream: true
      })
    });

    const reader = response.body.getReader();
    const decoder = new TextDecoder();

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      const chunk = decoder.decode(value);
      const lines = chunk.split('\n');

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = JSON.parse(line.slice(6));
          if (onData) onData(data);
          if (data.type === 'message_end' && onComplete) onComplete(data);
        }
      }
    }
  }

  // 获取文档列表
  async getDocumentList(params = {}) {
    const query = new URLSearchParams(params);
    const response = await fetch(`${this.baseUrl}/documents?${query}`);
    return await response.json();
  }

  // 获取对话列表
  async getConversations(userId) {
    const response = await fetch(`${this.baseUrl}/intelligent-search/conversations?user_id=${userId}`);
    return await response.json();
  }
}

// 使用示例
const client = new DocSearchClient();

// 1. 上传文档
const uploadResult = await client.uploadDocument(file, {
  category: '工作',
  tags: ['重要'],
  user_id: 'user_001'
});
console.log('文档ID:', uploadResult.documentId);

// 2. 文档模式提问
await client.intelligentQuery(
  '总结这个文档的核心观点',
  'document',
  { documentId: uploadResult.documentId, userId: 'user_001' },
  (data) => {
    if (data.type === 'content') console.log('AI:', data.data);
    else if (data.type === 'sources') console.log('来源:', data.sources);
  },
  (endData) => console.log('完成，使用token:', endData.metadata.tokensUsed)
);

// 3. 通用模式对话
await client.intelligentQuery(
  '帮我写一封感谢信',
  'general',
  { userId: 'user_001' },
  (data) => {
    if (data.type === 'content') console.log('AI:', data.data);
  }
);
```

---

## ⚠️ 注意事项

1. **流式输出处理**
   - 响应使用SSE格式
   - 需要逐行解析`data: `开头的行
   - 使用`type`字段判断数据类型

2. **模式选择**
   - `document`模式必须提供`document_id`
   - `general`模式不需要文档
   - `hybrid`模式自动判断

3. **多轮对话**
   - 使用相同的`conversation_id`
   - 系统会保留上下文历史

4. **支持的文件格式**
   - PDF, Word, Excel, PowerPoint
   - TXT, MD
   - JPG, PNG, GIF
   - 最大100MB

5. **用户隔离**
   - 所有接口需要`user_id`参数
   - 不同用户的数据完全隔离

---

## 📊 接口统计

| 类别 | 接口数 | 状态 |
|------|--------|------|
| 文档管理 | 9 | ✅ 全部可用 |
| 智能检索 | 9 | ✅ 全部可用 |
| 标签分类 | 6 | ✅ 全部可用 |
| 统计分析 | 3 | ✅ 全部可用 |
| **总计** | **27** | **✅ 全部可用** |

---

## 🎯 快速测试

```bash
# 1. 健康检查
curl http://localhost:8000/api/v1/docsearch/health

# 2. 获取文档列表
curl "http://localhost:8000/api/v1/docsearch/documents?page=1&pageSize=5"

# 3. 通用对话
curl -N -X POST "http://localhost:8000/api/v1/docsearch/intelligent-search/query" \
  -H "Content-Type: application/json" \
  -d '{"query":"你好","mode":"general","user_id":"test"}'

# 4. 获取模型列表
curl http://localhost:8000/api/v1/docsearch/intelligent-search/models
```

---

**服务状态**: ✅ 运行中 (8000端口)
**最后更新**: 2026-01-28
