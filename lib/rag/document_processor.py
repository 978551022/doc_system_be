import os
import uuid
from typing import List, Optional
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_core.documents import Document as LangchainDocument
from .document_model import Document
import logging

logger = logging.getLogger("app")


class DocumentProcessor:
    """文档处理器，负责文档的存储、切分和向量化"""

    def __init__(self, upload_dir: str = "./uploads", vector_db_path: str = "./chroma_docs"):
        """
        初始化文档处理器

        Args:
            upload_dir: 上传文件存储目录
            vector_db_path: 向量数据库存储路径
        """
        self.upload_dir = upload_dir
        self.vector_db_path = vector_db_path

        # 确保目录存在
        os.makedirs(self.upload_dir, exist_ok=True)
        os.makedirs(self.vector_db_path, exist_ok=True)

        # 延迟加载嵌入模型（不在这里初始化，而是在首次使用时加载）
        self._embeddings = None

    @property
    def embeddings(self):
        """延迟加载嵌入模型"""
        if self._embeddings is None:
            self._embeddings = self._load_embeddings()
        return self._embeddings

    def _load_embeddings(self):
        """
        加载嵌入模型，带有错误处理和重试逻辑

        Returns:
            HuggingFaceEmbeddings实例
        """
        import time
        max_retries = 2
        retry_delay = 1

        for attempt in range(max_retries):
            try:
                logger.info(f"正在加载HuggingFace嵌入模型... (尝试 {attempt + 1}/{max_retries})")
                embeddings = HuggingFaceEmbeddings(
                    model_name="./models/all-MiniLM-L6-v2",
                    model_kwargs={"device": "cpu"},
                    encode_kwargs={"normalize_embeddings": True},
                    show_progress_bar=False  # 避免进度条输出问题
                )
                logger.info("HuggingFace嵌入模型加载成功")
                return embeddings
            except Exception as e:
                logger.warning(f"加载嵌入模型失败 (尝试 {attempt + 1}/{max_retries}): {str(e)}")
                if attempt < max_retries - 1:
                    time.sleep(retry_delay)
                else:
                    # 最后一次尝试失败，抛出异常
                    logger.error("无法加载嵌入模型，请检查模型文件和依赖")
                    raise RuntimeError(f"嵌入模型加载失败: {str(e)}")
    
    async def save_document(
        self, 
        file_content: bytes, 
        filename: str, 
        content_type: Optional[str] = None,
        user_id: Optional[str] = None
    ) -> Document:
        """
        保存上传的文档
        
        Args:
            file_content: 文件内容
            filename: 原始文件名
            content_type: 文件MIME类型
            user_id: 用户ID（可选）
            
        Returns:
            Document: 保存的文档对象
        """
        # 生成唯一文件名
        unique_filename = f"{uuid.uuid4()}_{filename}"
        file_path = os.path.join(self.upload_dir, unique_filename)
        
        # 保存文件
        with open(file_path, "wb") as f:
            f.write(file_content)
        
        # 创建文档记录
        doc = await Document.create(
            filename=filename,
            file_path=file_path,
            file_size=len(file_content),
            content_type=content_type,
            user_id=user_id
        )
        
        logger.info(f"文档已保存: {filename} (ID: {doc.id})")
        return doc
    
    def _split_document(self, content: str, chunk_size: int = 1000, chunk_overlap: int = 100) -> List[LangchainDocument]:
        """
        切分文档内容为小块
        
        Args:
            content: 文档内容
            chunk_size: 块大小
            chunk_overlap: 块重叠大小
            
        Returns:
            List[LangchainDocument]: 切分后的文档块列表
        """
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
            is_separator_regex=False,
        )
        
        # 创建一个Langchain文档对象
        doc = LangchainDocument(page_content=content)
        
        # 切分文档
        splits = text_splitter.split_documents([doc])
        logger.info(f"文档切分为 {len(splits)} 个块")
        return splits
    
    async def process_document(self, doc_id: str) -> bool:
        """
        处理文档：切分并创建向量索引
        
        Args:
            doc_id: 文档ID
            
        Returns:
            bool: 处理是否成功
        """
        try:
            # 获取文档记录
            doc = await Document.get(id=doc_id)
            
            # 更新状态为处理中
            await doc.update_from_dict({"processing_status": 1}).save()
            
            # 根据文件类型读取内容
            if doc.content_type == "application/pdf":
                # 处理PDF文件
                from PyPDF2 import PdfReader
                reader = PdfReader(doc.file_path)
                content = ""
                for page in reader.pages:
                    content += page.extract_text() + "\n"
            else:
                # 处理文本文件
                with open(doc.file_path, "r", encoding="utf-8") as f:
                    content = f.read()
            
            # 切分文档
            doc_chunks = self._split_document(content)
            
            # 为每个文档块添加元数据
            for chunk in doc_chunks:
                chunk.metadata["doc_id"] = str(doc.id)
                chunk.metadata["filename"] = doc.filename
                chunk.metadata["user_id"] = doc.user_id
            
            # 生成集合名称
            collection_name = f"doc_{doc.id}".replace("-", "_")
            
            # 创建向量存储
            vectorstore = Chroma.from_documents(
                documents=doc_chunks,
                embedding=self.embeddings,
                persist_directory=self.vector_db_path,
                collection_name=collection_name
            )
            
            # 更新文档记录
            await doc.update_from_dict({
                "processing_status": 2,
                "collection_name": collection_name
            }).save()
            
            logger.info(f"文档处理完成: {doc.filename} (ID: {doc.id})")
            return True
            
        except Exception as e:
            # 更新状态为处理失败
            await Document.filter(id=doc_id).update(processing_status=3)
            logger.error(f"文档处理失败: {str(e)}")
            return False
    
    async def generate_summary(self, doc_id: str, llm) -> Optional[str]:
        """
        生成文档摘要
        
        Args:
            doc_id: 文档ID
            llm: 语言模型实例
            
        Returns:
            Optional[str]: 文档摘要
        """
        try:
            # 获取文档记录
            doc = await Document.get(id=doc_id)
            
            # 根据文件类型读取内容
            if doc.content_type == "application/pdf":
                # 处理PDF文件
                from PyPDF2 import PdfReader
                reader = PdfReader(doc.file_path)
                content = ""
                for page in reader.pages:
                    content += page.extract_text() + "\n"
            else:
                # 处理文本文件
                with open(doc.file_path, "r", encoding="utf-8") as f:
                    content = f.read()
            
            # 生成摘要提示词
            prompt = f"""
            请为以下文档内容生成一个简洁的摘要：
            
            {content[:4000]}  # 限制内容长度以避免超出模型上下文窗口
            
            摘要:
            """
            
            # 调用语言模型生成摘要
            response = await llm.acall(prompt)
            summary = response.content if hasattr(response, 'content') else str(response)
            
            # 更新文档记录
            await doc.update_from_dict({"summary": summary}).save()
            
            logger.info(f"文档摘要生成完成: {doc.filename} (ID: {doc.id})")
            return summary
            
        except Exception as e:
            logger.error(f"文档摘要生成失败: {str(e)}")
            return None
    
    def search_similar_documents(self, query: str, collection_name: str, k: int = 4) -> List[LangchainDocument]:
        """
        搜索相似文档片段
        
        Args:
            query: 查询文本
            collection_name: 集合名称
            k: 返回结果数量
            
        Returns:
            List[LangchainDocument]: 相似文档片段列表
        """
        try:
            # 加载向量存储
            vectorstore = Chroma(
                persist_directory=self.vector_db_path,
                embedding_function=self.embeddings,
                collection_name=collection_name
            )
            
            # 执行相似度搜索
            results = vectorstore.similarity_search(query, k=k)
            logger.info(f"相似文档搜索完成，返回 {len(results)} 个结果")
            return results
            
        except Exception as e:
            logger.error(f"相似文档搜索失败: {str(e)}")
            return []


# ==================== 单例模式 ====================

# 全局文档处理器实例
_document_processor: Optional[DocumentProcessor] = None
_processor_lock = False  # 简单锁，防止并发创建


def get_document_processor(
    upload_dir: str = "./uploads",
    vector_db_path: str = "./chroma_docs"
) -> DocumentProcessor:
    """
    获取文档处理器单例实例

    Args:
        upload_dir: 上传文件存储目录
        vector_db_path: 向量数据库存储路径

    Returns:
        DocumentProcessor单例实例
    """
    global _document_processor, _processor_lock

    if _document_processor is None:
        if _processor_lock:
            # 防止并发创建，等待已有实例完成初始化
            import time
            while _processor_lock and _document_processor is None:
                time.sleep(0.1)
        else:
            _processor_lock = True
            try:
                logger.info("初始化DocumentProcessor单例...")
                _document_processor = DocumentProcessor(
                    upload_dir=upload_dir,
                    vector_db_path=vector_db_path
                )
                logger.info("DocumentProcessor单例初始化完成")
            except Exception as e:
                logger.error(f"DocumentProcessor初始化失败: {str(e)}")
                _processor_lock = False
                raise
            _processor_lock = False

    return _document_processor