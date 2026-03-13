from langchain_community.utilities import SQLDatabase
from langchain_community.tools.sql_database.tool import QuerySQLDatabaseTool
from langchain_core.messages import SystemMessage, HumanMessage
from langchain.prompts import ChatPromptTemplate
from langchain.agents import create_tool_calling_agent, AgentExecutor
from utils.llm_utils import chatmodel

# 连接数据库
db = SQLDatabase.from_uri("mysql+pymysql://root:wsb5858.@localhost:3306/test")

# 智能提示词，支持自然语言查询
system_prompt = """
你是一个专业的MySQL数据库查询助手，能够理解自然语言并生成准确的SQL查询。请严格按照以下步骤进行：
1. 首先，查看数据库中的所有表名，使用MySQL语法：SHOW TABLES;
2. 对于查询各科最高成绩学生信息的请求，必须查看student、Course和Score表的结构，使用DESCRIBE 表名;
3. 根据用户查询请求和表结构，生成正确的MySQL语法SQL语句;
4. 执行SQL语句，获取查询结果;
5. 请以以下格式输出结果，不得添加任何其他内容：
   查询SQL：[完整的SQL语句]
   查询结果：[查询结果]

注意事项：
- 必须使用MySQL语法进行查询
- 只查询必要的表和字段
- 对于查询各科最高成绩学生信息的请求，必须使用student、Course和Score表
- 确保查询结果准确反映用户的需求
- 必须按照指定格式输出结果
"""

# 创建提示词模板
agent_prompt = ChatPromptTemplate.from_messages([
    SystemMessage(content=system_prompt),
    HumanMessage(content="{input}"),
    ("placeholder", "{agent_scratchpad}")
])

# 初始化SQL工具
execute_sql = QuerySQLDatabaseTool(db=db)
tools = [execute_sql]

# 创建代理
agent = create_tool_calling_agent(chatmodel, tools, agent_prompt)

# 创建代理执行器
agent_executor = AgentExecutor(
    agent=agent,
    tools=tools,
    verbose=True,
    max_iterations=15,
    handle_parsing_errors=True
)

# 测试: 查询各科最高成绩学生的信息
query = "查询各科最高成绩学生的信息"
result = agent_executor.invoke({"input": query})

# 解析并格式化输出
output = result['output']
print(output)

# 提取查询结果并进行格式化显示
if "查询结果：" in output:
    # 提取结果部分
    result_part = output.split("查询结果：")[1].strip()
    
    # 移除Decimal包装，只保留数值
    import re
    result_part = re.sub(r'Decimal\(([^)]+)\)', r'\1', result_part)
    
    # 打印格式化后的列表
    print("\n=== 格式化查询结果 ===")
    print("各科最高成绩学生信息：")
    print("-" * 50)
    
    # 提取所有元组数据
    tuples = re.findall(r'\(([^)]+)\)', result_part)
    
    # 遍历并格式化输出每个结果
    for i, tuple_str in enumerate(tuples, 1):
        # 分割元组内的值
        values = [v.strip().strip("'").strip('"') for v in tuple_str.split(', ')]
        if len(values) >= 3:
            course_name, student_name, score = values
            print(f"{i}. 课程: {course_name}, 学生: {student_name}, 最高分: {score}")

