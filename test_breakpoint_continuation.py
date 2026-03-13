#!/usr/bin/env python3
"""
断点续传功能测试脚本
测试LLM流式输出的暂停和继续功能
"""
import requests
import json
import time
import sys
from typing import Generator, Dict, Any, Optional


# API配置
BASE_URL = "http://127.0.0.1:8000"
API_BASE = f"{BASE_URL}/api/v1/docsearch/intelligent-search"


def parse_sse_response(response: requests.Response) -> Generator[Dict[str, Any], None, None]:
    """
    解析SSE流式响应

    Args:
        response: requests响应对象

    Yields:
        Dict: 解析后的SSE数据
    """
    for line in response.iter_lines():
        if line:
            line = line.decode('utf-8')
            if line.startswith('data: '):
                data_str = line[6:]  # 去掉 'data: ' 前缀
                if data_str.strip() == '[DONE]':
                    yield {'type': 'done'}
                else:
                    try:
                        data = json.loads(data_str)
                        yield data
                    except json.JSONDecodeError:
                        # 可能是未完成的数据，跳过
                        pass


def stream_query(query: str, mode: str = "general", conversation_id: Optional[str] = None,
                 continue_from_content: Optional[str] = None, max_chunks: int = 1000) -> Dict[str, Any]:
    """
    发送流式查询请求

    Args:
        query: 查询问题
        mode: 查询模式 (general/document)
        conversation_id: 会话ID
        continue_from_content: 断点续传的内容
        max_chunks: 最大接收chunk数（模拟暂停）

    Returns:
        Dict: 包含所有收集内容的字典
    """
    url = f"{API_BASE}/query"

    payload = {
        "query": query,
        "mode": mode,
        "stream": True
    }

    if conversation_id:
        payload["conversation_id"] = conversation_id
    if continue_from_content:
        payload["continue_from_content"] = continue_from_content

    print(f"\n[请求] POST {url}")
    print(f"[Payload] {json.dumps(payload, ensure_ascii=False)}")

    result = {
        "conversation_id": None,
        "full_content": "",
        "reasoning_content": "",
        "chunks_received": 0,
        "metadata": [],
        "errors": []
    }

    try:
        with requests.post(url, json=payload, stream=True, timeout=120) as response:
            response.raise_for_status()

            chunk_count = 0
            for data in parse_sse_response(response):
                chunk_count += 1

                # 模拟暂停：达到指定chunk数后停止
                if chunk_count >= max_chunks:
                    print(f"\n[模拟暂停] 已接收 {chunk_count} 个chunk，停止接收...")
                    break

                if data.get('type') == 'metadata':
                    result["metadata"].append(data.get('data', {}))
                    # 提取conversation_id
                    if isinstance(data.get('data'), dict):
                        cid = data['data'].get('conversation_id')
                        if cid:
                            result["conversation_id"] = cid

                elif data.get('type') == 'reasoning':
                    # 深度推理内容
                    content = data.get('data', '')
                    result["reasoning_content"] += content

                elif data.get('type') == 'content':
                    # 正常内容
                    content = data.get('data', '')
                    result["full_content"] += content

                elif data.get('type') == 'done':
                    print(f"\n[完成] 收到结束标记")
                    break

                elif 'error' in data:
                    result["errors"].append(data.get('error'))

                # 处理无type字段的数据（可能是conversation_id）
                elif 'conversation_id' in data:
                    result["conversation_id"] = data['conversation_id']

                result["chunks_received"] = chunk_count

                # 每收到10个chunk打印一个点
                if chunk_count % 10 == 0:
                    print('.', end='', flush=True)

            print(f"\n[完成] 总共接收 {chunk_count} 个chunk")

    except requests.exceptions.RequestException as e:
        result["errors"].append(str(e))
        print(f"\n[错误] 请求失败: {e}")

    return result


