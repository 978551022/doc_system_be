"""
简历解析服务
提供简历解析能力，集成到智能检索流程中
"""

import logging
import torch
from pathlib import Path
from typing import Dict, Any, Optional
from .training.model import ResumeParserModel, MODEL_CONFIG
from .file_parsers.parser_factory import ParserFactory

logger = logging.getLogger("app.docsearch.resume_parser")


class ResumeParseService:
    """简历解析服务单例"""

    _instance: Optional["ResumeParseService"] = None
    _model: Optional[ResumeParserModel] = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, model_path: Optional[str] = None):
        """
        初始化简历解析服务

        Args:
            model_path: 训练好的模型权重路径
        """
        if self._model is not None:
            return  # 已初始化

        try:
            device = "mps" if torch.backends.mps.is_available() else "cpu"
            logger.info(f"初始化简历解析模型，设备: {device}")

            self._model = ResumeParserModel(
                model_name=MODEL_CONFIG["base_model"],
                device=device,
                dtype=torch.float32
            )

            # 加载训练权重
            if model_path and Path(model_path).exists():
                logger.info(f"加载训练权重: {model_path}")
                state_dict = torch.load(model_path, map_location=device)
                self._model.load_state_dict(state_dict, strict=False)
                logger.info("训练权重加载完成")
            else:
                logger.info("使用基础模型（未加载训练权重）")

            self._model.eval()
            self._device = device

            param_count = sum(p.numel() for p in self._model.parameters()) / 1e6
            logger.info(f"简历解析模型初始化完成，参数量: {param_count:.2f}M")

        except Exception as e:
            logger.error(f"初始化简历解析服务失败: {str(e)}", exc_info=True)
            self._model = None

    def is_available(self) -> bool:
        """检查模型是否可用"""
        return self._model is not None

    def parse_resume_text(self, resume_text: str) -> Dict[str, Any]:
        """
        解析简历文本

        Args:
            resume_text: 简历文本内容

        Returns:
            解析结果字典
        """
        if not self._model:
            raise RuntimeError("简历解析模型未初始化")

        if not resume_text or len(resume_text.strip()) < 50:
            return {
                "success": False,
                "error": "简历内容太短",
                "data": None
            }

        try:
            with torch.no_grad():
                result = self._model.parse_resume(resume_text)

            return {
                "success": True,
                "error": None,
                "data": result
            }

        except Exception as e:
            logger.error(f"简历解析失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "data": None
            }

    async def parse_resume_file(self, file_path: str) -> Dict[str, Any]:
        """
        解析简历文件

        Args:
            file_path: 简历文件路径

        Returns:
            解析结果字典
        """
        if not self._model:
            raise RuntimeError("简历解析模型未初始化")

        try:
            # 使用解析器提取文本
            parser = ParserFactory.get_parser(file_path)
            if not parser:
                return {
                    "success": False,
                    "error": f"不支持的文件格式: {Path(file_path).suffix}",
                    "data": None
                }

            parse_result = await parser.parse(file_path)
            resume_text = parse_result.get("text", "")

            if not resume_text or len(resume_text.strip()) < 50:
                return {
                    "success": False,
                    "error": "简历内容太短或解析失败",
                    "data": None
                }

            # 使用模型解析
            with torch.no_grad():
                result = self._model.parse_resume(resume_text)

            return {
                "success": True,
                "error": None,
                "data": result
            }

        except Exception as e:
            logger.error(f"简历文件解析失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "data": None
            }

    def can_parse_query(self, query: str) -> bool:
        """
        判断查询是否应该使用简历解析模型

        Args:
            query: 用户查询

        Returns:
            是否使用简历解析模型
        """
        # 简历相关的关键词
        resume_keywords = [
            "简历", "个人", "信息", "经验", "项目", "技能",
            "学历", "学校", "专业", "工作", "职位", "公司",
            "解析", "提取", "分析简历", "简历信息",
            "基本信息", "工作经历", "项目经验", "教育背景"
        ]

        query_lower = query.lower()
        return any(keyword in query_lower for keyword in resume_keywords)


# 全局服务实例
_resume_service: Optional[ResumeParseService] = None


def get_resume_service(model_path: Optional[str] = None, force_reload: bool = False) -> ResumeParseService:
    """
    获取简历解析服务实例

    Args:
        model_path: 模型路径
        force_reload: 是否强制重新加载模型

    Returns:
        ResumeParseService实例
    """
    global _resume_service

    if _resume_service is None or force_reload:
        _resume_service = ResumeParseService(model_path=model_path)

    return _resume_service


def is_resume_query(query: str, document_id: Optional[str] = None, model_path: Optional[str] = None) -> bool:
    """
    判断是否应该使用简历解析

    判断条件：
    1. 查询包含简历相关关键词
    2. 有上传的文档
    3. 文档类型可能是简历（根据扩展名判断）

    Args:
        query: 用户查询
        document_id: 文档ID
        model_path: 模型路径

    Returns:
        是否使用简历解析
    """
    # 先检查是否有文档
    if not document_id:
        return False
    
    # 先检查查询关键词（使用临时服务实例）
    temp_service = get_resume_service(model_path=model_path)
    if not temp_service.can_parse_query(query):
        return False
    
    # 如果查询匹配，再检查服务是否可用
    service = get_resume_service(model_path=model_path)
    if not service.is_available():
        return False
    
    # 如果有文档，检查是否可能是简历
    if document_id:
        # TODO: 这里可以添加文档类型判断逻辑
        # 目前简单返回True
        return True

    return True
