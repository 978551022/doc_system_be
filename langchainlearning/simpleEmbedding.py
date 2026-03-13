from langchain.embeddings.base import Embeddings
from typing import List
import numpy as np


# 2. 创建一个简单的内置嵌入类，避免依赖外部API
class SimpleEmbeddings(Embeddings):
    def __init__(self):
        self.word_list = None

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        # 简单的词袋模型实现
        all_words = set()
        for text in texts:
            words = text.lower().split()
            all_words.update(words)
        self.word_list = list(all_words)

        embeddings = []
        for text in texts:
            words = text.lower().split()
            embedding = [1.0 if word in words else 0.0 for word in self.word_list]
            embeddings.append(embedding)
        return embeddings

    def embed_query(self, text: str) -> List[float]:
        if self.word_list is None:
            # 如果还没有构建词汇表，先初始化
            self.word_list = []

        words = text.lower().split()
        # 使用已构建的词汇表生成嵌入
        embedding = [1.0 if word in words else 0.0 for word in self.word_list]
        return embedding
