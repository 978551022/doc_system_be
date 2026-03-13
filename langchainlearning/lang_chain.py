import sys
import os
from langchain.schema import HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain.prompts import MessagesPlaceholder
from langchain_community.chat_message_histories import ChatMessageHistory
from langchain_core.runnables.history import RunnableWithMessageHistory

# Add the parent directory to the Python path to allow importing from utils
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.llm_utils import chatmodel

# 进行对话
messages = [HumanMessage(content="你好，请简单介绍一下你自己")]

result = chatmodel.invoke(messages)

paser = StrOutputParser()
# res_data = paser.invoke(result)
# print(res_data)
prompt_template = ChatPromptTemplate.from_messages([
    ('system', '你是一名优秀的软件开发工程师请使用{language}语言回答我的一些问题'),
    MessagesPlaceholder(variable_name="my_msg")
    # ('user', '{text}')
])

chain = prompt_template | chatmodel | paser

# 保存聊天记录
chat_store = {

}


def get_session_history(session_id: str):
    if session_id not in chat_store:
        chat_store[session_id] = ChatMessageHistory()
    return chat_store[session_id]


do_message = RunnableWithMessageHistory(
    chain,
    get_session_history,
    input_messages_key="my_msg"
)

config = {'configurable': {'session_id': 'zs123'}}

# # 第一轮
# resp = do_message.invoke(
#     {"my_msg": [HumanMessage(content="你好，请简单介绍一下你自己")], "language": "中文"},
#     config=config
# )
# print(resp, '\n', '------------------')
#
# # 第二轮
# resp2 = do_message.invoke(
#     {"my_msg": [HumanMessage(content="你为何要起这个名字")], "language": "中文"},
#     config=config
# )
# print(resp2)
#
# # 第三轮流式输出
# config = {'configurable': {'session_id': 'ls123'}}
# for strem_resp in do_message.stream(
#         {"my_msg": [HumanMessage(content="请简述mysql存储原理")],
#          "language": "中文"}, config=config):
#     print(strem_resp, end="", flush=True)

# print("历史记录:", '\n', '-----------------', chat_store)


# # 使用自定义嵌入embedding
# embeddings = SimpleEmbeddings()
#
# # 实例化向量化数据库
# vector_store = Chroma.from_documents(
#     documents=long_documents,
#     embedding=embeddings
# )  # 向量化
# # 4. 创建检索器
# retriever = vector_store.as_retriever()
# print("\n检索器配置:")
# print(retriever)
#
# # 相似度计算
# similarity = vector_store.similarity_search_with_score("机器学习模型训练流程", k=3)  # 相似度计算
# print("\n相似度搜索结果:")
# for doc, score in similarity:
#     print(f"\n文档源: {doc.metadata.get('source', '未知')}")
#     print(f"相似度得分: {score:.4f}")
#     # print(f"文档内容预览: {doc.page_content[:100]}...")


# vector_store = Chroma.from_documents(
#     documents=long_documents,
#     embedding=OpenAIEmbeddings(
#         model=BASE_MODEL_CONFIG['qwen2']['model'],
#         openai_api_key=BASE_MODEL_CONFIG['qwen2']['api_key']
#     )
# )  # 向量化
# similarity = vector_store.similarity_search_with_score("机器学习模型训练流程", k=3)  # 相似度计算
# print("\n相似度搜索结果:", similarity)
