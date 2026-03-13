from langchain_core.documents import Document

long_documents = [
    Document(
        page_content="""
        机器学习模型训练流程

        1. 数据收集：获取高质量的训练数据
        2. 数据预处理：清洗、标准化、特征工程
        3. 模型选择：根据问题选择合适的算法
        4. 模型训练：使用训练数据拟合模型
        5. 模型评估：在测试集上评估性能
        6. 模型部署：将训练好的模型投入生产环境

        注意事项：需要持续监控模型性能并进行迭代优化。
        """,
        metadata={"source": "ML流程指南", "type": "教程", "难度": "初级"}
    ),
    Document(
        page_content="""
        LangChain核心概念

        - Document: 表示文本数据的基类
        - VectorStore: 向量存储接口
        - Chain: 组合多个组件的流水线
        - Agent: 自主决策的智能体
        - Memory: 对话记忆管理

        LangChain简化了构建LLM应用的过程。
        """,
        metadata={"source": "LangChain文档", "type": "技术文档", "框架": "LangChain"}
    )
]