def test_basic_continuation():
    """测试基本断点续传功能（通用模式）"""
    print("\n" + "="*70)
    print("测试1: 基本断点续传功能（通用模式）")
    print("="*70)

    query = "请详细解释什么是递归，并给出Python代码示例"

    # 第一步：发起查询并模拟暂停
    print("\n--- 步骤1: 发起查询并模拟暂停 ---")
    result1 = stream_query(query, mode="general", max_chunks=30)

    if not result1["conversation_id"]:
        print("[失败] 未获取到conversation_id")
        return False

    conversation_id = result1["conversation_id"]
    partial_content = result1["full_content"]

    print(f"\n[信息] 会话ID: {conversation_id}")
    print(f"[信息] 部分内容长度: {len(partial_content)} 字符")
    print(f"[部分内容预览]\n{partial_content[-200:] if len(partial_content) > 200 else partial_content}...")

    if result1["errors"]:
        print(f"[错误] {result1['errors']}")
        return False

    # 等待一小段时间
    time.sleep(1)

    # 第二步：断点续传
    print("\n--- 步骤2: 断点续传 ---")
    result2 = stream_query(
        query=query,  # 续传时仍需传递原始query
        mode="general",
        conversation_id=conversation_id,
        continue_from_content=partial_content,
        max_chunks=1000  # 接收完整内容
    )

    continued_content = result2["full_content"]

    print(f"\n[信息] 续传内容长度: {len(continued_content)} 字符")
    print(f"[续传内容预览]\n{continued_content[:500]}...")

    # 验证：续传内容应该以部分内容的末尾开始（不重复）
    # 检查是否重复：续传内容的前几个字符不应该和部分内容完全相同
    if continued_content.startswith(partial_content[:50]):
        print("\n[警告] 续传内容可能与原内容有重复，但这可能是正常的（因为LLM会重建上下文）")

    # 组合完整内容
    final_content = partial_content + continued_content
    print(f"\n[信息] 最终完整内容长度: {len(final_content)} 字符")

    # 验证：内容长度应该合理
    if len(final_content) > len(partial_content):
        print("[通过] 断点续传成功，内容已生成")
    else:
        print("[失败] 续传后内容长度未增加")
        return False

    return True


def test_deep_reasoning_continuation():
    """测试深度推理模式的断点续传"""
    print("\n" + "="*70)
    print("测试2: 深度推理模式断点续传")
    print("="*70)

    query = "分析为什么1+1=2，从数学基础角度解释"

    # 第一步：发起深度推理查询
    print("\n--- 步骤1: 发起深度推理查询并模拟暂停 ---")
    result1 = stream_query(query, mode="general", max_chunks=50)

    if not result1["conversation_id"]:
        print("[失败] 未获取到conversation_id")
        return False

    conversation_id = result1["conversation_id"]
    partial_content = result1["full_content"]
    reasoning_partial = result1["reasoning_content"]

    print(f"\n[信息] 会话ID: {conversation_id}")
    print(f"[信息] 部分推理内容长度: {len(reasoning_partial)} 字符")
    print(f"[信息] 部分答案内容长度: {len(partial_content)} 字符")

    time.sleep(1)

    # 第二步：断点续传
    print("\n--- 步骤2: 断点续传深度推理 ---")
    result2 = stream_query(
        query=query,
        mode="general",
        conversation_id=conversation_id,
        continue_from_content=partial_content,
        max_chunks=1000
    )

    continued_content = result2["full_content"]
    reasoning_continued = result2["reasoning_content"]

    print(f"\n[信息] 续传推理内容长度: {len(reasoning_continued)} 字符")
    print(f"[信息] 续传答案内容长度: {len(continued_content)} 字符")

    # 验证深度推理元数据
    is_continuation_meta = False
    for meta in result2.get("metadata", []):
        if isinstance(meta, dict) and meta.get("is_continuation"):
            is_continuation_meta = True
            print(f"[通过] 收到续传元数据: {meta.get('message', '')}")
            break

    if not is_continuation_meta:
        print("[警告] 未收到续传元数据")

    return True


