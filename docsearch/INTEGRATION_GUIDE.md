# 智能检索系统前端集成指南

## 系统概述

智能检索系统整合了文档RAG检索和大模型对话能力，支持以下三种模式：

1. **文档模式** (`document`): 基于上传文档的RAG检索，适合处理特定文档内容
2. **通用模式** (`general`): 直接与LLM对话，适合通用问答
3. **混合模式** (`hybrid`): 自动选择最佳模式（默认）

## 快速开始

### 1. 基础配置

```javascript
// API基础配置
const API_CONFIG = {
  baseURL: 'http://localhost:8000/api/v1/docsearch',
  headers: {
    'Content-Type': 'application/json'
  }
};

// 用户ID（实际应用中从登录状态获取）
const USER_ID = 'user_001';
```

### 2. 核心API封装

```javascript
class IntelligentSearchAPI {
  constructor(baseURL = 'http://localhost:8000/api/v1/docsearch') {
    this.baseURL = baseURL;
  }

  /**
   * 智能查询（核心接口）
   * @param {Object} params 查询参数
   * @param {Function} onMessage 消息回调
   * @param {Function} onError 错误回调
   * @param {Function} onComplete 完成回调
   */
  async query(params, onMessage, onError, onComplete) {
    const {
      query,                    // 查询内容（必填）
      mode = 'hybrid',          // 模式: document/general/hybrid
      documentId,               // 文档ID（文档模式必需）
      conversationId,           // 会话ID（多轮对话）
      userId,                   // 用户ID
      modelName = 'glm',        // 大模型名称
      stream = true,            // 是否流式输出
      onlineSearch = false      // 是否联网搜索
    } = params;

    try {
      const response = await fetch(`${this.baseURL}/intelligent-search/query`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          query,
          mode,
          document_id: documentId,
          conversation_id: conversationId,
          user_id: userId,
          model_name: modelName,
          stream,
          online_search: onlineSearch
        })
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      // 处理流式响应
      const reader = response.body.getReader();
      const decoder = new TextDecoder();

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value);
        const lines = chunk.split('\n');

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6));
              
              switch (data.type) {
                case 'content':
                  onMessage?.({ type: 'content', data: data.data });
                  break;
                case 'metadata':
                  onMessage?.({ type: 'metadata', data: data.data });
                  break;
                case 'error':
                  onError?.(data.data);
                  break;
                case 'done':
                  onComplete?.();
                  break;
              }
            } catch (e) {
              console.warn('解析SSE数据失败:', line);
            }
          }
        }
      }
    } catch (error) {
      onError?.(error.message);
    }
  }

  /**
   * 获取对话列表
   */
  async getConversations(userId) {
    const response = await fetch(
      `${this.baseURL}/intelligent-search/conversations?user_id=${userId}`
    );
    return response.json();
  }

  /**
   * 获取对话详情
   */
  async getConversation(conversationId) {
    const response = await fetch(
      `${this.baseURL}/intelligent-search/conversations/${conversationId}`
    );
    return response.json();
  }

  /**
   * 删除对话
   */
  async deleteConversation(conversationId, userId) {
    const response = await fetch(
      `${this.baseURL}/intelligent-search/conversations/${conversationId}?user_id=${userId}`,
      { method: 'DELETE' }
    );
    return response.json();
  }

  /**
   * 切换联网搜索
   */
  async toggleOnlineSearch(conversationId, enabled) {
    const response = await fetch(
      `${this.baseURL}/intelligent-search/conversations/${conversationId}/online-search?enabled=${enabled}`,
      { method: 'PUT' }
    );
    return response.json();
  }

  /**
   * 获取可用模型列表
   */
  async getModels() {
    const response = await fetch(`${this.baseURL}/intelligent-search/models`);
    return response.json();
  }
}

// 导出API实例
export const intelligentSearchAPI = new IntelligentSearchAPI();
```

## 使用场景示例

### 场景1：文档对话（上传文档后提问）

