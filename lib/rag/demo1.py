import os.path

import lancedb
from langchain_community.vectorstores import LanceDB
from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableParallel, RunnablePassthrough

from utils.llm_utils import chatmodel

loader = TextLoader("/Users/wushibo/Desktop/提示词.txt", encoding="utf-8")
documents = loader.load()

text_spliter = RecursiveCharacterTextSplitter(
    chunk_size=500,
    chunk_overlap=0,
    length_function=len,
    is_separator_regex=False,
    separators=["\n\n", "\n", ".", "!", "。", "！", "？", "，", ",", ";", ":", " ", ""]
)

docs = text_spliter.split_documents(documents)
import os

# Check if the model path exists, if not, use the model name directly
model_path = "./models/all-MiniLM-L6-v2"
if os.path.exists(model_path):
    embeddings = HuggingFaceEmbeddings(model_name=model_path)
else:
    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")

db_path = os.path.join(os.path.dirname(os.path.dirname(os.getcwd())), "lanceDB")
connect = lancedb.connect(db_path)

# Create or get table
table_name = "my_lancedb_vectors"
try:
    # Try to open existing table
    table = connect.open_table(table_name)
    vector_store = LanceDB(connection=connect, table_name=table_name, embedding=embeddings)
except:
    # If table doesn't exist, create it
    vector_store = LanceDB.from_documents(docs, embeddings, connection=connect, table_name=table_name)

query = "输出最符合git提交规范的内容"
# res = vector_store.similarity_search_with_score(query, k=3)
# for doc, score in res:
#     print('----------------')
#     print("score:", score)
#     print("content:", doc.page_content)


retrieval = vector_store.as_retriever(search_kwargs={"k": 3})
template = """
answer question based only on the following context:
{context}
Question:{question}
"""

prompt = ChatPromptTemplate.from_template(template)

output_parser = StrOutputParser()

start_retriever = RunnableParallel(
    {"context": retrieval, "question": RunnablePassthrough()}
)

chain = start_retriever | prompt | chatmodel | output_parser

result = chain.invoke(query)
print(result)