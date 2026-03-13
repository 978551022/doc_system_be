import sys
import os

# 添加项目根目录到搜索路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from langgraph.prebuilt import chat_agent_executor

from utils.llm_utils import chatmodel
from langchain_tavily import TavilySearch
from langchain_core.messages import HumanMessage

# 初始化搜索工具
search = TavilySearch(max_results=2)

# 测试模型绑定工具功能
# if hasattr(chatmodel, 'bind_tools'):
#     model_with_tool = chatmodel.bind_tools([search])
#     queries = ["钢铁侠的演员叫什么？", "复仇者联盟最新版电影哪天上映？"]
#
#     for query in queries:
#         resp = model_with_tool.invoke([HumanMessage(content=query)])
#         print(f"\n查询: {query}")
#         print(f"模型返回: {resp.content}")
#         if hasattr(resp, 'tool_calls') and resp.tool_calls:
#             print(f"工具调用: {resp.tool_calls}")

# 调用代理
if hasattr(chatmodel, 'bind_tools'):
    queries = ["简复朔州属于哪里", "简复复仇者联盟最新版电影哪天上映？"]
    agent_executor = chat_agent_executor.create_tool_calling_executor(chatmodel, [search])

    for query in queries:
        resp = agent_executor.invoke({"messages": [HumanMessage(content=query)]})
        print(f"\n查询: {query}")

        if 'messages' in resp and resp['messages']:
            messages = resp['messages']
            last_message = messages[-1]

            # 收集工具调用记录
            tool_names = [
                call.get('name', 'unknown') if isinstance(call, dict)
                else (call.name if hasattr(call, 'name') else 'unknown')
                for msg in messages
                if hasattr(msg, 'tool_calls') and msg.tool_calls
                for call in msg.tool_calls
            ]

            # 根据是否调用工具打印不同信息
            if tool_names:
                # 调用了工具，打印工具返回结果
                print(f"工具返回: {last_message.content}")
            else:
                # 模型直接返回，打印模型回复
                print(f"模型返回: {last_message.content}")