```javascript
import { intelligentSearchAPI } from './api';

// Vue/React 组件示例
class DocumentChatComponent {
  constructor() {
    this.conversationId = null;
    this.messages = [];
    this.currentDocumentId = null;
  }

  // 上传文档后设置当前文档
  setCurrentDocument(documentId) {
    this.currentDocumentId = documentId;
    this.conversationId = null; // 新文档，创建新会话
  }

  // 发送消息
  async sendMessage(query) {
    if (!this.currentDocumentId) {
      alert('请先上传文档');
      return;
    }

    // 添加用户消息到界面
    this.addMessage({ role: 'user', content: query });

    let assistantMessage = '';

    await intelligentSearchAPI.query({
      query,
      mode: 'document',
      documentId: this.currentDocumentId,
      conversationId: this.conversationId,
      userId: USER_ID,
      stream: true
    }, 
    // onMessage
    (data) => {
      if (data.type === 'content') {
        assistantMessage += data.data;
        this.updateAssistantMessage(assistantMessage);
      } else if (data.type === 'metadata') {
        // 保存会话ID
        if (data.data.conversation_id) {
          this.conversationId = data.data.conversation_id;
        }
      }
    },
    // onError
    (error) => {
      console.error('查询失败:', error);
      this.showError(error);
    },
    // onComplete
    () => {
      this.addMessage({ role: 'assistant', content: assistantMessage });
    });
  }

  addMessage(message) {
    this.messages.push(message);
    this.renderMessages();
  }

  updateAssistantMessage(content) {
    // 更新正在生成的助手消息
    const lastMessage = this.messages[this.messages.length - 1];
    if (lastMessage.role === 'assistant') {
      lastMessage.content = content;
    } else {
      this.messages.push({ role: 'assistant', content });
    }
    this.renderMessages();
  }

  renderMessages() {
    // 渲染消息列表到界面
    console.log('Messages:', this.messages);
  }

  showError(error) {
    alert(`错误: ${error}`);
  }
}
```

### 场景2：通用对话（无需上传文档）

```javascript
class GeneralChatComponent {
  constructor() {
    this.conversationId = null;
    this.messages = [];
    this.selectedModel = 'glm';
  }

  async sendMessage(query) {
    // 添加用户消息
    this.addMessage({ role: 'user', content: query });

    let assistantMessage = '';

    await intelligentSearchAPI.query({
      query,
      mode: 'general',
      conversationId: this.conversationId,
      userId: USER_ID,
      modelName: this.selectedModel,
      stream: true
    },
    (data) => {
      if (data.type === 'content') {
        assistantMessage += data.data;
        this.updateAssistantMessage(assistantMessage);
      } else if (data.type === 'metadata') {
        if (data.data.conversation_id) {
          this.conversationId = data.data.conversation_id;
        }
      }
    },
    (error) => {
      this.showError(error);
    },
    () => {
      this.addMessage({ role: 'assistant', content: assistantMessage });
    });
  }

  // 切换模型
  async switchModel(modelName) {
    this.selectedModel = modelName;
    // 切换模型后创建新会话（避免历史混淆）
    this.conversationId = null;
  }
}
```

### 场景3：混合模式（自动选择）

```javascript
class HybridChatComponent {
  constructor() {
    this.conversationId = null;
    this.messages = [];
    this.hasDocument = false;
    this.documentId = null;
  }

  // 用户可能上传了文档，也可能没有
  async sendMessage(query) {
    this.addMessage({ role: 'user', content: query });

    let assistantMessage = '';

    await intelligentSearchAPI.query({
      query,
      mode: 'hybrid',  // 自动选择模式
      documentId: this.hasDocument ? this.documentId : null,
      conversationId: this.conversationId,
      userId: USER_ID,
      stream: true
    },
    (data) => {
      if (data.type === 'content') {
        assistantMessage += data.data;
        this.updateAssistantMessage(assistantMessage);
      } else if (data.type === 'metadata') {
        if (data.data.conversation_id) {
          this.conversationId = data.data.conversation_id;
        }
        // 可以显示当前使用的模式
        if (data.data.mode) {
          this.showModeIndicator(data.data.mode);
        }
      }
    },
    (error) => {
      this.showError(error);
    },
    () => {
      this.addMessage({ role: 'assistant', content: assistantMessage });
    });
  }

  showModeIndicator(mode) {
    const modeNames = {
      document: '📄 文档检索',
      general: '💬 AI对话'
    };
    console.log(`当前模式: ${modeNames[mode] || mode}`);
  }
}
```

### 场景4：对话历史管理

```javascript
class ConversationManager {
  constructor() {
    this.conversations = [];
    this.currentConversationId = null;
  }

  // 加载对话列表
  async loadConversations() {
    const result = await intelligentSearchAPI.getConversations(USER_ID);
    this.conversations = result.conversations;
    this.renderConversationList();
  }

  // 加载特定对话
  async loadConversation(conversationId) {
    const detail = await intelligentSearchAPI.getConversation(conversationId);
    this.currentConversationId = conversationId;
    this.messages = detail.messages;
    this.renderMessages();
  }

  // 删除对话
  async deleteConversation(conversationId) {
    if (confirm('确定要删除这个对话吗？')) {
      await intelligentSearchAPI.deleteConversation(conversationId, USER_ID);
      await this.loadConversations();
    }
  }

  // 创建新对话
  createNewConversation() {
    this.currentConversationId = null;
    this.messages = [];
    this.renderMessages();
  }

  // 渲染对话列表
  renderConversationList() {
    const html = this.conversations.map(conv => `
      <div class="conversation-item" data-id="${conv.id}">
        <div class="title">${conv.title}</div>
        <div class="meta">
          <span class="mode">${conv.mode}</span>
          <span class="count">${conv.message_count} 条消息</span>
          <span class="time">${this.formatTime(conv.updated_at)}</span>
        </div>
        <button onclick="deleteConversation('${conv.id}')">删除</button>
      </div>
    `).join('');
    
    document.getElementById('conversation-list').innerHTML = html;
  }

  formatTime(isoString) {
    return new Date(isoString).toLocaleString();
  }
}
```

