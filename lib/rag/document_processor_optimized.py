    async def process_document(self, doc_id: str) -> bool:
        """
        处理文档：切分并创建向量索引，完成后删除原始文件

        Args:
            doc_id: 文档ID

        Returns:
            bool: 处理是否成功
        """
        original_file_path = None
        try:
            # 获取文档记录
            doc = await Document.get(id=doc_id)
            original_file_path = doc.file_path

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
                "collection_name": collection_name,
                "file_path": None  # 清空文件路径
            }).save()

            # 【优化】删除原始文件以节省空间
            if original_file_path and os.path.exists(original_file_path):
                os.remove(original_file_path)
                logger.info(f"已删除原始文件: {original_file_path}")

            logger.info(f"文档处理完成: {doc.filename} (ID: {doc.id})")
            return True

        except Exception as e:
            # 更新状态为处理失败
            await Document.filter(id=doc_id).update(processing_status=3)
            logger.error(f"文档处理失败: {str(e)}")
            return False
