import os
import json
import requests
import time
from typing import List, Dict, Any, Optional
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_core.documents import Document
from langchain.chains import RetrievalQA
from langchain.prompts import PromptTemplate
import logging
from langchain_community.vectorstores.utils import filter_complex_metadata

# 使用全局日志配置
logger = logging.getLogger("app")

class APIConfig:
    """API配置模型"""
    def __init__(
        self, 
        base_url: str = "http://127.0.0.1:8002",
        main_docs_path: str = "/api/v1/openapi.json",
        subapi_docs_path: str = "/subapi/openapi.json",
        refresh_interval: int = 3600
    ):
        self.base_url = base_url
        self.main_docs_path = main_docs_path
        self.subapi_docs_path = subapi_docs_path
        self.refresh_interval = refresh_interval

class APIDocsRAG:
    """API文档RAG系统"""
    
    def __init__(self, config: APIConfig, chatmodel):
        """初始化RAG系统"""
        self.config = config
        self.chatmodel = chatmodel
        self.vectorstore = None
        self.qa_chain = None
        self.last_refresh_time = 0
        
        # 初始化向量存储
        self._init_vectorstore()
        logger.info("APIDocsRAG系统初始化完成")
    
    def _init_vectorstore(self):
        """初始化向量存储"""
        try:
            # 使用HuggingFaceEmbeddings作为嵌入模型
            embedding = HuggingFaceEmbeddings(
                model_name="./models/all-MiniLM-L6-v2",
                model_kwargs={"device": "cpu"},
                encode_kwargs={"normalize_embeddings": True}
            )
            
            # 创建Chroma向量存储
            self.vectorstore = Chroma(
                persist_directory="./chroma_api_docs",
                embedding_function=embedding
            )
            
            logger.info("向量存储初始化成功")
        except Exception as e:
            logger.error(f"初始化向量存储失败: {str(e)}")
            raise
    
    def _fetch_openapi_docs(self, url: str) -> Dict[str, Any]:
        """获取OpenAPI文档"""
        try:
            # 对于HTTPS请求，跳过证书验证（因为我们使用的是自签名证书）
            response = requests.get(url, timeout=10, verify=False)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"获取OpenAPI文档失败 ({url}): {str(e)}")
            raise
    
    def _parse_openapi_docs(self, openapi_data: Dict[str, Any], api_name: str) -> List[Document]:
        """解析OpenAPI文档为Document对象"""
        documents = []
        
        # 解析基本信息
        info = openapi_data.get("info", {})
        title = info.get("title", "API")
        description = info.get("description", "")
        version = info.get("version", "")
        
        # 基本信息文档
        base_doc = Document(
            page_content=f"# {title} ({api_name})\n\n版本: {version}\n\n描述: {description}",
            metadata={"type": "api_info", "api_name": api_name}
        )
        documents.append(base_doc)
        
        # 解析路径
        paths = openapi_data.get("paths", {})
        for path, methods in paths.items():
            for method, details in methods.items():
                # 解析接口信息
                summary = details.get("summary", "")
                desc = details.get("description", "")
                tags = details.get("tags", [])
                
                # 解析请求参数
                parameters = details.get("parameters", [])
                params_text = "\n请求参数:\n"
                for param in parameters:
                    param_name = param.get("name", "")
                    param_in = param.get("in", "")
                    param_required = param.get("required", False)
                    param_type = param.get("schema", {}).get("type", "")
                    param_desc = param.get("description", "")
                    
                    params_text += f"- {param_name} ({param_in}, {'必填' if param_required else '可选'}, {param_type}): {param_desc}\n"
                
                # 解析请求体
                request_body = details.get("requestBody", {})
                body_text = ""
                if request_body:
                    body_text = "\n请求体:\n"
                    content = request_body.get("content", {})
                    for media_type, media_details in content.items():
                        schema = media_details.get("schema", {})
                        body_text += f"{media_type}: {json.dumps(schema, ensure_ascii=False, indent=2)}\n"
                
                # 解析响应
                responses = details.get("responses", {})
                responses_text = "\n响应:\n"
                for status_code, response_details in responses.items():
                    response_desc = response_details.get("description", "")
                    responses_text += f"{status_code}: {response_desc}\n"
                
                # 构建文档内容
                doc_text = f"# {summary}\n\n" if summary else ""
                doc_text += f"**路径**: {path}\n"
                doc_text += f"**方法**: {method.upper()}\n"
                doc_text += f"**标签**: {', '.join(tags)}\n\n" if tags else "\n"
                doc_text += f"**描述**: {desc}\n\n" if desc else "\n"
                doc_text += params_text
                doc_text += body_text
                doc_text += responses_text
                
                # 创建文档
                document = Document(
                    page_content=doc_text,
                    metadata={
                        "type": "api_endpoint",
                        "api_name": api_name,
                        "path": path,
                        "method": method,
                        "tags": tags
                    }
                )
                documents.append(document)
        
        logger.info(f"解析完成 {len(documents)} 个文档 ({api_name})")
        return documents
    
    def refresh_docs(self, main_openapi_data=None, subapi_openapi_data=None) -> bool:
        """刷新API文档并重建索引
        
        Args:
            main_openapi_data: 直接传入的主应用OpenAPI文档数据，可选
            subapi_openapi_data: 直接传入的子应用OpenAPI文档数据，可选
        """
        current_time = time.time()
        if current_time - self.last_refresh_time < self.config.refresh_interval and not main_openapi_data and not subapi_openapi_data:
            logger.info("文档未到刷新时间")
            return False
        
        logger.info("开始刷新API文档...")
        
        try:
            all_documents = []
            
            # 获取主应用文档
            if main_openapi_data:
                main_documents = self._parse_openapi_docs(main_openapi_data, "main_api")
                all_documents.extend(main_documents)
            else:
                main_docs_url = f"{self.config.base_url}{self.config.main_docs_path}"
                main_openapi_data = self._fetch_openapi_docs(main_docs_url)
                main_documents = self._parse_openapi_docs(main_openapi_data, "main_api")
                all_documents.extend(main_documents)
            
            # 获取子应用文档
            if subapi_openapi_data:
                subapi_documents = self._parse_openapi_docs(subapi_openapi_data, "sub_api")
                all_documents.extend(subapi_documents)
            else:
                subapi_docs_url = f"{self.config.base_url}{self.config.subapi_docs_path}"
                subapi_openapi_data = self._fetch_openapi_docs(subapi_docs_url)
                subapi_documents = self._parse_openapi_docs(subapi_openapi_data, "sub_api")
                all_documents.extend(subapi_documents)
            
            logger.info(f"共获取 {len(all_documents)} 个文档")
            
            # 切割文档
            text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
            split_docs = text_splitter.split_documents(all_documents)
            # 过滤复杂元数据
            split_docs = filter_complex_metadata(split_docs)
            logger.info(f"文档切割完成，共 {len(split_docs)} 个chunk")
            
            # 重建向量存储
            self.vectorstore.add_documents(split_docs)
            
            # 创建检索器
            retriever = self.vectorstore.as_retriever(search_kwargs={"k": 3})
            
            # 创建提示模板
            prompt_template = PromptTemplate(
                template="""你是一个API文档助手，负责回答关于API接口的问题。请根据提供的上下文信息，清晰、准确地回答用户的问题。如果上下文没有相关信息，请回答'不知道'。

上下文：
{context}

问题：
{question}

回答：""",
                input_variables=["context", "question"]
            )
            
            # 创建QA链
            self.qa_chain = RetrievalQA.from_chain_type(
                llm=self.chatmodel,
                chain_type="stuff",
                retriever=retriever,
                return_source_documents=True,
                chain_type_kwargs={"prompt": prompt_template}
            )
            
            self.last_refresh_time = current_time
            logger.info("文档刷新和索引重建完成")
            return True
        except Exception as e:
            logger.error(f"刷新文档失败: {str(e)}")
            return False
    
    def query(self, query: str) -> Dict[str, Any]:
        """查询API文档"""
        if not self.qa_chain:
            # 如果QA链未初始化，先刷新文档
            logger.info("QA链未初始化，尝试刷新文档...")
            success = self.refresh_docs()
            if not success or not self.qa_chain:
                logger.error("索引初始化失败")
                return {
                    "answer": "API文档索引正在构建中，请稍后再试。您可以尝试刷新API文档来加速构建。",
                    "references": [],
                    "success": False
                }
        
        start_time = time.time()
        
        try:
            # 查询
            result = self.qa_chain.invoke(query)
            
            # 格式化参考文档
            references = []
            for doc in result["source_documents"]:
                # 将文档内容转换为字符串格式
                doc_content = f"Content: {doc.page_content[:500]}{'...' if len(doc.page_content) > 500 else ''}\n"
                doc_content += f"Metadata: {doc.metadata}"
                references.append(doc_content)
            
            total_time = time.time() - start_time
            logger.info(f"查询完成，耗时 {total_time:.2f} 秒")
            
            return {
                "answer": result["result"],
                "references": references,
                "success": True,
                "response_time": total_time
            }
        except Exception as e:
            logger.error(f"查询失败: {str(e)}", exc_info=True)
            return {
                "answer": f"查询失败: {str(e)}",
                "references": [],
                "success": False
            }