### 场景5：联网搜索开关

```javascript
class OnlineSearchToggle {
  constructor(conversationId) {
    this.conversationId = conversationId;
    this.enabled = false;
  }

  async toggle() {
    this.enabled = !this.enabled;
    
    await intelligentSearchAPI.toggleOnlineSearch(
      this.conversationId,
      this.enabled
    );
    
    this.updateUI();
  }

  updateUI() {
    const btn = document.getElementById('online-search-btn');
    btn.textContent = this.enabled ? '🔍 联网搜索: 开' : '🔍 联网搜索: 关';
    btn.className = this.enabled ? 'enabled' : 'disabled';
  }
}
```

## React Hook示例

```typescript
// hooks/useIntelligentSearch.ts
import { useState, useCallback } from 'react';
import { intelligentSearchAPI } from '../api';

interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
}

interface UseIntelligentSearchOptions {
  mode?: 'document' | 'general' | 'hybrid';
  documentId?: string;
  userId: string;
}

export function useIntelligentSearch(options: UseIntelligentSearchOptions) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [currentStreamingContent, setCurrentStreamingContent] = useState('');

  const sendMessage = useCallback(async (query: string) => {
    setIsLoading(true);
    
    // 添加用户消息
    const userMessage: Message = {
      id: Date.now().toString(),
      role: 'user',
      content: query,
      timestamp: new Date()
    };
    setMessages(prev => [...prev, userMessage]);

    let assistantContent = '';

    await intelligentSearchAPI.query({
      query,
      mode: options.mode || 'hybrid',
      documentId: options.documentId,
      conversationId,
      userId: options.userId,
      stream: true
    },
    (data) => {
      if (data.type === 'content') {
        assistantContent += data.data;
        setCurrentStreamingContent(assistantContent);
      } else if (data.type === 'metadata') {
        if (data.data.conversation_id) {
          setConversationId(data.data.conversation_id);
        }
      }
    },
    (error) => {
      console.error('Error:', error);
    },
    () => {
      // 完成
      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: assistantContent,
        timestamp: new Date()
      };
      setMessages(prev => [...prev, assistantMessage]);
      setCurrentStreamingContent('');
      setIsLoading(false);
    });
  }, [options, conversationId]);

  return {
    messages,
    isLoading,
    conversationId,
    currentStreamingContent,
    sendMessage
  };
}

// 使用示例
function ChatComponent() {
  const { messages, isLoading, currentStreamingContent, sendMessage } = 
    useIntelligentSearch({
      mode: 'document',
      documentId: 'doc_123',
      userId: 'user_001'
    });

  return (
    <div className="chat-container">
      <div className="messages">
        {messages.map(msg => (
          <div key={msg.id} className={`message ${msg.role}`}>
            {msg.content}
          </div>
        ))}
        {isLoading && (
          <div className="message assistant streaming">
            {currentStreamingContent}
            <span className="cursor">▊</span>
          </div>
        )}
      </div>
      <input
        type="text"
        placeholder="输入问题..."
        onKeyPress={(e) => {
          if (e.key === 'Enter') {
            sendMessage(e.currentTarget.value);
            e.currentTarget.value = '';
          }
        }}
      />
    </div>
  );
}
```

## 错误处理

```javascript
// 统一的错误处理
function handleAPIError(error) {
  if (error.message.includes('404')) {
    return '会话或文档不存在';
  } else if (error.message.includes('403')) {
    return '没有权限执行此操作';
  } else if (error.message.includes('500')) {
    return '服务器内部错误，请稍后重试';
  } else if (error.message.includes('document_id')) {
    return '文档模式必须提供文档ID';
  }
  return error.message || '未知错误';
}

// 使用示例
try {
  await intelligentSearchAPI.query(params, onMessage, onError, onComplete);
} catch (error) {
  const message = handleAPIError(error);
  showToast(message, 'error');
}
```

## 性能优化建议

1. **消息防抖**: 用户快速发送消息时进行防抖处理
2. **消息缓存**: 已加载的对话消息进行本地缓存
3. **虚拟滚动**: 消息列表长时使用虚拟滚动
4. **连接保持**: 复用SSE连接，避免频繁创建
5. **增量更新**: 只更新变化的UI部分

## 安全注意事项

1. **用户认证**: 生产环境需要添加JWT Token验证
2. **输入过滤**: 对用户输入进行XSS过滤
3. **长度限制**: 限制单条消息长度（最大2000字符）
4. **频率限制**: 避免API被恶意频繁调用
5. **敏感信息**: 不在前端暴露API密钥

---

**技术支持**: 如有问题请参考 `API_EXAMPLES.md` 获取更详细的API说明。
