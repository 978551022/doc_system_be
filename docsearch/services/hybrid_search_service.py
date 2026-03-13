"""
混合检索服务
整合文档RAG检索和大模型对话，支持多轮对话和流式输出
"""
import logging
import uuid
import json
from typing import Optional, AsyncIterator, Dict, Any, List
from datetime import datetime, timezone

from lib.rag.document_rag import DocumentRAG
from lib.rag.document_processor import DocumentProcessor
from lib.rag.conversation_manager import ConversationManager
from lib.rag.online_search import OnlineSearcher
from lib.rag.structured_prompts import (
    get_general_prompt, get_document_prompt, get_deep_reasoning_prompt,
    get_continuation_prompt_with_format_check, detect_continuation_phase,
    history_contains_deep_reasoning
)
from utils.llm_utils import get_chatmodel, chatmodel
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain.prompts import PromptTemplate

from ..schemas.intelligent_search_schemas import (
    QueryRequest, QueryMode, MessageRole, MessageInfo,
    ConversationInfo, SourceReference
)

logger = logging.getLogger("app.docsearch.hybrid_search")


class HybridSearchService:
    """
    混合检索服务
    
    提供统一的查询接口，支持：
    1. 文档RAG模式：基于上传文档进行向量检索 + LLM生成
    2. 通用对话模式：直接与LLM对话（支持多轮）
    3. 混合模式：先尝试文档检索，无结果则使用通用模式
    """
    
    def __init__(self, document_processor: DocumentProcessor, chatmodel=None):
        """
        初始化混合检索服务

        Args:
            document_processor: 文档处理器实例
            chatmodel: 默认聊天模型实例（可选）
        """
        self.document_processor = document_processor
        self.default_chatmodel = chatmodel or get_chatmodel("glm")
        self.conversation_manager = ConversationManager()

        # 初始化DocumentRAG
        self.document_rag = DocumentRAG(
            document_processor=document_processor,
            chatmodel=self.default_chatmodel
        )

        # 初始化联网搜索器
        self.online_searcher: Optional[OnlineSearcher] = None

        # 会话存储扩展：添加用户ID和标题
        self._conversation_metadata: Dict[str, Dict[str, Any]] = {}
    
    async def query(self, request: QueryRequest) -> AsyncIterator[str]:
        """
        统一查询入口

        Args:
            request: 查询请求

        Yields:
            流式响应数据（SSE格式）
        """
        try:
            # 检查是否是断点续传请求
            is_continuation = bool(request.continue_from_content and request.conversation_id)

            # 确定使用的文档ID（优先使用document_ids）
            # 确保 document_ids 是列表类型
            doc_ids = request.document_ids if request.document_ids else []

            # 如果有单独的 document_id，转换并添加到列表
            if request.document_id:
                doc_id_str = str(request.document_id) if request.document_id else None
                if doc_id_str and doc_id_str not in doc_ids:
                    doc_ids = [doc_id_str] + doc_ids

            # 确定实际使用的深度推理设置
            # 优先级：请求参数 > 会话设置
            # 1. 先使用请求参数
            deep_reasoning_to_use = request.deep_reasoning
            # 2. 只有当请求参数为None时，才使用会话设置作为默认值
            if deep_reasoning_to_use is None and request.conversation_id and self.conversation_manager.conversation_exists(request.conversation_id):
                conversation_deep_reasoning = self.conversation_manager.is_deep_reasoning_enabled(request.conversation_id)
                if conversation_deep_reasoning is not None:
                    deep_reasoning_to_use = conversation_deep_reasoning

            # 确保会话存在
            conversation_id = self._ensure_conversation(
                request.conversation_id,
                request.user_id,
                request.mode,
                doc_ids[0] if doc_ids else None,  # 向后兼容
                doc_ids,  # 传递完整文档列表
                request.online_search,
                deep_reasoning_to_use  # 使用计算后的深度推理参数
            )

            # 更新会话的深度推理设置（无论开启还是关闭）
            self.conversation_manager.update_deep_reasoning(conversation_id, deep_reasoning_to_use)

            # 处理断点续传逻辑
            if is_continuation:
                # 断点续传：不重复添加用户消息，更新已有的助手消息
                logger.info(f"[断点续传] 会话ID: {conversation_id}, 已生成内容长度: {len(request.continue_from_content)}")

                # 更新最后一条助手消息为部分内容
                last_message = self.conversation_manager.get_last_message(conversation_id)
                if last_message and last_message.role == "assistant":
                    # 更新已有消息的内容
                    last_message.content = request.continue_from_content
                else:
                    # 如果没有助手消息，添加一条
                    self.conversation_manager.add_message(
                        conversation_id=conversation_id,
                        role="assistant",
                        content=request.continue_from_content
                    )
            else:
                # 正常请求：添加用户消息到历史
                self.conversation_manager.add_message(
                    conversation_id=conversation_id,
                    role="user",
                    content=request.query,
                    document_id=doc_ids[0] if doc_ids else None
                )

            # 更新会话元数据
            self._update_conversation_metadata(conversation_id)

            # 根据模式执行不同的查询逻辑（传递续传状态和深度推理参数）
            if request.mode == QueryMode.DOCUMENT:
                async for chunk in self._query_document_mode(request, conversation_id, is_continuation, deep_reasoning_to_use):
                    yield chunk

            elif request.mode == QueryMode.GENERAL:
                async for chunk in self._query_general_mode(request, conversation_id, is_continuation):
                    yield chunk

            elif request.mode == QueryMode.HYBRID:
                async for chunk in self._query_hybrid_mode(request, conversation_id, is_continuation):
                    yield chunk

        except Exception as e:
            logger.error(f"查询失败: {str(e)}")
            yield f"data: {{\"type\": \"error\", \"data\": \"查询失败: {str(e)}\"}}\n\n"
            yield "data: {\"type\": \"done\", \"data\": null}\n\n"
    
    async def _query_document_mode(
        self,
        request: QueryRequest,
        conversation_id: str,
        is_continuation: bool = False,
        deep_reasoning_to_use: Optional[bool] = None
    ) -> AsyncIterator[str]:
        """
        文档模式查询 - 使用DocumentRAG

        支持单文档和多文档检索
        如果不提供document_id/document_ids，会自动使用会话的活跃文档列表

        Args:
            request: 查询请求
            conversation_id: 会话ID
            is_continuation: 是否为断点续传
            deep_reasoning_to_use: 计算后的深度推理参数（优先级：请求参数 > 会话设置）
        """
        # 确定文档ID列表：优先使用 document_ids，其次使用 document_id
        # 如果都没有，则传None让document_rag使用会话的活跃文档列表
        document_ids = request.document_ids if request.document_ids else ([request.document_id] if request.document_id else None)

        # 获取续传内容
        continue_from_content = request.continue_from_content if is_continuation else None

        try:
            # 使用DocumentRAG的流式查询
            answer_content = ""
            sources = []

            # 确定深度推理参数（优先级：传入参数 > 会话设置）
            dr_param = deep_reasoning_to_use
            if dr_param is None:
                dr_param = self.conversation_manager.is_deep_reasoning_enabled(conversation_id)

            async for chunk in self.document_rag.query_document_stream(
                query=request.query,
                doc_id=request.document_id,  # 向后兼容
                conversation_id=conversation_id,
                user_id=request.user_id,
                document_ids=document_ids,  # 传递文档列表
                continue_from_content=continue_from_content,  # 传递续传参数
                deep_reasoning=dr_param  # 使用计算后的深度推理参数
            ):
                # 解析chunk
                if chunk.startswith("data: "):
                    try:
                        import json
                        data = json.loads(chunk[6:].strip())

                        # 确保data是字典类型
                        if isinstance(data, dict):
                            # 处理错误
                            if "error" in data:
                                yield f"data: {{\"type\": \"error\", \"data\": \"{data['error']}\"}}\n\n"
                                continue

                            # 处理会话ID
                            if "conversation_id" in data:
                                yield f"data: {{\"type\": \"metadata\", \"data\": {{\"conversation_id\": \"{data['conversation_id']}\", \"mode\": \"document\"}}}}\n\n"
                                continue

                            # 处理联网搜索结果
                            if "online_search_results" in data:
                                yield f"data: {{\"type\": \"metadata\", \"data\": {{\"online_search_enabled\": true, \"online_search_results\": {json.dumps(data['online_search_results'], ensure_ascii=False)}}}}}\n\n"
                                continue

                        # 普通内容（data不是字典或者不包含特殊字段）
                        if chunk.strip() != "data: [DONE]":
                            content = chunk[6:].strip() if chunk.startswith("data: ") else chunk
                            if content and content != "[DONE]":
                                # 如果data是字符串类型，直接使用
                                if isinstance(data, str):
                                    answer_content += data
                                    yield f"data: {{\"type\": \"content\", \"data\": {json.dumps(data, ensure_ascii=False)}}}\n\n"
                                else:
                                    # 否则使用原始content
                                    answer_content += content
                                    yield f"data: {{\"type\": \"content\", \"data\": {json.dumps(content, ensure_ascii=False)}}}\n\n"
                    except json.JSONDecodeError:
                        # 不是JSON格式，直接输出
                        content = chunk[6:].strip() if chunk.startswith("data: ") else chunk
                        if content and content != "[DONE]":
                            answer_content += content
                            yield f"data: {{\"type\": \"content\", \"data\": {json.dumps(content, ensure_ascii=False)}}}\n\n"
                
            # 保存助手回答到历史
            if answer_content:
                self.conversation_manager.add_message(
                    conversation_id=conversation_id,
                    role="assistant",
                    content=answer_content,
                    document_id=request.document_id
                )
                self._update_conversation_metadata(conversation_id, title_preview=answer_content[:50])
            
            # 发送完成标记
            yield "data: {\"type\": \"done\", \"data\": null}\n\n"
            
        except Exception as e:
            logger.error(f"文档模式查询失败: {str(e)}")
            yield f"data: {{\"type\": \"error\", \"data\": \"文档查询失败: {str(e)}\"}}\n\n"
            yield "data: {\"type\": \"done\", \"data\": null}\n\n"
    
    async def _query_general_mode(
        self,
        request: QueryRequest,
        conversation_id: str,
        is_continuation: bool = False
    ) -> AsyncIterator[str]:
        """
        通用模式查询 - 直接使用LLM，支持联网搜索和深度推理

        Args:
            request: 查询请求
            conversation_id: 会话ID
            is_continuation: 是否为断点续传
        """
        try:
            # 获取续传内容
            partial_content = request.continue_from_content if is_continuation else ""

            # 获取指定的模型
            model = get_chatmodel(request.model_name) if request.model_name != "glm" else self.default_chatmodel

            # 获取历史对话
            history = self.conversation_manager.get_conversation_history(
                conversation_id=conversation_id,
                limit=request.max_history * 2  # 每轮包含user和assistant
            )

            # 检查是否启用联网搜索
            online_search_enabled = self.conversation_manager.is_online_search_enabled(conversation_id)

            # 检查是否启用深度推理（优先使用请求参数，会话设置作为后备）
            # 优先级：请求参数 > 会话设置
            deep_reasoning_enabled = request.deep_reasoning
            if deep_reasoning_enabled is None:
                deep_reasoning_enabled = self.conversation_manager.is_deep_reasoning_enabled(conversation_id)

            # 联网搜索（续传时不重新搜索）
            online_search_results = []
            if online_search_enabled and not is_continuation:
                try:
                    if not self.online_searcher:
                        self.online_searcher = OnlineSearcher()

                    # 发送联网搜索状态通知
                    yield f"data: {{\"type\": \"metadata\", \"data\": {{\"stage\": \"online_search\", \"message\": \"正在联网搜索...\"}}}}\n\n"

                    # 执行联网搜索（使用auto引擎，优先Tavily）
                    search_results = await self.online_searcher.search_with_retry(request.query, max_retries=2)
                    online_search_results = [r.to_dict() for r in search_results]

                    # 发送搜索结果元数据
                    yield f"data: {{\"type\": \"metadata\", \"data\": {{\"online_search_enabled\": true, \"online_search_results\": {json.dumps(online_search_results, ensure_ascii=False)}}}}}\n\n"

                    logger.info(f"联网搜索完成，返回 {len(online_search_results)} 条结果")
                except Exception as e:
                    logger.error(f"联网搜索失败: {str(e)}")
                    yield f"data: {{\"type\": \"metadata\", \"data\": {{\"message\": \"联网搜索失败: {str(e)}\"}}}}\n\n"

            # 构建消息列表
            messages = []

            # 检测对话历史中是否包含深度推理格式（用于格式转换）
            # 注意：需要在构建messages之前检测，因为history会被用于构建messages
            history_has_reasoning = history_contains_deep_reasoning(history)

            # 深度推理模式
            if deep_reasoning_enabled:
                # 使用深度推理提示词
                system_prompt = get_deep_reasoning_prompt(is_document_mode=False)

                # 发送推理开始通知（续传时不发送）
                if not is_continuation:
                    yield f"data: {{\"type\": \"metadata\", \"data\": {{\"stage\": \"reasoning_start\", \"message\": \"开始深度思考...\"}}}}\n\n"
            else:
                # 使用结构化提示词，如果历史中包含推理格式则添加格式转换指令
                system_prompt = get_general_prompt(
                    online_search=online_search_enabled,
                    history_contains_reasoning=history_has_reasoning
                )

                # 记录格式转换（用于调试）
                if history_has_reasoning:
                    logger.info("[格式转换] 检测到历史包含推理格式，添加格式转换指令")

            messages.append(SystemMessage(content=system_prompt))

            # 添加历史消息（最近几轮）
            # 续传时：history包含用户问题 + 部分助手响应
            # 正常时：history包含之前的历史 + 当前用户问题
            for msg in history:
                if msg.role == "user":
                    messages.append(HumanMessage(content=msg.content))
                elif msg.role == "assistant":
                    messages.append(AIMessage(content=msg.content))

            # 续传时添加继续提示和部分内容
            if is_continuation:
                # 检测续传阶段并使用相应的提示词
                continuation_phase = detect_continuation_phase(partial_content) if deep_reasoning_enabled else "general"
                continuation_prompt = get_continuation_prompt_with_format_check(partial_content, is_deep_reasoning=deep_reasoning_enabled)

                # 将续传提示词添加到系统消息中
                messages[0] = SystemMessage(content=system_prompt + "\n\n" + continuation_prompt)

                # 续传时的关键处理：
                # 根据messages中的最后一条消息类型，决定如何触发继续
                if not messages or len(messages) == 1:
                    # 只有SystemMessage，说明是首次续传（history为空）
                    # 添加用户消息来触发继续
                    messages.append(HumanMessage(content=f"{request.query}\n\n[续传] 你之前的回答被中断在：\"{partial_content}\"，请从这里继续完成。"))
                elif isinstance(messages[-1], HumanMessage):
                    # 最后一条是用户消息，说明是新的续传请求
                    # 修改该用户消息，告诉LLM继续之前的回答
                    messages[-1] = HumanMessage(content=f"{request.query}\n\n[续传] 你之前的回答被中断在：\"{partial_content}\"，请从这里继续完成。")
                elif isinstance(messages[-1], AIMessage):
                    # 最后一条是助手消息（之前保存的部分内容）
                    # 需要添加新的用户消息来触发继续
                    messages.append(HumanMessage(content=f"{request.query}\n\n[续传] 请继续完成你之前的回答，你之前说到：\"{partial_content}\""))

                logger.info(f"[断点续传] 阶段: {continuation_phase}, 已生成内容长度: {len(partial_content)}")

                # 发送续传元数据（包含阶段信息）
                yield f"data: {{\"type\": \"metadata\", \"data\": {{\"is_continuation\": true, \"continuation_phase\": \"{continuation_phase}\", \"message\": \"继续生成...\"}}}}\n\n"
            elif online_search_results:
                # 将联网搜索结果添加到用户消息中
                search_context_parts = []
                for i, result in enumerate(online_search_results):
                    if result.get('source') == 'tavily_answer':
                        search_context_parts.append(f"[AI摘要] {result.get('snippet', '')}")
                    else:
                        title = result.get('title', '')[:80]
                        snippet = result.get('snippet', '')
                        url = result.get('url', '')
                        search_context_parts.append(f"[搜索{i+1}] {title}\n内容: {snippet}\n来源: {url}")

                search_context = "\n\n".join(search_context_parts)
                user_content = f"## 联网搜索结果\n{search_context}\n\n用户问题: {request.query}"
                messages.append(HumanMessage(content=user_content))
            else:
                # 正常模式：添加用户问题
                messages.append(HumanMessage(content=request.query))

            # 发送元数据
            metadata = {
                "conversation_id": conversation_id,
                "mode": "general",
                "model": request.model_name,
                "deep_reasoning_enabled": deep_reasoning_enabled
            }
            if online_search_results:
                metadata["online_search_enabled"] = True
                metadata["online_search_count"] = len(online_search_results)
            yield f"data: {{\"type\": \"metadata\", \"data\": {json.dumps(metadata, ensure_ascii=False)}}}\n\n"

            # 流式调用LLM
            answer_content = ""

            logger.info(f"[通用模式] 开始流式生成，模型: {request.model_name}, 深度推理: {deep_reasoning_enabled}, 联网搜索: {online_search_enabled}")
            print(f"\n{'='*60}")
            print(f"[LLM 通用模式] 用户问题: {request.query[:100]}{'...' if len(request.query) > 100 else ''}")
            print(f"{'='*60}")

            if deep_reasoning_enabled:
                # 深度推理模式：处理推理过程和最终答案，细粒度流式输出
                reasoning_buffer = ""
                reasoning_full = ""  # 完整推理内容（用于日志）
                in_reasoning = False
                in_answer = False

                # 推理开始日志
                logger.info("[深度推理] 推理过程开始...")
                print("\n📝 [推理过程]")

                async for chunk in model.astream(messages, temperature=0.2):
                    # 只处理有实际内容的chunk
                    if hasattr(chunk, 'content'):
                        content = chunk.content
                        # 跳过空内容（流式结束信号）
                        if not content:
                            continue
                    else:
                        # 如果不是标准格式，跳过
                        continue

                    answer_content += content

                    # 检测推理过程标记（支持多种格式）
                    if "<推理过程>" in content:
                        in_reasoning = True
                        in_answer = False
                        continue
                    elif "</推理过程>" in content or "<最终答案>" in content:
                        if "</推理过程>" in content:
                            in_reasoning = False
                            # 推理结束日志
                            if reasoning_full.strip():
                                logger.info(f"[深度推理] 推理完成，长度: {len(reasoning_full)} 字符")
                                print(f"\n{'='*60}")
                        if "<最终答案>" in content:
                            in_answer = True
                            in_reasoning = False
                            # 发送答案开始通知
                            yield f"data: {{\"type\": \"metadata\", \"data\": {{\"stage\": \"answer_start\", \"message\": \"开始生成答案...\"}}}}\n\n"
                            # 答案开始日志
                            logger.info("[深度推理] 开始生成最终答案...")
                            print("\n💡 [最终答案]")
                        continue

                    # 根据当前状态输出不同类型的数据
                    if in_reasoning:
                        # 推理过程内容 - 细粒度流式输出
                        reasoning_buffer += content
                        reasoning_full += content

                        # 检测段落边界，增强换行效果
                        display_content = content
                        if "\n\n" in content:
                            display_content = content.replace("\n\n", "\n\n\n\n")

                        # 立即发送给前端，保持细粒度
                        yield_type = "reasoning"
                        logger.info(f"[深度推理-yield] 类型:reasoning, 原始:{repr(content[:30])}, 显示:{repr(display_content[:30])}")
                        print(f"  [yield] {content}")
                        yield f"data: {{\"type\": \"{yield_type}\", \"data\": {json.dumps(display_content, ensure_ascii=False)}}}\n\n"

                    elif in_answer:
                        # 最终答案内容 - 细粒度流式输出，增强段落间距
                        display_content = content
                        if "\n\n" in content:
                            display_content = content.replace("\n\n", "\n\n\n\n")

                        logger.info(f"[深度推理-yield] 类型:content, 原始:{repr(content[:30])}, 显示:{repr(display_content[:30])}")
                        print(content, end="", flush=True)
                        yield f"data: {{\"type\": \"content\", \"data\": {json.dumps(display_content, ensure_ascii=False)}}}\n\n"

                    else:
                        # 未进入标记区域，作为普通内容输出
                        display_content = content
                        if "\n\n" in content:
                            display_content = content.replace("\n\n", "\n\n\n\n")

                        logger.info(f"[深度推理-yield] 类型:content, 原始:{repr(content[:30])}, 显示:{repr(display_content[:30])}")
                        print(content, end="", flush=True)
                        yield f"data: {{\"type\": \"content\", \"data\": {json.dumps(display_content, ensure_ascii=False)}}}\n\n"

                # 输出剩余的推理内容
                if reasoning_buffer.strip():
                    logger.info(f"[深度推理-yield-最终] 类型:reasoning, 内容:{repr(reasoning_buffer[:50])}")
                    print(f"  [yield-最终] {reasoning_buffer}")
                    yield f"data: {{\"type\": \"reasoning\", \"data\": {json.dumps(reasoning_buffer, ensure_ascii=False)}}}\n\n"

                # 打印换行分隔
                print()
            else:
                # 普通模式：细粒度流式输出，带详细日志
                # 答案开始日志
                logger.info("[通用模式-普通] 开始生成答案...")
                print("\n💡 [回答]")

                async for chunk in model.astream(messages, temperature=0.3):
                    # 只处理有实际内容的chunk
                    if hasattr(chunk, 'content'):
                        content = chunk.content
                        # 跳过空内容（流式结束信号）
                        if not content:
                            continue
                    else:
                        # 如果不是标准格式，跳过
                        continue

                    answer_content += content

                    # 检测段落边界，增强换行效果
                    # 如果内容包含 \n\n，额外增加换行使前端展示更有层次感
                    display_content = content
                    if "\n\n" in content:
                        # 将 \n\n 替换为 \n\n\n\n（增加2个额外换行）
                        display_content = content.replace("\n\n", "\n\n\n\n")

                    # 立即发送给前端，保持细粒度流式输出
                    # 记录每次yield的详细日志
                    logger.info(f"[通用模式-yield] 原始:{repr(content[:30])}, 显示:{repr(display_content[:30])}")
                    print(content, end="", flush=True)

                    # 发送给前端
                    yield f"data: {{\"type\": \"content\", \"data\": {json.dumps(display_content, ensure_ascii=False)}}}\n\n"

                # 打印换行分隔
                print()

            # 保存助手回答到历史
            if answer_content:
                if is_continuation and partial_content:
                    # 续传模式：合并部分内容和新生成的内容，更新已有的助手消息
                    full_content = partial_content + answer_content
                    self.conversation_manager.update_last_message_content(
                        conversation_id=conversation_id,
                        content=full_content
                    )
                    logger.info(f"[断点续传] 内容已合并，部分: {len(partial_content)}, 新增: {len(answer_content)}, 总计: {len(full_content)}")
                else:
                    # 正常模式：添加新的助手消息
                    self.conversation_manager.add_message(
                        conversation_id=conversation_id,
                        role="assistant",
                        content=answer_content
                    )

            # 记录完整回答到日志和控制台
            total_length = len(partial_content + answer_content) if (is_continuation and partial_content) else len(answer_content)
            logger.info(f"[通用模式] 生成完成，回答长度: {total_length} 字符")
            print(f"[LLM 回答] {answer_content[:500]}{'...' if len(answer_content) > 500 else ''}")
            print(f"{'='*60}\n")
            self._update_conversation_metadata(conversation_id, title_preview=answer_content[:50])

            # 发送完成标记
            yield "data: {\"type\": \"done\", \"data\": null}\n\n"

        except Exception as e:
            logger.error(f"通用模式查询失败: {str(e)}")
            yield f"data: {{\"type\": \"error\", \"data\": \"对话失败: {str(e)}\"}}\n\n"
            yield "data: {\"type\": \"done\", \"data\": null}\n\n"
    
    async def _query_hybrid_mode(
        self,
        request: QueryRequest,
        conversation_id: str,
        is_continuation: bool = False
    ) -> AsyncIterator[str]:
        """
        混合模式查询

        优先级：
        1. 如果是简历相关查询且有文档，先尝试简历解析
        2. 如果简历解析失败或无法回答，使用文档检索
        3. 如果文档检索无结果，使用通用模式

        Args:
            request: 查询请求
            conversation_id: 会话ID
            is_continuation: 是否为断点续传
        """
        # 确定深度推理参数（优先级：请求参数 > 会话设置）
        deep_reasoning_to_use = request.deep_reasoning
        if deep_reasoning_to_use is None:
            deep_reasoning_to_use = self.conversation_manager.is_deep_reasoning_enabled(conversation_id)

        # 确定使用的文档ID列表
        # 确保 document_ids 是列表类型，并且所有元素都是字符串
        doc_ids = request.document_ids if request.document_ids else []

        # 如果有单独的 document_id，转换并添加到列表
        if request.document_id:
            doc_id_str = str(request.document_id) if request.document_id else None
            if doc_id_str and doc_id_str not in doc_ids:
                doc_ids = [doc_id_str] + doc_ids

        # 如果提供了文档ID，先尝试文档模式
        if doc_ids:
            from lib.rag.document_model import Document as DocModel

            # 检查所有文档是否已处理完成
            processed_docs = []
            for doc_id in doc_ids:
                # 确保 doc_id 是字符串
                doc_id_str = str(doc_id) if doc_id else None
                if not doc_id_str:
                    continue

                doc = await DocModel.get_or_none(id=doc_id_str)
                if doc and doc.processing_status == 2:
                    processed_docs.append(doc)

            # 如果有已处理的文档，使用文档模式
            if processed_docs:
                # 检查是否应该使用简历解析
                try:
                    # 查找训练好的模型权重
                    import os
                    from pathlib import Path
                    checkpoint_dir = Path("/Users/wushibo/some_code/BE/Demo/FastApi/docsearch/training/checkpoints")
                    best_model_path = None
                    
                    # 查找所有checkpoint目录，按时间倒序
                    all_checkpoints = sorted([d for d in checkpoint_dir.iterdir() if d.is_dir()], reverse=True)
                    for checkpoint in all_checkpoints:
                        model_file = checkpoint / "best_model.pt"
                        if model_file.exists():
                            best_model_path = str(model_file)
                            break
                    
                    from ..services.resume_parser.resume_service import is_resume_query

                    if is_resume_query(request.query, request.document_id, model_path=best_model_path):
                        logger.info(f"检测到简历相关查询，尝试使用简历解析模型")
                        yield f"data: {{\"type\": \"metadata\", \"data\": {{\"mode\": \"resume_parser\", \"message\": \"正在使用简历解析模型...\"}}}}\n\n"

                        # 尝试简历解析
                        parse_success = False
                        try:
                            from ..services.resume_parser.resume_service import get_resume_service
                            
                            # 发送消息，告诉客户端正在加载模型
                            yield f"data: {{\"type\": \"metadata\", \"data\": {{\"message\": \"正在加载简历解析模型...\"}}}}\n\n"
                            
                            # 如果找到训练好的模型权重，就强制重新加载模型
                            if best_model_path:
                                logger.info(f"找到训练好的模型权重: {best_model_path}")
                                resume_service = get_resume_service(model_path=best_model_path, force_reload=True)
                            else:
                                logger.info("未找到训练好的模型权重，使用基础模型")
                                resume_service = get_resume_service(model_path=best_model_path)

                            if resume_service.is_available():
                                # 解析第一个文档
                                doc_file = processed_docs[0].file_path
                                
                                # 发送消息，告诉客户端正在解析简历
                                yield f"data: {{\"type\": \"metadata\", \"data\": {{\"message\": \"正在解析简历...\"}}}}\n\n"
                                
                                parse_result = await resume_service.parse_resume_file(doc_file)

                                if parse_result["success"]:
                                    # 解析成功，获取结果
                                    result_data = parse_result["data"]
                                    
                                    # 检查是否需要通用大模型做收尾工作
                                    if "raw_output" in result_data:
                                        logger.info("简历解析结果需要通用大模型做收尾工作")
                                        
                                        # 使用通用大模型做收尾工作，格式校验
                                        yield f"data: {{\"type\": \"metadata\", \"data\": {{\"message\": \"正在使用通用大模型做收尾工作，格式校验...\"}}}}\n\n"
                                        
                                        # 构建提示词
                                        prompt = f"请对以下简历解析结果进行格式校验和优化，确保输出格式正确、内容完整：\n\n{json.dumps(result_data, ensure_ascii=False)}"
                                        
                                        # 使用通用大模型
                                        model = get_chatmodel(request.model_name) if request.model_name != "glm" else self.default_chatmodel
                                        
                                        # 流式调用LLM
                                        final_content = ""
                                        async for chunk in model.astream(
                                            [HumanMessage(content=prompt)],
                                            temperature=0.1
                                        ):
                                            if hasattr(chunk, 'content') and chunk.content:
                                                content = chunk.content
                                                final_content += content
                                                yield f"data: {{\"type\": \"content\", \"data\": {json.dumps(content, ensure_ascii=False)}}}\n\n"
                                        
                                        # 保存助手回答到历史
                                        self.conversation_manager.add_message(
                                            conversation_id=conversation_id,
                                            role="assistant",
                                            content=final_content,
                                            document_id=request.document_id
                                        )
                                        self._update_conversation_metadata(conversation_id, title_preview=final_content[:50])
                                        
                                        yield f"data: {{\"type\": \"done\", \"data\": null}}\n\n"
                                        parse_success = True
                                        logger.info("简历解析和通用大模型收尾工作完成")
                                        return
                                    else:
                                        # 解析结果格式正确，直接返回
                                        result_json = json.dumps(result_data, ensure_ascii=False, indent=2)
                                        resume_text = f"简历解析结果：\n\n{result_json}"
                                        yield f"data: {{\"type\": \"content\", \"data\": {json.dumps(resume_text)}}}\n\n"
                                        yield f"data: {{\"type\": \"done\", \"data\": null}}\n\n"
                                        parse_success = True
                                        logger.info("简历解析成功")
                                        return
                        except Exception as e:
                            logger.warning(f"简历解析失败: {str(e)}，回退到文档检索")

                        if not parse_success:
                            # 简历解析失败，回退到文档检索
                            yield f"data: {{\"type\": \"metadata\", \"data\": {{\"message\": \"简历解析无法满足需求，正在使用文档检索...\"}}}}\n\n"

                except ImportError:
                    logger.warning("简历解析服务未导入，使用文档检索")

                # 使用第一个已处理文档进行查询（确保ID是字符串）
                request.document_id = str(processed_docs[0].id)
                async for chunk in self._query_document_mode(request, conversation_id, is_continuation, deep_reasoning_to_use):
                    yield chunk
                return

        # 无文档或文档未处理，使用通用模式
        async for chunk in self._query_general_mode(request, conversation_id):
            yield chunk
    
    def _ensure_conversation(
        self,
        conversation_id: Optional[str],
        user_id: Optional[str],
        mode: QueryMode,
        document_id: Optional[str] = None,
        document_ids: Optional[List[str]] = None,
        online_search: bool = False,
        deep_reasoning: bool = False
    ) -> str:
        """
        确保会话存在，如果不存在则创建

        Args:
            conversation_id: 现有会话ID
            user_id: 用户ID
            mode: 会话模式
            document_id: 关联文档ID（单个，向后兼容）
            document_ids: 关联文档ID列表（多个）
            online_search: 是否启用联网搜索
            deep_reasoning: 是否启用深度推理

        Returns:
            会话ID
        """
        if conversation_id and self.conversation_manager.conversation_exists(conversation_id):
            return conversation_id

        # 整合document_id和document_ids
        final_doc_ids = document_ids or []
        if document_id and document_id not in final_doc_ids:
            final_doc_ids = [document_id] + final_doc_ids

        # 创建新会话，传递文档列表
        new_id = self.conversation_manager.create_conversation(
            online_search=online_search,
            deep_reasoning=deep_reasoning,
            document_ids=final_doc_ids if final_doc_ids else None
        )
        
        # 保存元数据
        self._conversation_metadata[new_id] = {
            "user_id": user_id,
            "mode": mode.value,
            "document_id": document_id,
            "title": None,
            "online_search": online_search,
            "deep_reasoning": deep_reasoning,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        }
        
        return new_id
    
    def _update_conversation_metadata(self, conversation_id: str, title_preview: str = None):
        """更新会话元数据"""
        if conversation_id in self._conversation_metadata:
            self._conversation_metadata[conversation_id]["updated_at"] = datetime.now(timezone.utc)
            
            # 自动生成标题（首次对话时）
            if title_preview and not self._conversation_metadata[conversation_id].get("title"):
                # 截取前20个字符作为标题
                title = title_preview[:20] + "..." if len(title_preview) > 20 else title_preview
                self._conversation_metadata[conversation_id]["title"] = title
    
    def get_conversations(self, user_id: Optional[str] = None) -> List[ConversationInfo]:
        """
        获取会话列表
        
        Args:
            user_id: 用户ID（用于过滤）
            
        Returns:
            会话信息列表
        """
        conversations = []
        
        for conv_id, metadata in self._conversation_metadata.items():
            # 用户过滤
            if user_id and metadata.get("user_id") != user_id:
                continue
            
            # 获取消息数量
            history = self.conversation_manager.get_conversation_history(conv_id)
            message_count = len(history)
            
            conversations.append(ConversationInfo(
                id=conv_id,
                user_id=metadata.get("user_id"),
                title=metadata.get("title") or "新对话",
                mode=QueryMode(metadata.get("mode", "general")),
                document_id=metadata.get("document_id"),
                online_search_enabled=metadata.get("online_search", False),
                deep_reasoning_enabled=metadata.get("deep_reasoning", False),
                message_count=message_count,
                created_at=metadata.get("created_at", datetime.now(timezone.utc)),
                updated_at=metadata.get("updated_at", datetime.now(timezone.utc))
            ))
        
        # 按更新时间排序
        conversations.sort(key=lambda x: x.updated_at, reverse=True)
        return conversations
    
    def get_conversation_detail(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        """
        获取会话详情
        
        Args:
            conversation_id: 会话ID
            
        Returns:
            会话详情（包含消息列表）
        """
        if not self.conversation_manager.conversation_exists(conversation_id):
            return None
        
        metadata = self._conversation_metadata.get(conversation_id, {})
        history = self.conversation_manager.get_conversation_history(conversation_id)
        
        # 转换消息格式
        messages = []
        for msg in history:
            messages.append(MessageInfo(
                id=msg.id,
                role=MessageRole(msg.role),
                content=msg.content,
                document_id=msg.document_id,
                timestamp=msg.timestamp
            ))
        
        conversation_info = ConversationInfo(
            id=conversation_id,
            user_id=metadata.get("user_id"),
            title=metadata.get("title") or "新对话",
            mode=QueryMode(metadata.get("mode", "general")),
            document_id=metadata.get("document_id"),
            online_search_enabled=metadata.get("online_search", False),
            deep_reasoning_enabled=metadata.get("deep_reasoning", False),
            message_count=len(messages),
            created_at=metadata.get("created_at", datetime.now(timezone.utc)),
            updated_at=metadata.get("updated_at", datetime.now(timezone.utc))
        )
        
        return {
            "conversation": conversation_info,
            "messages": messages
        }
    
    def delete_conversation(self, conversation_id: str, user_id: Optional[str] = None) -> bool:
        """
        删除会话
        
        Args:
            conversation_id: 会话ID
            user_id: 用户ID（用于权限检查）
            
        Returns:
            是否删除成功
        """
        # 检查权限
        metadata = self._conversation_metadata.get(conversation_id)
        if metadata and user_id and metadata.get("user_id") != user_id:
            return False
        
        # 删除会话
        if self.conversation_manager.conversation_exists(conversation_id):
            self.conversation_manager.delete_conversation(conversation_id)
        
        # 删除元数据
        if conversation_id in self._conversation_metadata:
            del self._conversation_metadata[conversation_id]
        
        return True
    
    def update_conversation_online_search(
        self, 
        conversation_id: str, 
        enabled: bool
    ) -> bool:
        """
        更新会话的联网搜索配置
        
        Args:
            conversation_id: 会话ID
            enabled: 是否启用
            
        Returns:
            是否更新成功
        """
        if not self.conversation_manager.conversation_exists(conversation_id):
            return False
        
        self.conversation_manager.update_conversation_config(
            conversation_id,
            {"online_search": enabled}
        )
        
        # 更新元数据
        if conversation_id in self._conversation_metadata:
            self._conversation_metadata[conversation_id]["online_search"] = enabled
        
        return True
    
    def get_conversation_messages(
        self, 
        conversation_id: str, 
        limit: Optional[int] = None
    ) -> List[MessageInfo]:
        """
        获取会话消息列表
        
        Args:
            conversation_id: 会话ID
            limit: 限制返回数量
            
        Returns:
            消息列表
        """
        history = self.conversation_manager.get_conversation_history(
            conversation_id, 
            limit=limit
        )
        
        messages = []
        for msg in history:
            messages.append(MessageInfo(
                id=msg.id,
                role=MessageRole(msg.role),
                content=msg.content,
                document_id=msg.document_id,
                timestamp=msg.timestamp
            ))

        return messages

    def update_conversation_deep_reasoning(
        self,
        conversation_id: str,
        enabled: bool
    ) -> bool:
        """
        更新会话的深度推理配置

        Args:
            conversation_id: 会话ID
            enabled: 是否启用

        Returns:
            是否更新成功
        """
        if not self.conversation_manager.conversation_exists(conversation_id):
            return False

        self.conversation_manager.update_deep_reasoning(conversation_id, enabled)

        # 更新元数据
        if conversation_id in self._conversation_metadata:
            self._conversation_metadata[conversation_id]["deep_reasoning"] = enabled

        return True


# 创建全局混合检索服务实例
# 延迟初始化，避免循环依赖
_hybrid_search_service: Optional[HybridSearchService] = None


def get_hybrid_search_service(document_processor: DocumentProcessor = None) -> HybridSearchService:
    """
    获取混合检索服务实例（单例模式）

    Args:
        document_processor: 文档处理器实例（首次调用时需要，如果为None则使用单例）

    Returns:
        HybridSearchService实例
    """
    global _hybrid_search_service

    if _hybrid_search_service is None:
        if document_processor is None:
            # 使用单例获取函数
            from lib.rag.document_processor import get_document_processor as get_doc_processor
            document_processor = get_doc_processor()
        _hybrid_search_service = HybridSearchService(
            document_processor=document_processor,
            chatmodel=chatmodel
        )

    return _hybrid_search_service
