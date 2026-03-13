import sys
import os

# 添加当前工作目录到Python路径
sys.path.append(os.getcwd())

from operator import itemgetter
from langchain_core.output_parsers import StrOutputParser
from langchain_community.utilities import SQLDatabase
from langchain.chains.sql_database.query import create_sql_query_chain
from langchain_openai import ChatOpenAI
from langchain_community.tools import QuerySQLDatabaseTool
from langchain.prompts import PromptTemplate
from langchain_core.runnables import RunnablePassthrough

from utils.llm_utils import BASE_MODEL_CONFIG

db = SQLDatabase.from_uri("mysql+pymysql://root:wsb5858.@localhost:3306/test")
print(db.get_usable_table_names())

chatmodel = ChatOpenAI(
    model=BASE_MODEL_CONFIG['qwen2']['model'],
    openai_api_key=BASE_MODEL_CONFIG['qwen2']['api_key'],
    openai_api_base=BASE_MODEL_CONFIG['qwen2']['base_url'],
    # temperature=0
)

query_chain = create_sql_query_chain(
    llm=chatmodel,
    db=db
)

# query_chain.get_prompts()[0].pretty_print()
# res_sql = query_chain.invoke({"question": "查询各科成绩最高的学生的信息"})
# format_sql = (res_sql.split("SQLQuery")[1].split("SQLResult")[0]).replace("```sql", "").replace("```", "").strip()
# print("得到的sql:----------->", format_sql)

# db.run(res_sql['SQLQuery'])
exector_sql = QuerySQLDatabaseTool(db=db)

answer_prompt = PromptTemplate.from_template("""
    请根据用户的问题，生成sql语句并执行sql语句的结果，最后请使用中文回答
    Question:{question}
    SQL Query:{query}
    SQL Result:{result}
    Answer:
    """)
query_chain = query_chain | (
    lambda x: (x.split("SQLQuery")[1].split("SQLResult")[0]).replace("```sql", "").replace("```", "").strip(":"))

answer_chain = answer_prompt | chatmodel | StrOutputParser()

# chain = RunnablePassthrough.assign(query=query_chain).assign(result=itemgetter("result") | exector_sql) | answer_chain
chain = (
        RunnablePassthrough.assign(query=query_chain)
        .assign(
            result=lambda x: exector_sql.invoke({"query": x["query"]})
        )
        | answer_chain
)

res_data = chain.invoke({"question": "查询各科成绩最高的学生的主要信息以及对应的课程名"})
print(res_data)
