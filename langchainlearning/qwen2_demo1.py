from langchain_chroma import Chroma
from langchain_core.runnables import RunnableLambda
from langchain_community.embeddings import DashScopeEmbeddings

from utils.llm_utils import BASE_MODEL_CONFIG
from langchainlearning.long_documents import long_documents


# 文档数据


def setup_vector_store(documents):
    """设置向量数据库"""
    # 使用专门为阿里云百炼设计的 DashScopeEmbeddings
    embedding = DashScopeEmbeddings(
        model="text-embedding-v2",
        dashscope_api_key=BASE_MODEL_CONFIG['qwen2']['api_key']
    )

    # 创建向量存储
    vector_store = Chroma.from_documents(
        documents=documents,
        embedding=embedding,
        persist_directory="./chroma_db_qwen"  # 持久化存储
    )

    return vector_store


def calculate_similarity_scores(vector_store, query, k=2):
    """计算并显示相似度分数"""
    # 使用带分数的相似度搜索
    similar_docs_with_scores = vector_store.similarity_search_with_score(query, k=k)
    return similar_docs_with_scores


def main():
    """主函数"""
    try:
        # 1. 设置向量数据库
        vector_store = setup_vector_store(long_documents)

        # 检索器
        retriever = RunnableLambda(vector_store.similarity_search).bind(k=1)
        # print(retriever.batch(['pytorch', 'CNN']))

        # 2. 测试查询
        test_queries = [
            "机器学习模型训练的基本步骤是什么？",
            "LangChain有哪些核心组件？",
            "如何构建一个人工智能应用？"
        ]

        for query in test_queries:
            print(f"\n查询: {query}")
            # 只计算和输出详细相似度分数
            similar_docs_with_scores = calculate_similarity_scores(vector_store, query)

            # 去重处理：使用文档内容作为唯一标识
            unique_docs = {}
            for doc, score in similar_docs_with_scores:
                # 使用文档内容的前100个字符作为唯一标识
                doc_id = doc.page_content[:100]
                if doc_id not in unique_docs or score < unique_docs[doc_id][1]:
                    unique_docs[doc_id] = (doc, score)

            # 转换回列表并按相似度分数排序（分数越低越相似）
            unique_docs_list = sorted(unique_docs.values(), key=lambda x: x[1])

            # 提取并简化输出相似度结果
            print("\n相似度结果:")
            for i, (doc, score) in enumerate(unique_docs_list):
                print(f"文档 {i + 1} ({doc.metadata.get('source', '未知')}): {score:.4f}")

            print("-" * 50)

    except Exception as e:
        print(f"错误: {e}")
        print("请检查API密钥和网络连接")


if __name__ == "__main__":
    main()