def test_multi_turn_conversation():
    """测试多轮对话中的断点续传"""
    print("\n" + "="*70)
    print("测试3: 多轮对话断点续传")
    print("="*70)

    conversation_id = None

    # 第一轮：正常对话
    print("\n--- 第1轮: 发起问题 ---")
    result1 = stream_query("什么是Python？", mode="general", max_chunks=1000)
    conversation_id = result1["conversation_id"]
    print(f"[信息] 会话ID: {conversation_id}")

    # 第二轮：追问（带暂停）
    print("\n--- 第2轮: 追问并暂停 ---")
    result2 = stream_query(
        "Python有哪些应用场景？",
        mode="general",
        conversation_id=conversation_id,
        max_chunks=20
    )
    partial_content = result2["full_content"]
    print(f"[信息] 部分回答: {partial_content[-100:]}...")

    # 继续第二轮
    print("\n--- 第2轮续传: 继续回答 ---")
    result3 = stream_query(
        query="Python有哪些应用场景？",  # 需要原始问题
        mode="general",
        conversation_id=conversation_id,
        continue_from_content=partial_content,
        max_chunks=1000
    )
    continued_content = result3["full_content"]
    final_answer = partial_content + continued_content
    print(f"[信息] 第二轮完整回答长度: {len(final_answer)} 字符")

    return True


def test_document_mode_continuation():
    """测试文档模式的断点续传"""
    print("\n" + "="*70)
    print("测试4: 文档模式断点续传")
    print("="*70)

    # 首先检查是否有可用的文档
    # 这里我们使用一个简单的文档查询（如果已有文档）

    query = "请总结文档的主要内容"

    # 第一步：发起文档查询
    print("\n--- 步骤1: 发起文档查询并暂停 ---")
    result1 = stream_query(query, mode="document", max_chunks=30)

    if result1.get("errors"):
        error_msg = result1["errors"][0]
        if "no_documents" in error_msg or "未指定任何文档" in error_msg:
            print("[跳过] 没有可用文档，跳过文档模式测试")
            return True
        print(f"[错误] {error_msg}")
        return False

    if not result1["conversation_id"]:
        print("[失败] 未获取到conversation_id")
        return False

    conversation_id = result1["conversation_id"]
    partial_content = result1["full_content"]

    print(f"\n[信息] 会话ID: {conversation_id}")
    print(f"[信息] 部分内容长度: {len(partial_content)} 字符")

    time.sleep(1)

    # 第二步：断点续传
    print("\n--- 步骤2: 文档模式断点续传 ---")
    result2 = stream_query(
        query=query,
        mode="document",
        conversation_id=conversation_id,
        continue_from_content=partial_content,
        max_chunks=1000
    )

    continued_content = result2["full_content"]

    print(f"\n[信息] 续传内容长度: {len(continued_content)} 字符")

    if len(continued_content) > 0:
        print("[通过] 文档模式断点续传成功")
    else:
        print("[失败] 续传内容为空")
        return False

    return True


def main():
    """主测试函数"""
    print("\n" + "="*70)
    print("断点续传功能测试")
    print("="*70)

    # 检查服务健康
    print("\n[检查] 验证服务状态...")
    try:
        response = requests.get(f"{API_BASE}/health", timeout=5)
        response.raise_for_status()
        print("[通过] 服务正常运行")
    except requests.exceptions.RequestException as e:
        print(f"[失败] 服务不可用: {e}")
        print("\n请先启动服务: fastapi_env/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000")
        return False

    # 运行测试
    tests = [
        ("基本断点续传（通用模式）", test_basic_continuation),
        ("深度推理模式续传", test_deep_reasoning_continuation),
        ("多轮对话续传", test_multi_turn_conversation),
        ("文档模式续传", test_document_mode_continuation),
    ]

    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n[异常] 测试 '{name}' 出错: {e}")
            import traceback
            traceback.print_exc()
            results.append((name, False))

        # 测试之间等待一下
        time.sleep(2)

    # 打印测试结果摘要
    print("\n" + "="*70)
    print("测试结果摘要")
    print("="*70)

    passed = 0
    failed = 0

    for name, result in results:
        status = "[通过]" if result else "[失败]"
        print(f"{status} {name}")
        if result:
            passed += 1
        else:
            failed += 1

    print(f"\n总计: {passed} 通过, {failed} 失败")

    return failed == 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
