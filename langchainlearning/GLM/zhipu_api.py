from zhipuai import ZhipuAI
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage
from utils.llm_utils import BASE_MODEL_CONFIG

client = ZhipuAI(api_key=BASE_MODEL_CONFIG['glm']['api_key'], base_url=BASE_MODEL_CONFIG['glm']['base_url'])

response = client.chat.completions.create(
    model=BASE_MODEL_CONFIG['glm']['model'],
    messages=[
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Who won the world series in 2020?"},
        {"role": "assistant", "content": "The Los Angeles Dodgers won the World Series in 2020."},
        {"role": "user", "content": "Where was it played?"}
    ],
    stream=False
)
# print(response.choices[0].message.content)


model = ChatOpenAI(model=BASE_MODEL_CONFIG['glm']['model'],
                   api_key=BASE_MODEL_CONFIG['glm']['api_key'],
                   base_url=BASE_MODEL_CONFIG['glm']['base_url'],
                   temperature=0.6)

# #实现带有历史记录的对话
# messages = []
#
# messages.append(HumanMessage(content="你好，请简单介绍一下你自己"))
# response = model.invoke(messages)
# print(response)
# messages.append(HumanMessage(content="你为何要起这个名字"))
# response = model.invoke(messages)
# print(response)
# messages.append(HumanMessage(content="请简述mysql存储原理"))
# response = model.invoke(messages)
# print(response)