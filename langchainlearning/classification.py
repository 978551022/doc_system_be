from utils.llm_utils import BASE_MODEL_CONFIG
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate

model = ChatOpenAI(
    model=BASE_MODEL_CONFIG['qwen2']['model'],
    openai_api_key=BASE_MODEL_CONFIG['qwen2']['api_key'],
    openai_api_base=BASE_MODEL_CONFIG['qwen2']['base_url'],
    temperature=0
)


class Classfication(BaseModel):
    sentiment: str = Field(..., enum=["positive", "negative"], description="文本的情感")
    language: str = Field(..., enum=["中文", "english", "french", "spanlish"], description="文本的语言")
    # 文本的攻击性，0-10
    attack: int = Field(..., enum=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10], description="文本的攻击性")


tagging_prompt = ChatPromptTemplate.from_template(
    """
    请严格按照以下要求从段落中提取信息，并以JSON格式输出：
    1. sentiment：文本的情感，只能是"positive"或"negative"
    2. language：文本的语言，只能是"中文"、"english"、"french"或"spanlish"
    3. attack：文本的攻击性评分，必须是1-10之间的整数（1表示没有攻击性，10表示非常具有攻击性）
    直接返回包含以上三个字段的JSON对象，不要包含其他嵌套结构或解释。
    段落:
    {input}
    """
)

chain = tagging_prompt | model.with_structured_output(Classfication)
result = chain.invoke({"input": "中国人民大学王教授师德败坏，做出的事情让我生气"})
print(result)
