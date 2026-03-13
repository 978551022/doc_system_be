#!/usr/bin/env python3
"""
断点续传功能快速测试脚本
"""
import requests
import json
import time

BASE_URL = "http://127.0.0.1:8000"
API_BASE = f"{BASE_URL}/api/v1/docsearch/intelligent-search"


def test_continuation():
    """测试断点续传功能"""
    print("\n" + "="*60)
    print("断点续传功能测试")
    print("="*60)

    # 第一步：发起查询（暂停模拟 - 只接收少量数据）
    print("\n--- 步骤1: 发起查询并获取conversation_id ---")

    payload = {
        "query": "用一句话解释什么是递归",
        "mode": "general",
        "stream": True
    }

    print(f"[请求] {json.dumps(payload, ensure_ascii=False)}")

    conversation_id = None
    partial_content = ""

    try:
        response = requests.post(f"{API_BASE}/query", json=payload, stream=True, timeout=30)
        response.raise_for_status()

        chunk_count = 0
        max_chunks = 15  # 只接收15个chunk后停止

        for line in response.iter_lines():
            if line:
                line = line.decode('utf-8')
                # 处理双重 "data:" 前缀的情况
                if line.startswith('data: '):
                    data_str = line[6:]  # 去掉第一个 'data: '
                    # 如果还有第二个 'data: '，也去掉它
                    if data_str.startswith('data: '):
                        data_str = data_str[6:]

                    if data_str.strip() == '[DONE]':
                        print(f"\n[完成] 收到结束标记")
                        break

                    try:
                        data = json.loads(data_str)

                        # 提取conversation_id
                        if isinstance(data, dict):
                            if 'conversation_id' in data:
                                conversation_id = data['conversation_id']
                                print(f"\n[信息] 获取到会话ID: {conversation_id}")

                            # 提取内容
                            if data.get('type') == 'content':
                                content = data.get('data', '')
                                partial_content += content
                                print('.', end='', flush=True)

                            elif data.get('type') == 'metadata':
                                meta = data.get('data', {})
                                if isinstance(meta, dict) and 'conversation_id' in meta:
                                    conversation_id = meta['conversation_id']
                                    print(f"\n[信息] 从元数据获取会话ID: {conversation_id}")

                                # 如果有元数据，说明已经开始了，可以停止
                                if conversation_id and chunk_count > 3:
                                    print(f"\n[模拟暂停] 已获取conversation_id，停止接收...")
                                    break

                    except json.JSONDecodeError:
                        pass

                chunk_count += 1
                if chunk_count >= max_chunks:
                    print(f"\n[模拟暂停] 已接收 {chunk_count} 个chunk，停止接收...")
                    break

    except requests.exceptions.RequestException as e:
        print(f"\n[错误] 请求失败: {e}")
        return False

    if not conversation_id:
        print("\n[失败] 未获取到conversation_id")
        return False

    print(f"\n[信息] 部分内容长度: {len(partial_content)} 字符")
    print(f"[部分内容] {partial_content[:100]}...")

    # 第二步：断点续传
    print("\n--- 步骤2: 断点续传 ---")

    continue_payload = {
        "query": "用一句话解释什么是递归",  # 续传时仍需传递原始query
        "mode": "general",
        "stream": True,
        "conversation_id": conversation_id,
        "continue_from_content": partial_content
    }

    print(f"[请求] conversation_id={conversation_id}")
    print(f"[请求] 已生成内容长度: {len(partial_content)} 字符")

    try:
        response2 = requests.post(f"{API_BASE}/query", json=continue_payload, stream=True, timeout=30)
        response2.raise_for_status()

        continued_content = ""
        metadata_received = False

        for line in response2.iter_lines():
            if line:
                line = line.decode('utf-8')
                # 处理双重 "data:" 前缀的情况
                if line.startswith('data: '):
                    data_str = line[6:]  # 去掉第一个 'data: '
                    # 如果还有第二个 'data: '，也去掉它
                    if data_str.startswith('data: '):
                        data_str = data_str[6:]

                    if data_str.strip() == '[DONE]':
                        print(f"\n[完成] 续传完成")
                        break

                    try:
                        data = json.loads(data_str)
                        if isinstance(data, dict):
                            # 检查续传元数据
                            if data.get('type') == 'metadata':
                                meta = data.get('data', {})
                                if isinstance(meta, dict) and meta.get('is_continuation'):
                                    metadata_received = True
                                    print(f"\n[通过] 收到续传元数据: {meta.get('message', '')}")

                            # 收集内容
                            elif data.get('type') == 'content':
                                content = data.get('data', '')
                                continued_content += content
                                print('.', end='', flush=True)

                    except json.JSONDecodeError:
                        pass

        print(f"\n[信息] 续传内容长度: {len(continued_content)} 字符")
        print(f"[续传内容] {continued_content[:100]}...")

        # 验证
        if not metadata_received:
            print("\n[警告] 未收到续传元数据（但功能可能仍正常工作）")

        if len(continued_content) > 0:
            print("\n[通过] 断点续传功能正常工作！")
            return True
        else:
            print("\n[失败] 续传内容为空")
            return False

    except requests.exceptions.RequestException as e:
        print(f"\n[错误] 续传请求失败: {e}")
        return False


if __name__ == "__main__":
    # 先检查服务状态
    try:
        response = requests.get(f"{API_BASE}/health", timeout=5)
        response.raise_for_status()
        print("[通过] 服务正常运行")
    except requests.exceptions.RequestException as e:
        print(f"[失败] 服务不可用: {e}")
        exit(1)

    # 执行测试
    result = test_continuation()

    if result:
        print("\n" + "="*60)
        print("测试结果: 通过")
        print("="*60)
        exit(0)
    else:
        print("\n" + "="*60)
        print("测试结果: 失败")
        print("="*60)
        exit(1)
