from typing import Optional, AsyncIterator, List
from langchain.prompts import PromptTemplate
import logging
import json
from .conversation_manager import ConversationManager
from .document_model import Document
from .online_search import OnlineSearcher
from .structured_prompts import (
    get_document_prompt, get_deep_reasoning_prompt,
    get_continuation_prompt_with_format_check, detect_continuation_phase,
    history_contains_deep_reasoning
)

logger = logging.getLogger("app")


class DocumentRAG:
    """基于文档的RAG系统"""
    
    def __init__(self, document_processor, chatmodel):
        """
        初始化文档RAG系统

        Args:
            document_processor: 文档处理器实例
            chatmodel: 聊天模型实例
        """
        self.document_processor = document_processor
        self.chatmodel = chatmodel
        self.conversation_manager = ConversationManager()
        # 创建联网搜索器实例（不在__init__中初始化session，使用时再初始化）
        self.online_searcher = None
    
    async def query_document(self, query: str, doc_id: str, user_id: Optional[str] = None) -> dict:
        """
        查询文档内容
        
        Args:
            query: 查询问题
            doc_id: 文档ID
            user_id: 用户ID（可选）
            
        Returns:
            dict: 包含答案和相关文档片段的响应
        """
        try:
            # 获取文档信息
            doc = await Document.get(id=doc_id)
            
            # 检查文档处理状态
            if doc.processing_status != 2:
                return {
                    "error": "文档尚未处理完成，请稍后再试",
                    "status": "processing" if doc.processing_status == 1 else "failed"
                }
            
            # 检查用户权限（如果需要）
            if user_id and doc.user_id and doc.user_id != user_id:
                return {"error": "无权访问此文档", "status": "unauthorized"}
            
            # 搜索相似文档片段（极致优化：减少到3个）
            similar_docs = self.document_processor.search_similar_documents(
                query, doc.collection_name, k=3  # 进一步减少到3
            )

            if not similar_docs:
                return {"answer": "未找到相关文档内容", "references": []}

            # 构建提示词模板（极致精简版）
            template = "文档:\n{context}\n\n问:{question}\n\n答:"

            prompt = PromptTemplate(
                template=template,
                input_variables=["context", "question"]
            )

            # 准备上下文（简化格式）
            context = "\n".join([f"[{i+1}]{doc.page_content}" for i, doc in enumerate(similar_docs)])

            # 直接使用聊天模型生成回答
            full_prompt = prompt.format(context=context, question=query)

            # 调用聊天模型（降低temperature）
            result = await self.chatmodel.ainvoke(
                full_prompt,
                temperature=0.3  # 降低temperature以加快速度
            )
            
            # 格式化响应
            response = {
                "answer": result.content if hasattr(result, 'content') else str(result),
                "references": [
                    {
                        "content": doc.page_content,
                        "metadata": doc.metadata
                    }
                    for doc in similar_docs
                ]
            }
            
            logger.info(f"文档查询完成: {query}")
            return response
            
        except Exception as e:
            logger.error(f"文档查询失败: {str(e)}")
            return {"error": f"查询失败: {str(e)}", "status": "error"}

    async def query_document_stream(self, query: str, doc_id: Optional[str] = None, conversation_id: Optional[str] = None,
                                  user_id: Optional[str] = None, document_ids: Optional[List[str]] = None,
                                  continue_from_content: Optional[str] = None, deep_reasoning: Optional[bool] = None) -> AsyncIterator[str]:
        """
        流式查询文档内容，支持多轮对话和多文档检索

        Args:
            query: 查询问题
            doc_id: 单个文档ID（已弃用，建议使用 document_ids）
            conversation_id: 会话ID（可选，用于多轮对话）
            user_id: 用户ID（可选）
            document_ids: 文档ID列表（支持多文档检索）
            continue_from_content: 断点续传：已生成的内容（用于从暂停处继续生成）
            deep_reasoning: 是否启用深度推理（优先使用，None时使用会话设置）

        Yields:
            str: 流式响应内容
        """
        try:
            # 检查是否是断点续传请求
            is_continuation = bool(continue_from_content and conversation_id)

            # 确定要查询的文档ID列表
            # 优先级：document_ids > doc_id > 会话活跃文档列表
            query_doc_ids = None

            if document_ids:
                # 使用提供的文档ID列表
                query_doc_ids = document_ids
                # 更新会话的活跃文档列表（续传时不更新）
                if conversation_id and not is_continuation:
                    self.conversation_manager.set_active_documents(conversation_id, document_ids)
            elif doc_id:
                # 使用单个文档ID（向后兼容）
                query_doc_ids = [doc_id]
                # 更新会话的活跃文档列表（续传时不更新）
                if conversation_id and not is_continuation:
                    self.conversation_manager.set_active_documents(conversation_id, [doc_id])
            elif conversation_id:
                # 使用会话的活跃文档列表
                query_doc_ids = self.conversation_manager.get_active_documents(conversation_id)

            # 检查是否有文档可查询
            if not query_doc_ids:
                yield f"data: {{\"error\": \"未指定任何文档，请先选择要查询的文档\", \"status\": \"no_documents\"}}\n\n"
                return

            # 处理会话逻辑 - 确保会话存在，如果不存在则自动恢复或创建
            conversation_id = self.conversation_manager.ensure_conversation_exists(
                conversation_id,
                online_search=False
            )

            # 处理断点续传的用户消息逻辑
            if is_continuation:
                # 断点续传：不重复添加用户消息，更新已有的助手消息
                logger.info(f"[文档模式-断点续传] 会话ID: {conversation_id}, 已生成内容长度: {len(continue_from_content)}")

                # 更新最后一条助手消息为部分内容
                last_message = self.conversation_manager.get_last_message(conversation_id)
                if last_message and last_message.role == "assistant":
                    last_message.content = continue_from_content
                else:
                    # 如果没有助手消息，添加一条
                    self.conversation_manager.add_message(conversation_id, "assistant", continue_from_content, query_doc_ids[0])
            else:
                # 正常请求：添加用户消息到会话历史（使用第一个文档ID）
                self.conversation_manager.add_message(conversation_id, "user", query, query_doc_ids[0])

            # 检查是否启用联网搜索
            online_search_enabled = self.conversation_manager.is_online_search_enabled(conversation_id)

            # 检查是否启用深度推理（优先使用传入参数，会话设置作为后备）
            # 优先级：传入参数 > 会话设置
            deep_reasoning_enabled = deep_reasoning
            if deep_reasoning_enabled is None:
                deep_reasoning_enabled = self.conversation_manager.is_deep_reasoning_enabled(conversation_id)

            # 获取会话历史
            history = self.conversation_manager.get_conversation_history(conversation_id, limit=6)  # 限制最近6条消息

            # 批量获取所有要查询的Document对象
            doc_objects = await Document.filter(id__in=query_doc_ids)
            doc_map = {str(d.id): d for d in doc_objects if d.collection_name}

            # 检查所有文档的处理状态和权限
            valid_doc_ids = []
            for doc_obj in doc_objects:
                # 检查文档处理状态
                if doc_obj.processing_status != 2:
                    logger.warning(f"文档 {doc_obj.id} 尚未处理完成，跳过")
                    continue

                # 检查用户权限
                if user_id and doc_obj.user_id and doc_obj.user_id != user_id:
                    logger.warning(f"无权访问文档 {doc_obj.id}，跳过")
                    continue

                valid_doc_ids.append(str(doc_obj.id))

            if not valid_doc_ids:
                yield f"data: {{\"error\": \"没有有效的文档可查询，请检查文档状态和权限\", \"status\": \"no_valid_documents\"}}\n\n"
                return

            # 从所有有效文档中检索
            all_similar_docs = []
            for doc_id in valid_doc_ids:
                if doc_id in doc_map:
                    try:
                        docs = self.document_processor.search_similar_documents(
                            query, doc_map[doc_id].collection_name, k=2  # 每个文档2个片段
                        )
                        all_similar_docs.extend(docs)
                    except Exception as e:
                        logger.warning(f"搜索文档 {doc_id} 失败: {str(e)}")
                        continue

            # 去重并限制结果数量（按相关性）
            seen_contents = set()
            similar_docs = []
            for doc in all_similar_docs:
                if doc.page_content not in seen_contents:
                    similar_docs.append(doc)
                    seen_contents.add(doc.page_content)
                if len(similar_docs) >= 5:  # 多文档检索时增加到5个片段
                    break

            # 联网搜索
            online_search_results = []
            if online_search_enabled:
                try:
                    if not self.online_searcher:
                        self.online_searcher = OnlineSearcher()

                    # 发送联网搜索状态通知
                    yield "data: {\"status\": \"searching_online\", \"message\": \"正在联网搜索...\"}\n\n"

                    # 执行联网搜索（使用auto引擎，优先Tavily）
                    search_results = await self.online_searcher.search_with_retry(query, max_retries=2)
                    online_search_results = [r.to_dict() for r in search_results]

                    logger.info(f"联网搜索完成，返回 {len(online_search_results)} 条结果")
                except Exception as e:
                    logger.error(f"联网搜索失败: {str(e)}")
                    yield f"data: {{\"status\": \"warning\", \"message\": \"联网搜索失败: {str(e)}\"}}\n\n"

            if not similar_docs and not online_search_results:
                yield "data: {\"answer\": \"未找到相关文档内容\", \"references\": []}\n\n"
                # 将助手的回答添加到会话历史
                self.conversation_manager.add_message(conversation_id, "assistant", "未找到相关文档内容", doc_id)
                yield f"data: {{\"conversation_id\": \"{conversation_id}\"}}\n\n"
                return

            # 构建系统提示词
            if deep_reasoning_enabled:
                # 深度推理模式：使用专门的推理提示词
                system_prompt = get_deep_reasoning_prompt(is_document_mode=True)
                # 添加联网搜索说明（如果有）
                if online_search_results:
                    system_prompt += """

补充说明：
本次查询同时提供：
1. 文档内容（来自上传的文件）
2. 联网搜索结果（来自互联网）

在推理过程中，请优先使用文档内容，必要时引用联网搜索结果并标注来源。"""
            else:
                # 使用结构化提示词，如果历史中包含推理格式则添加格式转换指令
                history_has_reasoning = history_contains_deep_reasoning(history)
                system_prompt = get_document_prompt(
                    online_search=online_search_enabled,
                    history_contains_reasoning=history_has_reasoning
                )

                # 记录格式转换（用于调试）
                if history_has_reasoning:
                    logger.info("[文档模式-格式转换] 检测到历史包含推理格式，添加格式转换指令")

            # 准备用户消息内容
            context_parts = []

            # 添加文档上下文
            if similar_docs:
                doc_context = "\n".join([f"[文档{i+1}] {doc.page_content}" for i, doc in enumerate(similar_docs)])
                context_parts.append(f"## 文档内容\n{doc_context}")

            # 添加联网搜索结果（关键修改：将搜索结果整合到prompt中）
            if online_search_results:
                search_context_parts = []
                for i, result in enumerate(online_search_results):
                    if result.get('source') == 'tavily_answer':
                        search_context_parts.append(f"[AI摘要] {result.get('snippet', '')}")
                    else:
                        title = result.get('title', '')[:80]
                        snippet = result.get('snippet', '')
                        url = result.get('url', '')
                        search_context_parts.append(f"[搜索{i+1}] {title}\n内容: {snippet}\n来源: {url}")

                context_parts.append(f"## 联网搜索结果\n" + "\n\n".join(search_context_parts))

            # 组合所有上下文
            if context_parts:
                full_context = "\n\n".join(context_parts)
                user_message_content = f"{full_context}\n\n问题: {query}"
            else:
                user_message_content = f"问题: {query}"

            # 流式调用语言模型
            # 将prompt包装为消息格式
            from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

            messages = [
                SystemMessage(content=system_prompt)
            ]

            # 添加历史消息（用于多轮对话）
            for msg in history:
                if msg.role == "user":
                    messages.append(HumanMessage(content=msg.content))
                elif msg.role == "assistant":
                    messages.append(AIMessage(content=msg.content))

            # 正常模式：添加当前用户消息
            # 续传模式：确保部分助手响应在消息列表中
            if is_continuation:
                # 检测续传阶段并使用相应的提示词
                continuation_phase = detect_continuation_phase(continue_from_content) if deep_reasoning_enabled else "general"
                continuation_prompt = get_continuation_prompt_with_format_check(continue_from_content, is_deep_reasoning=deep_reasoning_enabled)

                # 将续传提示词添加到系统消息中
                messages[0] = SystemMessage(content=system_prompt + "\n\n" + continuation_prompt)

                # 续传时的关键处理：
                # 根据messages中的最后一条消息类型，决定如何触发继续
                if not messages or len(messages) == 1:
                    # 只有SystemMessage，说明是首次续传（history为空）
                    # 添加用户消息来触发继续
                    messages.append(HumanMessage(content=f"{query}\n\n[续传] 你之前的回答被中断在：\"{continue_from_content}\"，请从这里继续完成。"))
                elif isinstance(messages[-1], HumanMessage):
                    # 最后一条是用户消息，说明是新的续传请求
                    # 修改该用户消息，告诉LLM继续之前的回答
                    messages[-1] = HumanMessage(content=f"{query}\n\n[续传] 你之前的回答被中断在：\"{continue_from_content}\"，请从这里继续完成。")
                elif isinstance(messages[-1], AIMessage):
                    # 最后一条是助手消息（之前保存的部分内容）
                    # 需要添加新的用户消息来触发继续
                    messages.append(HumanMessage(content=f"{query}\n\n[续传] 请继续完成你之前的回答，你之前说到：\"{continue_from_content}\""))

                logger.info(f"[文档模式-断点续传] 阶段: {continuation_phase}, 已生成内容长度: {len(continue_from_content)}")

                # 发送续传元数据（包含阶段信息）
                yield f"data: {{\"type\": \"metadata\", \"data\": {{\"is_continuation\": true, \"continuation_phase\": \"{continuation_phase}\", \"message\": \"继续生成...\"}}}}\n\n"
            else:
                # 正常模式：添加当前用户消息
                messages.append(HumanMessage(content=user_message_content))

            # 记录开始生成日志
            logger.info(f"[文档模式] 开始流式生成，文档ID: {doc_id}, 深度推理: {deep_reasoning_enabled}, 联网搜索: {bool(online_search_results)}")
            print(f"\n{'='*60}")
            print(f"[LLM 文档模式] 用户问题: {query[:100]}{'...' if len(query) > 100 else ''}")
            print(f"{'='*60}")

            # 深度推理模式的流式输出处理
            if deep_reasoning_enabled:
                # 发送推理开始的元数据通知
                yield f"data: {{\"type\": \"metadata\", \"data\": {{\"stage\": \"reasoning_start\", \"message\": \"开始深度思考...\"}}}}\n\n"

                answer = ""
                reasoning_buffer = ""
                reasoning_full = ""  # 完整推理内容（用于日志）
                in_reasoning = False
                in_answer = False

                # 推理开始日志
                logger.info("[文档模式-深度推理] 推理过程开始...")
                print("\n📝 [推理过程]")

                async for chunk in self.chatmodel.astream(
                    messages,
                    temperature=0.3
                ):
                    # 只处理有实际内容的chunk
                    if hasattr(chunk, 'content'):
                        content = chunk.content
                        # 跳过空内容（流式结束信号）
                        if not content:
                            continue
                    else:
                        # 如果不是标准格式，跳过
                        continue

                    answer += content

                    # 检测推理过程标记
                    if "<推理过程>" in content:
                        in_reasoning = True
                        in_answer = False
                        continue
                    elif "</推理过程>" in content:
                        in_reasoning = False
                        # 推理结束日志
                        if reasoning_full.strip():
                            logger.info(f"[文档模式-深度推理] 推理完成，长度: {len(reasoning_full)} 字符")
                            print(f"\n{'='*60}")
                        continue
                    elif "<最终答案>" in content:
                        in_answer = True
                        in_reasoning = False
                        # 发送答案开始的元数据通知
                        yield f"data: {{\"type\": \"metadata\", \"data\": {{\"stage\": \"answer_start\", \"message\": \"开始生成最终答案...\"}}}}\n\n"
                        # 答案开始日志
                        logger.info("[文档模式-深度推理] 开始生成最终答案...")
                        print("\n💡 [最终答案]")
                        continue
                    elif "</最终答案>" in content:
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
                        logger.info(f"[文档模式-yield] 类型:reasoning, 原始:{repr(content[:30])}, 显示:{repr(display_content[:30])}")
                        print(f"  [yield] {content}")
                        yield f"data: {{\"type\": \"reasoning\", \"data\": {json.dumps(display_content, ensure_ascii=False)}}}\n\n"

                    elif in_answer:
                        # 最终答案内容 - 细粒度流式输出，增强段落间距
                        display_content = content
                        if "\n\n" in content:
                            display_content = content.replace("\n\n", "\n\n\n\n")

                        logger.info(f"[文档模式-yield] 类型:content, 原始:{repr(content[:30])}, 显示:{repr(display_content[:30])}")
                        print(content, end="", flush=True)
                        yield f"data: {{\"type\": \"content\", \"data\": {json.dumps(display_content, ensure_ascii=False)}}}\n\n"

                    else:
                        # 未进入标记区域，作为普通内容输出
                        display_content = content
                        if "\n\n" in content:
                            display_content = content.replace("\n\n", "\n\n\n\n")

                        logger.info(f"[文档模式-yield] 类型:content, 原始:{repr(content[:30])}, 显示:{repr(display_content[:30])}")
                        print(content, end="", flush=True)
                        yield f"data: {{\"type\": \"content\", \"data\": {json.dumps(display_content, ensure_ascii=False)}}}\n\n"

                # 输出剩余的推理内容
                if reasoning_buffer.strip():
                    logger.info(f"[文档模式-yield-最终] 类型:reasoning, 内容:{repr(reasoning_buffer[:50])}")
                    print(f"  [yield-最终] {reasoning_buffer}")
                    yield f"data: {{\"type\": \"reasoning\", \"data\": {json.dumps(reasoning_buffer, ensure_ascii=False)}}}\n\n"

                # 打印换行分隔
                print()

            else:
                # 普通模式：细粒度流式输出，带详细日志
                answer = ""

                # 答案开始日志
                logger.info("[文档模式-普通] 开始生成答案...")
                print("\n💡 [回答]")

                async for chunk in self.chatmodel.astream(
                    messages,
                    temperature=0.3
                ):
                    # 只处理有实际内容的chunk
                    if hasattr(chunk, 'content'):
                        content = chunk.content
                        # 跳过空内容（流式结束信号）
                        if not content:
                            continue
                    else:
                        # 如果不是标准格式，跳过
                        continue

                    answer += content

                    # 检测段落边界，增强换行效果
                    display_content = content
                    if "\n\n" in content:
                        display_content = content.replace("\n\n", "\n\n\n\n")

                    # 立即发送给前端，保持细粒度流式输出
                    # 记录每次yield的详细日志
                    logger.info(f"[文档模式-yield] 原始:{repr(content[:30])}, 显示:{repr(display_content[:30])}")
                    print(content, end="", flush=True)

                    # 发送给前端
                    yield f"data: {{\"type\": \"content\", \"data\": {json.dumps(display_content, ensure_ascii=False)}}}\n\n"

                # 打印换行分隔
                print()


            # 将助手的回答添加到会话历史
            if is_continuation and continue_from_content:
                # 续传模式：合并部分内容和新生成的内容，更新已有的助手消息
                full_content = continue_from_content + answer
                self.conversation_manager.update_last_message_content(conversation_id, full_content)
                logger.info(f"[文档模式-断点续传] 内容已合并，部分: {len(continue_from_content)}, 新增: {len(answer)}, 总计: {len(full_content)}")
            else:
                # 正常模式：添加新的助手消息
                self.conversation_manager.add_message(conversation_id, "assistant", answer, doc_id)

            # 记录完整回答到日志和控制台
            total_length = len(continue_from_content + answer) if (is_continuation and continue_from_content) else len(answer)
            logger.info(f"[文档模式] 生成完成，回答长度: {total_length} 字符")
            print(f"[LLM 回答] {answer[:500]}{'...' if len(answer) > 500 else ''}")
            print(f"{'='*60}\n")

            # 发送会话ID、联网搜索结果和结束标记
            metadata = {
                "conversation_id": conversation_id
            }
            if online_search_results:
                metadata["online_search_results"] = online_search_results
                metadata["online_search_enabled"] = True

            # 使用 json.dumps 确保正确的 JSON 格式
            import json
            yield f"data: {json.dumps(metadata, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"
            
        except Exception as e:
            logger.error(f"文档流式查询失败: {str(e)}")
            yield f"data: {{\"error\": \"查询失败: {str(e)}\", \"status\": \"error\"}}\n\n"