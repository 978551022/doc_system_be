from typing import Optional, List
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field
from langchain_core.runnables import RunnablePassthrough
from langchain.output_parsers import PydanticOutputParser

from utils.llm_utils import chatmodel


# noinspection PyCompatibility
class Person(BaseModel):
    '''
    关于一个人的数据模型
    '''
    name: Optional[str] = Field(default=None, description="表示人的名字")
    age: Optional[int] = Field(default=None, description="表示人的年龄")
    height_in_meters: Optional[str] = Field(default=None, description="表示人的身高")


class ManyPeople(BaseModel):
    people: List[Person] = Field(default=[], description="人员列表")


# Create parser

parser = PydanticOutputParser(pydantic_object=ManyPeople)

# Update prompt to include format instructions
prompt = ChatPromptTemplate.from_messages([
    ('system', '你是一个专业的信息提取算法，专门从中文文本中提取结构化信息。{format_instructions}'),
    ('human', '{text}')
])

# Update chain
chain = (
        {'text': RunnablePassthrough(), 'format_instructions': lambda _: parser.get_format_instructions()}
        | prompt
        | chatmodel
        | parser
)
if __name__ == "__main__":
    result = chain.invoke({'text': '黑暗的巷尾走来一位20左右的女神，隐约看着身高1.7米，旁边是她的帅气男朋友黑色短发1.85'})
    print(result)
