import bs4
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import WebBaseLoader
from langchain_chroma import Chroma
from langchain.prompts import ChatPromptTemplate
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain.chains import create_retrieval_chain
from langchain_core.prompts import MessagesPlaceholder
from langchain.chains import create_history_aware_retriever
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_community.chat_message_histories import ChatMessageHistory

from utils.llm_utils import chatmodel
# from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_huggingface import HuggingFaceEmbeddings

# 保存聊天记录
chat_store = {}


def get_session_history(session_id: str):
    if session_id not in chat_store:
        chat_store[session_id] = ChatMessageHistory()
    return chat_store[session_id]


class RAGSystem:
    """RAG问答系统类，封装了从数据加载到回答生成的完整流程"""

    def __init__(self, vector_db_path="/Users/wushibo/some_code/BE/Demo/FastApi/chroma_db"):
        """初始化RAG系统"""
        self.vector_db_path = vector_db_path
        self.vectorstore = None
        self.retriever = None
        self.result_with_history_chain = None

    def load_documents(self, urls):
        """加载指定URL的文档"""
        loader = WebBaseLoader(web_paths=urls, bs_kwargs=dict(
            parse_only=bs4.SoupStrainer(attrs={'class': ['act_title', 'detail-top', 'content-box __imgtext-content']})
        ))
        return loader.load()

    def process_documents(self, docs):
        """处理文档：切割、去重"""
        # 大文本切割
        spliter = RecursiveCharacterTextSplitter(chunk_size=200, chunk_overlap=50)

        # 合并所有文档的 chunks
        all_chunks = []
        for i, doc in enumerate(docs):
            chunks = spliter.split_documents([doc])
            all_chunks.extend(chunks)
            print(f"Document {i + 1} 切割为 {len(chunks)} 个 chunk")

        # 对所有文档块进行去重
        unique_chunks = []
        seen_content = set()
        for chunk in all_chunks:
            content_hash = hash(chunk.page_content)
            if content_hash not in seen_content:
                seen_content.add(content_hash)
                unique_chunks.append(chunk)

        print(f"所有文档共切割为 {len(all_chunks)} 个 chunk，去重后剩余 {len(unique_chunks)} 个 chunk")

        return unique_chunks

    def setup_vectorstore(self, chunks):
        """创建向量存储"""
        # 使用HuggingFaceEmbeddings作为嵌入模型，指定本地模型路径
        self.vectorstore = Chroma.from_documents(
            documents=chunks,
            persist_directory=self.vector_db_path,
            embedding=HuggingFaceEmbeddings(
                model_name="./models/all-MiniLM-L6-v2",
                model_kwargs={"device": "cpu"},
                encode_kwargs={"normalize_embeddings": True}
            )
        )

    def setup_retriever(self):
        """创建检索器"""
        self.retriever = self.vectorstore.as_retriever(
            search_kwargs={
                "k": 10,  # 先获取更多结果，用于后续去重
            }
        )

    def setup_chains(self):
        """设置链式调用"""
        # 定义提示模板
        system_prompt = """
        你是一个知识问答助手，请根据提供的上下文内容回答用户的问题。
        如果上下文没有相关信息，请回答'不知道'。
        
        上下文：
        {context}
        
        """
        prompt = ChatPromptTemplate.from_messages(
            [
                ('system', system_prompt),
                MessagesPlaceholder(variable_name="chat_history"),
                ('human', '{input}')
            ]
        )

        contextualize_q_system_prompt = """
        给定一个聊天历史和最近用户的提问信息，它可能引用聊天历史中的上下文，制定一个可以在没有聊天历史的情况下理解的独立问题。
        不要回答这个问题，只是在需要时重新表述它，否则就原样返回
        """

        retriever_history_temp = ChatPromptTemplate.from_messages(
            [
                ('system', contextualize_q_system_prompt),
                MessagesPlaceholder(variable_name="chat_history"),
                ('human', '{input}')
            ]
        )

        # 创建文档链
        document_chain = create_stuff_documents_chain(
            llm=chatmodel,
            prompt=prompt,
            document_variable_name="context"
        )

        # 创建历史感知检索器
        retriever_chain = create_history_aware_retriever(
            llm=chatmodel,
            retriever=self.retriever,
            prompt=retriever_history_temp
        )

        # 创建完整的检索链
        retrieval_chain = create_retrieval_chain(
            retriever_chain,
            document_chain
        )

        # 创建带历史记录的链式调用
        self.result_with_history_chain = RunnableWithMessageHistory(
            retrieval_chain,
            get_session_history,
            input_messages_key="input",
            history_messages_key="chat_history",
            output_messages_key="answer"
        )

    def deduplicate_results(self, docs):
        """对检索结果进行去重处理"""
        unique_docs = []
        seen_content = set()
        for doc in docs:
            # 计算文档内容的哈希值，用于去重
            content_hash = hash(doc.page_content)
            if content_hash not in seen_content:
                seen_content.add(content_hash)
                unique_docs.append(doc)
        return unique_docs

    def initialize(self, urls):
        """初始化整个RAG系统"""
        print("=== 开始初始化RAG系统 ===")
        # 1. 加载文档
        docs = self.load_documents(urls)

        # 2. 处理文档
        chunks = self.process_documents(docs)

        # 3. 设置向量存储
        self.setup_vectorstore(chunks)

        # 4. 设置检索器
        self.setup_retriever()

        # 5. 设置链式调用
        self.setup_chains()

        print("=== RAG系统初始化完成 ===")

    def ask_question(self, question, session_id="zs123"):
        """向RAG系统提问"""
        if not self.result_with_history_chain:
            raise ValueError("RAG系统尚未初始化，请先调用initialize方法")

        result = self.result_with_history_chain.invoke(
            {"input": question},
            {"configurable": {'session_id': session_id}}
        )
        return result

    def run_demo(self):
        """运行演示"""
        # 初始化系统
        urls = [
            "https://www.kepuchina.cn/article/articleinfo?business_type=100&classify=0&ar_id=637113",
            "http://www.rcees.cas.cn/kx/kxpj/kpwz/202412/t20241230_7511906.html",
            "https://cloud.kepuchina.cn/newSearch/imgText?id=7370569018039435264"
        ]
        self.initialize(urls)

        # 执行链式调用
        print("\n=== 开始演示问答 ===")

        # 第一次提问
        user_query = "如何优化现在的生态环境"
        result = self.ask_question(user_query)
        print("第一次回答:", result['answer'])

        # 第二次提问，基于历史上下文
        result1 = self.ask_question("简述生态服务是什么")
        print("第二次回答:", result1['answer'])

        # 对检索结果进行去重处理
        unique_docs = self.deduplicate_results(result1['context'])

        # 输出结果
        print("\n=== 链式调用结果 ===")
        print(f"输入问题: {result1['input']}")
        print(f"回答: {result1['answer']}")

        print("\n=== 检索到的相关文档 ===")
        for i, doc in enumerate(unique_docs[:3]):
            print(f"文档 {i + 1}: {doc.page_content[:200]}...")


# if __name__ == "__main__":
#     # 创建RAG系统实例
#     rag_system = RAGSystem()
#     # 运行演示
#     rag_system.run_demo()
