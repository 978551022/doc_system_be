from utils.llm_utils import chatmodel
from langchain.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough

message = """
使用提供的上下文回答该问题：
{question}
上下文:
{context}
"""

prompt = ChatPromptTemplate.from_messages(['human', message])

chain = {'question': RunnablePassthrough(), 'context': RunnablePassthrough()} | prompt | chatmodel
resp = chain.invoke('请谈一下人生')
print(resp.content)